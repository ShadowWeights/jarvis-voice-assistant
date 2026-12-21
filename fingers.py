"""Jarvis's FINGERS: they type on the keyboard and move the mouse.

You talk to Jarvis in HIS window, but "type hello" or "close this window" is
meant for the window you were using just before. So a little watcher runs in
the background and always remembers the last window you used that is not
Jarvis's own.

Before the fingers type or click, they bring that window to the front. And they
stop at once if another window comes in between: Jarvis must never type into
the wrong window.
"""
import ctypes
import os
import re
import subprocess
import threading
import time
from ctypes import wintypes
from difflib import SequenceMatcher

TITLE = "J.A.R.V.I.S."      # the name on Jarvis's own window, so he can tell it from the others

_user = ctypes.WinDLL("user32", use_last_error=True)
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_user.GetForegroundWindow.restype = wintypes.HWND
_user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user.GetWindowThreadProcessId.restype = wintypes.DWORD
_user.IsWindow.argtypes = _user.IsWindowVisible.argtypes = _user.IsIconic.argtypes = [wintypes.HWND]
_user.SetForegroundWindow.argtypes = _user.BringWindowToTop.argtypes = [wintypes.HWND]
_user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
_user.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_user.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
_user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
_user.GetWindow.restype = wintypes.HWND
_user.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_kernel.OpenProcess.restype = wintypes.HANDLE
_kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                               ctypes.POINTER(wintypes.DWORD)]
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]
_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

try:    # count the screen in real dots, also when Windows is set to "make everything bigger"
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except (OSError, AttributeError):
    pass

# ---------------------------------------------------------------- which window?

_family = {os.getpid()}     # Jarvis's own program, and the programs that started it
_chain = [os.getpid()]      # the same programs in order: Jarvis first, then who started him, then who started that...
_family_found = False
_last = None                # the last window you used that is not Jarvis's
_watching = False


class _Process(ctypes.Structure):
    """One line of Windows' list of running programs."""
    _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("id", wintypes.DWORD),
                ("heap", ctypes.c_size_t), ("module", wintypes.DWORD), ("threads", wintypes.DWORD),
                ("parent", wintypes.DWORD), ("priority", wintypes.LONG), ("flags", wintypes.DWORD),
                ("name", wintypes.WCHAR * 260)]


def _born(program):
    """The moment a running program was started (as Windows counts time), or None if Windows won't tell."""
    _kernel.OpenProcess.restype = wintypes.HANDLE
    _kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = _kernel.OpenProcess(0x1000, False, program)             # 0x1000 = "I only want to ask about it"
    if not handle:
        return None
    times = [wintypes.FILETIME() for _ in range(4)]
    fine = _kernel.GetProcessTimes(handle, *[ctypes.byref(moment) for moment in times])
    _kernel.CloseHandle(handle)
    return (times[0].dwHighDateTime << 32 | times[0].dwLowDateTime) if fine else None


def _find_family():
    """Jarvis runs inside a terminal window. Find the programs that started him, so that window counts as his own."""
    global _family_found
    if _family_found:
        return
    _family_found = True
    _kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _kernel.Process32FirstW.argtypes = _kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Process)]
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = _kernel.CreateToolhelp32Snapshot(2, 0)
    entry = _Process()
    entry.size = ctypes.sizeof(_Process)
    programs = {}
    more = _kernel.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        programs[entry.id] = (entry.parent, entry.name.lower())
        more = _kernel.Process32NextW(snapshot, ctypes.byref(entry))
    _kernel.CloseHandle(snapshot)
    program = os.getpid()
    for _ in range(12):
        parent, name = programs.get(program, (0, ""))
        if not parent or parent not in programs or programs[parent][1] == "explorer.exe":
            break                                # Explorer starts everything: it is not part of the family
        # Windows gives the number of a program that has ended to a new program. So check that the "parent"
        # is really older than its child: if not, it is a stranger that only got the old number.
        child_born, parent_born = _born(program), _born(parent)
        if child_born and parent_born and parent_born > child_born:
            break
        _family.add(parent)
        _chain.append(parent)
        program = parent


