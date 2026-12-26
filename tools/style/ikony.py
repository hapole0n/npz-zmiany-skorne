"""Original pixel icons, drawn by code at 32x32 and 16x16. No system icons are copied."""
from __future__ import annotations

import random
from functools import lru_cache

from PIL import Image, ImageDraw

K = (0, 0, 0, 255)
W = (255, 255, 255, 255)
G = (192, 192, 192, 255)
D = (128, 128, 128, 255)
N = (0, 0, 128, 255)
B = (16, 82, 206, 255)
C = (96, 200, 255, 255)
R = (208, 32, 32, 255)
Y = (255, 214, 64, 255)
O = (242, 150, 40, 255)
E = (46, 200, 96, 255)
CR = (196, 118, 34, 255)
CRD = (132, 72, 20, 255)
GO = (242, 188, 84, 255)
ON = (255, 244, 214, 255)


def _new(s):
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    return im, d


def cebularz(s):
    """The Lublin onion flatbread: golden crust, onion and poppy seeds."""
    im, d = _new(s)
    if s == 16:
        d.ellipse([0, 1, 15, 14], fill=CRD)
        d.ellipse([1, 2, 14, 13], fill=CR)
        d.ellipse([3, 4, 12, 11], fill=GO)
        d.point([(5, 6), (6, 6), (9, 5), (10, 8), (7, 9), (8, 9), (4, 8)], fill=ON)
        d.point([(7, 7), (10, 6), (6, 9), (9, 9), (5, 7), (8, 5)], fill=K)
        d.point([(3, 4), (4, 3), (5, 3)], fill=GO)
        return im
    d.ellipse([1, 3, 30, 28], fill=CRD)
    d.ellipse([1, 2, 30, 26], fill=CR)
    d.arc([3, 3, 28, 24], 170, 280, fill=GO)
    d.arc([4, 4, 27, 23], 180, 270, fill=GO)
    d.ellipse([6, 6, 25, 21], fill=GO)
    d.arc([6, 6, 25, 21], 0, 360, fill=CR)
    for x, y in [(10, 9), (17, 8), (21, 12), (13, 13), (18, 16), (10, 16), (14, 18), (8, 13)]:
        d.line([(x, y), (x + 2, y), (x + 3, y + 1)], fill=ON)
        d.point((x + 1, y + 1), fill=ON)
    rnd = random.Random(7)
    for _ in range(26):
        x, y = rnd.randint(8, 23), rnd.randint(8, 19)
        if im.getpixel((x, y))[:3] == GO[:3]:
            d.point((x, y), fill=(58, 44, 60, 255))
    return im


def kropka(s):
    im, d = _new(s)
    if s == 16:
        d.ellipse([1, 1, 10, 10], fill=C, outline=K)
        d.rectangle([5, 5, 6, 6], fill=R)
        d.line([(10, 10), (14, 14)], fill=K, width=2)
        return im
    d.line([(6, 25), (13, 14), (24, 6)], fill=D)
    d.line([(13, 14), (25, 24)], fill=D)
    for x, y in [(6, 25), (24, 6), (25, 24)]:
        d.rectangle([x - 2, y - 2, x + 2, y + 2], fill=W, outline=K)
    d.ellipse([4, 4, 21, 21], fill=C, outline=K)
    d.ellipse([5, 5, 20, 20], outline=W)
    d.ellipse([10, 10, 15, 15], fill=R)
    d.line([(20, 20), (28, 28)], fill=K, width=4)
    d.line([(21, 20), (28, 27)], fill=O, width=1)
    return im


def bcm(s):
    im, d = _new(s)
    if s == 16:
        d.polygon([(3, 7), (5, 3), (10, 3), (12, 7)], fill=C, outline=K)
        d.rectangle([1, 7, 14, 11], fill=R, outline=K)
        d.rectangle([2, 8, 3, 9], fill=Y)
        d.rectangle([12, 8, 13, 9], fill=Y)
        d.rectangle([3, 12, 5, 13], fill=K)
        d.rectangle([10, 12, 12, 13], fill=K)
        return im
    d.polygon([(7, 14), (10, 6), (21, 6), (24, 14)], fill=C, outline=K)
    d.line([(11, 8), (9, 13)], fill=W)
    d.rectangle([3, 14, 28, 23], fill=R, outline=K)
    d.line([(4, 15), (27, 15)], fill=(255, 120, 120, 255))
    d.rectangle([5, 17, 8, 20], fill=Y, outline=K)
    d.rectangle([23, 17, 26, 20], fill=Y, outline=K)
    d.rectangle([11, 18, 20, 21], fill=D, outline=K)
    d.line([(11, 20), (20, 20)], fill=K)
    d.rectangle([5, 24, 9, 27], fill=K)
    d.rectangle([22, 24, 26, 27], fill=K)
    d.line([(0, 16), (2, 18), (0, 20)], fill=O)
    d.line([(31, 16), (29, 18), (31, 20)], fill=O)
    return im


