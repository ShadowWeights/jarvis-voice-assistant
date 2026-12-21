"""Jarvis's BROWSER hands: Chrome tabs (also Edge and Brave), by their number or by what is written on them.

"Close the YouTube tab", "go to the Gmail tab", "go to the third tab", "close the other tabs", "which tabs are open?"

How it works: like the ad skipper (adskip.py), Jarvis uses Windows' UI Automation, the system that screen readers
use. It lists the tab buttons at the top of the browser, and can pick one or press its little "Close" button.
- Your mouse is not moved.
- The tab names are only compared with your words. They are not kept or sent anywhere.
"""
import ctypes
import re
import threading
import time
from ctypes import wintypes
from difflib import SequenceMatcher

import fingers

BROWSERS = ("chrome", "msedge", "brave")         # (their tabs all work in the same way)
# Apps where "new tab" and "close tab" mean the app's OWN tabs. In any other app, those go to the browser.
TAB_APPS = BROWSERS + ("notepad", "explorer", "windowsterminal", "code", "firefox")
_COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
          "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5}
_ORDER = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
          "ninth": 9, "tenth": 10, "pehle": 1, "pahle": 1, "pehla": 1, "doosre": 2, "dusre": 2, "doosra": 2,
          "teesre": 3, "tisre": 3, "teesra": 3, "chauthe": 4, "chautha": 4, "paanchve": 5, "panchve": 5, "paanchva": 5}

_local = threading.local()


def number_of(word):
    """ "third" -> 3, "3rd" -> 3, "last" -> -1."""
    word = word.lower().strip()
    if word in ("last", "aakhri", "akhri", "aakhiri", "final"):
        return -1
    if word in _ORDER:
        return _ORDER[word]
    if word in _COUNT:
        return _COUNT[word]
    digits = re.match(r"^(\d+)(?:st|nd|rd|th)?$", word)
    return int(digits.group(1)) if digits else None


def _auto():
    """Windows' UI Automation, made once for each thread."""
    if getattr(_local, "auto", None) is None:
        import comtypes
        import comtypes.client
        try:
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
        except OSError:
            pass                                 # (this thread is ready for it already)
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as uia
        _local.uia = uia
        _local.auto = comtypes.client.CreateObject(uia.CUIAutomation, interface=uia.IUIAutomation)
    return _local.auto, _local.uia


def is_browser(window):
    return bool(window) and fingers._program(window) in BROWSERS


def windows():
    """The browser windows that have tabs, the front-most first."""
    return [window for window in fingers.all_windows() if is_browser(window) and tabs(window)]


def window():
    """The browser window a tab command is meant for: the one in front, or else the one used last. None if none."""
    front = fingers.target()
    if is_browser(front) and tabs(front):
        return front
    found = windows()
    return found[0] if found else None


def tabs(window):
    """The tabs of one browser window, left to right: a list of (name, the tab's element)."""
    try:
        auto, uia = _auto()
        top = auto.ElementFromHandle(window)
        found = top.FindAll(uia.TreeScope_Descendants,
                            auto.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_TabItemControlTypeId))
        edge = wintypes.RECT()
        ctypes.windll.user32.GetWindowRect(window, ctypes.byref(edge))
    except Exception:                            # the window closed, or the browser is busy
        return []
    found_tabs = []
    for number in range(found.Length if found else 0):
        tab = found.GetElement(number)
        try:
            box = tab.CurrentBoundingRectangle
            if box.top - edge.top > 120 * fingers_scale():
                continue                         # (a "tab" inside a web page, not one of the browser's own tabs)
            found_tabs.append((box.left, _CHROME_ADDS.sub("", (tab.CurrentName or "").strip()), tab))
        except Exception:
            continue
    return [(name, tab) for _, name, tab in sorted(found_tabs, key=lambda item: item[0])]


# Chrome adds things to a tab's name: "Cats - Memory usage - 16.4 MB", "Song - Audio playing". They are not the name.
_CHROME_ADDS = re.compile(r"(?:\s+-\s+(?:Memory usage\s+-\s+[\d.,]+\s*[KMG]B|Audio playing|Audio muted|Pinned|"
                          r"Network error|Crashed|Loading|Camera in use|Microphone in use|Sharing your screen))+$", re.I)


