"""Jarvis's FILING: he makes, finds, opens, renames, moves and deletes your files and folders.

CHANGING things (making, renaming, moving, deleting) Jarvis only does inside
your own folders: Desktop, Documents, Downloads, Pictures, Music and Videos
(plus the folders you add to MORE_PLACES below).
FINDING and OPENING is harmless, so there he also looks further: in your user
folder and at the top of every drive ("open the file report in my AI folder").
He never touches Windows' own folders or programs.

Deleting is the only risky job here, so:
  - Jarvis first says what he found and asks "yes or no";
  - the thing goes to the Recycle Bin, so you can always get it back.

Like in hands.py, most functions give back two sentences for Jarvis to say:
the first in English, the second in Hindi.
"""
import ctypes
import os
import re
import shutil
import time
from ctypes import wintypes
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

import hands

# Other folders Jarvis may look in, for example  [r"C:\AI", r"D:\School"]
MORE_PLACES = []

# ---------------------------------------------------------------- your folders

# Windows' ID numbers for your folders. (We ask Windows where they really are:
# on some laptops the Desktop lives inside OneDrive.)
_IDS = {"desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
        "downloads": "{374DE290-123F-4565-9164-39C4925E467B}", "pictures": "{33E28130-4E1E-4676-835A-98395C3BC3BB}",
        "music": "{4BD8D571-6D19-48D3-BE97-422220080E43}", "videos": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}"}


class _Id(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]


def _ask_windows(id_text, usual):
    try:
        number, answer = _Id(), ctypes.c_void_p()
        ctypes.windll.ole32.CLSIDFromString(id_text, ctypes.byref(number))
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(number), 0, None, ctypes.byref(answer)) == 0:
            folder = Path(ctypes.wstring_at(answer.value))
            ctypes.windll.ole32.CoTaskMemFree(answer)
            return folder
    except OSError:
        pass
    return Path.home() / usual


PLACES = {place: _ask_windows(id_text, place.title()) for place, id_text in _IDS.items()}
NOTES = PLACES["documents"] / "Jarvis Notes.txt"

_JARVIS = Path(__file__).resolve().parent        # Jarvis's own folder: he must not delete himself
_SKIP = {"node_modules", "__pycache__", "site-packages", "venv", "appdata", "windows", "program files",
         "program files (x86)", "programdata", "$recycle.bin", "system volume information", "perflogs", "recovery",
         "msocache", "windows.old", "$windows.~bt", "$windows.~ws", "onedrivetemp", "intel", "drivers"}


def _drives():
    """The top of every fixed drive: C:\\, D:\\ ..."""
    found = []
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        drive = f"{letter}:\\"
        if ctypes.windll.kernel32.GetDriveTypeW(drive) == 3:     # 3 = a disk built into the laptop
            found.append(Path(drive))
    return found


def where(place):
    """ "desktop" -> ("on the Desktop", "Desktop पर"),  "music" -> ("in Music", "Music में")."""
    name = place.title()
    if place == "desktop":
        return "on the Desktop", "Desktop पर"
    return f"in {name}", f"{name} में"


def clean(name):
    """Make a name that Windows accepts:  ' my: notes. ' -> 'My notes'."""
    name = " ".join(re.sub(r'[\\/:*?"<>|]', " ", name).split()).strip(". ")[:80]
    if name.upper() in ("CON", "PRN", "AUX", "NUL") or re.fullmatch(r"(?i)(COM|LPT)\d", name):
        return ""                                # names that Windows keeps for itself
    return name[:1].upper() + name[1:]


# ---------------------------------------------------------------- making

def make_folder(name, place="desktop"):
    name = clean(name)
    here, here_hindi = where(place)
    if not name:
        return "Sorry, I can't use that name.", "माफ़ कीजिए, यह नाम नहीं चल सकता।"
    folder = PLACES[place] / name
    if folder.exists():
        return f"There is already something called {name} {here}.", f"{here_hindi} {name} नाम का कुछ पहले से है।"
    try:
        folder.mkdir()
    except OSError:
        return "Sorry, I could not make that folder.", "माफ़ कीजिए, वह folder नहीं बन पाया।"
    return f"Done. I made a folder called {name} {here}.", f"हो गया। {here_hindi} {name} नाम का folder बना दिया।"


