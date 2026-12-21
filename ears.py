"""Jarvis's EARS: records your voice from the microphone and turns it into text.

How it works, step by step:
  1. The microphone gives us sound as a long list of numbers:
     16,000 numbers for every second of sound.
  2. A small AI model listens for speech. We keep recording until you have
     been quiet for about 1 second, then keep only the part with your voice.
  3. A big AI model turns the sound into text. It was trained on Indian voices
     speaking Hindi, English and Hinglish, and it writes everything in English
     letters, for example:  "YouTube par gaane chalao."

  4. A SECOND big model listens to the same sound at the same time. It only
     knows English, but it is very good at it. Then the two are put together:
       - Did you speak Hindi or Hinglish? Then the first model's words count.
       - Did you speak English? Then the English model's words count - except
         for a word where the first model is completely sure of something else.
     Two listeners who check each other make far fewer mistakes than one.

Everything happens on the laptop. Your voice is never sent to the internet,
and it is NOT kept: when the words are worked out, the sound is thrown away.
(KEEP below can switch on keeping your last commands as sound files in the
folder "heard", to hunt for a hearing mistake. It is 0: nothing is kept.)

Three speed tricks:
  - The big model runs on the laptop's graphics card (an NVIDIA chip made for
    games, which is also very fast at AI maths): about 1 second per command.
    On the normal processor the same model needs several seconds.
    (The English model is built differently and is quick on the processor:
    about half a second. So the two never get in each other's way.)
  - The model normally studies a 30-second window of sound, even for a 2-second
    command. We give it a shorter window (12 seconds) instead. (Even shorter
    windows were tested: faster, but they made more hearing mistakes.)
  - A HEAD START: Jarvis must wait about a second of silence to be sure you
    have finished. He does not waste that second: as soon as you pause, the
    model already starts working out the words, while the microphone keeps
    listening. If you really were finished, the words are ready at once.
    If you talk on, that early work is thrown away.
If there is no NVIDIA graphics card, a smaller model is used on the processor.

Two accuracy tricks:
  - We tell the model the names Jarvis should know (the list NAMES below),
    so it writes "Chrome" and not "Kron".
  - The model makes several guesses. The best one is returned, and all of them
    are kept in `last_guesses`, because sometimes the 2nd or 3rd guess is the
    right one. Jarvis's brain can then pick the guess that makes sense.
"""
import collections
import os
import queue
import re
import sys
import threading
import time
import wave
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np
import sounddevice as sd

# The graphics card needs some helper files (DLLs) that pip installed. Tell Windows where they are.
for _part in ("cublas", "cudnn", "cuda_nvrtc"):
    _folder = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia" / _part / "bin"
    if _folder.exists():
        os.add_dll_directory(str(_folder))
        os.environ["PATH"] = str(_folder) + os.pathsep + os.environ["PATH"]

from faster_whisper import WhisperModel
from faster_whisper.audio import pad_or_trim
from faster_whisper.tokenizer import Tokenizer
from faster_whisper.vad import VadOptions, get_speech_timestamps

RATE = 16000    # numbers per second of sound (this is what the models want)
BLOCK = 1600    # the microphone hands us sound in pieces of 0.1 second
WINDOW = 1200   # the model counts sound in steps of 1/100 second, so 1200 = 12 seconds
GUESSES = 8     # how many different guesses the model works on at the same time
EARLY = 0.35    # after this many seconds of silence the model already starts on the words (the head start)
KEEP = 0        # how many of your last commands are kept as sound files in the folder "heard" (0 = keep none)
LEAD = 0.8      # the recording starts this many seconds BEFORE you press the key (people start talking early)
NAME_WAIT = 3.0 # after only "Hey Jarvis", the ears wait up to this many seconds of silence for the command
BOOST = 30      # a quiet voice (a whisper, someone far away) is made up to this many times louder (see louder)
HEARD = Path(__file__).parent / "heard"
MODELS = Path(__file__).parent / "models"
BIG = MODELS / "hinglish-big"        # most accurate, needs the graphics card to be fast
SMALL = MODELS / "hinglish-small"    # less accurate, but fast on any laptop
ENGLISH = MODELS / "english-parakeet"    # the second listener: English only, quick on the processor

# Names that Jarvis must spell correctly. The model reads this list as a hint
# just before it starts writing. Add a name here when Jarvis learns a new app.
# Keep the list SHORT: in tests, a list of 20 names made the ears worse again.
NAMES = ["Jarvis", "YouTube", "Chrome", "Calculator", "WhatsApp", "Google", "ChatGPT", "RAM"]