def robot(s):
    im, d = _new(s)
    if s == 16:
        d.rectangle([2, 12, 8, 14], fill=D, outline=K)
        d.line([(5, 11), (5, 5)], fill=K, width=3)
        d.line([(5, 11), (5, 5)], fill=G, width=1)
        d.line([(5, 5), (12, 5)], fill=K, width=3)
        d.line([(5, 5), (12, 5)], fill=(180, 220, 30, 255), width=1)
        d.line([(11, 7), (11, 10)], fill=K)
        d.line([(14, 7), (14, 10)], fill=K)
        d.point([(5, 5), (12, 5)], fill=R)
        return im
    lime = (190, 226, 40, 255)
    d.rectangle([3, 25, 17, 29], fill=D, outline=K)
    d.line([(10, 24), (7, 13)], fill=K, width=6)
    d.line([(10, 24), (7, 13)], fill=G, width=4)
    d.line([(7, 12), (21, 6)], fill=K, width=6)
    d.line([(7, 12), (21, 6)], fill=lime, width=4)
    d.line([(22, 7), (24, 13)], fill=K, width=5)
    d.line([(22, 7), (24, 13)], fill=G, width=3)
    for x, y in [(7, 13), (21, 7), (10, 24)]:
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=W, outline=K)
        d.point((x, y), fill=K)
    d.line([(21, 16), (28, 14)], fill=K, width=2)
    d.line([(21, 16), (22, 21)], fill=K, width=2)
    d.line([(28, 14), (29, 20)], fill=K, width=2)
    d.rectangle([23, 24, 28, 29], fill=B, outline=K)
    return im


def key(s):
    im, d = _new(s)
    if s == 16:
        d.rectangle([3, 3, 12, 12], fill=(40, 48, 56, 255), outline=K)
        for i in (4, 7, 10):
            d.point([(1, i), (2, i), (13, i), (14, i), (i, 1), (i, 2), (i, 13), (i, 14)], fill=D)
        d.ellipse([5, 5, 8, 8], outline=Y)
        d.line([(8, 8), (11, 11)], fill=Y)
        d.point([(11, 9), (9, 11)], fill=Y)
        return im
    d.rectangle([5, 5, 26, 26], fill=(40, 48, 56, 255), outline=K)
    d.line([(6, 6), (25, 6)], fill=D)
    for i in range(7, 26, 4):
        for a, b in (((1, i), (4, i)), ((27, i), (30, i)), ((i, 1), (i, 4)), ((i, 27), (i, 30))):
            d.line([a, b], fill=G)
            d.point(b, fill=K)
    d.ellipse([9, 9, 16, 16], outline=Y, width=2)
    d.line([(15, 15), (22, 22)], fill=Y, width=2)
    d.line([(22, 18), (19, 21)], fill=Y, width=1)
    d.line([(20, 16), (17, 19)], fill=Y, width=1)
    return im


def radar(s):
    im, d = _new(s)
    dark, g = (4, 40, 32, 255), E
    if s == 16:
        d.ellipse([0, 0, 15, 15], fill=dark, outline=K)
        d.ellipse([3, 3, 12, 12], outline=(20, 110, 70, 255))
        d.line([(7, 7), (13, 3)], fill=g)
        d.point([(5, 10), (10, 9), (4, 5)], fill=R)
        return im
    d.ellipse([1, 1, 30, 30], fill=dark, outline=K)
    d.pieslice([2, 2, 29, 29], 300, 335, fill=(16, 110, 64, 255))
    for r in (5, 10):
        d.ellipse([15 - r, 15 - r, 16 + r, 16 + r], outline=(20, 110, 70, 255))
    d.line([(16, 2), (16, 29)], fill=(20, 110, 70, 255))
    d.line([(2, 16), (29, 16)], fill=(20, 110, 70, 255))
    d.line([(16, 16), (28, 9)], fill=g)
    for x, y in [(9, 21), (22, 20), (10, 9)]:
        d.rectangle([x, y, x + 1, y + 1], fill=R)
    return im


def scope(s):
    im, d = _new(s)
    if s == 16:
        d.rectangle([0, 2, 15, 13], fill=G, outline=K)
        d.rectangle([2, 4, 10, 11], fill=(4, 40, 32, 255), outline=K)
        d.line([(3, 9), (4, 9), (4, 6), (6, 6), (6, 9), (8, 9), (8, 6), (9, 6)], fill=E)
        d.rectangle([12, 5, 13, 6], fill=Y)
        d.rectangle([12, 9, 13, 10], fill=R)
        return im
    d.rectangle([1, 5, 30, 26], fill=G, outline=K)
    d.line([(2, 6), (29, 6)], fill=W)
    d.rectangle([4, 9, 21, 22], fill=(4, 40, 32, 255), outline=K)
    d.line([(5, 19), (7, 19), (7, 12), (10, 12), (10, 19), (13, 19), (13, 12), (15, 12), (15, 19), (18, 19), (18, 12), (20, 12)], fill=E)
    d.ellipse([24, 9, 28, 13], fill=Y, outline=K)
    d.ellipse([24, 16, 28, 20], fill=R, outline=K)
    d.rectangle([5, 27, 8, 28], fill=K)
    d.rectangle([23, 27, 26, 28], fill=K)
    return im