def make_file(name, place="desktop"):
    """Make an empty text file and open it, so you can start writing."""
    name = clean(re.sub(r" dot (\w+)$", r".\1", name))        # "notes dot txt" -> "notes.txt"
    here, here_hindi = where(place)
    if not name:
        return "Sorry, I can't use that name.", "माफ़ कीजिए, यह नाम नहीं चल सकता।"
    if not re.search(r"\.\w{1,5}$", name):
        name += ".txt"
    file = PLACES[place] / name
    if file.exists():
        return f"There is already a file called {file.stem} {here}.", f"{here_hindi} {file.stem} नाम की file पहले से है।"
    try:
        file.touch()
        os.startfile(file)
    except OSError:
        return "Sorry, I could not make that file.", "माफ़ कीजिए, वह file नहीं बन पाई।"
    return (f"Done. I made a file called {file.stem} {here}, and opened it.",
            f"हो गया। {here_hindi} {file.stem} नाम की file बनाकर खोल दी।")


# ---------------------------------------------------------------- finding

def _everything(deep=3, seconds=3.0, roots=None):
    """Walk through your folders (not too deep) and hand out everything in them: (path, is it a folder?, how deep).

    roots = the folders to start in. Without it: your own folders (Desktop, Documents, Downloads ...).
    """
    began = time.time()
    if roots is None:
        roots = list(PLACES.values()) + [Path(place) for place in MORE_PLACES]
    waiting = [(folder, 0) for folder in roots]
    while waiting and time.time() - began < seconds:
        folder, depth = waiting.pop(0)
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for entry in entries:
            try:
                hidden = entry.stat(follow_symlinks=False).st_file_attributes & 0x406     # hidden, system or a link
                is_folder = entry.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if hidden or entry.name.startswith((".", "~$")):
                continue
            yield Path(entry.path), is_folder, depth
            if is_folder and depth < deep and entry.name.lower() not in _SKIP:
                waiting.append((Path(entry.path), depth + 1))