_model = None        # the speech model, loaded once and then reused
_english = None      # the second speech model (English only), or None if it is not there
_tokenizer = None    # turns the model's number codes back into words
_use_names = True    # give the model the NAMES hint? (switched off for the small model)
using = ""           # which model is in use (shown when Jarvis starts)
last_guesses = []    # everything the model thought you might have said, best guess first

# Jarvis's brain can help the ears decide when you have finished. If this is set, the ears call it with the
# early guesses, and it answers "more" (the sentence is clearly unfinished: "open Notepad and ..." - wait longer),
# "done" (a complete command: no need to wait long), "name" (only "Hey Jarvis" so far) or None (don't know).
judge = None
_early = None        # the head start of the recording that is going on: its sound, its guesses, its helper job
_last_word = 0.0     # the moment of your last word in the newest recording

# ---------------------------------------------------------------- the microphone
# The microphone stays switched on the whole time Jarvis is running, and we always
# remember the last 3 seconds of sound. So when you start talking, even the
# very first sound of your sentence is already there. (An earlier version switched
# the microphone on only after you pressed Enter, and lost the start of sentences.)

_mic = None                                  # the open microphone
_recent = collections.deque(maxlen=30)       # the last 3 seconds of sound, always fresh (room for a "Hey Jarvis")
_incoming = queue.Queue()                    # new pieces of sound while we are recording
_recording = False
listeners = []       # others who want every piece of sound too (the wake ear). They must be quick: they get it at once.

# A small AI model (a "voice activity detector") that can tell speech from other noise.
_SPEECH_FINDER = VadOptions(min_silence_duration_ms=500, speech_pad_ms=100, min_speech_duration_ms=150)


_want_mic = False    # should the microphone be on? (off only when "Always listen" is off and nobody talks to him)
_last_sound = 0.0    # when the microphone last sent a piece of sound
_zeros_since = None  # since when it sends only exact silence (a microphone that is gone often does that)
_mic_lock = threading.RLock()
can_restart_sound = lambda: True     # Jarvis sets this: may the sound system restart now? (not while he talks)


def _on_sound(block, frames, when, status):
    """The microphone calls this by itself, 10 times a second, with a new piece of sound."""
    global _last_sound, _zeros_since
    piece = block[:, 0].copy()
    _last_sound = time.time()
    if not piece.any():
        _zeros_since = _zeros_since or _last_sound
    else:
        _zeros_since = None
    _recent.append(piece)
    if _recording:
        _incoming.put(piece)
    for listener in listeners:
        try:
            listener(piece)
        except Exception:                        # (a listener that is full or broken must not stop the microphone)
            pass


def _open_mic():
    global _mic, _want_mic, _last_sound, _zeros_since
    with _mic_lock:
        _want_mic = True
        if _mic is None:
            _last_sound, _zeros_since = time.time(), None
            _mic = sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=BLOCK, callback=_on_sound)
            _mic.start()
        _start_watchdog()


def open_mic():
    """Switch the microphone on (it may fail when there is none: then the watchdog keeps trying)."""
    try:
        _open_mic()
    except Exception:
        pass


def close_mic():
    """Switch the microphone off (when "Always listen" is off). It comes back on by itself when he must listen."""
    global _mic, _want_mic
    with _mic_lock:
        _want_mic = False
        old, _mic = _mic, None
    if old is not None:
        try:
            old.abort()
            old.close()
        except Exception:
            pass
    _recent.clear()


def mic_is_on():
    return _mic is not None


_watching = False


def _start_watchdog():
    global _watching
    if not _watching:
        _watching = True
        threading.Thread(target=_watchdog, daemon=True).start()


