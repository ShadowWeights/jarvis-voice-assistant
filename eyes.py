"""Jarvis's EYES: a look at your screen, and only when you ask for it.

How it works:
  1. Windows hands us the picture of the screen (the same thing as a screenshot),
     straight into the laptop's memory. We also ask where your mouse pointer is.
  2. THE FAST WAY (text): Windows' own text reader finds the words around the
     mouse pointer. Those few lines of text go to the AI brain with your
     question. Reading takes well under a second, so the answer comes quickly.
  3. THE SLOW WAY (pictures): for a photo or a diagram there is nothing to read.
     Then the part of the screen around the pointer is packed as a PNG picture
     and shown to the AI brain itself. That takes many seconds on this laptop.

"Text reader" = OCR, a part of Windows that finds letters in a picture. It works
without internet. On this laptop it knows English letters only.

PRIVATE: the picture is never saved as a file. It lives in memory for a few
seconds, is used only on this laptop, and is then thrown away.
Jarvis looks once each time he wakes up ("Hey Jarvis" or the hotkey), so that "what is this?" can be answered
(LOOK_ON_WAKE in jarvis.py; False = only when you ask). That look is thrown away when your command is done.

Try it alone:   python eyes.py     (prints the size of one look, and saves nothing)
"""
import asyncio
import base64
import ctypes
import struct
import zlib
from ctypes import wintypes

import numpy as np

import fingers       # (importing it also tells Windows to give us the screen's real size, not a zoomed one)

try:                 # Windows' text reader. If these small packages are missing, Jarvis still has the slow way.
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter
except ImportError:
    OcrEngine = None

# The text reader can be given the picture 2 or 3 times bigger. I measured it on a screen with small letters:
# at 1 it reads the whole screen in 0.2 seconds and just as well as at 2 (1.1 seconds), so 1 it is.
ZOOM = 1
# How many words of the screen go to the AI brain at most. More words = a slower answer.
WORDS = 70
# Lines that are further from the mouse pointer than this part of the screen's height are "somewhere else".
REACH = 0.22
# For the slow way: this many dots around the pointer (wide and tall) are shown to the AI brain as a picture...
PICTURE = 896
# ...made this small first. I measured it: 448 dots takes the AI brain about 9 seconds, 672 about 15, 896 about 19.
SMALL = 448

# The picture is made at most this many dots wide. I measured it: at 1280 the AI brain is NOT faster (it shrinks the
# picture for itself anyway) and it starts to misread small text; at 960 it is a little faster and misreads a lot.
WIDE = 1920

_user = ctypes.WinDLL("user32", use_last_error=True)
_gdi = ctypes.WinDLL("gdi32", use_last_error=True)
_user.GetDC.argtypes = [wintypes.HWND]
_user.GetDC.restype = wintypes.HDC
_user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_gdi.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi.CreateCompatibleDC.restype = wintypes.HDC
_gdi.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
_gdi.CreateCompatibleBitmap.restype = wintypes.HBITMAP
_gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi.SelectObject.restype = wintypes.HGDIOBJ
_gdi.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                        wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
_gdi.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                           ctypes.c_void_p, wintypes.UINT]
_gdi.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi.DeleteDC.argtypes = [wintypes.HDC]
_user.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]

_reader = None       # Windows' text reader, made the first time it is needed (False = this laptop has none)


class _PictureInfo(ctypes.Structure):            # tells Windows in which form we want the dots of the picture
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("packing", wintypes.DWORD),
                ("bytes", wintypes.DWORD), ("x_per_metre", wintypes.LONG), ("y_per_metre", wintypes.LONG),
                ("colours", wintypes.DWORD), ("important", wintypes.DWORD)]


def grab():
    """The screen as it is right now: a table of dots, height x width x 3 (red, green, blue). None if it failed."""
    width, height = _user.GetSystemMetrics(0), _user.GetSystemMetrics(1)     # the main screen
    if width <= 0 or height <= 0:
        return None
    screen = _user.GetDC(None)
    copy = _gdi.CreateCompatibleDC(screen)
    sheet = _gdi.CreateCompatibleBitmap(screen, width, height)
    before = _gdi.SelectObject(copy, sheet)
    try:
        # 0x00CC0020 = "copy the dots as they are", 0x40000000 = "also the see-through windows"
        if not _gdi.BitBlt(copy, 0, 0, width, height, screen, 0, 0, 0x00CC0020 | 0x40000000):
            return None
        _gdi.SelectObject(copy, before)
        info = _PictureInfo(size=ctypes.sizeof(_PictureInfo), width=width, height=-height, planes=1, bits=32)
        dots = ctypes.create_string_buffer(width * height * 4)
        if _gdi.GetDIBits(copy, sheet, 0, height, dots, ctypes.byref(info), 0) != height:
            return None
        # Windows gives blue-green-red-empty for every dot: turn that into red-green-blue.
        return np.frombuffer(dots, dtype=np.uint8).reshape(height, width, 4)[:, :, 2::-1].copy()
    finally:
        _gdi.DeleteObject(sheet)
        _gdi.DeleteDC(copy)
        _user.ReleaseDC(None, screen)


