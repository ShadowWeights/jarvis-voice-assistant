"""Jarvis's MOUTH: turns text into speech, fully on the laptop (no internet).

How it works, step by step:
  1. The text is cut into sentences.
  2. An AI voice model (called Supertonic) turns each sentence into sound.
     Hindi sentences and English sentences both use the same voice.
  3. While one sentence is playing, the next one is already being prepared
     in the background, so Jarvis doesn't pause between sentences.

Three tricks make Jarvis start talking quickly:
  - MEMORY: a sentence he has said before ("Opening Calculator.") is kept as a
    sound file in the folder voice_cache. Next time it plays at once.
  - NO EMPTY SOUND: the model puts almost a second of silence around every
    sentence. We cut that off.
  - PIECE BY PIECE: the AI brain's answer can be handed over while it is still
    being written. Jarvis says the first words while the rest is on its way.

speak() can also be STOPPED in the middle with stop(): that is what happens
when you press Enter (or the hotkey) while Jarvis is still talking.

Tips for writing Jarvis's lines (found by testing this voice):
  - In Hindi sentences write his name as "Jarvis" (not in Hindi letters).
  - In Hindi sentences write numbers as English words: "eighty percent".
  - In English sentences digits are fine: "80 percent", "7:30 PM".
"""
import hashlib
import io
import os
import queue
import re
import sys
import threading
import time
import wave
import winsound
from pathlib import Path

import numpy as np
import sounddevice as sd
from supertonic import TTS

VOICE = "M5"     # the voice you picked in the voice test (A5)
SPEED = 1.15     # how fast Jarvis talks: 1.0 is calm, 1.3 is very quick
STEPS = 5        # how often the model polishes a sentence: more is a little nicer, but slower (4 to 8)
MODEL_DIR = Path(__file__).parent / "models" / "supertonic3"
KEPT = Path(__file__).parent / "voice_cache"     # the sentences Jarvis remembers as sound
KEPT_MB = 60                                     # how big that folder may get

# Some windows can't show Hindi letters; this stops Python from crashing there.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

_tts = None    # the voice model, loaded once and then reused
_style = None  # the chosen voice
_rate = 44100  # numbers per second of sound (the model tells us the real value)
_stop = threading.Event()            # set when Jarvis must stop talking
_one_at_a_time = threading.Lock()    # so a timer can't start talking in the middle of another sentence
talking = False                      # is Jarvis speaking right now?
quiet_since = 0.0                    # the moment he last stopped speaking (the ears must not take his voice for yours)
watchers = []                        # functions that want to know each sentence he says (his window, face.py)
sound_watchers = []                  # functions that get each piece of his voice as it plays (for the sound bars)


def _show(text):
    """Print what he says, and tell the watchers."""
    print("Jarvis:", text)
    for watcher in watchers:
        try:
            watcher(text)
        except Exception:
            pass


def _load():
    """Load the voice model the first time Jarvis speaks."""
    global _tts, _style, _rate
    if _tts is None:
        if not (MODEL_DIR / "onnx").exists():
            print("(First run: downloading Jarvis's voice, about 400 MB. This happens only once.)")
        _tts = TTS(model_dir=str(MODEL_DIR), auto_download=True)
        _style = _tts.get_voice_style(voice_name=VOICE)
        _rate = _tts.sample_rate
        threading.Thread(target=_tidy_memory, daemon=True).start()


def _sentences(text):
    """Cut the text into sentences. Hindi sentences end with the danda mark (।)."""
    parts = re.split(r"(?<=[.!?।])\s+", text.strip())
    return [part for part in parts if part]


def _language(sentence):
    """Hindi if the sentence has any Hindi letters, otherwise English."""
    return "hi" if re.search(r"[ऀ-ॿ]", sentence) else "en"


