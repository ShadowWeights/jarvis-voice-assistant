"""Jarvis's WINDOW (his "face").

Two sizes. The button at the bottom of the left bar switches between them:
    small: a side panel at the bottom right of the screen (how he starts)
    big:   a full window with a greeting, quick buttons, the clock, how busy the laptop is, and recent commands

In the middle is his ORB: glowing ribbons with a sound wave inside. Its colour and movement show what he does:
    blue, turning slowly ..... waiting for "Hey Jarvis"
    green, breathing ......... listening to you (the wave moves with your voice)
    orange, spinning ......... thinking
    cyan, pulsing ............ talking (the wave moves with his voice)
    grey, still .............. asleep ("go to sleep")

The left bar has four pages: Home, Chat (what was said since he started; nothing is saved), Commands
(examples you can tap) and Settings (switches, saved in settings.json: see settings.py). The window can be
maximized: then it shows the big layout, filling the screen. The mic button is the same as Ctrl+Alt+J; type a command in the box and press Enter.
The pin keeps the window on top of the others. Closing the window ends Jarvis, like typing q.

How it is drawn: the still parts (background, glass cards, neon borders) are painted ONCE as a picture with Pillow;
only the orb, the words and the numbers move, as Tkinter canvas shapes. The window runs in its own thread, because
Tkinter wants all its work done by one thread; Jarvis tells it what happens by putting small notes into a queue.
His icon is made by this file too (jarvis_icon.png and jarvis.ico, the first time).

Try it alone:   python face.py     (a demo that goes through all the states; nothing is listened to)
"""
import math
import queue
import threading
import time
from pathlib import Path

import numpy as np

import settings

HERE = Path(__file__).parent
ICON_FILE = HERE / "jarvis_icon.png"            # his icon, big, with his name under it
ICO_FILE = HERE / "jarvis.ico"                  # the same for Windows (shortcuts), without the name

BG = "#080a1c"                                  # the darkest blue, for mixing glows
TEXT, SOFT, DIM = "#eef2ff", "#a9b4e8", "#646c9a"
NEON = ("#38bdf8", "#a855f7")                   # the cyan and purple of the glowing borders
GLASS = (14, 17, 46)                            # the colour of the glass cards
STATES = {"waiting": ("#3b82f6", "#a855f7"),    # blue (with purple), turning slowly
          "listening": ("#22c55e", "#2dd4bf"),  # green, breathing
          "thinking": ("#f59e0b", "#f97316"),   # orange, spinning
          "talking": ("#22d3ee", "#3b82f6"),    # cyan, pulsing
          "asleep": ("#64748b", "#475569")}     # grey, still
PILL = {"waiting": "Standing by", "listening": "Listening...", "thinking": "Thinking...", "talking": "Speaking...",
        "asleep": "Asleep"}
HINT = {"waiting": 'or press the mic button', "listening": "Go ahead, I am listening",
        "thinking": "Working on it...", "talking": "", "asleep": 'Press the mic and say "wake up"'}
QUICK = [("System Status", "chip", "system status"), ("Play Music", "music", "play some music"),
         ("Tell a Joke", "smile", "tell me a joke"), ("Screenshot", "camera", "take a screenshot")]
EXAMPLES = ["What is the time?", "How much battery is left?", "Open Notepad", "Tell me a joke", "Open a new tab",
            "Which apps are open?", "System status", "Is Bluetooth on?", "Minimize everything", "Play some music",
            "Take a screenshot", "What can you do?"]
SIZES = {"small": (460, 724), "big": (1180, 690)}
WAVE_BANDS = 24                                 # how many pitch bands the sound is split into

_news = queue.Queue()                           # notes from Jarvis to the window
_sound = {"bands": np.zeros(WAVE_BANDS), "when": 0.0}     # the newest sound (from the microphone or his voice)
_masks = {}
running = False
error = None                                    # the first drawing error, if one ever happens (for tests)
stats = {"frames": 0, "busy": 0.0}              # pictures drawn, and seconds spent on them (for tests)


# ------------------------------------------------------------------ what Jarvis calls
def state(name):
    """waiting / listening / thinking / asleep. (Talking is seen by itself, while his voice plays.)"""
    _news.put(("state", name))


def you(text):
    _news.put(("you", text))


def him(text):
    _news.put(("him", text))


def view(size=None, page=None):
    """Switch the window: size "small" or "big", page "home", "chat" or "commands"."""
    _news.put(("view", (size, page)))


def sound(piece, rate=16000):
    """A piece of sound (from the microphone, or his own voice): it moves the wave in the orb. Cheap, and safe to call
    from any thread. The sound itself is not kept."""
    if not running:
        return
    raw = np.asarray(piece).ravel()
    x = raw.astype(np.float32) / (32768.0 if raw.dtype.kind == "i" else 1.0)      # (his voice comes as whole numbers)
    if len(x) < 256:
        return
    x = x[-1024:]
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    key = (len(x), rate)
    if key not in _masks:                        # which frequencies belong to which band (worked out once)
        hertz = np.fft.rfftfreq(len(x), 1 / rate)
        edges = np.geomspace(90, 6000, WAVE_BANDS + 1)
        _masks[key] = [(hertz >= lo) & (hertz < max(hi, lo + 2 * rate / len(x))) for lo, hi in zip(edges, edges[1:])]
    bands = np.array([spectrum[mask].mean() if mask.any() else 0.0 for mask in _masks[key]])
    loud = np.clip((20 * np.log10(bands + 1e-9) + 32) / 52, 0, 1)
    _sound["bands"], _sound["when"] = np.maximum(loud, _sound["bands"] * 0.6), time.time()


def start(talk, typed, close, is_talking=lambda: False, where=None, name=lambda: "", big=False):
    """Open the window. talk() = the mic button, typed(text) = a typed command, close() = the window was closed,
    name() = the user's name if Jarvis knows it. where = (x, y) puts it somewhere else (tests: off the screen)."""
    global running
    running = True
    threading.Thread(target=_Face, args=(talk, typed, close, is_talking, where, name, big), daemon=True).start()


# ------------------------------------------------------------------ colours and pictures
def _rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _blend(color, into, part):
    """A colour part of the way towards another one."""
    one, two = _rgb(color), _rgb(into)
    return "#" + "".join(f"{round(a + (b - a) * part):02x}" for a, b in zip(one, two))


def _toward(color, target, part):
    """Glide a colour towards a target; the last tiny step jumps, so it really arrives."""
    if max(abs(a - b) for a, b in zip(_rgb(color), _rgb(target))) <= 4:
        return target
    return _blend(color, target, part)


def _cut(text, size):
    text = " ".join(str(text).split())
    return text if len(text) <= size else text[:size - 1].rstrip() + "…"


def _ribbon(cx, cy, R, i, n, phase, spin, points=48, flat=True):
    """One ribbon of the orb: a wobbly loop, squashed and tilted, so many of them look like a turning ball."""
    own = i * 2 * math.pi / n
    theta = np.linspace(0, 2 * math.pi, points, endpoint=False)
    r = R * (1 + 0.07 * np.sin(3 * theta + own + phase * 2.0) + 0.045 * np.sin(2 * theta - 1.7 * own - phase * 1.3))
    squash = 0.42 + 0.5 * abs(math.sin(own * 0.5 + phase * 0.8))
    x, y = r * np.cos(theta), r * np.sin(theta) * squash
    a = own * 0.5 + spin
    xs = cx + x * math.cos(a) - y * math.sin(a)
    ys = cy + x * math.sin(a) + y * math.cos(a)
    if flat:
        return np.column_stack((xs, ys)).ravel().tolist()
    return list(zip(xs.tolist(), ys.tolist()))


def _gradient(w, h, one, two, slant=0.0):
    """A picture going from colour one (left) to colour two (right); slant tilts it towards top-to-bottom."""
    from PIL import Image
    x = np.linspace(0, 1, max(w, 1))[None, :]
    y = np.linspace(0, 1, max(h, 1))[:, None]
    part = np.clip(x * (1 - slant) + y * slant, 0, 1)
    a, b = np.array(_rgb(one), np.float32), np.array(_rgb(two), np.float32)
    return Image.fromarray((a + (b - a) * part[..., None]).astype(np.uint8), "RGB").convert("RGBA")


def _paste(img, piece, x, y):
    """Lay a see-through piece onto the picture, also when it hangs over the edge."""
    left, top = max(0, -x), max(0, -y)
    right, bottom = min(piece.width, img.width - x), min(piece.height, img.height - y)
    if right > left and bottom > top:
        img.alpha_composite(piece.crop((left, top, right, bottom)), dest=(x + left, y + top))


