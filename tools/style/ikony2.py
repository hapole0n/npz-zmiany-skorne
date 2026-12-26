"""More original pixel icons in the same hand as ikony.py: folders, papers and one icon for every repository."""
from __future__ import annotations

import math
import random
from collections import Counter
from functools import lru_cache

from PIL import Image, ImageDraw

from ikony import B, C, CR, CRD, D, E, G, GO, K, N, O, R, W, Y

LG = (223, 223, 223, 255)
DK = (40, 48, 56, 255)
SK = (236, 188, 150, 255)
SKD = (200, 146, 110, 255)
BR = (112, 62, 38, 255)
BRD = (70, 36, 26, 255)
GD = (24, 120, 60, 255)
TE = (0, 128, 128, 255)
P = (170, 90, 210, 255)


def _new():
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    return im, d


def folder():
    im, d = _new()
    d.polygon([(2, 8), (4, 6), (12, 6), (14, 8), (28, 8), (28, 26), (2, 26)], fill=(222, 178, 60, 255), outline=K)
    d.rectangle([2, 11, 28, 26], fill=Y, outline=K)
    d.line([(3, 12), (27, 12)], fill=(255, 240, 170, 255))
    d.line([(3, 12), (3, 25)], fill=(255, 240, 170, 255))
    d.line([(4, 27), (30, 27), (30, 10)], fill=D)
    return im


def notepad():
    im, d = _new()
    d.rectangle([6, 4, 26, 29], fill=W, outline=K)
    d.line([(27, 6), (27, 30), (8, 30)], fill=D)
    d.rectangle([7, 5, 25, 7], fill=(80, 150, 230, 255))
    for x in range(8, 26, 3):
        d.line([(x, 2), (x, 6)], fill=K)
        d.point((x, 2), fill=W)
    for y in range(11, 28, 3):
        d.line([(9, y), (23 if y % 2 else 19, y)], fill=(120, 140, 170, 255))
    return im


def player():
    im, d = _new()
    d.rectangle([2, 5, 29, 26], fill=DK, outline=K)
    for x in range(4, 28, 4):
        d.rectangle([x, 7, x + 1, 8], fill=W)
        d.rectangle([x, 23, x + 1, 24], fill=W)
    d.rectangle([4, 11, 27, 20], fill=C)
    d.polygon([(13, 12), (13, 19), (19, 15), (19, 16)], fill=W, outline=K)
    return im


def mail():
    im, d = _new()
    d.rectangle([2, 7, 29, 25], fill=W, outline=K)
    d.line([(3, 8), (15, 18), (16, 18), (28, 8)], fill=K)
    d.line([(3, 24), (11, 16)], fill=D)
    d.line([(28, 24), (20, 16)], fill=D)
    d.rectangle([23, 9, 27, 13], fill=R)
    d.line([(4, 26), (30, 26), (30, 9)], fill=D)
    return im


def globe():
    im, d = _new()
    d.ellipse([3, 3, 28, 28], fill=(48, 120, 220, 255), outline=K)
    d.polygon([(9, 7), (15, 6), (17, 10), (13, 14), (10, 13), (7, 15), (6, 11)], fill=E)
    d.polygon([(18, 13), (25, 12), (26, 18), (21, 25), (18, 20)], fill=E)
    d.arc([9, 3, 22, 28], 0, 360, fill=(150, 200, 255, 255))
    d.line([(4, 16), (27, 16)], fill=(150, 200, 255, 255))
    d.arc([3, 3, 28, 28], 0, 360, fill=K)
    return im


def computer():
    im, d = _new()
    d.rectangle([4, 3, 27, 20], fill=G, outline=K)
    d.line([(5, 4), (26, 4)], fill=W)
    d.rectangle([7, 6, 24, 17], fill=TE, outline=K)
    d.rectangle([9, 8, 13, 9], fill=W)
    d.rectangle([9, 11, 17, 11], fill=C)
    d.rectangle([2, 22, 29, 28], fill=G, outline=K)
    d.line([(3, 23), (28, 23)], fill=W)
    d.rectangle([19, 25, 26, 25], fill=K)
    d.point((5, 26), fill=E)
    return im


