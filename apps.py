"""The apps, websites and folders Jarvis knows.

Every entry has three things:
  say   - the ways you might say its name, in small letters. You can also put
          spelling mistakes the ears often make here, like "krom" for Chrome.
  open  - what Windows should start: a program ("calc.exe"), a website address
          ("https://...") or a special Windows folder ("shell:Downloads").
  close - the words at the END of its window title (look at the very top of
          the window). Leave it "" for things Jarvis can't close (websites).

To teach Jarvis something new, copy one line and change it.

You do NOT need to add every program here: when Jarvis starts, he also asks
Windows for the list of everything in your Start menu. So "open Paint" or
"Roblox kholo" work by themselves. This table is for websites, folders,
and for names that need extra spellings.
"""
import json
import os
import re
import shutil
import subprocess
import winreg
from difflib import SequenceMatcher
from pathlib import Path

APPS = {
    # ---- programs
    "Chrome":        {"say": ["chrome", "google chrome", "krom", "kron", "crome", "browser",
                              "crew", "grow", "crore", "crow", "crumb"],   # what the ears made of "Chrome" on other days
                      "open": "chrome.exe", "close": "Google Chrome"},
    "Calculator":    {"say": ["calculator", "calc"],                       "open": "calc.exe",            "close": "Calculator"},
    "Notepad":       {"say": ["notepad", "note pad", "note pen", "notepet"],  "open": "notepad.exe",         "close": "Notepad"},
    "File Explorer": {"say": ["file explorer", "files", "explorer", "my files", "file manager"], "open": "explorer.exe", "close": "File Explorer"},
    "Settings":      {"say": ["settings", "setting"],                      "open": "ms-settings:",        "close": "Settings"},
    # ---- websites
    "YouTube":       {"say": ["youtube", "you tube"],                      "open": "https://www.youtube.com",   "close": ""},
    "Google":        {"say": ["google"],                                   "open": "https://www.google.com",    "close": ""},
    "WhatsApp":      {"say": ["whatsapp", "whats app", "whatsapp web"],    "open": "https://web.whatsapp.com",  "close": ""},
    "Gmail":         {"say": ["gmail", "g mail", "email", "mail"],         "open": "https://mail.google.com",   "close": ""},
    "Google Maps":   {"say": ["maps", "google maps", "map"],               "open": "https://maps.google.com",   "close": ""},
    "Instagram":     {"say": ["instagram", "insta"],                       "open": "https://www.instagram.com", "close": ""},
    "Facebook":      {"say": ["facebook"],                                 "open": "https://www.facebook.com",  "close": ""},
    "Wikipedia":     {"say": ["wikipedia"],                                "open": "https://www.wikipedia.org", "close": ""},
    "Amazon":        {"say": ["amazon"],                                   "open": "https://www.amazon.in",     "close": ""},
    "Flipkart":      {"say": ["flipkart"],                                 "open": "https://www.flipkart.com",  "close": ""},
    "GitHub":        {"say": ["github", "git hub"],                        "open": "https://github.com",        "close": ""},
    "Netflix":       {"say": ["netflix"],                                  "open": "https://www.netflix.com",   "close": ""},
    "YouTube Music": {"say": ["youtube music", "yt music"],                "open": "https://music.youtube.com", "close": ""},
    "Google Translate": {"say": ["translate", "google translate", "translator"], "open": "https://translate.google.com", "close": ""},
    "Google Drive":  {"say": ["drive", "google drive"],                    "open": "https://drive.google.com",  "close": ""},
    # ("installed": True means: if you have an app with this name in the Start menu, that app is opened, not the website.)
    "ChatGPT":       {"say": ["chatgpt", "chat gpt", "chart gpt", "chat gbt", "chat g p t", "charge gpt", "chatgbt", "kya gpt",
                              "chat gpd", "chad gpt", "check gpt", "jet gpt", "chat jpt", "chatgpd", "chat gp", "gpt"],
                      "open": "https://chatgpt.com", "close": "", "installed": True},
    "Gemini":        {"say": ["gemini", "google gemini"],                  "open": "https://gemini.google.com", "close": "", "installed": True},
    "Claude":        {"say": ["claude", "claude ai"],                      "open": "https://claude.ai",         "close": "", "installed": True},
    "Google Docs":   {"say": ["google docs", "docs"],                      "open": "https://docs.google.com",   "close": "", "installed": True},
    "Google Classroom": {"say": ["classroom", "google classroom"],         "open": "https://classroom.google.com", "close": "", "installed": True},
    "Google Meet":   {"say": ["google meet"],                              "open": "https://meet.google.com",   "close": "", "installed": True},
    "Spotify":       {"say": ["spotify"],                                  "open": "https://open.spotify.com",  "close": "", "installed": True},
    "Cricbuzz":      {"say": ["cricbuzz", "cric buzz"],                    "open": "https://www.cricbuzz.com",  "close": "", "installed": True},
    "Canva":         {"say": ["canva"],                                    "open": "https://www.canva.com",     "close": "", "installed": True},
    # ---- folders
    "Downloads":     {"say": ["downloads", "download"],                    "open": "shell:Downloads",     "close": ""},
    "Documents":     {"say": ["documents", "document", "my documents"],    "open": "shell:Personal",      "close": ""},
    "Desktop":       {"say": ["desktop folder"],                           "open": "shell:Desktop",       "close": ""},
    "Pictures":      {"say": ["pictures", "photos folder", "my pictures"], "open": "shell:My Pictures",   "close": ""},
    "Music folder":  {"say": ["music folder", "my music"],                 "open": "shell:My Music",      "close": ""},
    "Videos":        {"say": ["videos", "videos folder", "my videos"],     "open": "shell:My Video",      "close": ""},
    "Screenshots":   {"say": ["screenshots", "screenshot folder"],         "open": "shell:Screenshots",   "close": ""},
    "This PC":       {"say": ["this pc", "my computer"],                   "open": "shell:MyComputerFolder", "close": ""},
    "Recycle Bin":   {"say": ["recycle bin", "dustbin"],                   "open": "shell:RecycleBinFolder", "close": ""},
}