def title_of(window):
    buffer = ctypes.create_unicode_buffer(300)
    _user.GetWindowTextW(window, buffer, 300)
    return buffer.value


def _kind(window):
    buffer = ctypes.create_unicode_buffer(100)
    _user.GetClassNameW(window, buffer, 100)
    return buffer.value


def is_own(window):
    """Is this Jarvis's own window?"""
    _find_family()                               # (only the first time: after that the answer is kept)
    program = wintypes.DWORD()
    _user.GetWindowThreadProcessId(window, ctypes.byref(program))
    return program.value in _family or title_of(window).endswith(TITLE)


# Things that are in front for a moment but are not "a window you use": the taskbar, the Start menu, the desktop.
_NOT_WINDOWS = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "Windows.UI.Core.CoreWindow",
                "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "TaskListThumbnailWnd", "ForegroundStaging",
                "TopLevelWindowForOverflowXamlIsland", "NotifyIconOverflowWindow", "Shell_InputSwitchTopLevelWindow"}


def _usable(window):
    return bool(window) and _user.IsWindowVisible(window) and not is_own(window) \
        and _kind(window) not in _NOT_WINDOWS and title_of(window) != ""


def front():
    """The window that is in front right now."""
    return _user.GetForegroundWindow()


def watch():
    """Start the watcher (once). It looks five times a second which window you are using."""
    global _watching
    if _watching:
        return
    _watching = True
    _kernel.SetConsoleTitleW(TITLE)
    _find_family()                               # before anything else can happen: know which windows are his own

    def look():
        global _last
        while True:
            window = front()
            if window != _last and _usable(window):
                _last = window
            time.sleep(0.2)

    threading.Thread(target=look, daemon=True).start()


def target():
    """The window your command is meant for: the one in front, or the last one you used. None if there is none."""
    window = front()
    if _usable(window):
        return window
    if _last and _user.IsWindow(_last) and _user.IsWindowVisible(_last):
        return _last
    return None


def remember(window):
    """Tell Jarvis: THIS is the window the next commands are meant for."""
    global _last
    _last = window


# ---------------------------------------------------------------- a window you NAME ("minimize Chrome")

def _ghost(window):
    """Windows keeps some windows you can't see: apps asleep in the background, little helper windows."""
    asleep = ctypes.c_int(0)
    _dwm.DwmGetWindowAttribute(window, 14, ctypes.byref(asleep), ctypes.sizeof(asleep))
    owned = _user.GetWindow(window, 4)                       # a "Save as" box belongs to another window
    helper = _user.GetWindowLongW(window, -20) & 0x80        # 0x80 = "don't show me in the taskbar"
    return bool(asleep.value or owned or helper)


def _program(window):
    """The file name of the program a window belongs to, in small letters: "chrome", "notepad", "spotify"."""
    number = wintypes.DWORD()
    _user.GetWindowThreadProcessId(window, ctypes.byref(number))
    program = _kernel.OpenProcess(0x1000, False, number.value)       # 0x1000 = "I only want to ask its name"
    if not program:
        return ""
    buffer, size = ctypes.create_unicode_buffer(520), wintypes.DWORD(520)
    found = _kernel.QueryFullProcessImageNameW(program, 0, buffer, ctypes.byref(size))
    _kernel.CloseHandle(program)
    return os.path.splitext(os.path.basename(buffer.value))[0].lower() if found else ""


def all_windows(own=False):
    """Every app window that is open (the minimized ones too), the front-most first.

    Jarvis's own window is left out, unless own=True.
    """
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):                         # Windows calls this once for every window, from front to back
        if (_usable(window) or (own and _is_mine(window))) and not _ghost(window):
            found.append(window)
        return True

    _user.EnumWindows(look, 0)
    return found


def _is_mine(window):
    """Jarvis's own window: the terminal he runs in (or VS Code, when he runs in VS Code's terminal)."""
    return bool(window) and _user.IsWindowVisible(window) and is_own(window) \
        and _kind(window) not in _NOT_WINDOWS and title_of(window) != ""


