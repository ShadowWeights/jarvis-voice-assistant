"""Jarvis's HANDS: they do the things the brain decided.

Most functions here do one job and give back two sentences for Jarvis to say:
the first in English, the second in Hindi. (Jarvis answers in the language
you spoke.)

In the Hindi sentences, numbers are written as English words ("eighty percent"),
because that is how Jarvis's voice says them correctly.
"""
import ctypes
import os
import subprocess
import threading
import time
import winreg
from ctypes import wintypes
from datetime import datetime
from urllib.parse import quote_plus

import fingers

_user32 = ctypes.windll.user32
_user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

# ---------------------------------------------------------------- numbers as words

_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def in_words(number):
    """Write a number in words:  45 -> "forty five",  2.5 -> "two point five"."""
    if number < 0:
        return "minus " + in_words(-number)
    if number != int(number):                    # a number with a decimal point
        whole, decimals = f"{number:.2f}".rstrip("0").split(".")
        return in_words(int(whole)) + " point " + " ".join(_SMALL[int(digit)] for digit in decimals)
    number = int(number)
    if number < 20:
        return _SMALL[number]
    if number < 100:
        tens, ones = divmod(number, 10)
        return _TENS[tens - 2] + (" " + _SMALL[ones] if ones else "")
    for size, name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1000, "thousand"), (100, "hundred")):
        if number >= size:
            many, rest = divmod(number, size)
            return in_words(many) + " " + name + (" " + in_words(rest) if rest else "")


# ---------------------------------------------------------------- time, day, battery

def tell_time():
    now = datetime.now()
    hour = now.hour % 12 or 12                   # 19 o'clock -> 7,  0 o'clock -> 12
    if now.minute == 0:
        clock = in_words(hour)
    elif now.minute < 10:
        clock = f"{in_words(hour)} zero {in_words(now.minute)}"    # 7:05 -> "seven zero five"
    else:
        clock = f"{in_words(hour)} {in_words(now.minute)}"
    if 5 <= now.hour < 12:
        part, part_hindi = "in the morning", "सुबह"
    elif now.hour < 17:
        part, part_hindi = "in the afternoon", "दोपहर"
    elif now.hour < 21:
        part, part_hindi = "in the evening", "शाम"
    else:
        part, part_hindi = "at night", "रात"
    o_clock = " o'clock" if now.minute == 0 else ""
    return f"It is {clock}{o_clock} {part}.", f"अभी {part_hindi} के {clock} बज रहे हैं।"


_DAYS_HINDI = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]


def tell_day():
    now = datetime.now()
    day, month = now.strftime("%A"), now.strftime("%B")     # for example "Monday", "December"
    return (f"Today is {day}, {month} {now.day}.",
            f"आज {_DAYS_HINDI[now.weekday()]} है, {in_words(now.day)} {month}।")


class _Power(ctypes.Structure):
    """The little form that Windows fills in when we ask about the battery."""
    _fields_ = [("plugged_in", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                ("saver", ctypes.c_ubyte), ("seconds_left", ctypes.c_ulong), ("seconds_when_full", ctypes.c_ulong)]


def tell_battery():
    power = _Power()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power))
    if power.percent > 100:                      # Windows says 255 when it does not know
        return "Sorry, I can't read the battery.", "माफ़ कीजिए, battery पढ़ नहीं पा रहा हूँ।"
    percent = in_words(power.percent)
    if power.plugged_in == 1:
        return (f"The battery is at {percent} percent, and the charger is connected.",
                f"Battery {percent} percent है, और charger लगा हुआ है।")
    return f"The battery is at {percent} percent.", f"Battery {percent} percent बची है।"


# ---------------------------------------------------------------- pressing keys

# Windows' numbers for some keys on the keyboard.
VOLUME_MUTE, VOLUME_DOWN, VOLUME_UP = 0xAD, 0xAE, 0xAF
MEDIA_NEXT, MEDIA_PLAY_PAUSE = 0xB0, 0xB3
WINDOWS_KEY, PRINT_SCREEN, D_KEY = 0x5B, 0x2C, 0x44


def press(*keys, times=1):
    """Press keys together, like Windows + D. Windows believes you pressed them on the keyboard."""
    for _ in range(times):
        for key in keys:
            _user32.keybd_event(key, 0, 0, 0)    # key down
        for key in reversed(keys):
            _user32.keybd_event(key, 0, 2, 0)    # key up