def _plain(text):
    """Small letters and no punctuation:  "Maths_Notes-2"  ->  "maths notes 2"."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def find(name, kind=None, roots=None, deep=3, seconds=3.0, likes=()):
    """Find the file or folder whose name is most like `name`. kind can be "folder" or "file". Returns its path or None.

    roots = where to look. Without it: your own folders (Desktop, Documents, Downloads ...).
    likes = file endings that win when several files fit equally well: (".html", ".pdf") for a browser.
    """
    wanted = _plain(name)
    if not wanted:
        return None
    best, best_score = None, 0
    for path, is_folder, depth in _everything(deep, seconds, roots):
        if (kind == "folder" and not is_folder) or (kind == "file" and is_folder):
            continue
        have = _plain(path.name if is_folder else path.stem)
        if not have:
            continue
        if wanted in (have, _plain(path.name)) or wanted.replace(" ", "") == have.replace(" ", ""):
            score = 1.0
        else:
            score = SequenceMatcher(None, wanted, have).ratio()
            if all(word in have.split() for word in wanted.split()):
                score = max(score, 0.85)         # "maths" finds "Maths notes 2026"
        score -= 0.01 * depth                    # things near the top win
        if score >= 0.78 and not is_folder and path.suffix.lower() in likes:
            score += 0.05                        # the kind of file the app can show
        if score >= 0.78 and score > best_score:
            best, best_score = path, score
    return best


def find_folder(name):
    """A folder you name, wherever it is: "downloads", "my AI folder" (C:\\AI), "the school folder" (D:\\School)."""
    wanted = _plain(name)
    if wanted.rstrip("s") in {place.rstrip("s") for place in PLACES}:            # "download" = "downloads"
        return next(folder for place, folder in PLACES.items() if place.rstrip("s") == wanted.rstrip("s"))
    return (find(name, "folder")                                                 # in your own folders,
            or find(name, "folder", [Path.home()], deep=1, seconds=2.0)          # in your user folder,
            or find(name, "folder", _drives(), deep=1, seconds=3.0))             # or at the top of a drive


def locate(name, kind=None, inside=None, likes=()):
    """Find a file or folder for OPENING. inside = the folder it is in: its name, or its path.

    Returns (its path, None) - or (None, "folder") if that folder was not found, or (None, "name") if the thing was not.
    """
    if inside:
        folder = inside if isinstance(inside, Path) else find_folder(inside)
        if folder is None:
            return None, "folder"
        found = find(name, kind, [folder], deep=4, seconds=4.0, likes=likes)
        if found is None and kind:               # you said "file", but it is a folder (or the other way round)
            found = find(name, None, [folder], deep=4, seconds=3.0, likes=likes)
        return found, None if found else "name"
    found = (find(name, kind, likes=likes) or find(name, kind, [Path.home()], deep=2, seconds=2.5, likes=likes)
             or find(name, kind, _drives(), deep=2, seconds=3.0, likes=likes))
    return found, None if found else "name"


RUNNABLE = (".exe", ".bat", ".cmd", ".com", ".ps1", ".vbs", ".js", ".msi", ".py", ".pyw", ".reg", ".scr", ".jar", ".lnk")


def newest_in(folder):
    """The file in this folder that was changed last ("open the newest file in Downloads"). None if it has no file."""
    try:
        found = [path for path in folder.iterdir()
                 if path.is_file() and not path.name.startswith((".", "~")) and path.name.lower() != "desktop.ini"]
    except OSError:
        return None
    return max(found, key=lambda path: path.stat().st_mtime, default=None)


def page_in(folder):
    """The web page (an .html file) in a folder: for "open that folder in Chrome". None if it has none."""
    try:
        pages = [path for path in folder.iterdir() if path.suffix.lower() in (".html", ".htm")]
    except OSError:
        return None
    for page in pages:
        if page.stem.lower() == "index":
            return page
    wanted = _plain(folder.name)
    return max(pages, key=lambda page: SequenceMatcher(None, wanted, _plain(page.stem)).ratio(), default=None)


def say_name(path):
    """A name that is easy to say aloud:  "maths_notes-final.docx" -> "maths notes final"."""
    name = path.stem if path.is_file() else path.name
    return " ".join(re.sub(r"[_\-.]+", " ", name).split()[:6]) or path.name


def open_it(path):
    try:
        os.startfile(path)
    except OSError:
        return "Sorry, I could not open it.", "माफ़ कीजिए, वह नहीं खुल रहा।"
    name = say_name(path)
    return f"Opening {name}.", f"{name} खोल रहा हूँ।"


def show_in_folder(path):
    """Open the folder it is in, with the thing itself selected."""
    hands.subprocess.Popen(["explorer", "/select,", str(path)])


# ---------------------------------------------------------------- renaming, moving, deleting

def _mine(path):
    """Is this something Jarvis may change? Only things INSIDE your folders, and never Jarvis's own folder."""
    path = Path(path).resolve()
    if path == _JARVIS or _JARVIS in path.parents or path in _JARVIS.parents:
        return False
    homes = [folder.resolve() for folder in list(PLACES.values()) + [Path(place) for place in MORE_PLACES]]
    return any(home in path.parents for home in homes) and path not in homes


def rename(path, new_name):
    new_name = clean(new_name)
    if not new_name or not _mine(path):
        return "Sorry, I can't rename that.", "माफ़ कीजिए, इसका नाम मैं नहीं बदल सकता।"
    ending = path.suffix if path.is_file() else ""           # a file keeps its ending (.txt, .docx ...)
    new = path.with_name(new_name if ending and new_name.lower().endswith(ending.lower()) else new_name + ending)
    if new.exists():
        return f"There is already something called {new_name} there.", f"वहाँ {new_name} नाम का कुछ पहले से है।"
    old_name = say_name(path)
    try:
        path.rename(new)
    except OSError:
        return "Sorry, I could not rename it. Maybe it is open.", "माफ़ कीजिए, नाम नहीं बदल पाया। शायद वह खुला हुआ है।"
    return f"Done. {old_name} is now called {new_name}.", f"हो गया। {old_name} का नाम अब {new_name} है।"


def move(path, place):
    here, here_hindi = where(place)
    new = PLACES[place] / path.name
    if not _mine(path) or new.exists():
        return "Sorry, I can't move that there.", "माफ़ कीजिए, इसे वहाँ नहीं रख सकता।"
    name = say_name(path)
    try:
        shutil.move(str(path), str(new))
    except OSError:
        return "Sorry, I could not move it. Maybe it is open.", "माफ़ कीजिए, इसे हटा नहीं पाया। शायद वह खुला हुआ है।"
    return f"Done. {name} is now {here}.", f"हो गया। {name} अब {here_hindi} है।"