def shrink(dots, wide=None):
    """Make the picture at most `wide` dots wide (its shape stays the same). A smaller picture is read faster."""
    wide = wide or WIDE
    height, width, _ = dots.shape
    if width <= wide:
        return dots
    tall = max(1, round(height * wide / width))
    # Every new dot is a mix of the four old dots around its place (this keeps letters readable).
    ys, xs = np.linspace(0, height - 1, tall), np.linspace(0, width - 1, wide)
    top, left = np.floor(ys).astype(int), np.floor(xs).astype(int)
    bottom, right = np.minimum(top + 1, height - 1), np.minimum(left + 1, width - 1)
    down, across = (ys - top)[:, None, None].astype(np.float32), (xs - left)[None, :, None].astype(np.float32)
    upper = dots[top][:, left] * (1 - across) + dots[top][:, right] * across
    lower = dots[bottom][:, left] * (1 - across) + dots[bottom][:, right] * across
    return np.clip(upper * (1 - down) + lower * down + 0.5, 0, 255).astype(np.uint8)


def as_png(dots):
    """Pack the dots as a PNG picture (bytes in memory, not a file)."""
    height, width, _ = dots.shape
    rows = np.zeros((height, width * 3 + 1), dtype=np.uint8)     # every row starts with a 0: "these dots are plain"
    rows[:, 1:] = dots.reshape(height, width * 3)

    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + part(b"IDAT", zlib.compress(rows.tobytes(), 3)) + part(b"IEND", b""))


def look(wide=None):
    """One look at the WHOLE screen, ready for the AI brain (a PNG written as text, "base64"). None if it failed."""
    dots = grab()
    if dots is None:
        return None
    return base64.b64encode(as_png(shrink(dots, wide))).decode("ascii")


# ---------------------------------------------------------------- where you point, and what is written there

def pointer():
    """Where the mouse pointer is on the main screen: (dots from the left, dots from the top). None if it is not on it."""
    place = wintypes.POINT()
    if not _user.GetCursorPos(ctypes.byref(place)):
        return None
    inside = 0 <= place.x < _user.GetSystemMetrics(0) and 0 <= place.y < _user.GetSystemMetrics(1)
    return (place.x, place.y) if inside else None


