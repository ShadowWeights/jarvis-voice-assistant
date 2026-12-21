"""Jarvis's WAKE EAR: it waits for "Hey Jarvis".

Jarvis uses it by himself (see jarvis.py). To try the wake ear ALONE:   python wake.py   (or "Wake test.bat")
Then say "Hey Jarvis" a few times, near and far, loud and soft, and see when it hears you.

How it works, in two steps:
  1. THE WAKE EAR. The microphone hands over sound all the time. Three small AI models (3.5 MB together)
     look at it about 12 times a second:
       a. the first turns the sound into a "sound picture" (a mel spectrogram: how loud every pitch is,
          100 times a second - a bit like the bars of a music player),
       b. the second turns each new part of that picture into 96 numbers that describe the sound,
       c. the third looks at the numbers of the last 1.3 seconds and gives a SCORE between 0 and 1:
          0 = surely not "Hey Jarvis", 1 = surely "Hey Jarvis".
     The wake ear understands no words at all: it only knows the sound of "Hey Jarvis".
     A score of THRESHOLD (0.5) or more wakes Jarvis up at once.
  2. THE CHECK, for "almost". A soft voice, an accent or "Jarvis" without "Hey" can get a lower score
     like 0.3. Then Jarvis's English ear (the Parakeet model, the same one Jarvis already uses) turns just
     those last 2.5 seconds into words, and Jarvis wakes up if "Jarvis" is among them. So the wake ear
     hears a low voice better, without waking up for every "Hey" in the room.

PRIVATE: the wake ear keeps only the last 3 seconds of sound in memory. Only when it thinks it heard
"Hey Jarvis" are those seconds turned into words, and only to look for the name. Nothing is saved, and
nothing is sent anywhere. Everything happens on this laptop.

The three models come from the openWakeWord project by David Scripka (https://github.com/dscripka/openWakeWord).
The "Hey Jarvis" model is free to use for non-commercial projects (licence CC BY-NC-SA 4.0).
"""
import collections
import difflib
import queue
import re
import sys
import threading
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort

FOLDER = Path(__file__).parent / "models" / "wake"
ENGLISH = Path(__file__).parent / "models" / "english-parakeet"     # Jarvis's English ear, used for the check
WORD = "hey_jarvis_v0.1.onnx"      # the model that knows the words "Hey Jarvis"

# How easily the wake ear wakes up.
THRESHOLD = 0.5    # from this score on, Jarvis wakes up at once. Lower = hears you more easily, but also wakes
                   # up by mistake more often. Higher = fewer mistakes, but you may have to say it again.
MAYBE = 0.08       # from this score up to THRESHOLD, the English ear checks whether you said "Jarvis"
#                    (0.08 and not higher: "Okay Jarvis" often scores low, because the model learned "Hey Jarvis")

REST = 2.0         # after "Hey Jarvis" was heard, the wake ear rests this many seconds (so it does not fire twice)
RATE = 16000       # numbers per second of sound (the same as Jarvis's ears)
PIECE = 1280       # the models work on pieces of 0.08 seconds
CHECK_SECONDS = 2.5    # how much of the newest sound the English ear checks

DOWNLOAD = "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/"
FILES = ("melspectrogram.onnx", "embedding_model.onnx", WORD)


def ready():
    """Are the three model files there?"""
    return all((FOLDER / name).exists() for name in FILES)


# ---------------------------------------------------------------- the check: did you say "Jarvis"?

# How the English ear may write the name. Other words count when they are very close to "jarvis".
_NAMES = {"jarvis", "jarvi", "jarvys", "jervis", "javis", "jarvish", "jaarvis", "jarves", "jarvas", "charvis", "jarbis"}