def _make_sound(sentence):
    """Turn one sentence into sound: a list of whole numbers, _rate of them per second. None if nothing can be said."""
    # Throw away any character the voice model doesn't know (for example emoji).
    ok, unknown = _tts.model.text_processor.validate_text(sentence)
    if not ok:
        sentence = "".join(ch for ch in sentence if ch not in unknown)
    if not sentence.strip():
        return None
    samples, _ = _tts.synthesize(sentence, voice_style=_style, lang=_language(sentence), total_steps=STEPS, speed=SPEED)
    samples = np.clip(np.ravel(samples), -1, 1)
    # Cut off the silence before the first sound and after the last one...
    loud = np.flatnonzero(np.abs(samples) > 0.012)
    if len(loud) == 0:
        return None
    samples = samples[max(0, loud[0] - _rate * 3 // 100):loud[-1] + _rate * 8 // 100]
    # ...and put back a short, natural pause: longer after a full stop than after a comma.
    pause = 0.22 if sentence.rstrip()[-1] in ".!?।" else 0.05
    samples = np.concatenate([samples, np.zeros(int(_rate * pause))])
    # The model gives numbers between -1 and 1; the loudspeaker wants whole numbers.
    return (samples * 32767).astype("<i2")


def _file_for(sentence):
    """Where the sound of this sentence is kept. The name is a "fingerprint" of the voice settings and the words."""
    fingerprint = hashlib.sha1(f"{VOICE}|{SPEED}|{STEPS}|{sentence}".encode("utf-8")).hexdigest()[:24]
    return KEPT / (fingerprint + ".wav")


def _sound(sentence, keep):
    """The sound of a sentence: from memory if Jarvis said it before, otherwise freshly made."""
    file = _file_for(sentence)
    try:
        with wave.open(str(file)) as wav:
            sound = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        os.utime(file)                           # mark it as "used just now"
        return sound
    except (OSError, wave.Error, EOFError):
        pass
    sound = _make_sound(sentence)
    if keep and sound is not None and len(sentence) <= 160:
        try:
            KEPT.mkdir(exist_ok=True)
            with wave.open(str(file), "wb") as wav:
                wav.setnchannels(1)              # one speaker channel (mono)
                wav.setsampwidth(2)              # 2 bytes per number
                wav.setframerate(_rate)          # how many numbers per second
                wav.writeframes(sound.tobytes())
        except OSError:
            pass
    return sound


def _tidy_memory():
    """If the folder of remembered sentences gets too big, forget the ones not used for the longest time."""
    try:
        files = sorted(KEPT.glob("*.wav"), key=lambda file: file.stat().st_mtime)
        size = sum(file.stat().st_size for file in files)
        while files and size > KEPT_MB * 2 ** 20 * 0.8:
            size -= files[0].stat().st_size
            files.pop(0).unlink()
    except OSError:
        pass


def _play(sound, speaker, halt):
    """Send a sound to the loudspeaker in small pieces, so it can be stopped in between."""
    if speaker is None:                          # plan B: Windows' own simple player (can't be stopped)
        box = io.BytesIO()
        with wave.open(box, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(_rate)
            wav.writeframes(sound.tobytes())
        winsound.PlaySound(box.getvalue(), winsound.SND_MEMORY)
        return
    piece = _rate // 20                          # 1/20 of a second
    for start in range(0, len(sound), piece):
        if halt.is_set():
            speaker.abort()
            return
        speaker.write(sound[start:start + piece].reshape(-1, 1))
        for watcher in sound_watchers:           # (his window moves its sound bars with his voice)
            try:
                watcher(sound[start:start + piece], _rate)
            except Exception:
                pass


def stop():
    """Stop talking, right now."""
    if talking:
        _stop.set()


def speak(text, keep=True):
    """Show the words on screen and say them out loud. Waits until finished.

    text is a string, or something that hands out strings one by one (the AI
    brain's answer while it is still being written).
    Returns True if everything was said, False if Jarvis was stopped.
    """
    global talking, _stop, quiet_since
    with _one_at_a_time:
        halt = _stop = threading.Event()         # a fresh "stop!" flag, only for this one answer
        talking = True
        whole = isinstance(text, str)
        if whole:
            _show(text)
        _load()
        ready = queue.Queue()                    # sounds that are ready to play, in order

        def prepare():                           # runs beside the playing: makes the next sounds ahead of time
            try:
                for part in ([text] if whole else text):
                    for sentence in _sentences(part):
                        if halt.is_set():
                            return
                        try:
                            ready.put((sentence, _sound(sentence, keep and whole)))
                        except Exception as problem:
                            print(f"(I couldn't say this part: {sentence!r}: {problem})")
            finally:
                if not whole and hasattr(text, "close"):
                    text.close()                 # tell the AI brain it can stop writing
                ready.put(None)

        threading.Thread(target=prepare, daemon=True).start()
        speaker = None
        try:
            while not halt.is_set():
                try:
                    item = ready.get(timeout=0.05)
                except queue.Empty:
                    continue                     # nothing ready yet: look again (and notice a "stop!")
                if item is None:
                    break
                sentence, sound = item
                if not whole:
                    _show(sentence)
                if sound is None:
                    continue
                if speaker is None:
                    try:
                        speaker = sd.OutputStream(samplerate=_rate, channels=1, dtype="int16", latency="low")
                        speaker.start()
                    except Exception:            # no loudspeaker found this way: use plan B
                        speaker = None
                _play(sound, speaker, halt)
        finally:
            if speaker is not None:
                try:
                    speaker.close() if halt.is_set() else (speaker.stop(), speaker.close())
                except Exception:
                    pass
            talking = False
            quiet_since = time.time()
        return not halt.is_set()


if __name__ == "__main__":
    # Run "python mouth.py" to hear a quick test.
    speak("Testing, testing. नमस्ते!", keep=False)
