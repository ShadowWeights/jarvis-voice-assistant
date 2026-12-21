"""Jarvis's AD SKIPPER: when a video he plays starts with an ad, he presses YouTube's own "Skip" button for you.

How it works: Windows has an accessibility system called UI Automation. Screen readers for blind people use it to
find the buttons inside a window and to press them. Jarvis uses it in the same way: every 2 seconds he asks
"is there an ad's Skip button in my player window?", and only when there is one, he presses it.
He does it quietly: no message on the screen.
- Your mouse is not moved, and the player window does not have to be in front.
- Only Jarvis's own player window is watched (the one "play ..." opens), and only while it is open.
- An ad without a "Skip" button can't be skipped. Then he waits, just like you would.
- Nothing is read out, kept or sent anywhere: he only looks for the button's name.

Needs the small package comtypes (see requirements.txt). Without it, videos still play, only the ads stay.
"""

import ctypes
import re
import threading
import time
from ctypes import wintypes

import hands

# The names of YouTube's skip-the-ad button (English and Hindi pages). Only these: a YouTube page also has other
# "skip" buttons, like "Skip navigation" at the top, and those must never be pressed.
_AD_BUTTON = re.compile(r"^(?:skip|skip ads?|skip ad\(s\)|skip this ad|स्किप करें|स्किप|विज्ञापन छोड़ें|विज्ञापन स्किप करें)"
                        r"(?:\W*)$")
EVERY = 2.0              # seconds between two looks (one look costs about 0.2 s; the button stays for 10+ seconds)
FIRST_WAIT = 20          # seconds to wait for the player window to appear
PLAYER = "YouTube"       # Jarvis's player window: its title ends with "- YouTube" (a normal Chrome window does not)

_IACCESSIBLE = None      # (the name of the older screen-reader way, made below when comtypes is there)
try:
    import comtypes
    _IACCESSIBLE = comtypes.GUID("{618736E0-3C3D-11CF-810C-00AA00389B71}")
except ImportError:
    pass

_lock = threading.Lock()
_running = False         # is a watcher already on duty?
_asked = 0.0             # when Jarvis last started a video
skipped = 0              # how many ads he skipped since Jarvis started (for the test and the screen)


def _real(thing):
    """Did Windows really give us something? (An empty answer is a "null pointer", not None.)"""
    return thing is not None and bool(ctypes.cast(thing, ctypes.c_void_p).value)


class _Finder:
    """Talks to Windows' UI Automation. Made once per watcher thread (UI Automation belongs to one thread)."""

    def __init__(self):
        import comtypes
        import comtypes.client
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass                                 # (this thread was made ready for it already)
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as uia
        self._uia = uia
        self.auto = comtypes.client.CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
        self.buttons = self.auto.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_ButtonControlTypeId)
        self.names = self.auto.CreateCacheRequest()          # (all the buttons' names in one go: much faster)
        self.names.AddProperty(uia.UIA_NamePropertyId)
        self._knocked = set()

    def knock(self, window):
        """Chrome shows the inside of its pages to accessibility tools only after one has asked in the older
        screen-reader way (MSAA). So Jarvis asks that way once, for the player window and its page part."""
        import comtypes
        if window in self._knocked:
            return
        self._knocked.add(window)
        parts = [window]

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def child(handle, _):
            name = ctypes.create_unicode_buffer(100)
            ctypes.windll.user32.GetClassNameW(handle, name, 100)
            if name.value.startswith("Chrome_RenderWidgetHost"):
                parts.append(handle)
            return True
        ctypes.windll.user32.EnumChildWindows(window, child, 0)
        for part in parts:
            answer = ctypes.POINTER(comtypes.IUnknown)()
            try:
                ctypes.oledll.oleacc.AccessibleObjectFromWindow(part, ctypes.c_long(-4), ctypes.byref(_IACCESSIBLE),
                                                                ctypes.byref(answer))
            except OSError:
                pass

    def skip(self, window):
        """Press the Skip button in this window, if there is one. Returns True when he pressed it."""
        uia = self._uia
        self.knock(window)
        try:
            page = self.auto.ElementFromHandle(window)
            found = page.FindAllBuildCache(uia.TreeScope_Descendants, self.buttons, self.names)
        except Exception:                        # the window closed, or Chrome is busy: try again next time
            return False
        for number in range(found.Length if _real(found) else 0):
            button = found.GetElement(number)
            name = (button.CachedName or "").strip().lower()
            if _AD_BUTTON.match(name):
                try:
                    press = button.GetCurrentPattern(uia.UIA_InvokePatternId)
                    press.QueryInterface(uia.IUIAutomationInvokePattern).Invoke()
                    return True
                except Exception:
                    return False
        return False


def _watch():
    """Watch the player window(s) until none is left. Runs in its own thread."""
    global _running, skipped
    try:
        finder = _Finder()
        empty = 0
        while True:
            windows = hands.windows_titled(PLAYER)
            if windows:
                empty = 0
            else:
                empty += 1
                if time.time() - _asked > FIRST_WAIT and empty >= 3:
                    return                       # the player window is closed: off duty
            for window in windows:
                if finder.skip(window):
                    skipped += 1                 # (quietly: no message on the screen)
                    time.sleep(2)                # the button needs a moment to go away
            time.sleep(EVERY)
    except Exception:                            # (no comtypes, or no UI Automation: the ads simply stay)
        pass
    finally:
        with _lock:
            _running = False


def watch():
    """Start watching the player window for ads (called each time Jarvis plays a video)."""
    global _running, _asked
    import settings
    if not settings.get("skip_ads"):             # (switched off in Settings)
        return
    with _lock:
        _asked = time.time()                     # (a new video: the watcher waits for its window again)
        if _running:
            return                               # (one watcher is enough: it watches every player window)
        _running = True
    threading.Thread(target=_watch, daemon=True).start()