# ---------------------------------------------------------------- volume and brightness
# Windows has a volume knob for the loudspeaker, and a program may read it and turn it to an exact number.
# The knob is a "COM object": a little machine inside Windows with numbered buttons. _method() presses a button.
# (If Windows does not hand out the knob, Jarvis presses the volume keys instead, like before.)

class _Id(ctypes.Structure):
    """One of Windows' long ID numbers."""
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


def _id(text):
    number = _Id()
    ctypes.windll.ole32.CLSIDFromString(text, ctypes.byref(number))
    return number


def _method(thing, number, *kinds):
    """Button number `number` of a COM object. kinds = what must be handed to it."""
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.c_void_p))[0]
    address = ctypes.cast(table, ctypes.POINTER(ctypes.c_void_p))[number]
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(address)


def _knob():
    """The volume knob of the loudspeaker that is in use, or None. (Give it back with _done when finished.)"""
    ole = ctypes.windll.ole32
    ole.CoInitialize(None)
    ole.CoCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                     ctypes.POINTER(ctypes.c_void_p)]
    finder, speaker, knob = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    try:
        if ole.CoCreateInstance(ctypes.byref(_id("{BCDE0395-E52F-467C-8E3D-C4579291692E}")), None, 1,
                                ctypes.byref(_id("{A95664D2-9614-4F35-A746-DE8DB63617E6}")), ctypes.byref(finder)):
            return None                          # Windows' "finder of sound devices" is not there
        find_speaker = _method(finder, 4, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
        if find_speaker(finder, 0, 1, ctypes.byref(speaker)):        # 0 = a loudspeaker, 1 = the one for music
            return None
        get_knob = _method(speaker, 3, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
        if get_knob(speaker, ctypes.byref(_id("{5CDF2C82-841E-4546-9722-0CF74078229A}")), 23, None, ctypes.byref(knob)):
            return None
        return knob
    except (OSError, ValueError):
        return None
    finally:
        for thing in (speaker, finder):
            _done(thing)


def _done(thing):
    """Tell Windows we are finished with a COM object."""
    if thing:
        _method(thing, 2)(thing)


def volume():
    """How loud the laptop is set right now, from 0 to 100. None if Windows does not tell."""
    knob = _knob()
    if not knob:
        return None
    try:
        level = ctypes.c_float()
        if _method(knob, 9, ctypes.POINTER(ctypes.c_float))(knob, ctypes.byref(level)):
            return None
        return round(level.value * 100)
    finally:
        _done(knob)


def _turn_to(percent, mute=None):
    """Turn the knob to an exact number (and/or switch mute on or off). Returns True if Windows did it."""
    knob = _knob()
    if not knob:
        return False
    try:
        fine = True
        if percent is not None:
            fine = _method(knob, 7, ctypes.c_float, ctypes.c_void_p)(knob, ctypes.c_float(percent / 100), None) == 0
        if mute is not None:
            fine = _method(knob, 14, wintypes.BOOL, ctypes.c_void_p)(knob, bool(mute), None) in (0, 1) and fine
        return fine
    finally:
        _done(knob)


def _volume_is(percent):
    words = in_words(percent)
    return f"Volume is now {words} percent.", f"Volume अब {words} percent है।"


def change_volume(direction, steps=1):
    """direction +1 = louder, -1 = quieter: 10 out of 100 for every step."""
    return change_volume_by(10 * steps * (1 if direction > 0 else -1))


def change_volume_by(amount):
    """Make it louder (+) or quieter (-) by this much, out of 100."""
    now = volume()
    if now is not None:
        new = max(0, min(100, now + int(amount)))
        if _turn_to(new, mute=False):
            return _volume_is(new)
    press(VOLUME_UP if amount > 0 else VOLUME_DOWN, times=max(1, abs(int(amount)) // 2))     # one press is 2 out of 100
    if amount > 0:
        return "Volume increased.", "Volume बढ़ा दिया।"
    return "Volume decreased.", "Volume कम कर दिया।"


def set_volume(percent):
    """Set the volume to an exact number."""
    percent = max(0, min(100, int(percent)))
    if not _turn_to(percent, mute=False):        # plan B, with the keys: all the way down to 0 first, then up again
        press(VOLUME_DOWN, times=50)
        press(VOLUME_UP, times=round(percent / 2))
        percent = round(percent / 2) * 2
    words = in_words(percent)
    return f"Volume set to {words} percent.", f"Volume {words} percent कर दिया।"


def unmute():
    if not _turn_to(None, mute=False):
        press(VOLUME_UP)                         # touching the volume key switches the sound back on
        press(VOLUME_DOWN)
    return "Sound is on again.", "आवाज़ वापस चालू कर दी।"


def mute():
    if not _turn_to(None, mute=True):
        press(VOLUME_UP)                         # first make sure the sound is on...
        press(VOLUME_DOWN)
        press(VOLUME_MUTE)                       # ...so that this press switches it OFF, not on
    return "Muted.", "Mute कर दिया।"


def tell_volume():
    now = volume()
    if now is None:
        return "Sorry, I can't read the volume.", "माफ़ कीजिए, volume पढ़ नहीं पा रहा हूँ।"
    words = in_words(now)
    return f"The volume is at {words} percent.", f"Volume अभी {words} percent पर है।"


def _brightness(change=0, exact=None):
    """Ask Windows to change the screen brightness. Returns the new brightness, or None if it can't."""
    wanted = str(int(exact)) if exact is not None else f"[math]::Max(0, [math]::Min(100, $now + ({int(change)})))"
    script = ("$now = (Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness; "
              "$new = " + wanted + "; "
              "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | "
              "Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{Timeout = 1; Brightness = $new} | Out-Null; "
              "$new")
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True,
                                timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        return int(result.stdout.strip())
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def change_brightness(direction=0, exact=None, by=None):
    """direction +1 = brighter, -1 = darker (20 steps out of 100), or give an exact number, or by=+10 / by=-10."""
    new = _brightness(exact=max(0, min(100, exact))) if exact is not None else \
        _brightness(by if by is not None else 20 * direction)
    if new is None:
        return "Sorry, I can't change the brightness of this screen.", "माफ़ कीजिए, इस screen की brightness मैं नहीं बदल पा रहा।"
    return f"Brightness is now {in_words(new)} percent.", f"Brightness अब {in_words(new)} percent है।"


# ---------------------------------------------------------------- windows, apps, the web

def windows_titled(ending):
    """Find open windows whose title is `ending`, or ends with " - ending" (like "Untitled - Notepad")."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def look(window, _):                         # Windows calls this once for every window
        hidden = ctypes.c_int(0)
        ctypes.windll.dwmapi.DwmGetWindowAttribute(window, 14, ctypes.byref(hidden), ctypes.sizeof(hidden))
        if _user32.IsWindowVisible(window) and not hidden.value:
            buffer = ctypes.create_unicode_buffer(300)
            _user32.GetWindowTextW(window, buffer, 300)
            title = buffer.value.replace("​", "")     # Edge hides an invisible letter in its title
            if title == ending or title.endswith(" - " + ending):
                found.append(window)
        return True

    _user32.EnumWindows(look, 0)
    return found


def close_windows(ending):
    """Ask windows to close, like clicking their X. Returns how many were asked.

    Jarvis's own window is never asked here (fingers.close refuses it): closing that one needs your "yes".
    """
    return sum(1 for window in windows_titled(ending) if fingers.close(window))


def open_app(name, app):
    try:
        os.startfile(app["open"])                # the same as double-clicking it
    except OSError:
        return f"Sorry, I could not open {name}.", f"माफ़ कीजिए, {name} नहीं खुल रहा।"
    return f"Opening {name}.", f"{name} खोल रहा हूँ।"


def close_app(name, app):
    """Close an app politely. If it has unsaved work, the app itself will ask you first."""
    if not app["close"]:
        return (f"I can't close {name} myself. Please close it in the browser.",
                f"{name} मैं खुद बंद नहीं कर सकता। उसे browser में बंद कर दीजिए।")
    if not close_windows(app["close"]):
        return f"{name} is not open.", f"{name} तो खुला ही नहीं है।"
    for _ in range(15):                          # wait up to 1.5 seconds, but go on as soon as it is gone
        time.sleep(0.1)
        if not windows_titled(app["close"]):
            break
    if windows_titled(app["close"]):
        return (f"I asked {name} to close, but it is still open. Maybe it is asking you something.",
                f"मैंने {name} को बंद करने को कहा, पर वह अभी खुला है। शायद वह आपसे कुछ पूछ रहा है।")
    return f"Closed {name}.", f"{name} बंद कर दिया।"


def search_google(query):
    os.startfile("https://www.google.com/search?q=" + quote_plus(query))
    return "Okay, I searched it on Google.", "ठीक है, Google पर ढूँढ दिया।"


def show_weather():
    os.startfile("https://www.google.com/search?q=weather+today")
    return ("I can't feel the weather from inside a laptop, so I opened it on Google.",
            "Laptop के अंदर से मौसम पता नहीं चलता, इसलिए Google पर खोल दिया।")


def show_news():
    os.startfile("https://news.google.com")
    return "Here is today's news.", "ये रही आज की news।"


def take_screenshot():
    press(WINDOWS_KEY, PRINT_SCREEN)             # Windows saves the picture by itself
    return ("Screenshot taken. It is in your Screenshots folder.",
            "Screenshot ले लिया। वह आपके Screenshots folder में है।")


def show_desktop():
    press(WINDOWS_KEY, D_KEY)
    return "Done.", "हो गया।"


def open_site(address):
    """Open a website by its address, like "cricbuzz.com"."""
    try:
        os.startfile("https://" + address)
    except OSError:
        return "Sorry, I could not open that website.", "माफ़ कीजिए, वह website नहीं खुल रही।"
    return "Opening the website.", "Website खोल रहा हूँ।"


def dark_mode(on):
    """Switch Windows and its apps to dark colours (on=True) or light colours (on=False)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                            0, winreg.KEY_SET_VALUE) as key:
            for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
                winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 0 if on else 1)
    except OSError:
        return "Sorry, I could not change the colours.", "माफ़ कीजिए, रंग नहीं बदल पाया।"
    # Tell every open window that the colours have changed.
    tell = ctypes.WinDLL("user32").SendMessageTimeoutW
    tell.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR, wintypes.UINT, wintypes.UINT,
                     ctypes.c_void_p]
    tell(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 2, 500, None)
    if on:
        return "Dark mode is on.", "Dark mode चालू कर दिया।"
    return "Light mode is on.", "Light mode चालू कर दिया।"


# ---------------------------------------------------------------- lock, sleep, shut down

def lock():
    _user32.LockWorkStation()


def sleep():
    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])


