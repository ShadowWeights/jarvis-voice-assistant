"""Jarvis DRAWS in Paint, by moving the mouse the way you would.

How it works, step by step:
  1. Jarvis opens Paint (or uses the Paint window that is already open) and
     makes it fill the screen.
  2. He takes a picture of the screen and looks for the big white page, and
     for the little colour buttons at the top. So he knows where to draw and
     where to click for "red".
  3. Every picture he knows is a list of lines. Each line is a list of points
     inside a box that is 100 wide and 100 high, like this:
            (0,0) ------ (100,0)
              |             |
            (0,100) --- (100,100)
     He stretches that box to the right size, then "drags" the mouse along
     every line with the left button held down.
  4. The first picture goes in the top left of the page, the next one beside
     it, and so on: six pictures fit on one page.

To teach Jarvis a new picture, add it to DRAWINGS at the bottom of the list:
a name, the words you may say for it, and its lines.

Jarvis lets go of the mouse at once if Paint is no longer the window in front.
"""
import ctypes
import math
import os
import time
from ctypes import wintypes
from difflib import SequenceMatcher

import numpy as np

import fingers
import hands

# ---------------------------------------------------------------- helpers for making lines

def _arc(x, y, radius, start=0, end=360, tall=1.0):
    """Points on a circle, or on a part of it. Angles are in degrees: 0 = right, 90 = down, 180 = left, 270 = up.
    tall squashes the circle into an oval (tall=0.5 is half as high as wide)."""
    steps = max(6, int(abs(end - start) / 8))
    angles = [math.radians(start + (end - start) * step / steps) for step in range(steps + 1)]
    return [(x + radius * math.cos(angle), y + radius * tall * math.sin(angle)) for angle in angles]


def _shape(*points):
    """A closed shape: the line comes back to its first point."""
    return list(points) + [points[0]]


def _box(left, top, right, bottom):
    return _shape((left, top), (right, top), (right, bottom), (left, bottom))