def info():
    im, d = _new()
    d.ellipse([3, 2, 28, 25], fill=W, outline=K)
    d.polygon([(17, 23), (24, 30), (23, 22)], fill=W)
    d.line([(17, 25), (24, 30), (23, 23)], fill=K)
    d.rectangle([14, 6, 17, 9], fill=N)
    d.rectangle([14, 11, 17, 20], fill=N)
    d.line([(13, 11), (14, 11)], fill=N)
    d.line([(12, 20), (19, 20)], fill=N)
    return im


def joystick():
    im, d = _new()
    d.rectangle([4, 20, 27, 28], fill=D, outline=K)
    d.line([(5, 21), (26, 21)], fill=G)
    d.line([(14, 20), (16, 8)], fill=K, width=4)
    d.line([(14, 20), (16, 8)], fill=G, width=2)
    d.ellipse([12, 2, 20, 10], fill=R, outline=K)
    d.point([(14, 4), (15, 4), (14, 5)], fill=W)
    d.ellipse([21, 22, 25, 25], fill=Y, outline=K)
    return im


def skin():
    im, d = _new()
    d.rectangle([3, 3, 25, 25], fill=SK, outline=K)
    rnd = random.Random(3)
    for _ in range(16):
        d.point((rnd.randint(5, 23), rnd.randint(5, 23)), fill=SKD)
    d.polygon([(9, 10), (14, 8), (19, 10), (20, 15), (17, 20), (11, 19), (8, 15)], fill=BR)
    d.polygon([(12, 11), (16, 11), (17, 15), (14, 17), (11, 14)], fill=BRD)
    d.ellipse([14, 14, 27, 27], outline=K)
    d.ellipse([15, 15, 26, 26], outline=C)
    d.line([(26, 26), (30, 30)], fill=K, width=3)
    return im


def sun():
    im, d = _new()
    for a in range(0, 360, 30):
        x, y = 15.5 + 14.5 * math.cos(math.radians(a)), 15.5 + 14.5 * math.sin(math.radians(a))
        d.line([(15.5 + 10 * math.cos(math.radians(a)), 15.5 + 10 * math.sin(math.radians(a))), (x, y)], fill=O)
    d.ellipse([5, 5, 26, 26], fill=O, outline=(150, 70, 10, 255))
    d.ellipse([7, 7, 23, 23], fill=(255, 200, 60, 255))
    for x, y, r in [(11, 13, 2), (18, 17, 1), (20, 11, 1), (13, 20, 1)]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=BRD)
    return im


def ball():
    im, d = _new()
    d.ellipse([3, 3, 28, 28], fill=W, outline=K)
    d.polygon([(15, 10), (20, 14), (18, 20), (12, 20), (10, 14)], fill=K)
    for pts in ([(12, 4), (18, 4), (15, 7)], [(27, 12), (27, 18), (24, 15)], [(22, 25), (18, 27), (20, 23)],
                [(9, 25), (12, 27), (11, 23)], [(4, 12), (4, 18), (7, 15)]):
        d.polygon(pts, fill=K)
    for a, b in (((15, 7), (15, 10)), ((24, 15), (20, 14)), ((20, 23), (18, 20)), ((11, 23), (12, 20)), ((7, 15), (10, 14))):
        d.line([a, b], fill=K)
    return im


def avr():
    im, d = _new()
    d.rectangle([2, 7, 29, 24], fill=(28, 92, 60, 255), outline=K)
    for x0 in (5, 17):
        d.rectangle([x0, 9, x0 + 9, 22], fill=K)
        x1, m = x0 + 7, 15
        seg = [((x0 + 2, 10), (x1, 10)), ((x1, 11), (x1, m)), ((x1, m + 1), (x1, 21)), ((x0 + 2, 21), (x1, 21)),
               ((x0 + 2, m + 1), (x0 + 2, 21)), ((x0 + 2, 11), (x0 + 2, m)), ((x0 + 3, m), (x1 - 1, m))]
        on = (1, 2, 5, 6) if x0 == 5 else (0, 1, 3, 4, 6)
        for i, s in enumerate(seg):
            d.line(s, fill=(255, 60, 40, 255) if i in on else (70, 20, 20, 255))
    for x in range(4, 29, 4):
        d.line([(x, 4), (x, 6)], fill=G)
        d.line([(x, 25), (x, 27)], fill=G)
    return im