def _nearness(window):
    """How close a window of Jarvis's family is to Jarvis himself: 0 is closest."""
    if title_of(window).endswith(TITLE):
        return 0                                 # it carries his name: that is his terminal
    program = wintypes.DWORD()
    _user.GetWindowThreadProcessId(window, ctypes.byref(program))
    return 1 + _chain.index(program.value) if program.value in _chain else 99


def own_windows():
    """Every window that belongs to Jarvis's own family of programs. (Usually one: the terminal he runs in.)"""
    return [window for window in all_windows(own=True) if is_own(window)]


def own_window():
    """The window Jarvis himself lives in, or None if it can't be found.

    If his family has several windows, it is the one of the program nearest to him.
    """
    mine = own_windows()
    return min(mine, key=_nearness) if mine else None


def minimize_all():
    """Put every window away (Jarvis's own too). Returns the windows that were put away, the front-most first."""
    away = [window for window in all_windows(own=True) if not _user.IsIconic(window)]
    for window in away:
        _user.ShowWindow(window, 6)
    return away


def restore_all(windows=None):
    """Bring windows back: the ones given, or every window that is minimized. Returns how many came back."""
    if windows is None:
        windows = [window for window in all_windows(own=True) if _user.IsIconic(window)]
    back = [window for window in windows if is_window(window) and _user.IsIconic(window)]
    for window in reversed(back):                # the one that was in front comes back last, so it is in front again
        _user.ShowWindow(window, 9)
    return len(back)


def windows_of(name, ending="", said="", anywhere=True, own=False):
    """The open windows of the app you named, the front-most first. An empty list if it is not open.

    name = the app's full name ("Roblox Player"), said = the words you used for it ("roblox").
    Jarvis looks in three places, and stops at the first one that gives something:
      1. the END of the window's title, if he knows it for this app ("... - Google Chrome"),
      2. the program's file name ("chrome", "spotify"),
      3. the words anywhere in the title ("homework" fits the folder window "Homework - File Explorer").
         (anywhere=False skips this loosest step.)
    own=True also looks at Jarvis's own window (for "maximize VS Code" when he runs inside VS Code).
    """
    ways = [re.findall(r"\w+", way.lower()) for way in (name, said) if re.findall(r"\w+", way.lower())]
    if not ways:
        return []
    windows = [(window, title_of(window).replace("​", "").lower()) for window in all_windows(own)]
    ending = ending.lower()
    fits = [window for window, title in windows if ending and (title == ending or title.endswith(" - " + ending))]
    if not fits:
        whole = {"".join(words) for words in ways}
        parts = {word for words in ways for word in words if len(word) >= 3}
        fits = [window for window, _ in windows
                if _program(window) in whole | parts
                or any(len(word) >= 4 and _program(window).startswith(word) for word in whole)]
    if not fits and anywhere:
        fits = [window for window, title in windows
                if any(all(any(part.startswith(word) for part in re.findall(r"\w+", title)) for word in words)
                       for words in ways)]
    return fits


def is_minimized(window):
    return bool(_user.IsIconic(window))


def is_window(window):
    """Is this window still there (not closed meanwhile)?"""
    return bool(window) and bool(_user.IsWindow(window))


def open_names():
    """What is open right now? One entry for every app window: (the app's name from its title, its program's name),
    for example ("google chrome", "chrome"). The brain uses this list to make sense of a badly heard name."""
    names = []
    for window in all_windows():
        program = _program(window)
        title = title_of(window).replace("​", "").rsplit(" - ", 1)[-1].strip().lower()
        entry = (title if len(title) <= 30 else "", "" if program == "applicationframehost" else program)
        if any(entry) and entry not in names:
            names.append(entry)
    return names


def named(name):
    """The open windows whose own name is exactly this one (a name that open_names() gave)."""
    found = []
    for window in all_windows():
        title = title_of(window).replace("​", "").rsplit(" - ", 1)[-1].strip().lower()
        if name and name in (title, _program(window)):
            found.append(window)
    return found