def _card(img, box, radius, k, fill=GLASS, alpha=175, border=1.0, glow=0.5, colors=NEON, line=1.4):
    """A glass card: see-through dark fill, a cyan-to-purple border, and a soft glow around it."""
    from PIL import Image, ImageDraw, ImageFilter
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    m = int(18 * k) + 2
    w, h = x1 - x0 + 2 * m, y1 - y0 + 2 * m
    S = 3                                        # (drawn 3 times bigger, then shrunk: smooth round corners)

    def mask(**how):
        big = Image.new("L", (w * S, h * S), 0)
        ImageDraw.Draw(big).rounded_rectangle((m * S, m * S, (w - m) * S, (h - m) * S), radius * S, **how)
        return big.resize((w, h), Image.Resampling.LANCZOS)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ring = None
    if border:
        ring = _gradient(w, h, *colors, slant=0.35)
        ring.putalpha(mask(outline=255, width=max(S, int(line * k * S))).point(lambda v: int(v * border)))
        if glow:
            halo = ring.filter(ImageFilter.GaussianBlur(7 * k))
            halo.putalpha(halo.getchannel("A").point(lambda v: min(255, int(v * glow * 2.2))))
            out.alpha_composite(halo)
    if alpha:
        body = Image.new("RGBA", (w, h), tuple(fill) + (0,))
        body.putalpha(mask(fill=255).point(lambda v: v * alpha // 255))
        out.alpha_composite(body)
    if ring is not None:
        out.alpha_composite(ring)
    _paste(img, out, x0 - m, y0 - m)


def _scene(W, H, k, seed=11):
    """The big window's background: a night sky with stars, purple mountains and a few lights in the valley."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    stops_y = [0.0, 0.42, 0.66, 0.8, 1.0]
    stops = np.array([(4, 5, 18), (18, 12, 46), (78, 34, 92), (30, 16, 50), (8, 7, 20)], np.float32)
    y = np.linspace(0, 1, H)
    col = np.stack([np.interp(y, stops_y, stops[:, i]) for i in range(3)], axis=1)
    pic = np.repeat(col[:, None, :], W, axis=1)
    n = int(W * H / 2600)                        # stars
    xs, ys = rng.integers(0, W, n), (rng.random(n) ** 1.6 * H * 0.6).astype(int)
    shine = rng.random(n) ** 3 * 200 + 40
    pic[ys, xs] = np.maximum(pic[ys, xs], np.stack([shine, shine, np.minimum(255, shine * 1.05)], axis=1))
    big = rng.random(n) > 0.93
    for dx, dy in ((1, 0), (0, 1), (1, 1)):
        yy, xx = np.clip(ys[big] + dy, 0, H - 1), np.clip(xs[big] + dx, 0, W - 1)
        pic[yy, xx] = np.maximum(pic[yy, xx], (shine[big] * 0.7)[:, None])
    x = np.linspace(0, 1, W)
    rows = np.arange(H)[:, None]
    horizon = np.array((96, 44, 110), np.float32)
    tops = []
    for base, height, colour, extra in ((0.64, 0.16, (44, 28, 78), 1), (0.73, 0.13, (26, 18, 52), 2),
                                        (0.83, 0.1, (11, 10, 28), 3)):
        r2 = np.random.default_rng(seed + extra)
        ridge = np.zeros(W)
        for f in (1, 2, 3, 5, 8, 13, 21):
            ridge += (1 - np.abs(np.sin(np.pi * (f * x + r2.random())))) / f ** 0.9
        ridge = (ridge - ridge.min()) / (np.ptp(ridge) + 1e-9)
        top = ((base - height * ridge) * H).astype(int)
        tops.append(top)
        below = rows >= top[None, :]
        haze = np.clip(1 - (rows - top[None, :]) / (60 * k), 0, 1) * 0.3 * below
        pic[below] = colour
        pic = pic * (1 - haze[..., None]) + horizon * haze[..., None]
    for _ in range(int(W / 7)):                  # lights in the valley
        at = int(rng.integers(0, W))
        yy = tops[1][at] + int(rng.integers(int(4 * k), int(34 * k) + 1))
        if yy < tops[2][at] - 2 and yy < H - 1:
            warm = np.array((255, 190, 110)) * (0.5 + 0.5 * rng.random())
            pic[yy, at] = warm
            pic[yy, min(W - 1, at + 1)] = warm * 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    v = 1 - 0.45 * (((xx - W / 2) / (W / 2)) ** 2 * 0.6 + ((yy - H / 2) / (H / 2)) ** 2 * 0.4)
    pic = pic * 0.82 * v[..., None]
    return Image.fromarray(pic.clip(0, 255).astype(np.uint8), "RGB")


def _panel(W, H):
    """The small window's background: deep blue to purple, with two soft lights."""
    from PIL import Image
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    part = (yy / H) * 0.7 + (xx / W) * 0.3
    a, b = np.array((7, 8, 24), np.float32), np.array((17, 11, 40), np.float32)
    pic = a + (b - a) * part[..., None]
    for fx, fy, r, colour, strength in ((0.85, 0.1, 0.55, (90, 50, 180), 0.35), (0.1, 0.95, 0.6, (30, 80, 180), 0.25)):
        g = np.clip(1 - np.hypot(xx - fx * W, yy - fy * H) / (r * max(W, H)), 0, 1) ** 2 * strength
        pic = pic * (1 - g[..., None]) + np.array(colour, np.float32) * g[..., None]
    return Image.fromarray(pic.clip(0, 255).astype(np.uint8), "RGB")


def _sky_light(img, x, y, r, night):
    """The moon (at night) or the sun (by day), with a glow."""
    from PIL import Image, ImageDraw, ImageFilter
    size = int(r * 4)
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = size / 2
    if night:
        d.ellipse((c - r * 1.25, c - r * 1.25, c + r * 1.25, c + r * 1.25), fill=(170, 180, 255, 70))
        layer = layer.filter(ImageFilter.GaussianBlur(r * 0.45))
        d = ImageDraw.Draw(layer)
        d.ellipse((c - r, c - r, c + r, c + r), fill=(222, 226, 240, 255))
        for dx, dy, s in ((-0.3, -0.2, 0.22), (0.25, 0.3, 0.16), (0.35, -0.35, 0.1), (-0.15, 0.45, 0.12)):
            d.ellipse((c + dx * r - s * r, c + dy * r - s * r, c + dx * r + s * r, c + dy * r + s * r),
                      fill=(196, 200, 218, 255))
    else:
        d.ellipse((c - r * 1.4, c - r * 1.4, c + r * 1.4, c + r * 1.4), fill=(255, 160, 60, 90))
        layer = layer.filter(ImageFilter.GaussianBlur(r * 0.5))
        d = ImageDraw.Draw(layer)
        d.ellipse((c - r, c - r, c + r, c + r), fill=(255, 200, 90, 255))
    _paste(img, layer, int(x - c), int(y - c))


def make_icon(size=256, words=True):
    """His icon: a glowing rounded square with an orb of ribbons around a small robot head (and his name)."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
    S = size * 2                                 # (drawn twice as big, then shrunk: smooth edges)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    box, corner = (S * 0.05, S * 0.05, S * 0.95, S * 0.95), S * 0.2
    ImageDraw.Draw(img).rounded_rectangle(box, corner, fill=(5, 6, 18, 255))
    yy, xx = np.mgrid[0:S, 0:S]
    light = (np.clip(1 - np.hypot(xx - S * 0.5, yy - S * 0.45) / (S * 0.45), 0, 1) ** 2 * 80).astype(np.uint8)
    inside = Image.new("L", (S, S), 0)
    ImageDraw.Draw(inside).rounded_rectangle(box, corner, fill=255)
    tint = Image.new("RGBA", (S, S), (70, 50, 170, 0))
    tint.putalpha(ImageChops.multiply(Image.fromarray(light), inside))
    img.alpha_composite(tint)
    ring = Image.new("L", (S, S), 0)              # the neon border
    ImageDraw.Draw(ring).rounded_rectangle(box, corner, outline=255, width=max(2, int(S * 0.014)))
    border = _gradient(S, S, *NEON, slant=0.5)
    border.putalpha(ring)
    halo = border.filter(ImageFilter.GaussianBlur(S * 0.018))
    for layer in (halo, halo, border):
        img.alpha_composite(layer)
    cx, cy, R = S * 0.5, S * (0.43 if words else 0.5), S * (0.24 if words else 0.3)
    lines = Image.new("RGBA", (S, S), (0, 0, 0, 0))       # the orb's ribbons
    d = ImageDraw.Draw(lines)
    for i in range(6):
        colour = _rgb(_blend(NEON[0], NEON[1], i / 5))
        for scale, width, alpha in ((1.0, 0.007, 235), (0.9, 0.004, 150)):
            pts = _ribbon(cx, cy, R * scale, i, 6, 0.9, 0.35, points=160, flat=False)
            d.line(pts + pts[:1], fill=colour + (alpha,), width=max(1, int(S * width)), joint="curve")
    halo = lines.filter(ImageFilter.GaussianBlur(S * 0.012))
    for layer in (halo, halo, lines):
        img.alpha_composite(layer)
    d = ImageDraw.Draw(img)
    r = R * 1.33
    for begin, extent, colour in ((198, 38, NEON[0]), (300, 46, NEON[1]), (28, 22, NEON[0]), (112, 30, NEON[1])):
        d.arc((cx - r, cy - r, cx + r, cy + r), begin, begin + extent, fill=_rgb(colour) + (210,),
              width=max(1, int(S * 0.009)))
    head = Image.new("RGBA", (S, S), (0, 0, 0, 0))         # the robot head
    d = ImageDraw.Draw(head)
    hw, hh = R * 0.5, R * 0.36
    shape = [(cx - hw * 0.6, cy - hh), (cx + hw * 0.6, cy - hh), (cx + hw, cy - hh * 0.4), (cx + hw, cy + hh * 0.35),
             (cx + hw * 0.5, cy + hh), (cx - hw * 0.5, cy + hh), (cx - hw, cy + hh * 0.35), (cx - hw, cy - hh * 0.4)]
    white, line = (240, 248, 255, 255), max(2, int(S * 0.012))
    d.polygon(shape, fill=(5, 6, 18, 255))
    d.line(shape + shape[:2], fill=white, width=line, joint="curve")
    top = cy - hh - R * 0.24
    d.line((cx, cy - hh, cx, top), fill=white, width=line)
    e = R * 0.065
    d.ellipse((cx - e, top - e, cx + e, top + e), fill=white)
    eye = max(3, int(S * 0.03))
    for side in (-1, 1):
        x_in, x_out, y_in, y_out = cx + side * hw * 0.18, cx + side * hw * 0.58, cy + hh * 0.12, cy - hh * 0.06
        d.line((x_out, y_out, x_in, y_in), fill=(200, 240, 255, 255), width=eye)
        for px_, py_ in ((x_out, y_out), (x_in, y_in)):
            d.ellipse((px_ - eye / 2, py_ - eye / 2, px_ + eye / 2, py_ + eye / 2), fill=(200, 240, 255, 255))
    shine = Image.new("RGBA", (S, S), _rgb(NEON[0]) + (0,))
    shine.putalpha(head.getchannel("A").filter(ImageFilter.GaussianBlur(S * 0.015)).point(lambda v: min(255, v * 2)))
    img.alpha_composite(shine)
    img.alpha_composite(head)
    if words:
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("bahnschrift.ttf", int(S * 0.085))
        except OSError:
            font = ImageFont.load_default(int(S * 0.085))
        text, y = "J A R V I S", S * 0.8
        w = d.textlength(text, font=font)
        d.text((cx - w / 2, y), text, font=font, fill=(240, 244, 255, 255), anchor="lm")
        d.line((S * 0.15, y, cx - w / 2 - S * 0.04, y), fill=_rgb(NEON[0]) + (220,), width=max(1, int(S * 0.006)))
        d.line((cx + w / 2 + S * 0.04, y, S * 0.85, y), fill=_rgb(NEON[1]) + (220,), width=max(1, int(S * 0.006)))
    return img.resize((size, size), Image.Resampling.LANCZOS)


def save_icons():
    """Write his icon files into the Jarvis folder (only made once)."""
    make_icon(512, words=True).save(ICON_FILE)
    make_icon(256, words=False).save(ICO_FILE, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128),
                                                      (256, 256)])


# ------------------------------------------------------------------ the window itself
class _Face:
    def __init__(self, talk, typed, close, is_talking, where, name, big):
        import tkinter as tk
        try:                                     # (so the taskbar shows HIS icon, not Python's)
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Jarvis.Assistant")
        except Exception:
            pass
        self.talk, self.typed, self.close, self.is_talking = talk, typed, close, is_talking
        self.where, self.name = where, name
        self.root = root = tk.Tk()
        root.title("Jarvis")
        root.configure(bg=BG)
        self.k = self.k0 = root.winfo_fpixels("1i") / 96       # the screen's scaling (125 % = 1.25)
        self.ox = self.oy = 0.0                  # where the layout starts (it sits in the middle of a big window)
        self.built, self.fitted, self.zoomed, self.before_zoom, self.waiting = None, False, False, "small", None
        self.screen = (root.winfo_screenwidth(), root.winfo_screenheight())
        self.canvas = c = tk.Canvas(root, highlightthickness=0, bg=BG)
        c.pack(fill="both", expand=True)
        self.entry = tk.Entry(root, relief="flat", bd=0, fg=TEXT, insertbackground=TEXT, highlightthickness=0)
        self.size, self.page = ("big" if big else "small"), "home"
        self.topmost = bool(settings.get("on_top"))
        root.attributes("-topmost", self.topmost)
        settings.watch(lambda key, value: _news.put(("setting", key)))
        self.history = []                        # what was said (only while he runs; never saved)
        self.state, self.mood, self.orb = "waiting", None, None
        self.colA, self.colB = STATES["waiting"]
        self.phase = self.spin = self.orbit_angle = 0.0
        self.levels = np.zeros(13)
        self.last, self.second, self.status_time = time.time(), 0.0, 0.0
        self.scroll = 0
        self.bases, self.glows, self.items, self.hits, self.hover = {}, {}, {}, [], None
        self.hint_text = "Ask Jarvis anything..."
        self.make_icons()
        self.entry.bind("<FocusIn>", self.hide_hint)
        self.entry.bind("<FocusOut>", self.show_hint)
        self.entry.bind("<Return>", self.send)
        c.bind("<Motion>", self.motion)
        c.bind("<Leave>", lambda _: self.motion(None))
        c.bind("<Button-1>", self.click)
        c.bind("<MouseWheel>", self.wheel)
        root.protocol("WM_DELETE_WINDOW", self.closing)
        root.bind("<Configure>", self.resized)
        self.show_hint()
        self.build()
        root.after(80, self.dark_title)
        self.tick()
        root.mainloop()

    # ---------- sizes
    def P(self, v):
        return v * self.k

    def px(self, v):
        return int(round(v * self.k))

    def X(self, v):
        return v * self.k + self.ox

    def Y(self, v):
        return v * self.k + self.oy

    def B(self, box):
        """A box (x0, y0, x1, y1) in window units -> on the canvas."""
        return tuple(v * self.k + (self.ox if i % 2 == 0 else self.oy) for i, v in enumerate(box))

    def f(self, size, style="normal"):
        family, weight = {"normal": ("Segoe UI", "normal"), "semi": ("Segoe UI Semibold", "normal"),
                          "light": ("Segoe UI Light", "normal"), "bold": ("Segoe UI", "bold"),
                          "bahn": ("Bahnschrift", "normal"), "bahnbold": ("Bahnschrift", "bold")}[style]
        return (family, -max(6, self.px(size)), weight)

    # ---------- small drawing helpers
    def rrect(self, x0, y0, x1, y1, r, **how):
        r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
        points = (x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
                  x0, y1, x0, y1 - r, x0, y0 + r, x0, y0)
        return self.canvas.create_polygon(points, smooth=True, **how)

    def text(self, x, y, words, size, color=TEXT, style="normal", anchor="center", width=None, tags="static"):
        how = {"width": width} if width else {}
        return self.canvas.create_text(self.X(x), self.Y(y), text=words, font=self.f(size, style), fill=color,
                                       anchor=anchor, tags=tags, **how)

    def icon(self, kind, x, y, size, color, tags="static", level=None):
        """Small line icons, drawn with canvas shapes (x, y and size in window units)."""
        c, x, y, s = self.canvas, self.X(x), self.Y(y), self.P(size)
        h, w = s / 2, max(1.0, s * 0.09)

        def line(*p):
            return c.create_line(*p, fill=color, width=w, capstyle="round", joinstyle="round", tags=tags)

        def ring(x0, y0, x1, y1):
            return c.create_oval(x0, y0, x1, y1, outline=color, width=w, tags=tags)

        def dot(px_, py_, r):
            return c.create_oval(px_ - r, py_ - r, px_ + r, py_ + r, fill=color, outline="", tags=tags)

        def shape(*p):
            return c.create_polygon(*p, fill=color, outline="", tags=tags)
        if kind == "home":
            line(x - h * .9, y - h * .05, x, y - h * .85, x + h * .9, y - h * .05)
            line(x - h * .62, y - h * .3, x - h * .62, y + h * .8, x + h * .62, y + h * .8, x + h * .62, y - h * .3)
            line(x - h * .2, y + h * .8, x - h * .2, y + h * .3, x + h * .2, y + h * .3, x + h * .2, y + h * .8)
        elif kind == "chat":
            self.rrect(x - h * .9, y - h * .75, x + h * .9, y + h * .45, h * .3, outline=color, fill="", width=w,
                       tags=tags)
            line(x - h * .45, y + h * .45, x - h * .6, y + h * .9, x - h * .05, y + h * .45)
            for dx in (-.4, 0, .4):
                dot(x + h * dx, y - h * .15, w * .7)
        elif kind == "list":
            for dy in (-.6, 0, .6):
                dot(x - h * .75, y + h * dy, w * .8)
                line(x - h * .35, y + h * dy, x + h * .85, y + h * dy)
        elif kind == "big":
            line(x + h * .25, y - h * .85, x + h * .85, y - h * .85, x + h * .85, y - h * .25)
            line(x + h * .85, y - h * .85, x + h * .2, y - h * .2)
            line(x - h * .25, y + h * .85, x - h * .85, y + h * .85, x - h * .85, y + h * .25)
            line(x - h * .85, y + h * .85, x - h * .2, y + h * .2)
        elif kind == "small":
            line(x + h * .2, y - h * .85, x + h * .2, y - h * .2, x + h * .85, y - h * .2)
            line(x + h * .2, y - h * .2, x + h * .85, y - h * .85)
            line(x - h * .2, y + h * .85, x - h * .2, y + h * .2, x - h * .85, y + h * .2)
            line(x - h * .2, y + h * .2, x - h * .85, y + h * .85)
        elif kind == "pin":
            c.create_polygon(x - h * .2, y + h * .05, x + h * .3, y - h * .45, x + h * .6, y - h * .15,
                             x + h * .1, y + h * .35, outline=color, fill="", width=w, joinstyle="round", tags=tags)
            line(x - h * .5, y - h * .05, x + h * .2, y + h * .65)
            line(x + h * .2, y - h * .6, x + h * .75, y - h * .05)
            line(x - h * .1, y + h * .3, x - h * .8, y + h * 1.0)
        elif kind == "mic":
            self.rrect(x - h * .3, y - h * .9, x + h * .3, y + h * .25, h * .3, outline=color, fill="", width=w,
                       tags=tags)
            c.create_arc(x - h * .62, y - h * .55, x + h * .62, y + h * .55, start=200, extent=140, style="arc",
                         outline=color, width=w, tags=tags)
            line(x, y + h * .55, x, y + h * .9)
            line(x - h * .35, y + h * .9, x + h * .35, y + h * .9)
        elif kind == "send":
            shape(x - h * .85, y - h * .75, x + h * .9, y, x - h * .85, y + h * .75, x - h * .45, y)
        elif kind == "chip":
            self.rrect(x - h * .55, y - h * .55, x + h * .55, y + h * .55, h * .15, outline=color, fill="", width=w,
                       tags=tags)
            ring(x - h * .2, y - h * .2, x + h * .2, y + h * .2)
            for t in (-.3, 0, .3):
                line(x + h * t, y - h * .55, x + h * t, y - h * .85)
                line(x + h * t, y + h * .55, x + h * t, y + h * .85)
                line(x - h * .55, y + h * t, x - h * .85, y + h * t)
                line(x + h * .55, y + h * t, x + h * .85, y + h * t)
        elif kind == "music":
            line(x - h * .25, y + h * .55, x - h * .25, y - h * .8, x + h * .7, y - h * .95, x + h * .7, y + h * .35)
            c.create_oval(x - h * .75, y + h * .3, x - h * .2, y + h * .8, fill=color, outline="", tags=tags)
            c.create_oval(x + h * .2, y + h * .1, x + h * .75, y + h * .6, fill=color, outline="", tags=tags)
        elif kind == "smile":
            ring(x - h * .85, y - h * .85, x + h * .85, y + h * .85)
            c.create_arc(x - h * .5, y - h * .45, x + h * .5, y + h * .5, start=200, extent=140, style="arc",
                         outline=color, width=w, tags=tags)
            dot(x - h * .3, y - h * .25, w * .8)
            dot(x + h * .3, y - h * .25, w * .8)
        elif kind == "camera":
            self.rrect(x - h * .9, y - h * .5, x + h * .9, y + h * .75, h * .2, outline=color, fill="", width=w,
                       tags=tags)
            line(x - h * .35, y - h * .5, x - h * .2, y - h * .8, x + h * .2, y - h * .8, x + h * .35, y - h * .5)
            ring(x - h * .35, y - h * .2, x + h * .35, y + h * .5)
        elif kind == "wave":
            for dx, tall in ((-.8, .25), (-.4, .6), (0, .95), (.4, .6), (.8, .25)):
                line(x + h * dx, y - h * tall, x + h * dx, y + h * tall)
        elif kind == "bolt":
            shape(x + h * .15, y - h * .95, x - h * .6, y + h * .15, x - h * .05, y + h * .15, x - h * .2, y + h * .95,
                  x + h * .6, y - h * .2, x + h * .05, y - h * .2)
        elif kind == "pulse":
            line(x - h * .95, y, x - h * .45, y, x - h * .2, y - h * .7, x + h * .15, y + h * .7, x + h * .4, y,
                 x + h * .95, y)
        elif kind == "clock":
            ring(x - h * .85, y - h * .85, x + h * .85, y + h * .85)
            line(x, y - h * .5, x, y, x + h * .35, y + h * .25)
        elif kind == "gear":
            for t in range(8):
                a = t * math.pi / 4
                c.create_line(x + h * .55 * math.cos(a), y + h * .55 * math.sin(a), x + h * .92 * math.cos(a),
                              y + h * .92 * math.sin(a), fill=color, width=w * 1.9, capstyle="round", tags=tags)
            ring(x - h * .62, y - h * .62, x + h * .62, y + h * .62)
            ring(x - h * .24, y - h * .24, x + h * .24, y + h * .24)
        elif kind == "battery":
            self.rrect(x - h * .9, y - h * .45, x + h * .7, y + h * .45, h * .12, outline=color, fill="", width=w,
                       tags=tags)
            c.create_rectangle(x + h * .75, y - h * .18, x + h * .95, y + h * .18, fill=color, outline="", tags=tags)
            if level:
                c.create_rectangle(x - h * .72, y - h * .27, x - h * .72 + h * 1.25 * min(1, level), y + h * .27,
                                   fill=color, outline="", tags=tags)

    # ---------- building the window (again each time its size or page changes)
    def place(self):
        """Where the orb is: (x, y, radius) in window units."""
        if self.page == "home":
            return (262, 252, 100) if self.size == "small" else (670, 286, 126)
        return (104, 142, 16) if self.size == "small" else (498, 124, 18)

    def build(self, fit=None):
        from PIL import ImageTk
        began = time.perf_counter()
        c = self.canvas
        c.delete("all")
        self.hits, self.hover, self.items, self.glows = [], None, {}, {}
        W0, H0 = SIZES[self.size]
        sw, sh = self.screen
        if fit:                                  # maximized, or pulled bigger: the layout grows to fill the window
            W, H = fit
            self.k = min(W / W0, H / H0)
        else:
            self.k = min(self.k0, (sh - 90) / H0, (sw - 30) / W0)
            W, H = self.px(W0), self.px(H0)
            if self.where:
                x, y = self.where
            elif self.size == "small":
                x, y = sw - W - self.px(16), max(0, sh - H - self.px(84))
            else:
                x, y = max(0, (sw - W) // 2), max(0, (sh - H) // 2 - self.px(24))
            least = 0.7 if self.size == "small" else 0.6
            self.root.minsize(int(W * least), int(H * least))
            self.root.geometry(f"{W}x{H}+{x}+{y}")
            c.config(width=W, height=H)
        self.ox, self.oy = (W - W0 * self.k) / 2, (H - H0 * self.k) / 2
        self.built, self.fitted = (W, H), bool(fit)
        key = (self.size, self.page, W, H)
        if key not in self.bases:
            self.bases[key] = self.paint(W, H)
        self.base = self.bases[key]
        self.picture = ImageTk.PhotoImage(self.base.convert("RGB"), master=self.root)
        c.create_image(0, 0, image=self.picture, anchor="nw")
        self.glow_item = c.create_image(0, 0, anchor="nw")
        x, y, R = self.place()
        self.orb = self.make_orb(self.X(x), self.Y(y), self.P(R), mini=self.page != "home")
        (self.build_small if self.size == "small" else self.build_big)()
        self.mood, self.painted = None, None     # (the next picture sets all the colours and words)
        self.refresh_all()
        self.root.after(60, self.repaint)
        stats["build"] = time.perf_counter() - began

    def repaint(self):
        """After a switch: have Windows paint the whole window again (so no old piece stays behind)."""
        try:
            import ctypes
            ctypes.windll.user32.RedrawWindow(int(self.root.wm_frame(), 16), None, None, 0x0001 | 0x0004 | 0x0080 | 0x0100)
        except Exception:
            pass

    def paint(self, W, H):
        """The still picture under everything: background, glass cards, borders."""
        k, B, P = self.k, self.B, self.P
        small = self.size == "small"
        if small:
            from PIL import Image, ImageDraw
            img = _panel(W, H).convert("RGBA")
            img.alpha_composite(Image.new("RGBA", (int(self.X(64)), H), (4, 5, 16, 150)))
            ImageDraw.Draw(img).line((self.X(64), self.px(16), self.X(64), H - self.px(16)), fill=(52, 56, 128, 255))
            _card(img, (1, 1, W - 2, H - 2), P(16), k, alpha=0, glow=0.6, line=1.6)
            if self.page == "home":
                for i in range(4):
                    _card(img, B(self.quick_box(i)), P(14), k, fill=(36, 30, 92), alpha=120, border=0.75, glow=0.25)
                _card(img, B((80, 586, 444, 660)), P(14), k, alpha=150, border=0.45, glow=0)
            else:
                _card(img, B((80, 118, 444, 660)), P(16), k, alpha=130, border=0.5, glow=0.2)
            _card(img, B((80, 672, 444, 714)), P(21), k, alpha=200, border=1.0, glow=0.7)
        else:
            img = _scene(W, H, k).convert("RGBA")
            for box, glow in (((24, 96, 112, 664), 0.45), ((132, 96, 452, 232), 0.55), ((132, 248, 452, 440), 0.4),
                              ((132, 456, 452, 664), 0.35), ((888, 96, 1156, 216), 0.55),
                              ((888, 232, 1156, 420), 0.4), ((888, 436, 1156, 664), 0.35)):
                _card(img, B(box), P(20), k, alpha=175, glow=glow)
            for i in range(4):
                _card(img, B(self.quick_box(i)), P(14), k, fill=(36, 30, 92), alpha=120, border=0.7, glow=0.2)
            for i in range(3):
                _card(img, B((904, 484 + i * 58, 1140, 530 + i * 58)), P(12), k, fill=(20, 22, 60), alpha=140,
                      border=0.35, glow=0)
            if self.page != "home":
                _card(img, B((468, 96, 872, 596)), P(20), k, alpha=150, glow=0.35)
            _card(img, B((468, 612, 872, 664)), P(26), k, alpha=200, border=1.0, glow=0.8)
            hour = time.localtime().tm_hour
            _sky_light(img, self.X(1050), self.Y(150), P(17), night=hour >= 18 or hour < 6)
        if self.page == "home":
            x, y, R = self.place()
            self.decorate_orb(img, self.X(x), self.Y(y), P(R), stand=not small)
        return img

    def decorate_orb(self, img, cx, cy, R, stand):
        """Still parts around the orb: a faint circle, tick marks, and (big window) a glowing stand under it."""
        from PIL import Image, ImageDraw, ImageFilter
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        r = R * 1.18
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(90, 100, 200, 70), width=1)
        for first, last in ((22, 58), (202, 238)):
            for degree in range(first, last, 4):
                a = math.radians(degree)
                r1, r2 = R * 1.42, R * (1.5 if degree % 12 == 2 else 1.46)
                d.line((cx + r1 * math.cos(a), cy - r1 * math.sin(a), cx + r2 * math.cos(a), cy - r2 * math.sin(a)),
                       fill=(130, 140, 240, 170), width=max(1, int(R * 0.015)))
        if stand:
            y = cy + R * 1.62
            beam = Image.new("L", img.size, 0)
            ImageDraw.Draw(beam).polygon([(cx - R * 0.55, y), (cx + R * 0.55, y), (cx + R * 0.95, cy + R * 0.2),
                                          (cx - R * 0.95, cy + R * 0.2)], fill=255)
            fade = np.clip((np.arange(img.height)[:, None] - (cy + R * 0.2)) / (y - cy - R * 0.2), 0, 1) ** 1.6
            beam = Image.fromarray((np.asarray(beam, np.float32) * fade * 0.28).astype(np.uint8))
            light = Image.new("RGBA", img.size, (80, 160, 255, 0))
            light.putalpha(beam)
            layer.alpha_composite(light)
            d = ImageDraw.Draw(layer)
            for dy, rx, ry, fill, outline in ((R * 0.16, R * 1.12, R * 0.2, (8, 9, 26, 255), (60, 80, 190, 255)),
                                              (0, R * 1.12, R * 0.2, (14, 16, 44, 255), (90, 140, 255, 255)),
                                              (0, R * 0.8, R * 0.13, (20, 30, 80, 255), (140, 110, 255, 255)),
                                              (0, R * 0.48, R * 0.07, (120, 200, 255, 255), None)):
                d.ellipse((cx - rx, y + dy - ry, cx + rx, y + dy + ry), fill=fill, outline=outline,
                          width=max(1, int(R * 0.018)))
            glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse((cx - R * 0.9, y - R * 0.16, cx + R * 0.9, y + R * 0.16),
                                         fill=(90, 170, 255, 150))
            layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(R * 0.12)))
        img.alpha_composite(layer)

    def quick_box(self, i):
        col, row = i % 2, i // 2
        if self.size == "small":
            return (80 + col * 188, 456 + row * 64, 256 + col * 188, 508 + row * 64)
        return (150 + col * 148, 300 + row * 68, 286 + col * 148, 356 + row * 68)

    def make_orb(self, cx, cy, R, mini):
        c = self.canvas
        orb = {"cx": cx, "cy": cy, "R": R, "ribbons": [], "bars": [], "arcs": [], "orbit": None, "dot": None}
        if not mini:
            r = R * 1.3
            for i, extent in enumerate((52, 30, 70)):
                orb["arcs"].append(c.create_arc(cx - r, cy - r, cx + r, cy + r, start=i * 120, extent=extent,
                                                style="arc", width=max(2, self.px(3))))
        for i in range(3 if mini else 5):
            # (straight pieces, not Tk's "smooth": 48 points look round, and draw 5 times faster)
            parts = [c.create_polygon(0, 0, 0, 0, 0, 0, fill="", width=max(2, R * (0.12 if mini else 0.05))),
                     c.create_polygon(0, 0, 0, 0, 0, 0, fill="", width=max(1, R * 0.016))]
            if not mini:
                parts.append(c.create_polygon(0, 0, 0, 0, 0, 0, fill="", width=1))
            orb["ribbons"].append(parts)
        if not mini:
            a = math.radians(-18)
            t = np.linspace(0, 2 * math.pi, 72, endpoint=False)
            ex, ey = R * 1.42 * np.cos(t), R * 0.3 * np.sin(t)
            points = np.column_stack((cx + ex * math.cos(a) - ey * math.sin(a), cy + ex * math.sin(a) + ey * math.cos(a)))
            orb["orbit"] = c.create_polygon(*points.ravel().tolist(), fill="", width=max(1, R * 0.012))
            orb["dot"] = c.create_oval(0, 0, 0, 0, outline="")
        for _ in range(5 if mini else 13):
            orb["bars"].append(c.create_line(0, 0, 0, 0, width=max(2, R * (0.09 if mini else 0.05)), capstyle="round"))
        return orb

    def pill(self, x, y, wide, tall):
        x0, y0, x1, y1 = self.B((x - wide / 2, y - tall / 2, x + wide / 2, y + tall / 2))
        self.items["pill"] = self.rrect(x0, y0, x1, y1, (y1 - y0) / 2, fill="#0d0f2c", width=max(1, self.px(1.5)),
                                        outline=self.colA)
        self.icon("wave", x - wide / 2 + 22, y, 14, self.colA, tags="pillwave")
        self.items["pill_text"] = self.text(x - wide / 2 + 38, y, "", 14, TEXT, "semi", anchor="w")

    def hit(self, box, action, radius=12):
        self.hits.append((self.B(box), action, self.P(radius)))

    def rail_item(self, page, kind, x, y, label=None):
        active = self.page == page
        if active:
            self.rrect(*self.B((x - 22, y - 22 if not label else y - 30, x + 22, y + 22 if not label else y + 34)),
                       self.P(12), fill="#1d1a4d", outline="#6d5dfc", width=1)
        color = TEXT if active else SOFT
        self.icon(kind, x, y - (6 if label else 0), 22, color)
        if label:
            self.text(x, y + 22, label, 11, color)
        box = (x - 24, y - 24, x + 24, y + 24) if not label else (x - 30, y - 32, x + 30, y + 36)
        if kind in ("big", "small"):
            self.hit(box, lambda: self.go(size="big" if self.size == "small" else "small"))
        else:
            self.hit(box, lambda: self.go(page=page))

    def input_bar(self, x0, y0, x1, y1):
        c, mid = self.canvas, (y0 + y1) / 2
        r = (y1 - y0) / 2 - 5
        cx = x0 + 6 + r
        c.create_oval(*self.B((cx - r, mid - r, cx + r, mid + r)), fill="#2b2470", outline=NEON[1], width=1)
        self.icon("mic", cx, mid, r * 1.05, TEXT)
        self.hit((cx - r, mid - r, cx + r, mid + r), self.talk, radius=r)
        self.icon("send", x1 - 22, mid, 18, "#60a5fa")
        self.hit((x1 - 40, mid - 18, x1 - 4, mid + 18), self.send, radius=14)
        pixel = self.base.getpixel((int(self.X((x0 + x1) / 2)), int(self.Y(mid))))
        self.entry.config(bg="#%02x%02x%02x" % pixel[:3], font=self.f(14))
        left = cx + r + 12
        c.create_window(self.X(left), self.Y(mid), window=self.entry, anchor="w", width=self.P(x1 - 46 - left),
                        height=self.P(y1 - y0 - 14))

    def build_small(self):
        c = self.canvas
        from PIL import Image, ImageTk
        self.logo = ImageTk.PhotoImage(self.icon_picture.resize((self.px(34),) * 2, Image.Resampling.LANCZOS),
                                       master=self.root)
        c.create_image(self.X(98), self.Y(32), image=self.logo)
        self.text(122, 32, "JARVIS", 21, TEXT, "bahnbold", anchor="w")
        self.items["pin_at"] = (426, 32)
        self.hit((410, 16, 442, 48), self.toggle_pin)
        self.rail_item("home", "home", 32, 120)
        self.rail_item("chat", "chat", 32, 184)
        self.rail_item("commands", "list", 32, 248)
        self.rail_item("settings", "gear", 32, 312)
        self.rail_item(None, "big", 32, 676)
        self.pill(262, 88, 180, 32)
        if self.page == "home":
            self.items["big"] = self.text(262, 404, "", 24, TEXT, "semi")
            self.items["hint"] = self.text(262, 434, "", 13, SOFT)
            self.quick_buttons()
            self.text(96, 604, "YOU", 10, DIM, "bahnbold", anchor="w")
            self.items["conv_you"] = self.text(140, 604, "", 13, SOFT, anchor="w", width=self.P(296))
            self.text(96, 628, "JARVIS", 10, DIM, "bahnbold", anchor="w")
            self.items["conv_him"] = self.text(150, 619, "", 13, TEXT, anchor="nw", width=self.P(284))
            self.short = (44, 70)
        else:
            self.page_head(130, 142, 430)
            self.area = self.B((88, 168, 436, 652))
            if self.page == "commands":
                self.chips(88, 176, 436)
            self.rows_at = (88, 164, 436, 484 / len(settings.PAGE))
            self.settings_rows(hits=True)
        self.input_bar(80, 672, 444, 714)

    def build_big(self):
        c = self.canvas
        from PIL import Image, ImageTk
        self.logo = ImageTk.PhotoImage(self.icon_picture.resize((self.px(46),) * 2, Image.Resampling.LANCZOS),
                                       master=self.root)
        c.create_image(self.X(48), self.Y(44), image=self.logo)
        self.text(82, 36, "J A R V I S", 22, TEXT, "bahnbold", anchor="w")
        self.text(84, 61, "Your Personal AI Assistant", 12, SOFT, anchor="w")
        self.pill(590, 44, 200, 36)
        self.items["pin_at"] = (1140, 44)
        self.hit((1122, 26, 1158, 62), self.toggle_pin)
        self.rail_item("home", "home", 68, 144, "Home")
        self.rail_item("chat", "chat", 68, 230, "Chat")
        self.rail_item("commands", "list", 68, 316, "Commands")
        self.rail_item("settings", "gear", 68, 402, "Settings")
        self.rail_item(None, "small", 68, 614, "Small")
        # greeting
        self.icon("wave", 158, 128, 16, NEON[1])
        self.items["greet"] = self.text(174, 128, "", 16, SOFT, anchor="w")
        self.items["name"] = self.text(152, 172, "", 30, TEXT, "semi", anchor="w")
        self.text(153, 210, "How can I help you today?", 14, SOFT, anchor="w")
        # quick actions
        self.icon("bolt", 158, 274, 18, "#fbbf24")
        self.text(174, 274, "Quick Actions", 16, TEXT, "semi", anchor="w")
        self.quick_buttons()
        # conversation
        self.icon("chat", 160, 484, 18, NEON[0])
        self.text(178, 484, "Conversation", 16, TEXT, "semi", anchor="w")
        self.text(152, 516, "YOU", 10, DIM, "bahnbold", anchor="w")
        self.items["conv_you"] = self.text(152, 530, "", 13, SOFT, anchor="nw", width=self.P(284))
        self.text(152, 578, "JARVIS", 10, DIM, "bahnbold", anchor="w")
        self.items["conv_him"] = self.text(152, 592, "", 13, TEXT, anchor="nw", width=self.P(284))
        self.short = (80, 150)
        # the middle
        if self.page == "home":
            self.text(670, 540, "J A R V I S", 28, TEXT, "bahn")
            for x0, x1, color in ((540, 580, NEON[0]), (760, 800, NEON[1])):
                c.create_line(*self.B((x0, 540, x1, 540)), fill=color, width=max(1, self.px(2)))
            self.items["big"] = self.text(670, 574, "", 16, SOFT)
        else:
            self.page_head(526, 124, 856)
            self.area = self.B((484, 152, 856, 588))
            if self.page == "commands":
                self.chips(484, 160, 856)
            self.rows_at = (484, 146, 856, 440 / len(settings.PAGE))
            self.settings_rows(hits=True)
        self.input_bar(468, 612, 872, 664)
        # clock card
        self.items["clock"] = self.text(906, 146, "", 40, TEXT, "light", anchor="w")
        self.items["ampm"] = self.text(1000, 154, "", 16, TEXT, anchor="w")
        self.items["date"] = self.text(908, 190, "", 14, SOFT, anchor="w")
        self.items["bat"] = self.text(1122, 172, "", 14, TEXT, "semi")
        self.items["bat2"] = self.text(1122, 192, "", 11, SOFT)
        # system status
        self.icon("pulse", 912, 262, 18, NEON[0])
        self.text(930, 262, "System Status", 16, TEXT, "semi", anchor="w")
        for i, (label, color) in enumerate((("CPU", "#22d3ee"), ("RAM", "#a855f7"), ("Storage", "#f59e0b"))):
            x, y, r = 934 + i * 88, 344, 34
            c.create_oval(*self.B((x - r, y - r, x + r, y + r)), outline="#1f2350", width=self.px(7))
            self.items[f"gauge{i}"] = c.create_arc(*self.B((x - r, y - r, x + r, y + r)), start=90, extent=0,
                                                   style="arc", outline=color, width=self.px(7))
            self.text(x, y - 10, label, 10, SOFT)
            self.items[f"gauge_text{i}"] = self.text(x, y + 9, "", 15, TEXT, "semi")
        # recent commands
        self.icon("clock", 912, 466, 18, NEON[1])
        self.text(930, 466, "Recent Commands", 16, TEXT, "semi", anchor="w")
        self.text(1140, 466, "View all  →", 12, "#7dd3fc", anchor="e")
        self.hit((1060, 452, 1148, 480), lambda: self.go(page="chat"), radius=8)
        for i in range(3):
            y = 507 + i * 58
            self.icon("wave", 924, y, 12, NEON[0], tags=f"recent_icon{i}")
            self.items[f"recent{i}"] = self.text(940, y, "", 13, TEXT, anchor="w")
            self.items[f"ago{i}"] = self.text(1130, y, "", 11, DIM, anchor="e")

    def quick_buttons(self):
        colors = ("#60a5fa", "#c084fc", "#fbbf24", "#22d3ee")
        for i, (label, kind, command) in enumerate(QUICK):
            x0, y0, x1, y1 = self.quick_box(i)
            mid = (y0 + y1) / 2
            self.icon(kind, x0 + 24, mid, 20, colors[i])
            self.text(x0 + 44, mid, label, 13 if self.size == "small" else 12.5, TEXT, anchor="w")
            self.hit((x0, y0, x1, y1), lambda command=command: self.typed(command), radius=14)

    def page_head(self, x, y, right):
        title, note = {"chat": ("Conversation", "Not saved anywhere"), "commands": ("Try saying", "Tap one to send it"),
                       "settings": ("Settings", "Saved on this laptop")}[self.page]
        self.text(x, y, title, 16, TEXT, "semi", anchor="w")
        self.text(right, y, note, 11, DIM, anchor="e")

    def settings_rows(self, hits=False):
        """The Settings page: one row a setting, with a switch (or choices) on the right. A click changes it."""
        c = self.canvas
        c.delete("setting")
        if self.page != "settings":
            return
        x0, y0, x1, row = self.rows_at
        for i, (key, title, note, kind) in enumerate(settings.PAGE):
            y = y0 + i * row
            mid = y + row / 2
            if i:
                c.create_line(*self.B((x0 + 4, y, x1 - 4, y)), fill="#1f2452", tags="setting")
            self.text(x0 + 6, mid - 8, title, 13, TEXT, "semi", anchor="w", tags="setting")
            self.text(x0 + 6, mid + 10, note, 10.5, DIM, anchor="w", tags="setting")
            value = settings.get(key)
            if kind == "switch":
                on, sx1 = bool(value), x1 - 6
                sx0 = sx1 - 42
                self.rrect(*self.B((sx0, mid - 11, sx1, mid + 11)), self.P(11), width=1, tags="setting",
                           fill="#3b82f6" if on else "#252a52", outline="#7c9cff" if on else "#3a3f78")
                knob = sx1 - 11 if on else sx0 + 11
                c.create_oval(*self.B((knob - 8, mid - 8, knob + 8, mid + 8)), outline="", tags="setting",
                              fill="#ffffff" if on else "#8a90c0")
                if hits:
                    self.hit((x0, y + 2, x1, y + row - 2), lambda key=key: settings.set(key, not settings.get(key)),
                             radius=10)
            else:
                for j, (choice, label) in enumerate(kind):
                    bx1 = x1 - 6 - (len(kind) - 1 - j) * 58
                    bx0, chosen = bx1 - 54, value == choice
                    self.rrect(*self.B((bx0, mid - 13, bx1, mid + 13)), self.P(10), width=1, tags="setting",
                               fill="#3b82f6" if chosen else "#161a44", outline="#7c9cff" if chosen else "#3a3f78")
                    self.text((bx0 + bx1) / 2, mid, label, 11, TEXT, tags="setting")
                    if hits:
                        self.hit((bx0, mid - 13, bx1, mid + 13),
                                 lambda key=key, choice=choice: settings.set(key, choice), radius=10)

    def chips(self, x0, y0, x1):
        wide = (x1 - x0 - 10) / 2
        for i, words in enumerate(EXAMPLES):
            col, row = i % 2, i // 2
            bx0, by0 = x0 + col * (wide + 10), y0 + row * 50
            self.rrect(*self.B((bx0, by0, bx0 + wide, by0 + 40)), self.P(12), fill="#141845", outline="#3a3f9a",
                       width=1)
            self.text(bx0 + 14, by0 + 20, _cut(words, 26), 12.5, TEXT, anchor="w")
            self.hit((bx0, by0, bx0 + wide, by0 + 40), lambda words=words: self.typed(words), radius=12)
        last = y0 + (len(EXAMPLES) + 1) // 2 * 50 + 24
        self.text((x0 + x1) / 2, last, 'Say "What can you do?" for the full list.', 12, SOFT)

    # ---------- moving parts
    def glow_picture(self, mood):
        """The orb's coloured glow for one mood: a ring of light mixed into the background picture (made once)."""
        from PIL import Image, ImageTk
        o = self.orb
        cx, cy, R = o["cx"], o["cy"], o["R"]
        half = int(R * 1.9)
        x0, y0 = int(cx - half), int(cy - half)
        crop = np.asarray(self.base.crop((x0, y0, x0 + 2 * half, y0 + 2 * half)).convert("RGB"), np.float32)
        yy, xx = np.mgrid[0:2 * half, 0:2 * half]
        d = np.hypot(xx - (cx - x0), yy - (cy - y0)) / R
        ring = np.exp(-((d - 1.0) / 0.32) ** 2) * 0.42 + np.exp(-(d / 1.25) ** 2) * 0.22
        if mood == "asleep":
            ring = ring * 0.45
        A, B = (np.array(_rgb(c), np.float32) for c in STATES[mood])
        part = np.clip((xx - (cx - x0)) / (2 * R) + 0.5, 0, 1)[..., None]
        out = crop * (1 - ring[..., None]) + (A + (B - A) * part) * ring[..., None]
        heart = np.clip(1 - d / 0.75, 0, 1) ** 1.5 * 0.55          # a dark middle, so the wave shows well
        out = out * (1 - heart[..., None]) + np.array((4, 5, 16), np.float32) * heart[..., None]
        return ImageTk.PhotoImage(Image.fromarray(out.clip(0, 255).astype(np.uint8)), master=self.root), (x0, y0)

    def set_mood(self, mood):
        c = self.canvas
        if mood not in self.glows:
            self.glows[mood] = self.glow_picture(mood)
        picture, (x, y) = self.glows[mood]
        c.itemconfig(self.glow_item, image=picture)
        c.coords(self.glow_item, x, y)
        always = settings.get("wake_word")      # ("Always listen" off: he only hears you after the mic button)
        c.itemconfig(self.items["pill_text"], text=PILL[mood] if always or mood != "waiting" else "Mic ready")
        if "big" in self.items:
            who = self.who()
            big = {"waiting": 'Say "Hey Jarvis"' if always else "Press the mic to talk",
                   "listening": f"Yes, {who}?" if who else "Yes?",
                   "thinking": "Let me think...", "talking": "Answering...", "asleep": "Sleeping...  zZ"}[mood]
            c.itemconfig(self.items["big"], text=big)
        if "hint" in self.items:
            c.itemconfig(self.items["hint"], text=HINT[mood] if always or mood != "waiting" else "or press Ctrl+Alt+J")
        self.mood = mood

    def recolor(self):
        c, o, A, B = self.canvas, self.orb, self.colA, self.colB
        n = len(o["ribbons"])
        for i, parts in enumerate(o["ribbons"]):
            col = _blend(A, B, i / max(1, n - 1))
            c.itemconfig(parts[0], outline=_blend(col, BG, 0.72))
            c.itemconfig(parts[1], outline=col)
            if len(parts) > 2:
                c.itemconfig(parts[2], outline=_blend(col, BG, 0.45))
        m = len(o["bars"])
        for j, bar in enumerate(o["bars"]):
            edge = abs(j - (m - 1) / 2) / max(1, (m - 1) / 2)
            c.itemconfig(bar, fill=_blend(_blend(A, "#ffffff", 0.35), B, edge))
        for i, arc in enumerate(o["arcs"]):
            c.itemconfig(arc, outline=A if i % 2 == 0 else B)
        if o["orbit"]:
            c.itemconfig(o["orbit"], outline=_blend(B, BG, 0.4))
            c.itemconfig(o["dot"], fill=_blend(A, "#ffffff", 0.5))
        c.itemconfig(self.items["pill"], outline=A)
        c.itemconfig("pillwave", fill=A)
        c.itemconfig(self.items["pill_text"], fill=_blend(A, "#ffffff", 0.55))
        self.painted = (A, B)

    def animate(self, moment, gap, mood):
        c, o = self.canvas, self.orb
        speed = {"waiting": 0.35, "listening": 0.6, "thinking": 2.6, "talking": 0.9, "asleep": 0.0}[mood]
        self.phase += gap * speed
        self.spin += gap * speed * (1.2 if mood == "thinking" else 0.5)
        n = len(o["bars"])
        fresh = moment - _sound["when"] < 0.4
        if mood in ("listening", "talking") and fresh:
            pick = np.interp(np.abs(np.linspace(-1, 1, n)), [0, 1], [3, 15])   # middle: low voice, ends: higher
            wanted = 0.15 + 0.85 * np.interp(pick, np.arange(WAVE_BANDS), _sound["bands"])
        elif mood == "thinking":
            wanted = 0.35 + 0.3 * np.sin(np.arange(n) * 0.9 - moment * 8)
        elif mood == "asleep":
            wanted = np.full(n, 0.06)
        else:
            wanted = 0.3 + 0.18 * np.sin(np.arange(n) * 0.7 + moment * 2.4)
        envelope = 1 - 0.75 * np.abs(np.linspace(-1, 1, n)) ** 1.5
        levels = self.levels[:n] + (wanted * envelope - self.levels[:n]) * min(1.0, gap * 12)
        self.levels[:n] = levels
        level = float(levels.mean())
        scale = {"waiting": 1 + 0.015 * math.sin(moment * 1.3), "listening": 1 + 0.05 * math.sin(moment * 3.2),
                 "thinking": 1 + 0.02 * math.sin(moment * 9), "talking": 0.97 + 0.22 * level, "asleep": 1.0}[mood]
        cx, cy, R = o["cx"], o["cy"], o["R"]
        count = len(o["ribbons"])
        for i, parts in enumerate(o["ribbons"]):
            points = _ribbon(cx, cy, R * scale, i, count, self.phase, self.spin, points=48 if count > 3 else 24)
            c.coords(parts[0], *points)
            c.coords(parts[1], *points)
            if len(parts) > 2:
                c.coords(parts[2], *_ribbon(cx, cy, R * scale * 0.9, i, count, self.phase, self.spin, points=40))
        step = R * (0.12 if n > 5 else 0.3)
        for j, bar in enumerate(o["bars"]):
            x = cx + (j - (n - 1) / 2) * step
            tall = max(R * 0.02, R * (0.62 if n > 5 else 0.9) * levels[j])
            c.coords(bar, x, cy - tall / 2, x, cy + tall / 2)
        for i, arc in enumerate(o["arcs"]):
            c.itemconfig(arc, start=(i * 120 + math.degrees(self.spin) * (1.6 if i % 2 == 0 else -1.1)) % 360)
        if o["dot"]:
            self.orbit_angle += gap * (0.5 + speed)
            a, t = math.radians(-18), self.orbit_angle
            ex, ey = R * 1.42 * math.cos(t), R * 0.3 * math.sin(t)
            x, y = cx + ex * math.cos(a) - ey * math.sin(a), cy + ex * math.sin(a) + ey * math.cos(a)
            r = R * 0.035
            c.coords(o["dot"], x - r, y - r, x + r, y + r)

    # ---------- words and numbers
    def who(self):
        try:
            return str(self.name() or "").strip()
        except Exception:
            return ""

    def refresh_all(self):
        self.refresh_conv()
        self.refresh_list()
        self.refresh_pin()
        if self.size == "big":
            self.refresh_clock()
            self.refresh_status()
            self.refresh_recent()

    def refresh_conv(self):
        c = self.canvas
        if "conv_you" not in self.items:
            return
        last = self.history[-1] if self.history else {"you": "", "him": ""}
        c.itemconfig(self.items["conv_you"], text=_cut(last["you"], self.short[0]) or "-")
        said = " ".join(last["him"].split())
        c.itemconfig(self.items["conv_him"], text=said if len(said) <= self.short[1] else "…" + said[-self.short[1]:])

    def refresh_recent(self):
        if "recent0" not in self.items:
            return
        said = [entry for entry in self.history if entry["you"]][::-1]
        for i in range(3):
            entry = said[i] if i < len(said) else None
            self.canvas.itemconfig(self.items[f"recent{i}"], text=_cut(entry["you"], 24) if entry else
                                   ("Nothing yet" if i == 0 else ""))
            if entry:
                minutes = int((time.time() - entry["when"]) // 60)
                ago = "now" if minutes < 1 else f"{minutes} min ago" if minutes < 60 else f"{minutes // 60} h ago"
            else:
                ago = ""
            self.canvas.itemconfig(self.items[f"ago{i}"], text=ago)
            self.canvas.itemconfig(f"recent_icon{i}", state="normal" if entry else "hidden")

    def refresh_list(self):
        c = self.canvas
        c.delete("list")
        if self.page != "chat":
            return
        x0, y0, x1, y1 = self.area
        messages = [(who, entry[who]) for entry in self.history for who in ("you", "him") if entry[who].strip()]
        if not messages:
            c.create_text((x0 + x1) / 2, (y0 + y1) / 2, text='Nothing yet.\nSay "Hey Jarvis" or type below.',
                          font=self.f(13), fill=SOFT, justify="center", tags="list")
            return
        self.scroll = max(0, min(self.scroll, len(messages) - 1))
        y, pad = y1, self.P(10)
        for who, words in reversed(messages[:len(messages) - self.scroll]):
            item = c.create_text(0, 0, text=" ".join(words.split()), width=(x1 - x0) * 0.78, font=self.f(13),
                                 fill=TEXT, anchor="nw", tags="list")
            bx0, by0, bx1, by1 = c.bbox(item)
            tw, th = bx1 - bx0, by1 - by0
            top = y - th - 2 * pad
            if top < y0:
                c.delete(item)
                break
            left = x1 - tw - 2 * pad if who == "you" else x0
            c.coords(item, left + pad, top + pad)
            bubble = self.rrect(left, top, left + tw + 2 * pad, y, self.P(12), tags="list", width=1,
                                fill="#2a2266" if who == "you" else "#0f2149",
                                outline="#6d5dfc" if who == "you" else "#2b7bd8")
            c.tag_lower(bubble, item)
            y = top - self.P(8)

    def refresh_clock(self):
        c, now = self.canvas, time.localtime()
        if "clock" not in self.items:
            return
        c.itemconfig(self.items["clock"], text=time.strftime("%I:%M", now).lstrip("0"))
        right = c.bbox(self.items["clock"])[2]
        c.coords(self.items["ampm"], right + self.P(6), self.Y(154))
        c.itemconfig(self.items["ampm"], text=time.strftime("%p", now))
        c.itemconfig(self.items["date"], text=time.strftime("%a, %b ", now) + str(now.tm_mday) +
                     time.strftime(", %Y", now))
        hour = now.tm_hour
        part = "Morning" if 5 <= hour < 12 else "Afternoon" if hour < 17 else "Evening" if hour < 21 else "Night"
        if hour < 5:
            part = "Night"
        who = self.who()
        c.itemconfig(self.items["greet"], text=f"Good {part}," if who else f"Good {part}!")
        c.itemconfig(self.items["name"], text=_cut(who, 16) if who else "Welcome back")
        c.delete("battery")
        try:
            import psutil
            battery = psutil.sensors_battery()
        except Exception:
            battery = None
        if battery:
            color = "#34d399" if battery.power_plugged or battery.percent > 30 else "#f87171"
            self.icon("battery", 1122, 144, 26, color, tags="battery", level=battery.percent / 100)
            c.itemconfig(self.items["bat"], text=f"{battery.percent:.0f}%")
            c.itemconfig(self.items["bat2"], text="Charging" if battery.power_plugged else "On battery")

    def refresh_status(self):
        if "gauge0" not in self.items:
            return
        try:
            import psutil
            values = (psutil.cpu_percent(interval=None), psutil.virtual_memory().percent,
                      psutil.disk_usage("C:\\").percent)
        except Exception:
            return
        for i, value in enumerate(values):
            self.canvas.itemconfig(self.items[f"gauge{i}"], extent=-min(359.9, value * 3.6))
            self.canvas.itemconfig(self.items[f"gauge_text{i}"], text=f"{value:.0f}%")

    def refresh_pin(self):
        c = self.canvas
        c.delete("pin")
        x, y = self.items["pin_at"]
        self.icon("pin", x, y, 20, NEON[0] if self.topmost else DIM, tags="pin")

    # ---------- the user
    def go(self, size=None, page=None):
        fit = None
        if size:
            if self.zoomed:                      # (the Small button in a maximized window: back to normal first)
                self.zoomed = False
                self.root.state("normal")
            self.size = size
        elif self.fitted:
            fit = self.built
        if page:
            self.page = page
        self.scroll = 0
        self.build(fit)

    def resized(self, event):
        """The window got a new size (maximized, restored, or pulled at its edge): draw it again a moment later."""
        if event.widget is not self.root or (event.width, event.height) == self.built or event.width < 50:
            return
        if self.waiting:
            self.root.after_cancel(self.waiting)
        self.waiting = self.root.after(200, self.refit)

    def refit(self):
        self.waiting = None
        size = (self.root.winfo_width(), self.root.winfo_height())
        if size == self.built:
            return
        zoomed = self.root.state() == "zoomed"
        if zoomed and not self.zoomed:           # maximized: always the big window, filling the screen
            self.zoomed, self.before_zoom, self.size = True, self.size, "big"
        elif self.zoomed and not zoomed:         # back from maximized: the size it had before
            self.zoomed, self.size = False, self.before_zoom
        self.build(fit=size)

    def toggle_pin(self):
        settings.set("on_top", not self.topmost)

    def motion(self, event):
        found = None
        if event is not None:
            for box, action, radius in self.hits:
                if box[0] <= event.x <= box[2] and box[1] <= event.y <= box[3]:
                    found = (box, radius)
        if found != self.hover:
            self.canvas.delete("hover")
            self.hover = found
            if found:
                box, radius = found
                self.rrect(*box, radius, outline=NEON[0], fill="", width=max(1, self.px(1.5)), tags="hover")
            self.canvas.config(cursor="hand2" if found else "")

    def click(self, event):
        for box, action, _ in reversed(self.hits):
            if box[0] <= event.x <= box[2] and box[1] <= event.y <= box[3]:
                action()
                return

    def wheel(self, event):
        if self.page == "chat":
            self.scroll = max(0, self.scroll + (1 if event.delta > 0 else -1))
            self.refresh_list()

    def show_hint(self, _=None):
        if not self.entry.get():
            self.entry.insert(0, self.hint_text)
            self.entry.config(fg=DIM)

    def hide_hint(self, _=None):
        if self.entry.get() == self.hint_text:
            self.entry.delete(0, "end")
            self.entry.config(fg=TEXT)

    def send(self, _=None):
        words = self.entry.get().strip()
        if words and words != self.hint_text:
            self.entry.delete(0, "end")
            self.typed(words)

    def closing(self):
        self.close()
        self.root.destroy()

    def make_icons(self):
        from PIL import Image, ImageTk
        try:
            if not ICON_FILE.exists() or not ICO_FILE.exists():
                save_icons()
        except Exception:
            pass
        self.icon_picture = make_icon(128, words=False)
        self.window_icons = [ImageTk.PhotoImage(self.icon_picture.resize((s, s), Image.Resampling.LANCZOS),
                                                master=self.root) for s in (64, 32, 16)]
        self.root.iconphoto(True, *self.window_icons)

    def dark_title(self):
        """Windows 11: a dark title bar in the window's own colour (older Windows just keeps its normal one)."""
        try:
            import ctypes
            window = int(self.root.wm_frame(), 16)
            on, color = ctypes.c_int(1), ctypes.c_int(0x001c0a08)       # (0x00BBGGRR)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 20, ctypes.byref(on), 4)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(window, 35, ctypes.byref(color), 4)
        except Exception:
            pass

    # ---------- the clock of the window: notes in, then one picture
    def tick(self):
        global error
        mood = self.state
        began = time.perf_counter()
        try:
            changed = False
            while True:
                try:
                    kind, value = _news.get_nowait()
                except queue.Empty:
                    break
                if kind == "state":
                    self.state = value
                elif kind == "you":
                    self.history = (self.history + [{"you": value, "him": "", "when": time.time()}])[-60:]
                    changed = True
                elif kind == "him":
                    if not self.history:
                        self.history.append({"you": "", "him": "", "when": time.time()})
                    self.history[-1]["him"] = (self.history[-1]["him"] + " " + value).strip()
                    changed = True
                elif kind == "view":
                    self.go(*value)
                elif kind == "resize":          # (for tests: a new window size, like pulling its edge)
                    self.root.geometry(value)
                elif kind == "click":           # (for tests: a click at (x, y) in window units)
                    point = type("Click", (), {"x": self.X(value[0]), "y": self.Y(value[1])})
                    self.click(point)
                elif kind == "setting":
                    if value == "on_top":
                        self.topmost = bool(settings.get("on_top"))
                        self.root.attributes("-topmost", self.topmost)
                        self.refresh_pin()
                    self.mood = None             # (the words may change, e.g. "Always listen" off)
                    self.settings_rows()
            if changed:
                self.scroll = 0
                self.refresh_conv()
                self.refresh_recent()
                self.refresh_list()
            mood = "talking" if self.is_talking() and self.state != "asleep" else self.state
            if self.root.state() != "iconic":    # (minimized: no drawing at all)
                moment = time.time()
                gap, self.last = min(0.12, moment - self.last), moment
                if mood != self.mood:
                    self.set_mood(mood)
                target = STATES[mood]
                self.colA, self.colB = _toward(self.colA, target[0], min(1.0, gap * 6)), \
                    _toward(self.colB, target[1], min(1.0, gap * 6))
                if self.painted != (self.colA, self.colB):
                    self.recolor()
                self.animate(moment, gap, mood)
                drawing = time.perf_counter()
                self.canvas.update_idletasks()   # (draw it now, so the time is counted here)
                stats["paint"] = stats.get("paint", 0.0) + time.perf_counter() - drawing
                stats["frames"] += 1
                if self.size == "big" and moment - self.second >= 1:
                    self.second = moment
                    self.refresh_clock()
                    if moment - self.status_time >= 2:
                        self.status_time = moment
                        self.refresh_status()
                        self.refresh_recent()
        except Exception as problem:             # (a drawing mistake must never stop Jarvis; tests read `error`)
            if error is None:
                import traceback
                error = "".join(traceback.format_exception(problem))
        stats["busy"] += time.perf_counter() - began
        self.root.after({"listening": 40, "talking": 40, "thinking": 40, "asleep": 250}.get(mood, 70), self.tick)


if __name__ == "__main__":                       # the demo: all the states, then it waits for you to close it
    closed = threading.Event()
    talking = [False]
    start(lambda: print("mic pressed"), lambda text: print("typed:", text), closed.set, lambda: talking[0])
    rng = np.random.default_rng(1)
    for name, line in (("waiting", None), ("listening", "What is the time?"), ("thinking", None), ("talking", None),
                       ("asleep", None)):
        talking[0] = name == "talking"
        state("waiting" if name == "talking" else name)
        if line:
            you(line)
        if name == "talking":
            him("It is seven thirty in the evening.")
        print("now:", name)
        for _ in range(30):
            if name in ("listening", "talking"):
                sound(rng.standard_normal(1600).astype(np.float32) * 0.05 * (1 + math.sin(time.time() * 7)))
            time.sleep(0.1)
    state("waiting")
    print("Close the window to end the demo.")
    closed.wait()