def _curve(start, pull, end):
    """A bent line from start to end. `pull` is the point that pulls the line towards itself."""
    return [((1 - t) ** 2 * start[0] + 2 * (1 - t) * t * pull[0] + t ** 2 * end[0],
             (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * pull[1] + t ** 2 * end[1]) for t in [n / 10 for n in range(11)]]


def _leaf(start, end, fat=0.35):
    """A leaf (or petal) from start to end: two bent lines."""
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    side = (-(end[1] - start[1]) * fat, (end[0] - start[0]) * fat)
    return (_curve(start, (middle[0] + side[0], middle[1] + side[1]), end)
            + _curve(end, (middle[0] - side[0], middle[1] - side[1]), start))


def _bumpy(x, y, wide, high, bumps):
    """A fluffy outline, for clouds and treetops."""
    points = []
    for degree in range(0, 361, 4):
        angle = math.radians(degree)
        grow = 1 + 0.14 * abs(math.sin(bumps * angle / 2))
        points.append((x + wide * grow * math.cos(angle), y + high * grow * math.sin(angle)))
    return points


def _wave(left, y, right, high, waves):
    return [(left + (right - left) * step / (waves * 12), y + high * math.sin(step * math.pi / 6))
            for step in range(waves * 12 + 1)]


def _star(x, y, big, small, points=5):
    corners = []
    for corner in range(points * 2):
        angle = math.radians(270 + corner * 180 / points)
        radius = small if corner % 2 else big
        corners.append((x + radius * math.cos(angle), y + radius * math.sin(angle)))
    return _shape(*corners)


def _polygon(x, y, radius, sides, turn=270):
    """A shape with equal sides: 5 sides is a pentagon, 6 a hexagon. turn says where the first corner points (270 = up)."""
    return _shape(*[(x + radius * math.cos(math.radians(turn + corner * 360 / sides)),
                     y + radius * math.sin(math.radians(turn + corner * 360 / sides))) for corner in range(sides)])


def _spiral(x, y, radius, turns):
    return [(x + radius * step / (turns * 30) * math.cos(step * math.pi / 15),
             y + radius * step / (turns * 30) * math.sin(step * math.pi / 15)) for step in range(turns * 30 + 1)]


def _stripes(left, top, right, bottom, gap=2.0):
    """One long zigzag line that fills a box with stripes."""
    points, y, at_left = [], top, True
    while y <= bottom + 0.01:
        points += [(left, y), (right, y)] if at_left else [(right, y), (left, y)]
        at_left = not at_left
        y += gap
    return points


def _heart():
    points = []
    for degree in range(0, 361, 6):
        t = math.radians(degree)
        points.append((50 + 2.6 * 16 * math.sin(t) ** 3,
                       46 - 2.6 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
    return points


def _apple():
    points = []
    for degree in range(0, 361, 5):
        angle = math.radians(degree)
        dent = 1 - 0.25 * max(0, -math.sin(angle)) ** 6 - 0.08 * max(0, math.sin(angle)) ** 8
        points.append((50 + 30 * dent * math.cos(angle), 58 + 28 * dent * math.sin(angle)))
    return points


def _rays(x, y, near, far, count):
    return [[(x + near * math.cos(math.radians(ray * 360 / count)), y + near * math.sin(math.radians(ray * 360 / count))),
             (x + far * math.cos(math.radians(ray * 360 / count)), y + far * math.sin(math.radians(ray * 360 / count)))]
            for ray in range(count)]


def _window(left, top, right, bottom):
    """A window with a cross in it."""
    return [_box(left, top, right, bottom), [((left + right) / 2, top), ((left + right) / 2, bottom)],
            [(left, (top + bottom) / 2), (right, (top + bottom) / 2)]]


def _in(colour, *lines):
    """Give the same colour to several lines."""
    return [(colour, line) for line in lines]


# ---------------------------------------------------------------- the pictures
# name: (the words you may say for it, its lines). Each line is (colour, points).

DRAWINGS = {
    "circle": ("circle gola gol round ring", _in("blue", _arc(50, 50, 42))),
    "oval": ("oval egg anda", _in("blue", _arc(50, 50, 44, tall=0.62))),
    "square": ("square chaukor varg box dabba", _in("blue", _box(12, 12, 88, 88))),
    "rectangle": ("rectangle aayat", _in("blue", _box(6, 24, 94, 76))),
    "triangle": ("triangle tikon tribhuj", _in("blue", _shape((50, 10), (92, 86), (8, 86)))),
    "diamond": ("diamond heera", _in("blue", _shape((50, 6), (84, 50), (50, 94), (16, 50)),
                                     [(30, 32), (70, 32)], [(30, 32), (50, 94), (70, 32)], [(16, 50), (84, 50)])),
    "pentagon": ("pentagon", _in("blue", _polygon(50, 53, 44, 5))),
    "hexagon": ("hexagon", _in("blue", _polygon(50, 50, 44, 6, turn=0))),
    "star": ("star tara taara sitara", _in("orange", _star(50, 53, 46, 18))),
    "heart": ("heart dil love", _in("red", _heart())),
    "arrow": ("arrow teer", _in("blue", _shape((6, 40), (58, 40), (58, 20), (94, 50), (58, 80), (58, 60), (6, 60)))),
    "house": ("house home ghar makaan makan hut jhopdi", (
        _in("brown", _box(22, 48, 78, 90), [(43, 90), (43, 66), (57, 66), (57, 90)], [(64, 27), (64, 17), (72, 17), (72, 35)])
        + _in("red", _shape((14, 48), (50, 14), (86, 48)))
        + _in("blue", *_window(27, 56, 38, 67), *_window(62, 56, 73, 67))
        + _in("black", _arc(54, 79, 1.2)))),
    "sun": ("sun suraj sooraj surya", (
        _in("orange", _arc(50, 50, 21), *_rays(50, 50, 27, 44, 12))
        + _in("black", _arc(43, 45, 2), _arc(57, 45, 2))
        + _in("red", _arc(50, 50, 11, 25, 155)))),
    "tree": ("tree tray ped pedh per paudha vriksh", (
        _in("brown", [(45, 60), (44, 92)], [(55, 60), (56, 92)], [(36, 92), (64, 92)])
        + _in("green", _bumpy(50, 36, 27, 23, 9))
        + _in("red", _arc(40, 32, 2.5), _arc(58, 28, 2.5), _arc(52, 44, 2.5)))),
    "flower": ("flower phool phul ful gulab rose", (
        _in("pink", *[_arc(50 + 15 * math.cos(math.radians(a)), 34 + 15 * math.sin(math.radians(a)), 8.5) for a in range(0, 360, 45)])
        + _in("orange", _arc(50, 34, 7))
        + _in("green", [(50, 58), (50, 94)], _leaf((50, 80), (70, 66)), _leaf((50, 86), (30, 72))))),
    "smiley": ("smiley smile face chehra emoji happy", (
        _in("orange", _arc(50, 50, 42))
        + _in("black", _arc(36, 40, 4.5, tall=1.3), _arc(64, 40, 4.5, tall=1.3))
        + _in("red", _arc(50, 50, 26, 25, 155)))),
    "car": ("car gaadi gadi motor", (
        _in("red", [(18, 66), (6, 66), (6, 52), (22, 50), (34, 34), (66, 34), (80, 50), (94, 54), (94, 66), (82, 66)],
            [(38, 66), (62, 66)])
        + _in("blue", _shape((37, 38), (48, 38), (48, 50), (28, 50)), _shape((52, 38), (63, 38), (74, 50), (52, 50)))
        + _in("black", _arc(28, 66, 10), _arc(28, 66, 4), _arc(72, 66, 10), _arc(72, 66, 4))
        + _in("orange", _arc(90, 58, 2.2)))),
    "boat": ("boat naav nav ship jahaz jahaaz kashti", (
        _in("brown", _shape((10, 62), (90, 62), (76, 82), (24, 82)), [(48, 62), (48, 10)])
        + _in("red", _shape((52, 14), (52, 56), (84, 56)))
        + _in("orange", _shape((44, 24), (44, 56), (20, 56)))
        + _in("blue", _wave(4, 90, 96, 3, 5)))),
    "fish": ("fish machli machhli", (
        _in("orange", _arc(44, 50, 30, tall=0.6), _shape((72, 50), (92, 34), (92, 66)), [(36, 33), (46, 22), (56, 34)],
            _arc(40, 50, 9, 300, 420))
        + _in("black", _arc(27, 45, 2.5))
        + _in("blue", _arc(8, 30, 3), _arc(13, 18, 2)))),
    "rocket": ("rocket spaceship", (
        _in("blue", _curve((38, 36), (39, 14), (50, 5)) + _curve((50, 5), (61, 14), (62, 36)) + [(62, 70), (38, 70), (38, 36)],
            _arc(50, 38, 6))
        + _in("red", _shape((38, 52), (24, 76), (38, 70)), _shape((62, 52), (76, 76), (62, 70)))
        + _in("orange", [(42, 71), (45, 88), (50, 79), (55, 92), (58, 71)]))),
    "cloud": ("cloud badal baadal", _in("blue", _bumpy(50, 50, 38, 19, 7))),
    "mountain": ("mountain mountains pahad pahaad parvat hill hills", (
        _in("brown", [(4, 86), (32, 28), (46, 54), (66, 16), (96, 86), (4, 86)])
        + _in("blue", [(25, 42), (30, 47), (34, 41), (38, 46)], [(57, 32), (62, 38), (67, 31), (72, 37), (76, 33)]))),
    "kite": ("kite patang", (
        _in("red", _shape((50, 6), (76, 36), (50, 72), (24, 36)), [(50, 6), (50, 72)], [(24, 36), (76, 36)])
        + _in("blue", _curve((50, 72), (62, 82), (48, 88)) + _curve((48, 88), (38, 92), (46, 98)))
        + _in("orange", _shape((58, 80), (63, 77), (62, 84)), _shape((42, 90), (37, 87), (38, 94))))),
    "cat": ("cat billi billee", (
        _in("orange", _arc(50, 57, 28), [(27, 41), (25, 16), (43, 31)], [(73, 41), (75, 16), (57, 31)])
        + _in("green", _arc(39, 51, 4, tall=1.4), _arc(61, 51, 4, tall=1.4))
        + _in("pink", _shape((47, 61), (53, 61), (50, 65)))
        + _in("black", _arc(45.5, 66, 4.5, 0, 180), _arc(54.5, 66, 4.5, 0, 180), [(41, 63), (16, 58)], [(41, 67), (16, 70)],
              [(59, 63), (84, 58)], [(59, 67), (84, 70)]))),
    "moon": ("moon chand chaand chanda", _in("orange", _arc(46, 50, 36, 55.5, 304.5) + _arc(62, 50, 30, 278.4, 81.6))),
    "balloon": ("balloon gubbara gubara", (
        _in("red", _arc(50, 36, 25, tall=1.15), _shape((47, 65), (53, 65), (50, 70)))
        + _in("black", _curve((50, 70), (58, 78), (50, 86)) + _curve((50, 86), (44, 92), (50, 98))))),
    "umbrella": ("umbrella chhata chata chhatri chatri", (
        _in("purple", _arc(50, 48, 40, 180, 360), *[_arc(x, 48, 10, 180, 360) for x in (20, 40, 60, 80)], [(50, 8), (50, 4)])
        + _in("brown", [(50, 38), (50, 84)] + _arc(44, 84, 6, 0, 180)))),
    "apple": ("apple seb", (
        _in("red", _apple())
        + _in("brown", _curve((50, 36), (51, 24), (57, 17)))
        + _in("green", _leaf((53, 26), (74, 18))))),
    "butterfly": ("butterfly titli", (
        _in("purple", _arc(30, 36, 19, tall=0.9), _arc(70, 36, 19, tall=0.9))
        + _in("pink", _arc(35, 66, 13), _arc(65, 66, 13))
        + _in("black", _arc(50, 50, 3, tall=6.5), _curve((49, 32), (44, 20), (38, 15)), _curve((51, 32), (56, 20), (62, 15))))),
    "flag": ("flag jhanda tiranga tricolour tricolor", (
        _in("orange", _stripes(18, 11, 88, 25))
        + _in("green", _stripes(18, 43, 88, 57))
        + _in("indigo", _arc(53, 34, 6), *_rays(53, 34, 0, 6, 12))
        + _in("gray", _box(18, 10, 88, 58))
        + _in("brown", [(14, 6), (14, 96)], [(17, 6), (17, 96)], [(6, 96), (26, 96)]))),
    "robot": ("robot", (
        _in("blue", _box(32, 14, 68, 40), _box(26, 46, 74, 78), [(26, 50), (12, 54), (12, 72)], [(74, 50), (88, 54), (88, 72)],
            _box(34, 78, 44, 95), _box(56, 78, 66, 95), [(46, 40), (46, 46)], [(54, 40), (54, 46)])
        + _in("red", _arc(42, 25, 4), _arc(58, 25, 4), _arc(50, 4.5, 2.5))
        + _in("black", [(42, 34), (58, 34)], [(50, 14), (50, 7)])
        + _in("orange", _box(40, 54, 60, 68), [(44, 61), (56, 61)]))),
    "snowman": ("snowman snow man", (
        _in("blue", _arc(50, 76, 19), _arc(50, 46, 13), _arc(50, 24, 9.5))
        + _in("black", _arc(46.5, 22, 1.2), _arc(53.5, 22, 1.2), _arc(50, 42, 1.2), _arc(50, 49, 1.2), _box(43, 5, 57, 15),
              [(38, 15), (62, 15)])
        + _in("orange", _shape((50, 25), (60, 27.5), (50, 28.5)))
        + _in("brown", [(38, 44), (20, 34)], [(62, 44), (80, 34)]))),
    "ice cream": ("ice cream icecream ice-cream kulfi cone", (
        _in("brown", _shape((33, 50), (67, 50), (50, 95)), [(39, 50), (57, 78)], [(50, 50), (61, 67)], [(61, 50), (43, 78)],
            [(50, 50), (39, 67)])
        + _in("pink", _arc(50, 50, 18, 180, 360))
        + _in("orange", _arc(50, 32, 13, 160, 380))
        + _in("red", _arc(50, 15, 3.5)))),
    "rainbow": ("rainbow indradhanush", [(colour, _arc(50, 72, radius, 180, 360)) for colour, radius in
                                        zip(("red", "orange", "yellow", "green", "sky", "indigo", "purple"), range(46, 17, -4))]),
    "arc reactor": ("arc reactor reactor iron man ironman", (
        _in("sky", _arc(50, 50, 44), _arc(50, 50, 38), _arc(50, 50, 13), *_rays(50, 50, 20, 32, 10))
        + _in("blue", _arc(50, 50, 20), _arc(50, 50, 32), _polygon(50, 51, 9, 3)))),
    "bird": ("bird birds chidiya chidia panchhi pakshi", (
        _in("black", _curve((14, 52), (32, 26), (50, 50)) + _curve((50, 50), (68, 26), (86, 52)),
            _curve((30, 78), (40, 64), (50, 76)) + _curve((50, 76), (60, 64), (70, 78))))),
    "ball": ("ball football gend", (
        _in("black", _arc(50, 50, 42), _polygon(50, 50, 14, 5),
            *[[(50 + 14 * math.cos(math.radians(a)), 50 + 14 * math.sin(math.radians(a))),
               (50 + 42 * math.cos(math.radians(a)), 50 + 42 * math.sin(math.radians(a)))] for a in range(270, 630, 72)]))),
    "cake": ("cake", (
        _in("brown", _box(18, 50, 82, 88), [(10, 88), (90, 88)])
        + _in("pink", _wave(18, 60, 82, 4, 4))
        + _in("red", _box(32, 36, 36, 50), _box(48, 36, 52, 50), _box(64, 36, 68, 50))
        + _in("orange", _leaf((34, 36), (34, 24), 0.5), _leaf((50, 36), (50, 24), 0.5), _leaf((66, 36), (66, 24), 0.5)))),
    "clock": ("clock watch ghadi ghari", (
        _in("blue", _arc(50, 50, 43), *_rays(50, 50, 36, 41, 12))
        + _in("black", [(50, 50), (50, 22)], [(50, 50), (68, 60)], _arc(50, 50, 2)))),
    "cup": ("cup mug pyala", (
        _in("blue", [(24, 36), (28, 86), (64, 86), (68, 36), (24, 36)], _arc(68, 58, 14, 270, 450), [(16, 92), (76, 92)])
        + _in("gray", _curve((38, 28), (31, 20), (39, 10)), _curve((54, 28), (47, 20), (55, 10))))),
    "tv": ("tv television", (
        _in("black", _box(12, 24, 88, 78), [(30, 78), (24, 90)], [(70, 78), (76, 90)], [(50, 24), (36, 8)], [(50, 24), (64, 8)])
        + _in("blue", _box(18, 30, 74, 72))
        + _in("red", _arc(81, 40, 2.5), _arc(81, 52, 2.5)))),
    "crown": ("crown taj taaj mukut", (
        _in("orange", _shape((14, 78), (10, 34), (30, 54), (50, 22), (70, 54), (90, 34), (86, 78)), [(14, 68), (86, 68)])
        + _in("red", _arc(10, 30, 3), _arc(50, 18, 3), _arc(90, 30, 3), _arc(50, 58, 4)))),
    "mushroom": ("mushroom", (
        _in("red", _arc(50, 52, 38, 180, 360) + [(12, 52)], _arc(36, 34, 5), _arc(58, 28, 6), _arc(70, 42, 4))
        + _in("brown", [(40, 52), (37, 90), (63, 90), (60, 52)]))),
    "tent": ("tent tambu camp", (
        _in("orange", _shape((50, 16), (90, 84), (10, 84)), [(50, 42), (40, 84)], [(50, 42), (60, 84)], [(50, 16), (50, 4)])
        + _in("red", _shape((50, 4), (63, 8), (50, 12)))
        + _in("green", [(2, 84), (98, 84)]))),
    "cricket": ("cricket bat balla", (
        _in("brown", [(52, 30), (62, 30), (62, 80)] + _arc(53, 80, 9, 0, 180) + [(44, 80), (44, 30), (52, 30)],
            _box(50, 6, 56, 30), [(14, 44), (14, 90)], [(21, 44), (21, 90)], [(28, 44), (28, 90)], [(13, 44), (29, 44)])
        + _in("red", _arc(82, 78, 9), _curve((75, 73), (82, 80), (89, 73))))),
    "pencil": ("pencil kalam pen", (
        _in("orange", _box(14, 40, 74, 60), [(14, 46.5), (74, 46.5)], [(14, 53.5), (74, 53.5)])
        + _in("brown", _shape((74, 40), (94, 50), (74, 60)))
        + _in("black", _shape((88, 47), (94, 50), (88, 53)))
        + _in("pink", _box(6, 40, 14, 60)))),
    "lollipop": ("lollipop candy toffee", (
        _in("red", _arc(50, 34, 26))
        + _in("pink", _spiral(50, 34, 22, 3))
        + _in("brown", [(50, 60), (50, 97)]))),
    "ghost": ("ghost bhoot bhut", (
        _in("gray", _arc(50, 40, 28, 180, 360) + [(78, 86), (69, 77), (60, 86), (50, 77), (40, 86), (31, 77), (22, 86), (22, 40)])
        + _in("black", _arc(40, 40, 4, tall=1.5), _arc(60, 40, 4, tall=1.5), _arc(50, 58, 5)))),
}

# A whole scene: (picture, left, top, size) in hundredths of the page. Size is measured against the page's height.
# Everything stands on a line of grass that is 93 hundredths down the page.
SCENE = [("mountain", 1, 41, 60), ("mountain", 23, 50, 50), ("house", 49, 53, 44), ("tree", 72, 49, 48),
         ("flower", 44, 76, 18), ("flower", 92, 76, 18), ("sun", 84, 2, 30), ("cloud", 28, 2, 26), ("cloud", 54, 12, 22),
         ("bird", 8, 8, 12), ("bird", 68, 2, 10)]
SCENE_WORDS = "scenery scene scenario landscape drishya nazara village gaon"     # the ears often hear "scenario"


def find(text):
    """Which picture do you mean? Returns its name, "scenery", or None if Jarvis can't draw that."""
    said = " ".join(text.lower().replace("-", " ").split())
    best, best_score = None, 0
    for name, (ways, _) in list(DRAWINGS.items()) + [("scenery", (SCENE_WORDS, None))]:
        for way in ways.split() + [name]:
            for piece in said.split() + [said]:
                score = SequenceMatcher(None, piece, way).ratio()
                if score > best_score:
                    best, best_score = name, score
    return best if best_score >= 0.84 else None


def names():
    return list(DRAWINGS) + ["scenery"]


# ---------------------------------------------------------------- looking at the screen

_user = ctypes.WinDLL("user32")
_gdi = ctypes.WinDLL("gdi32")
_user.GetDC.restype = _gdi.CreateCompatibleDC.restype = wintypes.HDC
_user.GetDC.argtypes = [wintypes.HWND]
_user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
_gdi.CreateCompatibleDC.argtypes = _gdi.DeleteDC.argtypes = [wintypes.HDC]
_gdi.CreateCompatibleBitmap.restype = wintypes.HBITMAP
_gdi.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
_gdi.SelectObject.restype = wintypes.HGDIOBJ
_gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HDC,
                        ctypes.c_int, ctypes.c_int, wintypes.DWORD]
_gdi.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
                           ctypes.c_void_p, wintypes.UINT]


class _Header(ctypes.Structure):
    """Tells Windows how we want the picture: 4 numbers (blue, green, red, nothing) for every dot."""
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG), ("planes", wintypes.WORD),
                ("bits", wintypes.WORD), ("squeeze", wintypes.DWORD), ("bytes", wintypes.DWORD),
                ("x_per_meter", wintypes.LONG), ("y_per_meter", wintypes.LONG), ("used", wintypes.DWORD),
                ("important", wintypes.DWORD)]