def _watchdog():
    """Checks every 2 seconds that the microphone still sends sound, and starts it again when it does not.

    After a long time, a microphone can go quiet for good: the laptop slept and woke up, the Bluetooth earbuds were
    put away, or Windows chose another microphone. Then Jarvis heard nothing, not even "Hey Jarvis".
    """
    global _mic
    zero_restart = 0.0
    while True:
        time.sleep(2)
        with _mic_lock:
            if not _want_mic:
                continue
            now = time.time()
            stuck = _mic is None or not _mic.active or now - _last_sound > 4
            gone = _zeros_since is not None and now - _zeros_since > 10 and now - zero_restart > 60
            if not (stuck or gone):
                continue
            if gone and not stuck:
                zero_restart = now               # (a microphone that is muted by its key stays silent: try once a minute)
            old, _mic = _mic, None
            if old is not None:
                try:
                    old.abort()
                    old.close()
                except Exception:
                    pass
            # PortAudio (the sound library) only sees a NEW microphone after a restart. That would also cut off
            # Jarvis's voice, so it is only done while he is quiet.
            try:
                if can_restart_sound():
                    sd._terminate()
                    sd._initialize()
            except Exception:
                pass
            try:
                _open_mic()
            except Exception:
                pass                             # (no microphone right now: try again in 2 seconds)


def _loudness(piece):
    """How loud a piece of sound is (0 = silence)."""
    return float(np.sqrt(np.mean(piece ** 2))) if len(piece) else 0.0


def louder(sound):
    """A whisper, or a voice from across the room, arrives very quietly. Then the speech finder thinks nobody spoke,
    and the models guess badly. So quiet sound is made louder first (up to BOOST times). Loud sound stays as it is.
    (The level is measured without the few loudest clicks, so one tap on the table does not spoil it.)"""
    if not len(sound):
        return sound
    level = float(np.percentile(np.abs(sound), 99.7))
    if level <= 1e-5 or level >= 0.2:
        return sound
    return np.clip(sound * min(0.3 / level, BOOST), -1, 1).astype(np.float32)


def _voice_end(sound, speech):
    """Find where YOUR voice ends.

    A TV or someone talking far away also counts as "speech", but it is much
    quieter than you, because you sit right at the laptop. So we only trust
    speech that is at least a quarter as loud as the main voice.
    """
    pieces = [(start, _loudness(sound[start:start + BLOCK]))
              for part in speech for start in range(part["start"], part["end"], BLOCK)]
    main = np.percentile([loud for _, loud in pieces], 80)
    strong = [start + BLOCK for start, loud in pieces if loud >= 0.25 * main]
    return min(max(strong), speech[-1]["end"]) if strong else speech[-1]["end"]