def hare(s):
    im, d = _new(s)
    b1, b2 = (70, 130, 220, 255), (150, 196, 250, 255)
    if s == 16:
        d.rectangle([4, 0, 5, 6], fill=b1)
        d.rectangle([9, 0, 10, 6], fill=b1)
        d.ellipse([2, 5, 12, 14], fill=b1)
        d.ellipse([4, 9, 10, 14], fill=b2)
        d.point([(5, 8), (9, 8)], fill=K)
        d.point((7, 10), fill=(230, 100, 130, 255))
        return im
    for x in (9, 18):
        d.rounded_rectangle([x, 1, x + 4, 15], 2, fill=b1, outline=K)
        d.line([(x + 2, 4), (x + 2, 12)], fill=(240, 150, 170, 255))
    d.ellipse([5, 11, 26, 29], fill=b1, outline=K)
    d.ellipse([9, 19, 22, 28], fill=b2)
    d.rectangle([10, 17, 11, 19], fill=K)
    d.rectangle([20, 17, 21, 19], fill=K)
    d.point([(10, 17), (20, 17)], fill=W)
    d.rectangle([15, 21, 16, 22], fill=(230, 90, 120, 255))
    d.rectangle([14, 25, 17, 27], fill=W, outline=K)
    return im


def camera(s):
    im, d = _new(s)
    if s == 16:
        d.polygon([(1, 5), (11, 2), (13, 7), (3, 10)], fill=G, outline=K)
        d.rectangle([12, 3, 14, 7], fill=B, outline=K)
        d.line([(6, 10), (6, 14), (1, 14)], fill=K)
        d.point((10, 4), fill=R)
        return im
    d.polygon([(2, 10), (22, 4), (26, 14), (6, 20)], fill=G, outline=K)
    d.line([(3, 11), (22, 5)], fill=W)
    d.polygon([(22, 4), (28, 4), (30, 14), (26, 14)], fill=(40, 48, 60, 255), outline=K)
    d.ellipse([24, 7, 28, 12], fill=B)
    d.rectangle([17, 8, 18, 9], fill=R)
    d.line([(12, 19), (12, 26)], fill=K, width=3)
    d.rectangle([4, 25, 18, 28], fill=D, outline=K)
    return im


def chart(s):
    im, d = _new(s)
    if s == 16:
        d.rectangle([1, 1, 14, 14], fill=W, outline=K)
        d.line([(3, 11), (6, 8), (8, 9), (12, 4)], fill=R)
        d.line([(3, 12), (12, 12)], fill=N)
        return im
    d.rectangle([2, 2, 29, 29], fill=W, outline=K)
    d.line([(6, 25), (6, 6)], fill=K)
    d.line([(6, 25), (26, 25)], fill=K)
    for x, y, c in [(10, 20, B), (13, 18, B), (12, 22, B), (20, 10, R), (23, 12, R), (21, 14, R), (16, 15, B), (18, 9, R)]:
        d.rectangle([x, y, x + 1, y + 1], fill=c)
    d.line([(8, 8), (25, 22)], fill=E)
    return im


def camera_photo(s):
    im, d = _new(s)
    d.rectangle([1, 4, s - 2, s - 4], fill=W, outline=K)
    d.rectangle([3, 6, s - 4, s - 7], fill=C)
    d.polygon([(3, s - 7), (s // 2 - 2, s // 2), (s - 4, s - 7)], fill=E)
    d.rectangle([s - 10, 8, s - 7, 11], fill=Y)
    return im


def lock(s):
    im, d = _new(s)
    if s == 16:
        d.arc([4, 0, 11, 10], 180, 360, fill=D, width=2)
        d.rectangle([2, 6, 13, 14], fill=Y, outline=K)
        d.rectangle([7, 9, 8, 11], fill=K)
        return im
    d.arc([8, 2, 23, 22], 180, 360, fill=K, width=5)
    d.arc([9, 3, 22, 22], 180, 360, fill=G, width=3)
    d.rectangle([5, 13, 26, 28], fill=Y, outline=K)
    d.line([(6, 14), (25, 14)], fill=(255, 240, 160, 255))
    d.ellipse([13, 17, 18, 22], fill=K)
    d.rectangle([15, 20, 16, 25], fill=K)
    return im


def term(s):
    im, d = _new(s)
    if s == 16:
        d.rectangle([0, 1, 15, 14], fill=K, outline=D)
        d.line([(3, 5), (5, 7), (3, 9)], fill=W)
        d.line([(7, 10), (11, 10)], fill=W)
        return im
    d.rectangle([1, 3, 30, 28], fill=K, outline=D)
    d.rectangle([2, 4, 29, 7], fill=N)
    d.line([(6, 12), (10, 16), (6, 20)], fill=W, width=2)
    d.line([(13, 21), (21, 21)], fill=W, width=2)
    return im


ICONS = {f.__name__: f for f in (cebularz, kropka, bcm, robot, key, radar, scope, hare, camera, chart, camera_photo, lock, term)}


@lru_cache(None)
def icon(name: str, size: int = 32) -> Image.Image:
    if name not in ICONS:
        from ikony2 import icon2
        return icon2(name, size)
    return ICONS[name](size)