class _Job(ctypes.Structure):
    """The form Windows wants filled in for "move this to the Recycle Bin"."""
    _fields_ = [("window", wintypes.HWND), ("job", wintypes.UINT), ("what", ctypes.c_void_p), ("to", ctypes.c_void_p),
                ("flags", ctypes.c_ushort), ("stopped", wintypes.BOOL), ("names", ctypes.c_void_p),
                ("title", ctypes.c_void_p)]


def delete(path):
    """Move a file or folder to the Recycle Bin. (Jarvis asks you before he calls this.)"""
    if not _mine(path):
        return "Sorry, that is not something I may delete.", "माफ़ कीजिए, इसे मैं delete नहीं कर सकता।"
    name = say_name(path)
    what = ctypes.create_unicode_buffer(str(path) + "\0")     # Windows wants the name to end with two zeros
    # job 3 = delete;  flags: to the Recycle Bin, and without showing any windows
    job = _Job(job=3, what=ctypes.cast(what, ctypes.c_void_p), flags=0x0040 | 0x0010 | 0x0004 | 0x0400)
    failed = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(job))
    if failed or path.exists():
        return "Sorry, I could not delete it. Maybe it is open.", "माफ़ कीजिए, delete नहीं कर पाया। शायद वह खुला हुआ है।"
    return f"Done. {name} is in the Recycle Bin.", f"हो गया। {name} अब Recycle Bin में है।"


# ---------------------------------------------------------------- looking and counting

def look_in(place):
    """Say what is in one of your folders, and show the list on the screen."""
    try:
        entries = [entry for entry in os.scandir(PLACES[place])
                   if not entry.name.startswith(".") and not entry.stat().st_file_attributes & 0x6]
    except OSError:
        return "Sorry, I can't look in there.", "माफ़ कीजिए, वहाँ नहीं देख पा रहा।"
    name = place.title()
    if not entries:
        return f"Your {name} folder is empty.", f"आपका {name} folder खाली है।"
    entries.sort(key=lambda entry: entry.stat().st_mtime, reverse=True)      # the newest first
    folders = sum(entry.is_dir() for entry in entries)
    files = len(entries) - folders
    print(f"   In {name} (newest first):")
    for entry in entries[:15]:
        print("     ", "[folder]" if entry.is_dir() else "        ", entry.name)
    if len(entries) > 15:
        print(f"      ... and {len(entries) - 15} more")
    newest = say_name(Path(entries[0].path))
    count, count_hindi = hands.in_words(files), hands.in_words(folders)
    return (f"{name} has {count} file{'s' if files != 1 else ''} and {count_hindi} folder{'s' if folders != 1 else ''}. "
            f"The newest one is {newest}. The list is on the screen.",
            f"{name} में {count} files और {count_hindi} folders हैं। सबसे नई चीज़ है, {newest}. पूरी list screen पर है।")


def space():
    """How much room is left on the laptop's disk."""
    disk = shutil.disk_usage(Path.home().anchor)
    free, total = hands.in_words(disk.free // 2 ** 30), hands.in_words(disk.total // 2 ** 30)
    return (f"There are {free} gigabytes free, out of {total}.",
            f"{total} gigabyte में से {free} gigabyte खाली है।")


# ---------------------------------------------------------------- notes

def add_note(text):
    """Write one line into your notes file, with the date and time."""
    text = text.strip()
    try:
        with open(NOTES, "a", encoding="utf-8") as notes:
            notes.write(f"{datetime.now():%d %b %Y, %I:%M %p}   {text[:1].upper() + text[1:]}\n")
    except OSError:
        return "Sorry, I could not write the note.", "माफ़ कीजिए, note नहीं लिख पाया।"
    return "Okay, I noted it.", "ठीक है, मैंने note कर लिया।"


def notes():
    """Your notes, the newest last. Each one is the text without its date."""
    try:
        lines = NOTES.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [line.partition("   ")[2] or line for line in lines if line.strip()]


def delete_last_note():
    """Take the newest note out of your notes file. (Jarvis asks you before he calls this.)"""
    try:
        lines = [line for line in NOTES.read_text(encoding="utf-8").splitlines() if line.strip()]
        NOTES.write_text("".join(line + "\n" for line in lines[:-1]), encoding="utf-8")
    except OSError:
        return "Sorry, I could not change your notes.", "माफ़ कीजिए, आपके notes नहीं बदल पाया।"
    return "Done. I removed your last note.", "हो गया। आपका आख़िरी note हटा दिया।"