def look(left, top, wide, high):
    """A picture of a piece of the screen: picture[row][column] is that dot's (red, green, blue)."""
    screen = _user.GetDC(None)
    memory = _gdi.CreateCompatibleDC(screen)
    bitmap = _gdi.CreateCompatibleBitmap(screen, wide, high)
    before = _gdi.SelectObject(memory, bitmap)
    _gdi.BitBlt(memory, 0, 0, wide, high, screen, left, top, 0x00CC0020)       # copy the dots from the screen
    header = _Header(size=ctypes.sizeof(_Header), width=wide, height=-high, planes=1, bits=32)
    dots = ctypes.create_string_buffer(wide * high * 4)
    _gdi.GetDIBits(memory, bitmap, 0, high, dots, ctypes.byref(header), 0)
    _gdi.SelectObject(memory, before)
    _gdi.DeleteObject(bitmap)
    _gdi.DeleteDC(memory)
    _user.ReleaseDC(None, screen)
    return np.frombuffer(dots, dtype=np.uint8).reshape(high, wide, 4)[:, :, 2::-1]


def _longest_run(flags):
    """The longest unbroken run of True in a list: (first place, last place), or None."""
    best, start = None, None
    for place, flag in enumerate(list(flags) + [False]):
        if flag and start is None:
            start = place
        elif not flag and start is not None:
            if best is None or place - start > best[1] - best[0] + 1:
                best = (start, place - 1)
            start = None
    return best