def record(max_seconds=20, wait_seconds=7, quiet_seconds=0.9, fresh=False, since=None, lead=0.3):
    """Record from the microphone until you stop talking.

    Returns only the part with your speech, or None if nobody spoke.
    fresh=True is for when Jarvis himself has just spoken: then the last half
    second of sound is his own voice, so we don't keep it.
    since = the moment you pressed the key (from time.time()). Then the recording
    starts `lead` seconds before that moment, however long Jarvis needed to get ready.
    (Many people start talking a moment BEFORE they press the key. With a short lead,
    "Decrease the volume" was heard as "...ecrease the volume".)

    How long a silence means "finished"? After a short command, 0.9 second.
    In a long sentence people stop to think, so there Jarvis waits half a second longer.
    And while he waits, the model already works on the words (the head start).
    """
    global _recording, _early, _last_word
    _open_mic()
    while not _incoming.empty():             # throw away old leftovers
        _incoming.get()
    blocks = 5 if since is None else min(len(_recent), int((time.time() - since + lead) / (BLOCK / RATE)) + 1)
    kept = [] if fresh else list(_recent)[-blocks:]      # start with the sound from just before now
    _early = None
    _recording = True
    try:
        while True:
            kept.append(_incoming.get(timeout=2))
            if len(kept) % 2:                # check for speech every 0.2 second
                continue
            sound = np.concatenate(kept)
            seconds = len(sound) / RATE
            speech = get_speech_timestamps(louder(sound), _SPEECH_FINDER)
            if not speech:
                if seconds >= wait_seconds:  # nobody spoke
                    return None
                continue
            end = _voice_end(sound, speech)
            first = max(0, speech[0]["start"] - RATE * 3 // 10)            # keep 0.3 s before your first word
            last = min(len(sound), end + RATE * 3 // 10)                   # and 0.3 s after your last word
            quiet = seconds - end / RATE                                   # how long you have been silent
            talked = (end - speech[0]["start"]) / RATE                     # how long you have been talking
            patience = quiet_seconds if talked < 3 else quiet_seconds + 0.5
            if seconds >= max_seconds:
                break
            if quiet < EARLY:                # you are still talking
                continue
            # ---- the head start: work out the words now, while still listening
            same = _early is not None and _early["first"] == first and abs(_early["end"] - end) <= RATE * 15 // 100
            if _model is not None and not same and (_early is None or not _early["job"].is_alive()):
                _early, same = _head_start(sound[first:last], first, end), True
            if same and _early["job"].is_alive():
                if quiet < patience + 4:     # the words are not ready yet: keep listening meanwhile
                    continue
            elif same and judge is not None and _early["guesses"]:
                try:
                    verdict = judge(_early["guesses"])
                except Exception:            # a mistake in the brain must not break the ears
                    verdict = None
                if verdict == "more":        # "open Notepad and ...": you are surely not finished
                    patience = max(patience, 1.8)
                elif verdict == "name":      # only "Hey Jarvis" so far: the command is still coming
                    patience = max(patience, NAME_WAIT)
                elif verdict == "done":      # a complete command
                    patience = min(patience, 0.7)
            if quiet >= patience:            # you stopped talking
                break
    except queue.Empty:                      # the microphone stopped sending sound
        return None
    finally:
        _recording = False
    _last_word = time.time() - quiet             # the moment of your last word (for showing how quick Jarvis was)
    if _early is not None and _early["first"] == first and abs(_early["end"] - end) <= RATE * 15 // 100:
        return _early["sound"]               # exactly the sound whose words are (almost) ready
    _early = None
    return sound[first:last]


def _head_start(sound, first, end):
    """Start working out the words of this sound in the background. Returns the notes about that job."""
    early = {"sound": sound, "first": first, "end": end, "guesses": None}

    def work():
        try:
            early["guesses"] = _transcribe(sound)
        except Exception:                    # then the words are simply worked out again afterwards
            early["guesses"] = None

    early["job"] = threading.Thread(target=work, daemon=True)
    early["job"].start()
    return early


# ---------------------------------------------------------------- understanding

_HUSH = np.zeros(RATE, dtype="float32")    # one second of silence

# Common Hindi words written in English letters. Used only to guess which language you spoke.
# (Only words that are not English words too: "to", "do", "use", "main" and "sun" are not in the list.)
_HINDI_WORDS = set("""hai hain ho hoon tha thi kya kaun kab kahan kaise kyun kitna kitni kitne ka ki ke ko se mein par
aur ya nahi nahin haan ji mujhe mera meri aap tum karo kar kardo karna kholo khol band chalao chala bajao batao
bata dikhao sunao badhao ghatao kam zyada aaj kal abhi samay din raat gaana gaane awaaz aavaaz bachi hua
likh likho likhna jaakar jakar wahan wahaan vahaan vahan yahan yahaan ek teen mat bhi toh wala wali wale liye kijiye
dijiye banao bana chalu bada chhota chota thoda bahut achha accha theek thik naam mujhko humko hamein tumhe tumhara
aapka apna apni kuch koi sab saara phir wapas vapas dobara baad pehle andar bahar upar neeche niche lagao laga hatao
hata rakho rakh bolo suno dekho dekh jao aao chalo karke raha rahi rahe gaya gayi hoga hogi chahiye sakte sakta
kyunki lekin magar isko usko ise iska uska naya nayi purana bandh khula khuli daalo bhejo dhundo dhoondo khojo padho
sunna roko ruko shuru khatam jaldi dheere zara yaar bhai kyon kahaan idhar udhar matlab samajh pata bataiye kripya
shukriya namaste woh gaana gaane kardo kijiye wala lijiye dena lena hota hoti hote karta karti karte""".split())


def wake_up():
    """Switch the microphone on and load the speech models (takes a few seconds, only once)."""
    global _model, _tokenizer, _use_names, using
    _open_mic()
    if _model is None:
        second = threading.Thread(target=_load_english, daemon=True)     # the English model loads beside the first one
        second.start()
        try:
            # First choice: the big model on the graphics card.
            _model = WhisperModel(str(BIG), device="cuda", compute_type="int8")
            _use_names = True
            using = "big Hinglish model on the graphics card"
        except Exception:
            # No NVIDIA graphics card (or the big model is missing): the small model on the processor.
            _model = WhisperModel(str(SMALL), device="cpu", compute_type="int8", cpu_threads=4)
            _use_names = False
            using = "small Hinglish model on the processor"
        _tokenizer = Tokenizer(_model.hf_tokenizer, True, task="transcribe", language="en")
        _write(_study(np.zeros(RATE, dtype="float32")), _use_names)    # a practice run, so your first real command is fast
        second.join()
        if _english is not None:
            using += ", checked by the English model on the processor"
    return _model


def _load_english():
    """Load the second listener. If it is not on this laptop, Jarvis simply listens with one model, as before."""
    global _english
    try:
        import onnx_asr
        import onnxruntime
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 4
        options.log_severity_level = 3           # no chatter on the screen
        model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", str(ENGLISH), quantization="int8",
                                    sess_options=options, providers=["CPUExecutionProvider"])
        model.recognize(np.zeros(RATE, dtype="float32"), sample_rate=RATE)       # a practice run
        _english = model
    except Exception:                            # the model or its helper package is missing
        _english = None


def _plain(text):
    """Small letters and no punctuation:  "Chrome band karo."  ->  "chrome band karo"."""
    return " ".join(word.strip(".,?!").lower() for word in text.split())


def _study(sound):
    """The model studies the sound once and makes notes. _write() turns the notes into words."""
    # A little silence before and after helps the model catch the first and last word.
    sound = np.concatenate([_HUSH, sound, _HUSH])
    # Turn the sound into a picture of its tones (a "spectrogram").
    picture = _model.feature_extractor(sound)
    window = min(max(WINDOW, picture.shape[-1] + 200), 3000)
    return _model.encode(pad_or_trim(picture, window))


def _no_words(text):
    """"nan" is what this model writes when it could not make out any words."""
    return _plain(text) in ("", "nan")


def _write(studied, with_names, how_many=GUESSES):
    """The model writes down what it heard. Returns its different guesses, best first."""
    start = list(_tokenizer.sot_sequence) + [_tokenizer.no_timestamps]
    if with_names:
        # The hint goes in front, the same way the model would see the sentence before this one.
        hint = " " + ", ".join(NAMES) + "."
        start = [_tokenizer.sot_prev] + _tokenizer.encode(hint) + start
    result = _model.model.generate(
        studied, [start], beam_size=GUESSES, num_hypotheses=how_many, max_length=len(start) + 200,
        suppress_blank=True, no_repeat_ngram_size=3)[0]
    return [_tokenizer.decode(codes).strip() for codes in result.sequences_ids]


def _transcribe(sound):
    """Turn recorded sound into guesses of what you said, best first. An empty list if there were no words."""
    sound = louder(sound)                        # (a whisper or a far-away voice: made louder first)
    # No speech in the sound at all? Then don't even ask the big models.
    if not get_speech_timestamps(sound, _SPEECH_FINDER):
        return []
    second, helper = {}, None
    if _english is not None:                     # the English model listens at the same time, on the processor
        helper = threading.Thread(target=_hear_english, args=(sound, second), daemon=True)
        helper.start()
    guesses = _hinglish(sound)
    if helper is not None:
        helper.join()
    return _together(guesses, second.get("text", ""))


def _hear_english(sound, result):
    """The second listener writes down what it heard (it only knows English)."""
    try:
        result["text"] = " ".join(str(_english.recognize(sound, sample_rate=RATE)).split())
    except Exception:                            # then the first model's words are used alone
        result["text"] = ""


_NUMBER_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
                 "eight": "8", "nine": "9", "ten": "10", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50",
                 "sixty": "60", "seventy": "70", "eighty": "80", "ninety": "90", "hundred": "100", "okay": "ok"}