def part(dots, point, size):
    """Cut the part of the picture around a point. Returns (the part, its left edge, its top edge) in the big picture.

    size = (dots wide, dots tall). Near an edge of the screen the part is moved inwards, so it keeps its size.
    """
    height, width, _ = dots.shape
    wide, tall = min(size[0], width), min(size[1], height)
    left = min(max(point[0] - wide // 2, 0), width - wide)
    top = min(max(point[1] - tall // 2, 0), height - tall)
    return dots[top:top + tall, left:left + wide], left, top


def bigger(dots, times):
    """The same picture, `times` as wide and as tall (new dots are a mix of their neighbours, so letters stay smooth)."""
    if times == 1:
        return dots
    height, width, _ = dots.shape
    ys = (np.arange(height * times) + 0.5) / times - 0.5
    xs = (np.arange(width * times) + 0.5) / times - 0.5
    top, left = np.clip(np.floor(ys).astype(int), 0, height - 1), np.clip(np.floor(xs).astype(int), 0, width - 1)
    bottom, right = np.minimum(top + 1, height - 1), np.minimum(left + 1, width - 1)
    down = np.clip(ys - top, 0, 1)[:, None, None].astype(np.float32)
    across = np.clip(xs - left, 0, 1)[None, :, None].astype(np.float32)
    rows = dots[top].astype(np.float32) * (1 - down) + dots[bottom].astype(np.float32) * down       # taller first...
    return np.clip(rows[:, left] * (1 - across) + rows[:, right] * across + 0.5, 0, 255).astype(np.uint8)   # ...then wider


def can_read():
    """Does this laptop have Windows' text reader? (It is made ready the first time this is asked.)"""
    global _reader
    if _reader is None:
        _reader = False
        if OcrEngine is not None:
            try:
                _reader = OcrEngine.try_create_from_user_profile_languages() or False
                languages = list(OcrEngine.available_recognizer_languages)
                if not _reader and languages:                # (your Windows language has no reader: take one that it has)
                    _reader = OcrEngine.try_create_from_language(languages[0]) or False
            except Exception:
                _reader = False
    return bool(_reader)


def read(dots, zoom=None):
    """The text in a picture, found by Windows' text reader.

    Returns the lines from top to bottom: [(the words, left, top, right, bottom), ...] with the edges in dots of
    the picture you gave. An empty list means: nothing to read. None means: there is no text reader.
    """
    if not can_read():
        return None
    zoom = zoom or ZOOM
    large = bigger(dots, zoom)
    height, width, _ = large.shape
    # Windows wants every dot as blue-green-red plus a fourth number (how solid it is: 255 = fully).
    packed = np.empty((height, width, 4), dtype=np.uint8)
    packed[:, :, 0], packed[:, :, 1], packed[:, :, 2], packed[:, :, 3] = large[:, :, 2], large[:, :, 1], large[:, :, 0], 255

    async def work():
        writer = DataWriter()
        writer.write_bytes(packed.tobytes())
        sheet = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8, width, height)
        return await _reader.recognize_async(sheet)

    try:
        found = asyncio.run(work())
    except Exception:
        return None
    lines = []
    for line in found.lines:
        boxes = [word.bounding_rect for word in line.words]
        if boxes and line.text.strip():
            lines.append((line.text.strip(),
                          min(box.x for box in boxes) / zoom, min(box.y for box in boxes) / zoom,
                          max(box.x + box.width for box in boxes) / zoom, max(box.y + box.height for box in boxes) / zoom))
    return sorted(lines, key=lambda line: (round(line[2] / 12), line[1]))


def near(lines, point, reach, words=None):
    """Pick the lines around a point (the mouse pointer) and put them in reading order.

    reach = how many dots away a line may be and still belong to "what you point at".
    Returns (the text, how many words). The line the pointer is on starts with ">> ".
    """
    budget = words or WORDS
    # What stands side by side (the boxes of one table row) is first joined into one row.
    rows = []
    for text, left, top, right, bottom in sorted(lines, key=lambda line: ((line[2] + line[4]) / 2, line[1])):
        last = rows[-1] if rows else None
        if last and abs((last[2] + last[4]) / 2 - (top + bottom) / 2) <= 8 and 0 <= left - last[3] <= 260:
            rows[-1] = [last[0] + "  |  " + text, last[1], min(last[2], top), right, max(last[4], bottom)]
        else:
            rows.append([text, left, top, right, bottom])
    if not rows:
        return "", 0

    def far(row):                                # how many dots a row is away from the pointer
        _, left, top, right, bottom = row
        sideways = 0 if left <= point[0] <= right else min(abs(point[0] - left), abs(point[0] - right))
        updown = 0 if top <= point[1] <= bottom else min(abs(point[1] - top), abs(point[1] - bottom))
        return updown + sideways

    order = sorted(range(len(rows)), key=lambda place: far(rows[place]))
    on = order[0] if far(rows[order[0]]) <= 14 else None
    picked, count = [], 0
    for place in order:                          # the nearest rows first, until they are too far away or too many
        size = len(rows[place][0].replace("|", " ").split())
        if far(rows[place]) > reach or (picked and count + size > budget):
            break
        picked.append(place)
        count += size
    return "\n".join((">> " if place == on else "") + rows[place][0] for place in sorted(picked)), count


def read_around(dots, point):
    """What is written on the screen around the mouse pointer.

    Returns (the text, how many words). The text is "" when there is nothing to read, and None when this laptop
    has no text reader. Without a pointer (point = None) the middle of the screen is taken, and no line is marked.
    """
    lines = read(dots)
    if lines is None:
        return None, 0
    height, width, _ = dots.shape
    if point is None:
        text, count = near(lines, (width // 2, height // 2), reach=height)
        return text.replace(">> ", ""), count
    return near(lines, point, reach=REACH * height)


def picture_around(dots, point, size=None, small=None):
    """For the slow way: a small picture for the AI brain, as a PNG written as text ("base64").

    With a pointer it is the part of the screen around it, and a red ring is drawn where the pointer is, so the
    AI brain knows what you point at. Without a pointer (point = None) it is the whole screen.
    """
    size, small = size or PICTURE, small or SMALL
    if point is None:
        return base64.b64encode(as_png(shrink(dots, small * 2))).decode("ascii")
    cut, left, top = part(dots, point, (size, size))
    scale = min(1.0, small / cut.shape[1])
    cut = shrink(cut, small).copy()
    ys, xs = np.ogrid[:cut.shape[0], :cut.shape[1]]
    away = np.sqrt((xs - (point[0] - left) * scale) ** 2 + (ys - (point[1] - top) * scale) ** 2)
    cut[(away >= 11) & (away <= 13.5)] = (255, 0, 0)
    return base64.b64encode(as_png(cut)).decode("ascii")


if __name__ == "__main__":
    import time
    began = time.time()
    seen = grab()
    if seen is None:
        print("Could not get the picture of the screen.")
    else:
        print(f"Screen: {seen.shape[1]} x {seen.shape[0]} dots, taken in {time.time() - began:.2f} seconds. "
              f"Mouse pointer at: {pointer()}.")
        began = time.time()
        written, many = read_around(seen, pointer())
        if written is None:
            print("This laptop has no text reader, so Jarvis would use the slow way (the picture).")
        else:
            print(f"The text reader found {many} words around the pointer in {time.time() - began:.2f} seconds:\n")
            print(written)
        print("\nNothing was saved.")