def says_jarvis(text, score=0.0):
    """Is the name "Jarvis" (or something that sounds just like it) in these words?

    score = the wake ear's score. When it was fairly high (0.3 or more), a name that ENDS like Jarvis counts too:
    in the user's first test a soft "Hey Jarvis" came out as "Hey Donavis" (score 0.50) and "Hey Jerubis" (0.36).
    """
    words = re.findall(r"[a-z]+", text.lower())
    pairs = [a + b for a, b in zip(words, words[1:])]               # "jar vis" -> "jarvis"
    if any(word in _NAMES or (len(word) >= 5 and difflib.SequenceMatcher(None, word, "jarvis").ratio() >= 0.75)
           for word in words + pairs):
        return True
    return score >= 0.3 and any(4 <= len(word) <= 8 and word.endswith(("vis", "bis", "vish", "viss", "wis"))
                                and word not in _OTHER_NAMES for word in words)


# Real names (and words) that end like "Jarvis" but are somebody else: "Hey Travis" must not wake him.
_OTHER_NAMES = {"travis", "davis", "elvis", "mavis", "avis", "lewis", "louis", "clovis", "chavis", "nevis", "kubis"}


class Checker:
    """Jarvis's English ear, used to check for the name. Give it Jarvis's own loaded model, or it loads one."""

    def __init__(self, model=None):
        if model is None:
            import onnx_asr
            options = ort.SessionOptions()
            options.intra_op_num_threads = 4
            options.log_severity_level = 3
            model = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v2", str(ENGLISH), quantization="int8",
                                        sess_options=options, providers=["CPUExecutionProvider"])
        self._model = model
        self._model.recognize(np.zeros(RATE, dtype="float32"), sample_rate=RATE)       # a practice run

    def words(self, sound):
        """The words in a short piece of sound. A soft voice is made louder first, so the ear can follow it."""
        peak = float(np.max(np.abs(sound))) if len(sound) else 0.0
        if peak > 0:
            sound = sound * min(0.5 / peak, 60.0)                    # at most 60 times louder
        # A little silence before and after: the English ear often drops a word that ends right at the edge.
        sound = np.concatenate((np.zeros(RATE // 5), sound, np.zeros(RATE * 2 // 5))).astype(np.float32)
        return " ".join(str(self._model.recognize(sound, sample_rate=RATE)).split())


def load_checker(model=None):
    """The check, or None when the English ear is not on this laptop (then the score alone decides)."""
    try:
        return Checker(model)
    except Exception:
        return None


# ---------------------------------------------------------------- the wake ear

class WakeEar:
    """The wake ear. Give it sound with hear(); it tells you when it heard "Hey Jarvis"."""

    def __init__(self, checker=None):
        if not ready():
            raise FileNotFoundError(f"The wake ear's model files are missing in {FOLDER}. They can be downloaded from "
                                    f"{DOWNLOAD} : " + ", ".join(FILES))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1      # one processor core is plenty, so Jarvis's other parts stay fast
        options.inter_op_num_threads = 1

        def load(name):
            return ort.InferenceSession(str(FOLDER / name), sess_options=options, providers=["CPUExecutionProvider"])

        self._picture_model = load("melspectrogram.onnx")
        self._numbers_model = load("embedding_model.onnx")
        self._word_model = load(WORD)
        self._word_input = self._word_model.get_inputs()[0].name
        self._numbers_per_look = self._word_model.get_inputs()[0].shape[1]       # 16 = the last 1.3 seconds
        self.checker = checker
        self._resting_until = 0.0
        self.score = 0.0               # the newest score (0 to 1)
        self.wake_score = 0.0          # the best score of the last "maybe"
        self.word_end = 0.0            # the moment (time.time()) the name was heard best: about where it ended
        self.checked = None            # the words the English ear heard at the last check (None = no check)
        self.on_check = None           # (for the test window) called after every check: on_check(woke, score, words)
        self.reset()

    def reset(self):
        """Forget the sound heard so far (done after every "Hey Jarvis", so the same words don't count twice)."""
        self._sound = np.zeros(0, dtype=np.int16)        # the newest sound, a little more than one piece
        self._waiting = np.zeros(0, dtype=np.float32)    # sound that is not yet a whole piece
        self._recent = np.zeros(0, dtype=np.float32)     # the last 3 seconds of sound, for the check
        self._picture = np.ones((76, 32), dtype=np.float32)
        # The models need some history to start from: like openWakeWord, we start from 4 seconds of soft noise.
        noise = np.random.default_rng(7).integers(-1000, 1000, RATE * 4).astype(np.int16)
        picture = self._sound_picture(noise)
        windows = [picture[start:start + 76] for start in range(0, len(picture) - 75, 8)]
        self._numbers = self._numbers_model.run(None, {"input_1": np.array(windows)[:, :, :, None]})[0].reshape(-1, 96)
        self._looks = 0                # how many scores since the reset (the first few are not trusted)
        self._maybe = None             # a "maybe" that is going on: {"best": score, "after": pieces since the best}
        self.score = 0.0

    def _sound_picture(self, sound):
        """Model a: sound (whole numbers) -> sound picture, 32 pitches for every 1/100 second."""
        picture = self._picture_model.run(None, {"input": sound[None, :].astype(np.float32)})[0]
        return np.squeeze(picture).reshape(-1, 32) / 10 + 2          # (the same small change openWakeWord makes)

    def _one_piece(self, piece):
        """Work on 0.08 seconds of new sound. Returns the score."""
        # Model a gets the new piece plus a little of the sound before it (3/100 second), so nothing is lost between pieces.
        self._sound = np.concatenate((self._sound, piece))[-(PIECE + 480):]
        self._picture = np.vstack((self._picture, self._sound_picture(self._sound)))[-970:]
        # Model b: the newest 76 lines of the picture (0.76 seconds) -> 96 numbers.
        window = self._picture[-76:].astype(np.float32)[None, :, :, None]
        self._numbers = np.vstack((self._numbers, self._numbers_model.run(None, {"input_1": window})[0].reshape(1, 96)))[-120:]
        # Model c: the newest 16 sets of numbers -> the score.
        look = self._numbers[-self._numbers_per_look:][None, :, :].astype(np.float32)
        score = float(np.ravel(self._word_model.run(None, {self._word_input: look})[0])[0])
        self._looks += 1
        return score if self._looks >= 5 else 0.0

    def _decide(self):
        """A "maybe" has reached its best score: wake up or not?"""
        best, self.word_end, self._maybe = self._maybe["best"], self._maybe["when"], None
        self.wake_score, self.checked = best, None
        if best >= THRESHOLD:
            woke = True
        elif self.checker is None:
            woke = False
        else:
            self.checked = self.checker.words(self._recent[-int(RATE * CHECK_SECONDS):])
            woke = says_jarvis(self.checked, best)
        if self.on_check is not None:
            self.on_check(woke, best, self.checked)
        return woke

    def hear(self, sound, decide=True):
        """Give the wake ear new sound from the microphone (numbers between -1 and 1, any length).

        Returns True when it heard "Hey Jarvis" in it. self.score has the newest score.
        decide=False: Jarvis is busy or talking. The wake ear keeps up with the sound, but does not wake up
        (and makes no checks), so Jarvis can't wake himself up by saying his own name.
        """
        sound = np.asarray(sound, dtype=np.float32).ravel()
        self._recent = np.concatenate((self._recent, sound))[-RATE * 3:]
        # (No volume boost here: I measured it. The wake ear already hears a voice at 1/1000 of full loudness,
        # and a boost that changes with the sound made its scores slightly worse.)
        self._waiting = np.concatenate((self._waiting, sound))
        heard = False
        while len(self._waiting) >= PIECE and not heard:
            piece, self._waiting = self._waiting[:PIECE], self._waiting[PIECE:]
            self.score = self._one_piece(np.clip(piece * 32767, -32768, 32767).astype(np.int16))
            if not decide or time.time() < self._resting_until:
                self._maybe = None
                continue
            now = time.time() - len(self._waiting) / RATE           # (the moment this piece of sound ended)
            if self._maybe is None:
                if self.score >= MAYBE:
                    self._maybe = {"best": self.score, "after": 0, "pieces": 0, "when": now}
            else:
                self._maybe["pieces"] += 1
                if self.score > self._maybe["best"]:
                    self._maybe["best"], self._maybe["after"], self._maybe["when"] = self.score, 0, now
                else:
                    self._maybe["after"] += 1
            # Decide when the score has passed its top (2 pieces lower: the whole name is in the sound for the
            # check, and the top tells where the name ended), or after at most 0.64 seconds.
            if self._maybe is not None and (self._maybe["after"] >= 2 or self._maybe["pieces"] >= 8):
                heard = self._decide()
        if heard:
            self._resting_until = time.time() + REST
            self.reset()
        return heard


# ---------------------------------------------------------------- the speaker ear

class SpeakerEar:
    """A second wake ear that listens to what the laptop itself PLAYS (a video, a song, Jarvis's own voice).

    Windows can give a copy of the sound that goes to the loudspeaker ("loopback"). This ear runs the same "Hey Jarvis"
    model on that copy. When the microphone hears the name, Jarvis asks this ear: did the name come out of the
    speaker just then? If yes, it was Iron Man's Jarvis in a video, or a song, and not you: he stays asleep.
    It keeps the scores of the last 8 seconds and, like the wake ear, the last 3 seconds of the sound, in memory
    only. Nothing is saved.
    Needs the small package soundcard. Without it, he simply wakes up as before.
    """
    LEVEL = 0.1      # this score from the speaker's own sound means: the name came from the speaker

    def __init__(self, start=True):
        self.ear = WakeEar(None)
        self.scores = collections.deque(maxlen=100)          # (moment, score), 0.08 seconds each
        self.working = False
        self.paused = False                                  # True: don't listen to the speaker at all
        self._loud_until = 0.0
        self.last_sound = 0.0                                # when the speaker last played anything
        if start:
            threading.Thread(target=self._run, daemon=True).start()

    def take(self, sound, now):
        """One piece (0.08 seconds) of the speaker's sound, which ended at the moment `now`."""
        if np.abs(sound).max() > 0.001:
            self._loud_until = now + 10                      # (the model needs some sound before a word, too)
            self.last_sound = now
        if now < self._loud_until:
            self.ear.hear(sound, decide=False)
            self.scores.append((now, self.ear.score))
        elif self.ear.score:                                 # quiet for 10 seconds: no work, start fresh later
            self.ear.reset()
            self.ear.score = 0.0

    def _run(self):
        import soundcard                                     # (here: it must get ready in this thread)
        import warnings
        warnings.filterwarnings("ignore", message="data discontinuity")   # (a small gap in the copy: no message)
        while True:
            if self.paused:                                  # (Jarvis does not listen for his name right now)
                self.working = False
                time.sleep(1)
                continue
            try:
                name = soundcard.default_speaker().name
                copy = soundcard.get_microphone(id=str(name), include_loopback=True)
                with copy.recorder(samplerate=RATE, channels=1, blocksize=PIECE) as recorder:
                    self.working, looked = True, time.time()
                    while not self.paused:
                        sound = np.asarray(recorder.record(numframes=PIECE), dtype=np.float32)[:, 0]
                        now = time.time()
                        self.take(sound, now)
                        if now - looked > 5:                 # another speaker chosen (the JBL switched on or off)?
                            looked = now
                            if soundcard.default_speaker().name != name:
                                break
            except Exception:
                self.working = False
                time.sleep(5)                                # no speaker right now: try again a bit later

    def said_it(self, moment, checker=None):
        """Did the name come out of the speaker around this moment? (The microphone hears a Bluetooth speaker
        a little late, so the time before the moment counts more.)

        First the scores. But a plain "Jarvis" (without "Hey") gets low, jumpy scores, so when the speaker was
        playing something, the English ear (checker) also listens to its last 3 seconds and looks for the name.
        """
        near = [score for when, score in list(self.scores) if moment - 2.5 <= when <= moment + 1.0]
        if any(score >= self.LEVEL for score in near):
            return True
        sound = self.ear._recent
        if checker is None or not near or np.abs(sound).max() < 0.001:
            return False                                     # (the speaker was silent then)
        try:
            return says_jarvis(checker.words(sound))
        except Exception:
            return False


def speaker_ear():
    """A SpeakerEar, or None when the soundcard package is missing."""
    import importlib.util
    if importlib.util.find_spec("soundcard") is None:     # (not imported here: it must start in the ear's own thread)
        return None
    return SpeakerEar()


# ---------------------------------------------------------------- the test window

def _test():
    """Listen with the microphone and show what the wake ear hears. Nothing is saved."""
    import sounddevice as sd
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("Loading the wake ear and the English ear (about 10 seconds)...")
    checker = load_checker()
    ear = WakeEar(checker)
    pieces = queue.Queue()
    tries = {"woke": [], "no": []}

    def on_sound(block, frames, when, status):          # the microphone calls this by itself, 12 times a second
        pieces.put(block[:, 0].copy())

    def on_check(woke, score, words):
        tries["woke" if woke else "no"].append(score)
        heard = f', the English ear heard: "{words}"' if words is not None else ""
        if woke:
            print(f"\r>>> I heard \"Hey Jarvis\"!   (score {score:.2f}{heard})" + " " * 20)
        else:
            print(f"\r    not woken   (score {score:.2f}{heard})" + " " * 20)

    ear.on_check = on_check
    try:
        microphone = sd.query_devices(kind="input")["name"]
    except Exception:
        microphone = "the default microphone"
    print(f"\nWAKE EAR TEST. Say \"Hey Jarvis\" now. (Ctrl + C stops the test.)")
    print(f"Microphone: {microphone}   (the one Windows uses as the default)")
    if checker is None:
        print(f"(The English ear is missing, so the score alone decides: it wakes up at {THRESHOLD}.)")
    else:
        print(f"It wakes up at a score of {THRESHOLD}. From {MAYBE} to {THRESHOLD} the English ear checks for the name.")
    print("Nothing is recorded or saved.\n")
    times, loudest, began = [], 0.0, time.time()
    with sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=PIECE, callback=on_sound):
        try:
            while True:
                try:
                    piece = pieces.get(timeout=0.5)    # (with a time limit, so Ctrl + C always works on Windows)
                except queue.Empty:
                    continue
                start = time.perf_counter()
                ear.hear(piece)
                times.append(time.perf_counter() - start)
                loud = float(np.max(np.abs(piece)))
                loudest = max(loudest, loud)
                bar = "#" * min(20, int(np.sqrt(loud) * 28))
                print(f"\r    sound [{bar:<20}]  score {ear.score:.2f}   ", end="", flush=True)
        except KeyboardInterrupt:
            pass
    minutes = (time.time() - began) / 60
    print(f"\n\nSUMMARY ({minutes:.1f} minutes, microphone: {microphone})")
    print(f"  Woke up: {len(tries['woke'])} times" + (f"  (scores {', '.join(f'{s:.2f}' for s in tries['woke'])})" if tries["woke"] else ""))
    print(f"  Checked but not woken: {len(tries['no'])} times" + (f"  (scores {', '.join(f'{s:.2f}' for s in tries['no'])})" if tries["no"] else ""))
    print(f"  Loudest sound: {100 * loudest:.0f}% of the most the microphone can give.")
    if times:
        print(f"  Work per 0.08 seconds of sound: {1000 * np.mean(times):.1f} ms on average.")
    print("Nothing was saved. You can copy these lines into the chat for Claude.")


if __name__ == "__main__":
    _test()