def shut_down(restart=False, seconds=20):
    """Windows waits 20 seconds first (or as long as you said), so you can still say "cancel shutdown"."""
    subprocess.run(["shutdown", "/r" if restart else "/s", "/t", str(max(20, int(seconds)))], capture_output=True)


def cancel_shutdown():
    if subprocess.run(["shutdown", "/a"], capture_output=True).returncode == 0:
        return "Shutdown cancelled.", "Shutdown cancel कर दिया।"
    return "There is no shutdown to cancel.", "कोई shutdown चल ही नहीं रहा।"


# ---------------------------------------------------------------- timers and sums

_timers = []


def _how_long(seconds):
    """60 -> ("one minute", "one minute"),  90 -> "one minute thirty seconds"."""
    parts, parts_hindi = [], []
    for size, name in ((3600, "hour"), (60, "minute"), (1, "second")):
        count, seconds = divmod(seconds, size)
        if count:
            parts.append(f"{in_words(count)} {name}{'s' if count > 1 else ''}")
            parts_hindi.append(f"{in_words(count)} {name}")
    return " ".join(parts), " ".join(parts_hindi)


def set_timer(seconds, when_done):
    """Start a timer. when_done is called when the time is over (in the background)."""
    timer = threading.Timer(seconds, when_done)
    timer.daemon = True                          # the timer stops when Jarvis is closed
    timer.start()
    _timers.append(timer)
    long, long_hindi = _how_long(int(seconds))
    return f"Timer set for {long}.", f"{long_hindi} का timer लगा दिया।"


def cancel_timers():
    running = [timer for timer in _timers if timer.is_alive()]
    for timer in running:
        timer.cancel()
    _timers.clear()
    if running:
        return "Timer cancelled.", "Timer cancel कर दिया।"
    return "There is no timer running.", "कोई timer चल ही नहीं रहा।"


def work_out(first, sign, second):
    """A sum with two numbers. sign is + - * / or % (percent of)."""
    if sign == "/" and second == 0:
        return "I can't divide by zero. Nobody can!", "Zero से भाग नहीं हो सकता। यह कोई नहीं कर सकता!"
    answer = {"+": first + second, "-": first - second, "*": first * second,
              "/": first / second if second else 0, "%": first * second / 100}[sign]
    words = in_words(round(answer, 2))
    return f"The answer is {words}.", f"जवाब है {words}।"