def _keys(text):
    """A sentence as (word as written, word for comparing) pairs: "Laugh five times." -> ... ("five", "5") ..."""
    pairs = []
    for word in text.replace("-", " ").split():
        key = re.sub(r"[^a-z0-9]", "", word.lower())
        if key:
            pairs.append((word, _NUMBER_WORDS.get(key, key)))
    return pairs


def _alike(one, two):
    """How similar two sentences are, letter by letter: 0 = nothing in common, 1 = the same."""
    return SequenceMatcher(None, _plain(one), _plain(two), autojunk=False).ratio()


def _together(guesses, english):
    """Two models heard the same sound. Put their guesses together, best first.

    guesses = what the Hinglish model heard (several guesses), english = what the English model heard.
    """
    if not guesses or not english:
        return guesses                           # (whether there were words at all is decided by the first model)
    if language_of(guesses[0]) == "hi" or _alike(guesses[0], english) < 0.45:
        return guesses                           # Hindi or Hinglish: the English model can't know those words
    # English. Take the English model's sentence. But where the first model heard something else, and ALL its
    # guesses agree on it, it is very sure: then its words are taken ("thirty", where the other heard "thirteen").
    ours, theirs = _keys(english), _keys(guesses[0])
    others = [{key for _, key in _keys(guess)} for guess in guesses[1:4]]
    words = []
    match = SequenceMatcher(None, [key for _, key in ours], [key for _, key in theirs], autojunk=False)
    for kind, start, end, other_start, other_end in match.get_opcodes():
        heard_other = theirs[other_start:other_end]
        sure = len(others) >= 2 and heard_other and all(key in other for _, key in heard_other for other in others)
        if kind in ("replace", "insert") and sure:
            words += [word for word, _ in heard_other]
        else:
            words += [word for word, _ in ours[start:end]]
    merged = " ".join(words)
    together = []
    for guess in [merged, english] + guesses:
        if guess and _plain(guess) not in [_plain(kept) for kept in together]:
            together.append(guess)
    return together