def focus(window):
    """Bring a window to the front. Returns True when it really is in front."""
    if not window or not _user.IsWindow(window):
        return False
    if _user.IsIconic(window):
        _user.ShowWindow(window, 9)              # 9 = "restore": un-minimize it
    for attempt in range(3):
        if front() == window:
            return True
        # Windows only lets the program in front change the window in front.
        # So for a moment we join hands with that program, and then ask.
        mine = _kernel.GetCurrentThreadId()
        other = _user.GetWindowThreadProcessId(front(), None)
        if attempt == 1:                         # plan B: a tap on the Alt key also unlocks it
            _tap_code(0x12)
        _user.AttachThreadInput(mine, other, True)
        _user.BringWindowToTop(window)
        _user.SetForegroundWindow(window)
        _user.AttachThreadInput(mine, other, False)
        for _ in range(10):
            if front() == window:
                time.sleep(0.15)                 # give the window a moment to get ready for typing
                return True
            time.sleep(0.05)
    return False


def show(window, how):
    """how: "minimize", "maximize" or "restore"."""
    _user.ShowWindow(window, {"minimize": 6, "maximize": 3, "restore": 9}[how])


def close(window, mine_too=False):
    """Ask a window to close, like clicking its X. (If it has unsaved work, the app asks you first.)

    SAFETY: a window of Jarvis's own family is never closed here - closing it would stop Jarvis (and, inside
    VS Code, VS Code with all your work). Only mine_too=True does it, and jarvis.py passes that only after
    you said a clear "yes". Returns True when the window was asked to close.
    """
    if not window or (is_own(window) and not mine_too):
        return False
    _user.PostMessageW(window, 0x0010, 0, 0)     # 0x0010 is Windows' message for "please close"
    return True


def place_of(window):
    """Where a window is on the screen: (left, top, right, bottom)."""
    box = wintypes.RECT()
    _user.GetWindowRect(window, ctypes.byref(box))
    return box.left, box.top, box.right, box.bottom


# ---------------------------------------------------------------- finding buttons by name
# Windows can tell a program the name and place of every button in a window.
# (Screen readers for blind people use the same service.) So Jarvis can find
# the button called "Save" without knowing what the window looks like.

_ASK_FOR_NAMES = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]WINDOW)
$all = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, [System.Windows.Automation.Condition]::TrueCondition)
foreach ($e in $all) {
    try {
        $c = $e.Current
        if ($c.Name -and -not $c.IsOffscreen) {
            $r = $c.BoundingRectangle
            if (-not $r.IsEmpty) {
                "{0}|{1}|{2}|{3}|{4}|{5}" -f ($c.Name -replace '[|\r\n]', ' '), $c.ControlType.ProgrammaticName.Replace('ControlType.', ''), [int]$r.X, [int]$r.Y, [int]$r.Width, [int]$r.Height
            }
        }
    } catch {}
}
"""
_SET_SLIDER = r"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]WINDOW)
$sliders = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Slider)))
foreach ($s in $sliders) {
    if ($s.Current.Name -like 'NAME') {
        $s.GetCurrentPattern([System.Windows.Automation.RangeValuePattern]::Pattern).SetValue(VALUE)
        'done'
    }
}
"""


def _powershell(script, seconds=20):
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, encoding="utf-8",
                                errors="replace", timeout=seconds, creationflags=subprocess.CREATE_NO_WINDOW)
        return result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def named_things(window):
    """Everything in a window that has a name: a list of (name, kind, left, top, wide, high). Takes about a second."""
    things = []
    for line in _powershell(_ASK_FOR_NAMES.replace("WINDOW", str(int(window)))).splitlines():
        parts = line.rsplit("|", 5)
        if len(parts) == 6 and all(part.lstrip("-").isdigit() for part in parts[2:]):
            things.append((parts[0].strip(), parts[1], *[int(part) for part in parts[2:]]))
    return things


_CLICKABLE = ("Button", "MenuItem", "TabItem", "Hyperlink", "ListItem", "CheckBox", "RadioButton", "SplitButton",
              "TreeItem", "ComboBox", "Edit", "Text", "Image", "DataItem")