# Paint's colour buttons: the exact (red, green, blue) of each, and its place in the two rows.
_PAINTS = {"black": (0, 0, 0), "gray": (127, 127, 127), "darkred": (136, 0, 21), "red": (237, 28, 36),
           "orange": (255, 127, 39), "yellow": (255, 242, 0), "green": (34, 177, 76), "sky": (0, 162, 232),
           "indigo": (63, 72, 204), "purple": (163, 73, 164),
           "white": (255, 255, 255), "silver": (195, 195, 195), "brown": (185, 122, 87), "pink": (255, 174, 201),
           "gold": (255, 201, 14), "cream": (239, 228, 176), "lime": (181, 230, 29), "lightblue": (153, 217, 234),
           "blue": (112, 146, 190), "lavender": (200, 191, 231)}
_OTHER_NAMES = {"blue": "indigo"}      # the picture says "blue": use Paint's strong blue, not its pale one


def _page(picture):
    """Find the white page in a picture of the Paint window: (left, top, right, bottom), or None."""
    white = (picture == 255).all(axis=2)
    rows = _longest_run(white.sum(axis=1) > picture.shape[1] * 0.4)
    if not rows or rows[1] - rows[0] < 200:
        return None
    columns = _longest_run(white[rows[0]:rows[1] + 1].sum(axis=0) > (rows[1] - rows[0]) * 0.4)
    if not columns or columns[1] - columns[0] < 300:
        return None
    return columns[0], rows[0], columns[1], rows[1]