# Short names for apps from the Start menu:  what you say -> the app's real name.
# (Some of these are what the ears really wrote on other days: "viya score" and "power sale".)
OTHER_NAMES = {"vs code": "visual studio code", "vscode": "visual studio code", "v s code": "visual studio code",
               "vias code": "visual studio code", "viya score": "visual studio code", "via score": "visual studio code",
               "vya score": "visual studio code", "bs code": "visual studio code", "we s code": "visual studio code",
               "visual studio": "visual studio code", "code editor": "visual studio code",
               "power shell": "windows powershell", "powershell": "windows powershell",
               "power cell": "windows powershell", "power sale": "windows powershell",
               "power sell": "windows powershell", "power shall": "windows powershell",
               "ms paint": "paint", "cmd": "command prompt", "command": "command prompt", "store": "microsoft store",
               "play store": "microsoft store", "edge": "microsoft edge", "task": "task manager",
               "snip": "snipping tool", "snipping": "snipping tool"}

_installed = {}    # every app in the Start menu:  name -> Windows' ID for it


def load_installed():
    """Ask Windows for the list of all apps in the Start menu (takes a second or two)."""
    command = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
               "Get-StartApps | ForEach-Object { $_.Name + '|' + $_.AppID }")
    try:
        result = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True,
                                encoding="utf-8", errors="replace", timeout=30,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return
    for line in result.stdout.splitlines():
        name, _, app_id = line.rpartition("|")
        if name and app_id:
            _installed[name] = app_id


def _plain(text):
    """Small letters and no punctuation:  "VS Code!"  ->  "vs code"."""
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower()).split())


# Letters that sound alike count as the same letter, and vowels are dropped: mishearings keep the consonants.
_SAME_SOUND = str.maketrans({"c": "k", "q": "k", "g": "k", "z": "s", "x": "s", "d": "t", "b": "p", "v": "f", "m": "n",
                             "a": "", "e": "", "i": "", "o": "", "u": "", "y": "", "w": "", "h": "", " ": ""})


def _bones(text):
    """The "bones" of a word: "Chrome" -> "krn", and "Kron" -> "krn" too."""
    return re.sub(r"(.)\1+", r"\1", _plain(text).replace("ph", "f").translate(_SAME_SOUND))