def house():
    im, d = _new()
    d.rectangle([5, 13, 26, 28], fill=LG, outline=K)
    d.polygon([(2, 14), (15, 3), (16, 3), (29, 14)], fill=R, outline=K)
    d.rectangle([8, 17, 13, 22], fill=Y, outline=K)
    d.rectangle([18, 18, 23, 28], fill=CR, outline=K)
    d.point((21, 23), fill=K)
    d.arc([18, 1, 30, 13], 270, 360, fill=B)
    d.arc([21, 4, 27, 10], 270, 360, fill=B)
    return im


def texture():
    im, d = _new()
    d.rectangle([2, 2, 29, 29], fill=G, outline=K)
    rnd = random.Random(5)
    for y in range(3, 16):
        for x in range(3, 16):
            d.point((x, y), fill=(CR if (x + y) % 4 < 2 else GO))
    for y in range(3, 16):
        for x in range(16, 29):
            v = rnd.choice((90, 120, 150, 190))
            d.point((x, y), fill=(v, v, v, 255))
    for y in range(16, 29):
        for x in range(3, 16):
            d.point((x, y), fill=(60, 110, 190, 255) if (x // 3 + y // 3) % 2 else (190, 214, 245, 255))
    for y in range(16, 29):
        for x in range(16, 29):
            d.point((x, y), fill=(196, 60, 50, 255) if y % 4 else (240, 220, 200, 255))
            if y % 4 and (x + (y // 4 % 2) * 3) % 6 == 0:
                d.point((x, y), fill=(240, 220, 200, 255))
    d.line([(3, 16), (28, 16)], fill=K)
    d.line([(16, 3), (16, 28)], fill=K)
    return im


def container():
    im, d = _new()
    for i, (x, y, c) in enumerate([(3, 18, B), (17, 18, E), (10, 7, O)]):
        d.rectangle([x, y, x + 12, y + 9], fill=c, outline=K)
        for k in range(2, 12, 2):
            d.line([(x + k, y + 2), (x + k, y + 7)], fill=tuple(int(v * 0.72) for v in c[:3]) + (255,))
        d.line([(x + 1, y + 1), (x + 11, y + 1)], fill=W)
    d.line([(1, 29), (30, 29)], fill=K)
    return im


def slides():
    im, d = _new()
    d.rectangle([3, 4, 28, 22], fill=G, outline=K)
    d.rectangle([4, 5, 27, 8], fill=N)
    d.rectangle([24, 6, 25, 7], fill=G)
    d.rectangle([5, 10, 26, 20], fill=W)
    d.rectangle([7, 12, 8, 13], fill=N)
    d.line([(10, 12), (20, 12)], fill=K)
    d.rectangle([7, 16, 8, 17], fill=N)
    d.line([(10, 16), (17, 16)], fill=K)
    d.rectangle([20, 14, 24, 19], fill=C)
    d.line([(15, 23), (10, 29)], fill=K)
    d.line([(16, 23), (21, 29)], fill=K)
    return im


def lamp():
    im, d = _new()
    d.ellipse([7, 2, 24, 19], fill=(255, 236, 120, 255), outline=K)
    d.polygon([(11, 17), (20, 17), (19, 22), (12, 22)], fill=(255, 236, 120, 255))
    d.line([(10, 17), (12, 22)], fill=K)
    d.line([(21, 17), (19, 22)], fill=K)
    d.line([(13, 11), (14, 17)], fill=O)
    d.line([(18, 11), (17, 17)], fill=O)
    d.line([(13, 11), (18, 11)], fill=O)
    d.rectangle([12, 22, 19, 28], fill=G, outline=K)
    d.line([(12, 24), (19, 24)], fill=D)
    d.line([(12, 26), (19, 26)], fill=D)
    d.rectangle([14, 29, 17, 29], fill=K)
    for a, b in (((3, 10), (5, 10)), ((26, 10), (28, 10)), ((4, 3), (6, 5)), ((27, 3), (25, 5))):
        d.line([a, b], fill=O)
    return im


def tiles():
    im, d = _new()
    col = [R, B, Y, E, O, P, C, GD]
    for i in range(9):
        x, y = 3 + (i % 3) * 9, 3 + (i // 3) * 9
        if i == 8:
            d.rectangle([x, y, x + 7, y + 7], fill=DK)
            break
        d.rectangle([x, y, x + 7, y + 7], fill=col[i], outline=K)
        d.line([(x + 1, y + 1), (x + 6, y + 1)], fill=W)
        d.line([(x + 1, y + 1), (x + 1, y + 6)], fill=W)
    return im


def glow():
    im, d = _new()
    d.rectangle([12, 1, 19, 4], fill=G, outline=K)
    d.polygon([(8, 5), (23, 5), (23, 11), (8, 11)], fill=D, outline=K)
    d.line([(13, 6), (13, 10)], fill=K)
    d.line([(18, 6), (18, 10)], fill=K)
    d.rectangle([10, 12, 21, 18], fill=G, outline=K)
    for y in (13, 15, 17):
        d.line([(11, y), (20, y + 1)], fill=D)
    d.rectangle([13, 19, 18, 23], fill=(200, 70, 30, 255), outline=K)
    d.rectangle([13, 24, 18, 29], fill=(255, 170, 40, 255), outline=(150, 40, 10, 255))
    d.rectangle([15, 25, 16, 28], fill=(255, 250, 200, 255))
    for a, b in (((9, 24), (11, 25)), ((22, 24), (20, 25)), ((9, 29), (11, 28)), ((22, 29), (20, 28))):
        d.line([a, b], fill=O)
    return im


def tesla():
    im, d = _new()
    d.rectangle([5, 26, 20, 29], fill=BR, outline=K)
    d.rectangle([9, 8, 16, 25], fill=CR, outline=K)
    for y in range(10, 25, 2):
        d.line([(10, y), (15, y)], fill=GO)
    d.ellipse([6, 3, 19, 9], fill=G, outline=K)
    d.line([(9, 5), (15, 5)], fill=W)
    d.line([(19, 5), (22, 9), (21, 11), (26, 13), (24, 16), (29, 20)], fill=(140, 120, 255, 255))
    d.line([(20, 5), (23, 9), (22, 11), (27, 13)], fill=(220, 214, 255, 255))
    return im


def shear():
    im, d = _new()
    d.rectangle([2, 25, 29, 29], fill=D, outline=K)
    d.polygon([(4, 24), (4, 17), (19, 17), (19, 24)], fill=B, outline=K)
    d.polygon([(4, 15), (20, 9), (20, 15)], fill=LG, outline=K)
    d.line([(6, 15), (19, 15)], fill=W)
    d.line([(19, 11), (28, 3)], fill=K, width=4)
    d.line([(19, 11), (28, 3)], fill=R, width=2)
    d.ellipse([16, 9, 21, 14], fill=Y, outline=K)
    d.rectangle([21, 19, 29, 20], fill=G, outline=K)
    return im


def flood():
    im, d = _new()
    d.polygon([(6, 16), (6, 9), (13, 4), (20, 9), (20, 16)], fill=LG, outline=K)
    d.polygon([(4, 10), (13, 3), (22, 10)], fill=R, outline=K)
    d.rectangle([11, 11, 15, 16], fill=Y, outline=K)
    d.rectangle([1, 17, 30, 29], fill=(40, 110, 210, 255), outline=K)
    for y in (18, 22, 26):
        for x in range(2, 30, 6):
            d.arc([x, y, x + 5, y + 4], 180, 360, fill=C)
    d.rectangle([24, 3, 28, 5], fill=G, outline=K)
    d.rectangle([21, 3, 22, 5], fill=B)
    d.rectangle([29, 3, 30, 5], fill=B)
    for x, y in ((26, 7), (25, 9), (27, 11), (25, 13)):
        d.point((x, y), fill=E)
    return im


def wave():
    im, d = _new()
    d.rectangle([1, 4, 30, 27], fill=W, outline=K)
    for y in range(8, 27, 4):
        for x in range(3, 30, 2):
            d.point((x, y), fill=LG)
    pts = [(x, int(round(15.5 - 8 * math.sin((x - 2) / 26 * 4 * math.pi)))) for x in range(2, 30)]
    d.line(pts, fill=B, width=2)
    for x in range(3, 30, 5):
        y = int(round(15.5 - 8 * math.sin((x - 2) / 26 * 4 * math.pi)))
        d.line([(x, 15), (x, y)], fill=R)
        d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=R)
    return im


def motor():
    im, d = _new()
    d.rectangle([5, 7, 22, 24], fill=B, outline=K)
    for y in range(10, 24, 3):
        d.line([(6, y), (21, y)], fill=(90, 150, 240, 255))
    d.rectangle([2, 10, 4, 21], fill=D, outline=K)
    d.rectangle([23, 11, 25, 20], fill=D, outline=K)
    d.rectangle([26, 14, 30, 17], fill=G, outline=K)
    d.rectangle([9, 3, 17, 7], fill=G, outline=K)
    d.rectangle([5, 25, 9, 28], fill=K)
    d.rectangle([18, 25, 22, 28], fill=K)
    return im


def tree():
    im, d = _new()
    d.line([(15, 7), (8, 15)], fill=K)
    d.line([(16, 7), (23, 15)], fill=K)
    for a, b in (((8, 17), (4, 25)), ((8, 17), (12, 25)), ((23, 17), (19, 25)), ((23, 17), (27, 25))):
        d.line([a, b], fill=K)
    d.rectangle([11, 3, 20, 8], fill=Y, outline=K)
    d.rectangle([4, 13, 12, 18], fill=C, outline=K)
    d.rectangle([19, 13, 27, 18], fill=C, outline=K)
    for x, c in ((2, R), (10, E), (17, E), (25, R)):
        d.ellipse([x, 23, x + 5, 28], fill=c, outline=K)
    return im


def plug():
    im, d = _new()
    d.rectangle([4, 3, 27, 28], fill=LG, outline=K)
    d.line([(5, 4), (26, 4)], fill=W)
    for x, on in ((7, 1), (13, 1), (19, 0)):
        d.rectangle([x, 8, x + 4, 21], fill=W, outline=K)
        y = 10 if on else 15
        d.rectangle([x + 1, y, x + 3, y + 3], fill=B if on else R)
        d.point((x + 2, 24), fill=E if on else R)
        d.point((x + 2, 25), fill=E if on else R)
    d.line([(5, 6), (26, 6)], fill=D)
    return im


def photos():
    im, d = _new()
    d.rectangle([6, 2, 29, 20], fill=W, outline=K)
    d.rectangle([8, 4, 27, 18], fill=(255, 190, 90, 255))
    d.rectangle([2, 8, 25, 28], fill=W, outline=K)
    d.rectangle([4, 10, 23, 24], fill=C)
    d.polygon([(4, 24), (10, 15), (15, 24)], fill=GD)
    d.polygon([(11, 24), (17, 17), (23, 24)], fill=E)
    d.ellipse([18, 11, 21, 14], fill=Y)
    return im


def power():
    im, d = _new()
    d.rectangle([3, 3, 28, 28], fill=G, outline=K)
    d.line([(4, 4), (27, 4)], fill=W)
    d.line([(4, 4), (4, 27)], fill=W)
    d.arc([8, 8, 23, 23], 300, 240, fill=R, width=3)
    d.line([(15, 6), (15, 15)], fill=R, width=3)
    return im


def bin_():
    im, d = _new()
    d.polygon([(7, 9), (24, 9), (22, 29), (9, 29)], fill=G, outline=K)
    for x in (12, 15, 18):
        d.line([(x, 12), (x, 26)], fill=D)
    d.rectangle([5, 6, 26, 9], fill=LG, outline=K)
    d.rectangle([13, 3, 18, 6], outline=K)
    d.polygon([(14, 14), (17, 14), (19, 18), (12, 18)], fill=GD)
    return im


def window():
    im, d = _new()
    d.rectangle([2, 4, 29, 27], fill=G, outline=K)
    d.line([(3, 5), (28, 5)], fill=W)
    d.rectangle([4, 6, 27, 10], fill=N)
    d.rectangle([24, 7, 26, 9], fill=G)
    d.rectangle([20, 7, 22, 9], fill=G)
    d.rectangle([4, 12, 27, 25], fill=W, outline=D)
    for y, x in ((15, 22), (18, 25), (21, 17)):
        d.line([(7, y), (x, y)], fill=D)
    return im


def user():
    im, d = _new()
    d.ellipse([10, 3, 21, 16], fill=(244, 200, 160, 255), outline=K)
    d.polygon([(10, 9), (10, 5), (13, 2), (19, 2), (22, 5), (21, 9), (18, 6), (13, 6)], fill=BRD)
    d.point([(13, 10), (18, 10)], fill=K)
    d.line([(14, 13), (17, 13)], fill=(180, 80, 70, 255))
    d.polygon([(4, 29), (6, 20), (12, 17), (19, 17), (25, 20), (27, 29)], fill=B, outline=K)
    d.polygon([(13, 17), (18, 17), (15, 22), (16, 22)], fill=W)
    return im


def warning():
    im, d = _new()
    d.polygon([(15, 2), (16, 2), (30, 28), (1, 28)], fill=Y, outline=K)
    d.line([(29, 29), (4, 29)], fill=D)
    d.rectangle([14, 10, 17, 19], fill=K)
    d.rectangle([14, 22, 17, 25], fill=K)
    return im


def error():
    im, d = _new()
    d.ellipse([3, 3, 28, 28], fill=R, outline=(120, 10, 10, 255))
    d.line([(10, 10), (21, 21)], fill=W, width=4)
    d.line([(21, 10), (10, 21)], fill=W, width=4)
    return im


def question():
    im, d = _new()
    d.ellipse([3, 2, 28, 25], fill=W, outline=K)
    d.polygon([(17, 23), (24, 30), (23, 22)], fill=W)
    d.line([(17, 25), (24, 30), (23, 23)], fill=K)
    d.arc([11, 5, 20, 14], 170, 80, fill=N, width=3)
    d.rectangle([14, 13, 17, 16], fill=N)
    d.rectangle([14, 18, 17, 21], fill=N)
    return im


def disk():
    im, d = _new()
    d.polygon([(3, 3), (26, 3), (28, 5), (28, 28), (3, 28)], fill=(50, 60, 120, 255), outline=K)
    d.rectangle([9, 4, 22, 11], fill=G, outline=K)
    d.rectangle([17, 5, 19, 10], fill=(50, 60, 120, 255))
    d.rectangle([7, 15, 24, 28], fill=W, outline=K)
    for y in (18, 21, 24):
        d.line([(9, y), (22, y)], fill=C)
    return im


def printer():
    im, d = _new()
    d.polygon([(9, 3), (24, 3), (22, 13), (7, 13)], fill=W, outline=K)
    for y in (6, 9):
        d.line([(12, y), (20, y)], fill=D)
    d.rectangle([3, 13, 28, 23], fill=G, outline=K)
    d.line([(4, 14), (27, 14)], fill=W)
    d.rectangle([23, 17, 25, 18], fill=E)
    d.polygon([(7, 20), (24, 20), (26, 28), (5, 28)], fill=W, outline=K)
    return im


ICONS2 = {f.__name__.rstrip("_"): f for f in (
    folder, notepad, player, mail, globe, computer, info, joystick, skin, sun, ball, avr, house, texture, container, slides, lamp,
    tiles, glow, tesla, shear, flood, wave, motor, tree, plug, photos, power, bin_, window, user, warning, error, question,
    disk, printer)}


@lru_cache(None)
def icon2(name, size=32):
    """16 pixel versions: outline pixels win on the edge of the figure, the most frequent colour wins inside."""
    im = ICONS2[name]()
    if size == 32:
        return im
    solid = lambda x, y: 0 <= x < 32 and 0 <= y < 32 and im.getpixel((x, y))[3] > 0
    small = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    for y in range(16):
        for x in range(16):
            px = [im.getpixel((2 * x + i, 2 * y + j)) for j in (0, 1) for i in (0, 1)]
            c = Counter(p for p in px if p[3])
            if sum(c.values()) < 2:
                continue
            edge = any(not solid(2 * x + i, 2 * y + j) for i in range(-1, 3) for j in range(-1, 3))
            if edge and c.get(K, 0) >= 1:
                best = K
            else:
                inner = Counter({k: v for k, v in c.items() if k != K}) or c
                best = c.most_common(1)[0][0] if c.get(K, 0) >= 3 else inner.most_common(1)[0][0]
            small.putpixel((x, y), best)
    return small