def _palette(picture, above):
    """Find the colour buttons above the page: colour name -> (x, y) in the picture."""
    found = {}
    top = picture[:above]
    for name, colour in _PAINTS.items():
        if name in ("black", "white"):
            continue                             # those two colours are everywhere in the window
        rows, columns = np.nonzero((top == colour).all(axis=2))
        if len(columns) < 40:
            continue
        # The big "colour in use" circle may have this colour too: take the dots furthest to the right.
        right_most = columns > columns.max() - 30
        if 40 <= right_most.sum() <= 600:
            found[name] = (float(columns[right_most].mean()), float(rows[right_most].mean()))
    # Black and white sit at the start of the two rows: work out their places from their neighbours.
    for missing, first, second in (("black", "gray", "darkred"), ("white", "silver", "brown")):
        if first in found and second in found:
            step = found[second][0] - found[first][0]
            found[missing] = (found[first][0] - step, found[first][1])
    return found


# ---------------------------------------------------------------- drawing in Paint

THICK = 5      # how thick Jarvis's brush is (Paint's "Size" slider)

# What Jarvis remembers about the Paint window he draws in: which window, which place on the page is free next,
# where the colour buttons are, and where the brush button is.
_paper = {"window": None, "next": 0, "buttons": {}, "brush": None}