def sounds_like(said, name):
    """How much two names SOUND alike, from 0 to 1. The ears mix up "crew", "grow" and "Chrome": their bones match."""
    letters = SequenceMatcher(None, _plain(said), _plain(name)).ratio()
    one, two = _bones(said), _bones(name)
    bones = SequenceMatcher(None, one, two).ratio() if one and two else 0
    return max(letters, 0.25 * letters + 0.75 * bones)


def find(text):
    """Find the app, website or folder you mean.

    Returns (name, details) - details has "open" and "close" - or None.
    """
    said = _plain(text)
    if not said:
        return None
    # 1. The table above: the spelling that is most similar to what you said.
    best_name, best_score = None, 0
    for name, app in APPS.items():
        for spelling in app["say"]:
            score = SequenceMatcher(None, said, spelling).ratio()
            if score > best_score:
                best_name, best_score = name, score
    if best_score >= 0.8:
        if APPS[best_name].get("installed"):     # a website - but if you have it as an app, the app is meant
            for name in _installed:
                if _plain(name) == _plain(best_name):
                    return name, {"open": "shell:AppsFolder\\" + _installed[name], "close": name}
        return best_name, APPS[best_name]
    # 2. The Start menu: every word you said must start a word of the app's name
    #    ("vlc" fits "VLC media player"). If several fit, take the shortest name.
    said = OTHER_NAMES.get(said) or OTHER_NAMES.get(re.sub(r"^(?:the|my|a) ", "", said), said)
    words = said.split()
    fits = [name for name in _installed
            if all(any(part.startswith(word) for part in _plain(name).split()) for word in words)]
    if not fits:      # 3. ...or a name that is spelled almost the same
        fits = [name for name in _installed if SequenceMatcher(None, said, _plain(name)).ratio() >= 0.8]
    if fits:
        name = min(fits, key=len)
        return name, {"open": "shell:AppsFolder\\" + _installed[name], "close": name}
    return None


# ---------------------------------------------------------------- opening a file WITH an app
# "Open that file in Chrome": for this Jarvis must know where the app's program file is.

# Apps whose Start-menu entry does not say which program file they are.
_PROGRAM_FILES = {"paint": "mspaint.exe", "visual studio code": "code", "word": "winword.exe", "excel": "excel.exe",
                  "powerpoint": "powerpnt.exe", "microsoft edge": "msedge.exe", "vlc media player": "vlc.exe",
                  "vlc": "vlc.exe", "media player": "wmplayer.exe", "windows media player legacy": "wmplayer.exe",
                  "firefox": "firefox.exe", "brave": "brave.exe", "notepad": "notepad.exe", "wordpad": "wordpad.exe",
                  "photos": "", "google chrome": "chrome.exe", "chrome": "chrome.exe"}
BROWSERS = ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe")
_VAGUE_NAMES = set("windows microsoft google the app apps program my this that it new file folder".split())