def fingers_scale():
    try:
        return ctypes.windll.user32.GetDpiForSystem() / 96
    except Exception:
        return 1.0


def _plain(text):
    return " ".join(re.sub(r"[^a-z0-9\u0900-\u097f ]", " ", text.lower()).split())


def find(words, where=None):
    """The tab whose name fits your words best ("youtube", "gmail", "science project"), in every browser window.
    Returns (window, name, tab element) or None."""
    words = _plain(words)
    if not words:
        return None
    best, best_score = None, 0.0
    for window_ in ([where] if where else windows()):
        for name, tab in tabs(window_):
            plain = _plain(name)
            if not plain:
                continue
            if all(word in plain.split() for word in words.split()):
                score = 1.0
            elif words in plain:
                score = 0.95
            else:                                # a badly heard word: the most alike word (or two) of the name
                parts = plain.split()
                pieces = parts + [" ".join(parts[i:i + 2]) for i in range(len(parts) - 1)]
                score = max(SequenceMatcher(None, words, piece).ratio() for piece in pieces)
            if score > best_score:
                best, best_score = (window_, name, tab), score
    return best if best_score >= 0.75 else None


def _selected(tab):
    try:
        _, uia = _auto()
        pattern = tab.GetCurrentPattern(uia.UIA_SelectionItemPatternId)
        return bool(pattern.QueryInterface(uia.IUIAutomationSelectionItemPattern).CurrentIsSelected)
    except Exception:
        return False


def pick(tab):
    """Make this tab the one that is shown."""
    try:
        _, uia = _auto()
        pattern = tab.GetCurrentPattern(uia.UIA_SelectionItemPatternId)
        pattern.QueryInterface(uia.IUIAutomationSelectionItemPattern).Select()
        return True
    except Exception:
        return False


def close_tab(tab):
    """Press the little "Close" button on this tab (the window does not have to be in front)."""
    try:
        auto, uia = _auto()
        buttons = tab.FindAll(uia.TreeScope_Descendants,
                              auto.CreatePropertyCondition(uia.UIA_ControlTypePropertyId, uia.UIA_ButtonControlTypeId))
        for number in range(buttons.Length if buttons else 0):
            button = buttons.GetElement(number)
            if re.match(r"^(?:close|बंद करें)", (button.CurrentName or "").strip().lower()):
                pattern = button.GetCurrentPattern(uia.UIA_InvokePatternId)
                pattern.QueryInterface(uia.IUIAutomationInvokePattern).Invoke()
                return True
    except Exception:
        pass
    return False


def go_to(words):
    """Show the tab with these words in its name, and bring its window to the front. Returns the tab's name or None."""
    found = find(words)
    if found is None:
        return None
    window_, name, tab = found
    pick(tab)
    fingers.focus(window_)
    return name


def close_named(words):
    """Close the tab with these words in its name. Returns its name, or None when there is no such tab."""
    found = find(words)
    if found is None:
        return None
    window_, name, tab = found
    if not close_tab(tab):
        if not (pick(tab) and fingers.focus(window_)):
            return None
        fingers.press("ctrl", "w")
    return name


def go_to_number(number, window_=None):
    """Show the 3rd tab (number=3), or the last one (number=-1). Returns its name, or None if there is no such tab."""
    window_ = window_ or window()
    if window_ is None:
        return None
    all_tabs = tabs(window_)
    if not all_tabs or number == 0 or number > len(all_tabs):
        return None
    name, tab = all_tabs[number - 1 if number > 0 else -1]
    pick(tab)
    fingers.focus(window_)
    return name


def close_others(window_=None):
    """Close every tab of the window except the one that is shown. Returns how many were closed."""
    window_ = window_ or window()
    if window_ is None:
        return 0
    closed = 0
    for name, tab in tabs(window_):
        if not _selected(tab) and close_tab(tab):
            closed += 1
            time.sleep(0.15)
    return closed


def names(window_=None):
    """The names of the open tabs (all browser windows, or one)."""
    return [name for one in ([window_] if window_ else windows()) for name, _ in tabs(one)]