# Jarvis's colour names -> the names Paint gives its colour buttons.
_BUTTON_NAMES = {"black": "Black", "gray": "Gray", "darkred": "Dark red", "red": "Red", "orange": "Orange",
                 "yellow": "Yellow", "green": "Green", "sky": "Turquoise", "indigo": "Indigo", "purple": "Purple",
                 "white": "White", "silver": "Light gray", "brown": "Brown", "pink": "Rose", "gold": "Gold",
                 "cream": "Light yellow", "lime": "Lime", "lightblue": "Light turquoise", "blue": "Blue-gray",
                 "lavender": "Lavender"}


def _paint():
    """Find Paint's window, or start Paint. Returns (window, did Jarvis start it?)."""
    windows = hands.windows_titled("Paint")
    if windows:
        return windows[0], False
    try:
        os.startfile("mspaint.exe")
    except OSError:
        return None, False
    for _ in range(30):
        time.sleep(0.5)
        windows = hands.windows_titled("Paint")
        if windows:
            time.sleep(2)                        # Paint needs a moment before it listens to the mouse
            return windows[0], True
    return None, False


def _pick_brush():
    """Click Paint's brush button (its top part: the bottom part opens a menu)."""
    if _paper["brush"]:
        fingers.click(*_paper["brush"])
        time.sleep(0.4)
    return bool(_paper["brush"])