def where_is(program):
    """The full path of a program file like "chrome.exe" (Windows keeps a list of them), or None."""
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = winreg.QueryValue(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{program}").strip('"')
            if path and os.path.exists(path):
                return path
        except OSError:
            pass
    return shutil.which(program)


def program_of(name, details):
    """The program file of an app, for starting it with a file: its full path, or None if Jarvis can't tell."""
    target, file = details["open"], None
    if target.lower().endswith(".exe") and not target.lower().startswith("shell:"):
        file = os.path.basename(target)                          # "chrome.exe"
    elif target.startswith("shell:AppsFolder\\") and target.lower().endswith(".exe"):
        file = os.path.basename(target)                          # "{...}\Google\Chrome\Application\chrome.exe"
    if not file:
        file = _PROGRAM_FILES.get(_plain(name))
    return where_is(file) if file else None


def find_program(text):
    """Like find(), but only for PROGRAMS, and only when the name is clear: "in Chrome", "with Notepad", "using VS Code".

    Returns (name, details, the program's full path) or None.
    """
    said = re.sub(r"^(?:the|my|a) ", "", _plain(text))
    said = re.sub(r" (?:app|application|browser|program)$", "", said)
    if not said or said in _VAGUE_NAMES or len(said.split()) > 3:
        return None
    found = None
    for name, app in APPS.items():               # 1. the table
        if said in app["say"] or said == _plain(name):
            found = (name, app)
            break
    if not found:                                # 2. the Start menu: the same name, or the first word of a short name
        wanted = OTHER_NAMES.get(said, said)
        for name in sorted(_installed, key=len):
            plain = _plain(name)
            if plain == wanted or (len(wanted) >= 3 and len(plain.split()) <= 3 and plain.split()[0] == wanted):
                found = (name, {"open": "shell:AppsFolder\\" + _installed[name], "close": name})
                break
    if not found and said in _PROGRAM_FILES:     # 3. a program Windows knows, even if the Start menu was not read
        found = (said.title(), {"open": _PROGRAM_FILES[said], "close": said.title()})
    path = program_of(*found) if found else None
    return (found[0], found[1], path) if path else None


def start_with(program, target):
    """Start a program with a file, a folder or a web address. Returns True if it started."""
    if "\\windowsapps\\" in program.lower():                     # an app from the Store: Windows wants only its short name
        program = os.path.basename(program)
    try:
        if program.lower().endswith((".cmd", ".bat")):           # (VS Code's starter is such a file)
            subprocess.Popen(["cmd", "/c", program, str(target)], creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            subprocess.Popen([program, str(target)])
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- Chrome's profiles
# Chrome can have several users ("profiles"). Their names are read from Chrome's own settings file on this
# laptop, only at the moment you ask. They are never written down anywhere else.

def chrome_profiles():
    """Chrome's profiles: {its folder name ("Profile 1"): [the names it goes by]}. Empty if Chrome has none."""
    state = Path(os.environ.get("LOCALAPPDATA", "")) / "Google" / "Chrome" / "User Data" / "Local State"
    try:
        info = json.loads(state.read_text(encoding="utf-8"))["profile"]["info_cache"]
    except (OSError, ValueError, KeyError):
        return {}
    profiles = {}
    for folder, details in info.items():
        names = [details.get(key, "") for key in ("name", "gaia_name", "shortcut_name", "gaia_given_name")]
        profiles[folder] = list(dict.fromkeys(name for name in names if name))
    return profiles


def chrome_profile(said):
    """Which Chrome profile is named in this sentence? Returns (its folder name, its name) or None.

    The names are compared by their sound, because the ears often spell a person's name differently.
    """
    words = [word for word in _plain(said).split() if word not in ("chrome", "profile", "profiles", "open", "with", "of")]
    scores = []
    for folder, names in chrome_profiles().items():
        best = 0
        for name in names:
            size = len(_plain(name).split())
            for start in range(max(1, len(words) - size + 1)):
                best = max(best, sounds_like(" ".join(words[start:start + size]), name))
        scores.append((best, folder, names[0] if names else folder))
    scores.sort(reverse=True)
    if not scores or scores[0][0] < 0.75 or (len(scores) > 1 and scores[0][0] - scores[1][0] < 0.05):
        return None
    return scores[0][1], scores[0][2]


def open_chrome_profile(folder):
    """Start Chrome as one of its users. folder = the profile's folder name, from chrome_profile()."""
    chrome = where_is("chrome.exe")
    if not chrome:
        return False
    try:
        subprocess.Popen([chrome, "--profile-directory=" + folder])
        return True
    except OSError:
        return False


def find_like(text):
    """A badly heard name: which app SOUNDS most like it? "rootpad" -> Notepad.

    Only a clear winner counts. Returns (name, details, how sure from 0 to 1) or None.
    """
    said = re.sub(r"^(?:the|my|a|an) ", "", _plain(text))
    if len(said.replace(" ", "")) < 5 or len(said.split()) > 3:
        return None                              # too short to be sure, or too long to be a name
    scores = {}
    for name, app in APPS.items():
        scores[name] = max(sounds_like(said, spelling) for spelling in app["say"])
    for name in _installed:
        if name not in scores and len(_plain(name).split()) <= 3:
            scores[name] = sounds_like(said, _plain(name))
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    if not ranked or ranked[0][1] < 0.72 or (len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 0.08):
        return None
    name = ranked[0][0]
    details = APPS.get(name) or {"open": "shell:AppsFolder\\" + _installed[name], "close": name}
    return name, details, ranked[0][1]
