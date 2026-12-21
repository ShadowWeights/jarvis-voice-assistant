"""Jarvis's SETTINGS: the things you can switch on and off in the Settings page of his window (no code needed).

They are saved in settings.json in the Jarvis folder, only on this laptop, so they stay the same the next time.
Delete that file to go back to the starting values (DEFAULTS below).

Other parts of Jarvis ask   settings.get("wake_word")   and can   settings.watch(function)   to hear about changes.
"""
import json
import threading
from pathlib import Path

FILE = Path(__file__).parent / "settings.json"

DEFAULTS = {
    "wake_word": True,        # always listen for "Hey Jarvis" / "Okay Jarvis"
    "personality": "witty",   # how he talks: witty / buddy / calm (see STYLES in chat.py)
    "remember": True,         # remember what you tell him about yourself (memory.json, only on this laptop)
    "follow_up": True,        # after an answer, 5 seconds to speak again without his name
    "ta_ding": True,          # the ta-ding sound when he wakes up
    "look_on_wake": True,     # one quick look at the screen when he wakes up (for "What is this?")
    "skip_ads": True,         # press YouTube's "Skip" button on ads
    "keep_awake": True,       # Windows must not put the laptop to sleep while Jarvis runs
    "voice_speed": "normal",  # slow / normal / fast
    "on_top": False,          # his window stays on top of the others
    "start_big": False,       # start with the big window
}

# What the Settings page shows: (setting, title, a short explanation, "switch" or the choices)
PAGE = [
    ("wake_word", 'Always listen for "Hey Jarvis"', "Off: the microphone is only on after the mic button", "switch"),
    ("personality", "Personality", "How he talks with you", [("witty", "Witty"), ("buddy", "Buddy"), ("calm", "Calm")]),
    ("remember", "Remember what you tell him", "Only on this laptop. Off: forgotten when he closes", "switch"),
    ("follow_up", "Talk again without his name", "For 5 seconds after each answer", "switch"),
    ("ta_ding", "Ta-ding sound when he wakes up", "So you know he is listening", "switch"),
    ("look_on_wake", "Look at the screen when he wakes up", 'For questions like "What is this?"', "switch"),
    ("skip_ads", "Skip YouTube ads", "Presses the Skip button for you", "switch"),
    ("keep_awake", "Keep the laptop awake", "So it can't fall asleep and stop hearing you", "switch"),
    ("voice_speed", "Voice speed", "How fast he talks", [("slow", "Slow"), ("normal", "Normal"), ("fast", "Fast")]),
    ("on_top", "Keep this window on top", "Same as the pin", "switch"),
    ("start_big", "Start with the big window", "Next time Jarvis starts", "switch"),
]

_values = dict(DEFAULTS)
_watchers = []
_lock = threading.Lock()


def _load():
    try:
        saved = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    for key, value in saved.items():
        if key in DEFAULTS and type(value) is type(DEFAULTS[key]):    # (a wrong or old entry is simply skipped)
            _values[key] = value


def get(key):
    return _values.get(key, DEFAULTS.get(key))


def set(key, value):
    """Change a setting, save it, and tell everyone who watches."""
    with _lock:
        if _values.get(key) == value:
            return
        _values[key] = value
        try:
            FILE.write_text(json.dumps(_values, indent=2), encoding="utf-8")
        except OSError:
            pass                                 # (can't save: it still works until Jarvis is closed)
    for watcher in list(_watchers):
        try:
            watcher(key, value)
        except Exception:
            pass


def watch(function):
    """function(key, value) is called after every change."""
    _watchers.append(function)


_load()