def _study(window):
    """Ask Windows where Paint's buttons are, pick the brush and set its thickness. (Once for every Paint window.)"""
    things = fingers.named_things(window)
    places = {(name, kind): (left, top, wide, high) for name, kind, left, top, wide, high in things}
    buttons = {}
    for colour, name in _BUTTON_NAMES.items():
        if (name, "ListItem") in places:
            left, top, wide, high = places[(name, "ListItem")]
            buttons[colour] = (left + wide // 2, top + high // 2)
    brush = None
    if ("Brushes", "RadioButton") in places:
        left, top, wide, high = places[("Brushes", "RadioButton")]
        brush = (left + wide // 2, top + high // 3)
    _paper.update(window=window, next=0, buttons=buttons, brush=brush)
    tool = next((name for name, kind in places if kind == "Group" and name.startswith("Using ")), "")
    if "Brush" not in tool:
        _pick_brush()
    if things:
        fingers.set_slider(window, "Size", THICK)


def _ready():
    """Bring Paint to the front and look at it. Returns (window, page, colour buttons) or None."""
    window, fresh = _paint()
    if not window:
        return None
    fingers.show(window, "maximize")
    if not fingers.focus(window):
        return None
    time.sleep(0.5)
    if fresh or _paper["window"] != window:
        _study(window)
        if not fingers.focus(window):
            return None
    left, top, right, bottom = fingers.place_of(window)
    wide, high = fingers._screen_size()
    left, top, right, bottom = max(left, 0), max(top, 0), min(right, wide), min(bottom, high)
    picture = look(left, top, right - left, bottom - top)
    page = _page(picture)
    buttons = _paper["buttons"]
    if page:
        if not buttons:                          # Windows gave no names (another language?): find the colours by eye
            buttons = {name: (left + x, top + y) for name, (x, y) in _palette(picture, page[1]).items()}
        # Stay away from the edges (Paint has two sliders floating on the left side of the page).
        page = (left + page[0] + 90, top + page[1] + 20, left + page[2] - 25, top + page[3] - 20)
    else:                                        # no white page found (maybe a photo is open): guess where it is
        page = (left + 100, top + 200, right - 40, bottom - 70)
    return window, page, buttons


def _run(lines, window, buttons):
    """Draw lines that are already in screen dots. Returns True if all of them were drawn."""
    colour_now = None
    for colour, points in lines:
        colour = _OTHER_NAMES.get(colour, colour)
        if colour != colour_now and colour in buttons:
            if fingers.front() != window:
                return False
            fingers.click(*buttons[colour])
            colour_now = colour
        if not fingers.drag(points, window):
            return False
    return True


def _placed(name, left, top, size):
    """The lines of a picture, moved and stretched to their place on the screen."""
    return [(colour, [(left + x * size / 100, top + y * size / 100) for x, y in points])
            for colour, points in DRAWINGS[name][1]]


def _painted(page):
    """How many dots of the page are not white? (To check that the brush really leaves paint.)"""
    left, top, right, bottom = [int(value) for value in page]
    picture = look(left, top, right - left, bottom - top)
    return int((picture != 255).any(axis=2).sum())


def _wipe():
    """Wipe the page clean: select everything and press Delete. Paint then holds the "select" tool, so pick the brush again."""
    fingers.press("ctrl", "a")
    time.sleep(0.2)
    fingers.press("delete")
    time.sleep(0.2)
    fingers.press("esc")
    time.sleep(0.2)
    _paper["next"] = 0
    if not _pick_brush():
        _paper["window"] = None                  # the brush button is unknown: study Paint again next time


def clear():
    """Wipe the page clean, when you ask for it."""
    windows = hands.windows_titled("Paint")
    if not windows or not fingers.focus(windows[0]):
        return "Paint is not open.", "Paint तो खुला ही नहीं है।"
    if _paper["window"] != windows[0]:
        _study(windows[0])
        fingers.focus(windows[0])
    _wipe()
    return "The page is clean again.", "Page साफ़ कर दिया।"


def draw(name):
    """Draw one of the pictures (or the whole scenery) in Paint. Returns the two sentences for Jarvis to say."""
    ready = _ready()
    if ready is None:
        return "Sorry, I could not get Paint ready.", "माफ़ कीजिए, Paint तैयार नहीं हो पाया।"
    window, page, buttons = ready
    left, top, right, bottom = page
    mouse_before = wintypes.POINT()
    _user.GetCursorPos(ctypes.byref(mouse_before))

    if name == "scenery":
        if _paper["next"]:                       # the page already has pictures: start with a clean one
            _wipe()
        lines = []
        for part, x, y, size in SCENE:
            lines += _placed(part, left + (right - left) * x / 100, top + (bottom - top) * y / 100,
                             (bottom - top) * size / 100)
        ground = top + (bottom - top) * 0.93
        lines.append(("green", [(left, ground), (right, ground)]))
        _paper["next"] = 6                       # the page is full now
    else:
        if _paper["next"] >= 6:                  # six pictures fit on a page; then start a clean one
            _wipe()
        cell_wide, cell_high = (right - left) / 3, (bottom - top) / 2
        size = min(cell_wide, cell_high) * 0.88
        column, row = _paper["next"] % 3, _paper["next"] // 3
        lines = _placed(name, left + column * cell_wide + (cell_wide - size) / 2,
                        top + row * cell_high + (cell_high - size) / 2, size)
        _paper["next"] += 1

    # Draw the first line and check that it really left paint. If not, another tool
    # than the brush is chosen in Paint: pick the brush, and try that line once more.
    for attempt in range(2):
        before = _painted(page)
        finished = _run(lines[:1], window, buttons)
        time.sleep(0.15)
        if not finished or _painted(page) - before >= 20:
            break
        fingers.press("esc")
        if attempt == 1 or not _pick_brush():
            _paper["next"] = max(0, _paper["next"] - 1)
            return ("My brush is not drawing. Please click the brush in Paint once, and ask me again.",
                    "मेरा brush चल नहीं रहा। Paint में एक बार brush पर click कीजिए, और फिर से बोलिए।")
    finished = finished and _run(lines[1:], window, buttons)
    if "black" in buttons and fingers.front() == window:
        fingers.click(*buttons["black"])         # leave the colour on black, like it was
    fingers.move_to(mouse_before.x, mouse_before.y)
    if not finished:
        return ("I stopped drawing, because another window came in front.",
                "मैंने drawing रोक दी, क्योंकि बीच में दूसरी window आ गई।")
    if name == "scenery":
        return "Here is your scenery. I hope you like it!", "लीजिए, आपकी scenery तैयार है। उम्मीद है पसंद आएगी!"
    return f"Here is your {name}.", f"लीजिए, आपका {name} तैयार है।"