def _hinglish(sound):
    """What the first model (Hindi, English and Hinglish) heard: its guesses, best first."""
    studied = _study(sound)
    written = _write(studied, _use_names)
    # Safety check. With the names hint, the model sometimes "hears" a short word
    # like "Yeah." in a cough or a noise. So for very short answers we ask it
    # again without the hint. If it then hears no words at all, it was just noise.
    if _use_names and len(written[0].split()) <= 2 and _no_words(_write(studied, False, 1)[0]):
        return []
    if not written or _no_words(written[0]):
        return []
    # Keep each different guess once ("Chrome band karo." and "Chrome band karo?" count as the same).
    guesses = []
    for guess in written:
        if not _no_words(guess) and _plain(guess) not in [_plain(kept) for kept in guesses]:
            guesses.append(guess)
    return guesses


def understand(sound):
    """Turn recorded sound into text.

    Returns (text, language, seconds): language is our guess, "hi" (Hindi or
    Hinglish) or "en" (English); seconds is how long the thinking took.
    The model's other guesses are kept in `last_guesses`.
    """
    global last_guesses
    wake_up()
    began = time.time()
    last_guesses = _transcribe(sound)
    seconds = time.time() - began
    if not last_guesses:
        return "", "en", seconds
    return last_guesses[0], language_of(last_guesses[0]), seconds


def language_of(text):
    """Guess the language of a sentence: "hi" (Hindi or Hinglish) or "en" (English)."""
    return "hi" if any(word in _HINDI_WORDS for word in _plain(text).split()) else "en"


def _keep(sound):
    """Only when KEEP is more than 0 (it is 0: switched off): save this recording in the folder "heard",
    so that a hearing mistake can be studied. The folder never leaves this laptop (it is in .gitignore),
    and only the newest KEEP recordings stay.
    """
    if KEEP <= 0:
        return
    try:
        HEARD.mkdir(exist_ok=True)
        with wave.open(str(HEARD / time.strftime("%Y-%m-%d %H-%M-%S.wav")), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(RATE)
            file.writeframes((np.clip(sound, -1, 1) * 32767).astype("<i2").tobytes())
        for old in sorted(HEARD.glob("*.wav"))[:-KEEP]:
            old.unlink()
    except OSError:
        pass                                 # a full disk must not stop Jarvis from listening


def listen(fresh=False, since=None, lead=0.3, wait=7):
    """Record and understand in one go. Returns (text, language, seconds); text is "" if nothing was heard.

    seconds = how long you had to wait for the words, counted from your last word.
    wait = after this many seconds without any speech, he stops listening.
    """
    global last_guesses
    last_guesses = []
    sound = record(fresh=fresh, since=since, lead=lead, wait_seconds=wait)
    if sound is None:
        return "", "en", 0.0
    _keep(sound)
    early = _early
    if early is not None and early["sound"] is sound:
        early["job"].join()                  # the head start: the words are ready, or nearly
    if early is None or early["sound"] is not sound or early["guesses"] is None:
        text, language, _ = understand(sound)            # no head start (or it failed): the normal way
        return text, language, time.time() - _last_word
    last_guesses = early["guesses"]
    seconds = time.time() - _last_word
    if not last_guesses:
        return "", "en", seconds
    return last_guesses[0], language_of(last_guesses[0]), seconds


if __name__ == "__main__":
    # Run "python ears.py" for a quick test.
    wake_up()
    print("Using the", using)
    print("Speak now...")
    print(listen())
    print("All guesses:", last_guesses)