def find_named(window, said, things=None):
    """Find the button (or link, or menu) whose name is most like what you said. Returns (name, x, y) of its middle, or None."""
    said = " ".join(said.lower().split())
    best, best_score = None, 0
    for name, kind, left, top, wide, high in (things if things is not None else named_things(window)):
        if kind not in _CLICKABLE or wide < 4 or high < 4:
            continue
        plain = " ".join(name.lower().replace("&", "").split())
        score = SequenceMatcher(None, said, plain).ratio()
        if plain.startswith(said + " ") or said in plain.split():
            score = max(score, 0.82)             # "save" fits "Save as"
        score += 0.01 * (kind in ("Button", "MenuItem", "TabItem", "Hyperlink", "RadioButton"))    # real buttons win a tie
        if score > best_score:
            best, best_score = (name, left + wide // 2, top + high // 2), score
    return best if best_score >= 0.75 else None


def set_slider(window, name, value):
    """Move a slider in a window to an exact number. name may use * for "anything", like "*size*"."""
    script = _SET_SLIDER.replace("WINDOW", str(int(window))).replace("NAME", name).replace("VALUE", str(value))
    return "done" in _powershell(script)


# ---------------------------------------------------------------- the keyboard

class _Key(ctypes.Structure):
    _fields_ = [("key", wintypes.WORD), ("letter", wintypes.WORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class _Mouse(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG), ("data", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]


class _Either(ctypes.Union):
    _fields_ = [("key", _Key), ("mouse", _Mouse)]


class _Input(ctypes.Structure):
    """One thing "typed" or "moved": Windows believes it came from the real keyboard or mouse."""
    _fields_ = [("kind", wintypes.DWORD), ("it", _Either)]


_user.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]

# Windows' numbers for the keys.
KEYS = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "enter": 0x0D, "tab": 0x09, "esc": 0x1B,
        "backspace": 0x08, "delete": 0x2E, "space": 0x20, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
        "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22, "f2": 0x71, "f5": 0x74, "f11": 0x7A,
        "plus": 0xBB, "minus": 0xBD, "period": 0xBE, "f1": 0x70, "f3": 0x72, "f4": 0x73, "f6": 0x75, "f7": 0x76,
        "f8": 0x77, "f9": 0x78, "f10": 0x79, "f12": 0x7B, "printscreen": 0x2C, "capslock": 0x14, "insert": 0x2D}
_SPECIAL = {0x5B, 0x2E, 0x25, 0x26, 0x27, 0x28, 0x24, 0x23, 0x21, 0x22}     # keys from the "extra" part of a keyboard

# Keyboard shortcuts Jarvis knows: the name, and the keys to press together.
SHORTCUTS = {
    "copy": ("ctrl", "c"), "paste": ("ctrl", "v"), "cut": ("ctrl", "x"), "undo": ("ctrl", "z"), "redo": ("ctrl", "y"),
    "select all": ("ctrl", "a"), "save": ("ctrl", "s"), "find": ("ctrl", "f"), "print": ("ctrl", "p"),
    "bold": ("ctrl", "b"), "new": ("ctrl", "n"),
    "new tab": ("ctrl", "t"), "close tab": ("ctrl", "w"), "next tab": ("ctrl", "tab"),
    "previous tab": ("ctrl", "shift", "tab"), "reopen tab": ("ctrl", "shift", "t"), "refresh": ("f5",),
    "go back": ("alt", "left"), "go forward": ("alt", "right"),
    "enter": ("enter",), "escape": ("esc",), "backspace": ("backspace",), "delete": ("delete",), "tab": ("tab",),
    "space": ("space",), "up": ("up",), "down": ("down",), "left": ("left",), "right": ("right",),
    "scroll down": ("pagedown",), "scroll up": ("pageup",), "top": ("ctrl", "home"), "bottom": ("ctrl", "end"),
    "zoom in": ("ctrl", "plus"), "zoom out": ("ctrl", "minus"), "full screen": ("f11",),
    "snap left": ("win", "left"), "snap right": ("win", "right"),
    # (step 3) the browser
    "history": ("ctrl", "h"), "downloads page": ("ctrl", "j"), "bookmarks": ("ctrl", "shift", "o"),
    "incognito": ("ctrl", "shift", "n"), "clear browsing data": ("ctrl", "shift", "delete"), "reset zoom": ("ctrl", "0"),
    "new window": ("ctrl", "n"),
    # Windows itself
    "start menu": ("win",), "windows search": ("win", "s"), "notifications": ("win", "n"), "quick settings": ("win", "a"),
    "emoji": ("win", "period"), "clipboard history": ("win", "v"), "task view": ("win", "tab"), "run box": ("win", "r"),
    # a YouTube video
    "video forward": ("l",), "video back": ("j",), "captions": ("c",), "video full screen": ("f",),
    # text
    "delete word": ("ctrl", "backspace"), "start of line": ("home",), "end of line": ("end",),
}
# Shortcuts that are a few presses one after the other (a number = wait that many seconds).
SEQUENCES = {
    "bookmark": [("ctrl", "d"), 0.9, ("enter",)],                  # the star, then "Done"
    "duplicate tab": [("alt", "d"), 0.3, ("alt", "enter")],        # the address bar, then "open it in a new tab"
    "select line": [("home",), ("shift", "end")],
    "delete line": [("home",), ("shift", "end"), ("delete",), ("delete",)],
}


def press_named(name):
    """Press a shortcut from SHORTCUTS or SEQUENCES by its name."""
    for step in SEQUENCES.get(name, [SHORTCUTS[name]]):
        if isinstance(step, (int, float)):
            time.sleep(step)
        else:
            press(*step)


def _send(inputs):
    block = (_Input * len(inputs))(*inputs)
    return _user.SendInput(len(inputs), block, ctypes.sizeof(_Input))


def _key(code, up=False, letter=0):
    """One key going down or up. letter is for typing a character that has no key of its own."""
    flags = (2 if up else 0) | (4 if letter else 0) | (1 if code in _SPECIAL else 0)
    return _Input(kind=1, it=_Either(key=_Key(key=0 if letter else code, letter=letter, flags=flags)))


def _tap_code(code):
    _send([_key(code), _key(code, up=True)])


def press(*names):
    """Press keys together, like press("ctrl", "s"). A name is from KEYS, or a single letter or digit."""
    codes = [KEYS[name] if name in KEYS else ord(name.upper()) for name in names]
    _send([_key(code) for code in codes] + [_key(code, up=True) for code in reversed(codes)])
    time.sleep(0.05)


# ---------------------------------------------------------------- typing
# The clipboard is the place where Windows keeps what you copied with Ctrl + C.
# Jarvis "types" by putting his words there and pressing Ctrl + V (paste).
# Pressing the letters one by one was tried first, but the Notepad of Windows 11
# mixes up letters that arrive faster than a person types. Pasting is always
# exact, also for Hindi letters. Afterwards Jarvis puts YOUR copied text back.

_TEXT = 13                  # Windows' number for "plain text" on the clipboard
_borrowed = None            # your own copied text, while Jarvis is using the clipboard
_kernel.GlobalAlloc.restype = _kernel.GlobalLock.restype = _user.GetClipboardData.restype = ctypes.c_void_p
_kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
_kernel.GlobalLock.argtypes = _kernel.GlobalUnlock.argtypes = [ctypes.c_void_p]
_user.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
_user.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
# A note for Windows: "don't keep this in the clipboard history (Win + V), and don't send it to other devices".
_PRIVATE = _user.RegisterClipboardFormatW("ExcludeClipboardContentFromMonitorProcessing")


def _open_clipboard():
    for _ in range(10):                          # another program may be using it just now: try again
        if _user.OpenClipboard(None):
            return True
        time.sleep(0.05)
    return False


def copied():
    """The text you copied last (what Ctrl + V would paste). "" if it is not text."""
    text = ""
    if _open_clipboard():
        handle = _user.GetClipboardData(_TEXT)
        if handle:
            place = _kernel.GlobalLock(handle)
            if place:
                text = ctypes.wstring_at(place)
                _kernel.GlobalUnlock(handle)
        _user.CloseClipboard()
    return text


def copy_count():
    """A number that goes up every time something new is copied."""
    return _user.GetClipboardSequenceNumber()


def _block(data):
    """A piece of memory in the form the clipboard wants, holding these bytes."""
    block = _kernel.GlobalAlloc(0x0002, len(data))
    ctypes.memmove(_kernel.GlobalLock(block), data, len(data))
    _kernel.GlobalUnlock(block)
    return block


def put_copied(text, private=False):
    """Put text on the clipboard ("" empties it). Returns True if that worked."""
    if not _open_clipboard():
        return False
    _user.EmptyClipboard()
    if text:
        _user.SetClipboardData(_TEXT, _block(text.encode("utf-16-le") + b"\0\0"))
        if private:
            _user.SetClipboardData(_PRIVATE, _block(b"\0\0\0\0"))
    _user.CloseClipboard()
    return True


def type_text(text, window=None, more=False):
    """Put text into the window in front, at the place of the blinking cursor.

    If you give the window, nothing is typed when that window is no longer in
    front. more=True means: another piece follows right away (then your own
    copied text is given back only after the last piece).
    Returns True if the text was typed.
    """
    global _borrowed
    if window and front() != window:
        done_typing()
        return False
    if _borrowed is None:
        _borrowed = copied()                     # remember what YOU had copied
    typed = put_copied(text, private=True)
    if typed:
        press("ctrl", "v")
        time.sleep(0.08)                         # give the app a moment to take it
    if not more:
        done_typing()
    return typed


def done_typing():
    """Give your own copied text back. (Called by itself after typing; needed only after more=True.)"""
    global _borrowed
    if _borrowed is not None:
        time.sleep(0.25)                         # the app may still be busy pasting
        put_copied(_borrowed)
        _borrowed = None


# ---------------------------------------------------------------- the mouse

def _screen_size():
    return _user.GetSystemMetrics(0), _user.GetSystemMetrics(1)


def _mouse(flags, x=None, y=None):
    """One mouse event. Windows counts the screen from 0 to 65535 in both directions."""
    if x is None:
        return _Input(kind=0, it=_Either(mouse=_Mouse(flags=flags)))
    wide, high = _screen_size()
    return _Input(kind=0, it=_Either(mouse=_Mouse(x=round(x * 65535 / (wide - 1)), y=round(y * 65535 / (high - 1)),
                                                 flags=flags | 0x8001)))     # 0x8001 = move, to an exact place


def move_to(x, y):
    _send([_mouse(0, x, y)])


def click(x, y):
    _send([_mouse(0, x, y), _mouse(2), _mouse(4)])     # 2 = left button down, 4 = up
    time.sleep(0.05)


def click_here():
    """Click where the mouse is right now."""
    _send([_mouse(2), _mouse(4)])
    time.sleep(0.05)


def drag(points, window=None, step=7, pause=0.003):
    """Hold the left button and move through the points, like drawing one line with the mouse.

    Stops (and lets the button go) if `window` is no longer in front. Returns True if the line was finished.
    """
    if window and front() != window:
        return False
    x, y = points[0]
    _send([_mouse(0, x, y)])
    time.sleep(0.02)
    _send([_mouse(2)])
    time.sleep(0.02)
    finished = True
    try:
        for next_x, next_y in points[1:]:
            # Go in small steps: Paint only draws where it SEES the mouse.
            far = max(abs(next_x - x), abs(next_y - y))
            for part in range(1, max(1, round(far / step)) + 1):
                share = part / max(1, round(far / step))
                _send([_mouse(0, x + (next_x - x) * share, y + (next_y - y) * share)])
                time.sleep(pause)
            x, y = next_x, next_y
            if window and front() != window:
                finished = False
                break
    finally:
        _send([_mouse(4)])
        time.sleep(0.02)
    return finished
