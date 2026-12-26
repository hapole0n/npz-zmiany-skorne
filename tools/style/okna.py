"""Okna: drawing kit for the banners, cards and GIFs of the hapole0n profile.

Everything is drawn on a small canvas where 1 unit = 1 screen pixel of a 1995 desktop,
without antialiasing, and exported at 2x with nearest neighbour. That keeps text and
lines crisp on high density screens and GIFs small.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"

TEAL = (0, 128, 128)
TEAL_D = (0, 104, 106)
GRAY = (192, 192, 192)
LIGHT = (223, 223, 223)
WHITE = (255, 255, 255)
SHADOW = (128, 128, 128)
BLACK = (0, 0, 0)
NAVY = (0, 0, 128)
BLUE = (16, 82, 206)
GOLD = (242, 178, 51)
CRUST = (196, 118, 34)
RED = (208, 32, 32)
GREEN = (46, 230, 110)
SCOPE = (6, 24, 32)
GRID = (22, 66, 74)

_FILES = {
    "ui": ("LiberationSans-Regular.ttf", 12),
    "uib": ("LiberationSans-Bold.ttf", 12),
    "small": ("LiberationSans-Regular.ttf", 11),
    "mono": ("LiberationMono-Regular.ttf", 12),
    "monob": ("LiberationMono-Bold.ttf", 12),
    "lead": ("LiberationSans-Regular.ttf", 15),
    "leadb": ("LiberationSans-Bold.ttf", 15),
    "h2": ("LiberationSans-Bold.ttf", 22),
    "h1s": ("LiberationSans-Bold.ttf", 30),
    "h1": ("LiberationSans-Bold.ttf", 34),
    "h0": ("LiberationSans-Bold.ttf", 46),
    "term": ("VT323-Regular.ttf", 16),
    "term2": ("VT323-Regular.ttf", 32),
}
_cache: dict = {}


def font(name: str, size: int | None = None) -> ImageFont.FreeTypeFont:
    file, default = _FILES[name]
    key = (file, size or default)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(str(FONTS / file), key[1])
    return _cache[key]


@dataclass
class Box:
    x: int
    y: int
    w: int
    h: int

    @property
    def r(self) -> int:
        return self.x + self.w

    @property
    def b(self) -> int:
        return self.y + self.h

    def pad(self, a: int, b: int | None = None) -> "Box":
        b = a if b is None else b
        return Box(self.x + a, self.y + b, self.w - 2 * a, self.h - 2 * b)


class Screen:
    """A canvas in 1995 pixels."""

    def __init__(self, w: int = 840, h: int = 280, bg=TEAL):
        self.im = Image.new("RGB", (w, h), bg)
        self.d = ImageDraw.Draw(self.im)
        self.d.fontmode = "1"
        self.w, self.h = w, h

    def copy(self) -> "Screen":
        s = Screen.__new__(Screen)
        s.im = self.im.copy()
        s.d = ImageDraw.Draw(s.im)
        s.d.fontmode = "1"
        s.w, s.h = self.w, self.h
        return s

    # text -----------------------------------------------------------------
    def text(self, x, y, txt, f="ui", fill=BLACK, size=None, anchor="la"):
        self.d.text((x, y), txt, font=font(f, size), fill=fill, anchor=anchor)

    def width(self, txt, f="ui", size=None) -> int:
        return int(round(font(f, size).getlength(txt)))

    def lines(self, x, y, rows, f="ui", fill=BLACK, step=15, size=None):
        for i, row in enumerate(rows):
            self.text(x, y + i * step, row, f, fill, size)

    # 3D edges ---------------------------------------------------------------
    def rect(self, b: Box, fill):
        self.d.rectangle([b.x, b.y, b.r - 1, b.b - 1], fill=fill)

    def _edge(self, b: Box, tl, br):
        x0, y0, x1, y1 = b.x, b.y, b.r - 1, b.b - 1
        self.d.line([(x0, y1), (x0, y0), (x1, y0)], fill=tl)
        self.d.line([(x1, y0), (x1, y1), (x0, y1)], fill=br)

    def raised(self, b: Box, fill=GRAY):
        self.rect(b, fill)
        self._edge(b, WHITE, BLACK)
        self._edge(b.pad(1), LIGHT, SHADOW)

    def sunken(self, b: Box, fill=WHITE):
        self.rect(b, fill)
        self._edge(b, SHADOW, WHITE)
        self._edge(b.pad(1), BLACK, LIGHT)

    def status(self, b: Box, txt="", f="small"):
        self.rect(b, GRAY)
        self._edge(b, SHADOW, WHITE)
        self.text(b.x + 4, b.y + (b.h - 12) // 2, txt, f)

    def button(self, b: Box, txt="", f="ui", pressed=False):
        if pressed:
            self.rect(b, LIGHT)
            self._edge(b, BLACK, WHITE)
            self._edge(b.pad(1), SHADOW, LIGHT)
        else:
            self.raised(b)
        if txt:
            o = 1 if pressed else 0
            self.text(b.x + (b.w - self.width(txt, f)) // 2 + o, b.y + (b.h - 13) // 2 + o, txt, f)

    # windows ----------------------------------------------------------------
    def window(self, x, y, w, h, title, icon=None, active=True, menu=None, status=None) -> Box:
        b = Box(x, y, w, h)
        self.raised(b)
        bar = Box(x + 3, y + 3, w - 6, 18)
        self.rect(bar, NAVY if active else SHADOW)
        tx = bar.x + 3
        if icon is not None:
            self.icon(icon, bar.x + 2, bar.y + 1, 16)
            tx += 18
        self.text(tx, bar.y + 2, title, "uib", WHITE if active else GRAY)
        bx = bar.r - 18
        for kind in ("x", "max", "min"):
            bb = Box(bx, bar.y + 2, 16, 14)
            self.raised(bb)
            cx, cy = bb.x, bb.y
            if kind == "x":
                for i in range(7):
                    self.d.point([(cx + 4 + i, cy + 3 + i), (cx + 5 + i, cy + 3 + i)], fill=BLACK)
                    self.d.point([(cx + 10 - i, cy + 3 + i), (cx + 11 - i, cy + 3 + i)], fill=BLACK)
            elif kind == "max":
                self.d.rectangle([cx + 3, cy + 2, cx + 11, cy + 10], outline=BLACK)
                self.d.line([(cx + 3, cy + 3), (cx + 11, cy + 3)], fill=BLACK)
            else:
                self.d.rectangle([cx + 4, cy + 9, cx + 9, cy + 10], fill=BLACK)
            bx -= 18 if kind == "x" else 16
        top = bar.b + 1
        if menu:
            mx = x + 8
            for item in menu:
                self.text(mx, top + 2, item, "ui")
                self.d.line([(mx, top + 15), (mx + self.width(item[0], "ui") - 1, top + 15)], fill=BLACK)
                mx += self.width(item, "ui") + 14
            top += 18
        bottom = y + h - 4
        if status is not None:
            cells = status if isinstance(status, (list, tuple)) else [status]
            sy = y + h - 21
            sx = x + 4
            free = w - 8
            for i, cell in enumerate(cells):
                cw = free if i == len(cells) - 1 else self.width(cell, "small") + 14
                self.status(Box(sx, sy, cw - 2, 17), cell)
                sx += cw
                free -= cw
            bottom = sy - 2
        return Box(x + 4, top, w - 8, bottom - top)

    def progress(self, b: Box, frac: float, color=NAVY):
        self.sunken(b)
        inner = b.pad(3)
        n = (inner.w + 2) // 10
        for i in range(int(round(n * max(0.0, min(1.0, frac))))):
            self.d.rectangle([inner.x + i * 10, inner.y, inner.x + i * 10 + 7, inner.b - 1], fill=color)

    @staticmethod
    def picture_size(w, h) -> tuple[int, int]:
        """Size of the picture inside player(w, h): render clips exactly at this size."""
        return w - 10, h - 53

    def player(self, x, y, w, h, title, icon, frame, frac=0.0, clock="00:00", active=True, playing=True) -> Box:
        """Media player window: picture, track bar with a thumb, transport buttons, time. Returns the picture box."""
        c = self.window(x, y, w, h, title, icon, active)
        bar = 25
        pic = Box(c.x + 1, c.y + 1, c.w - 2, c.h - bar - 2)
        if frame is None:
            self.rect(pic, BLACK)
        else:
            self.photo(pic, frame)
        by = c.b - bar + 3
        for i, kind in enumerate(("play", "pause", "stop")):
            b = Box(c.x + 2 + i * 21, by, 20, 19)
            down = (kind == "play") == playing and kind != "stop" if kind != "pause" else not playing
            self.button(b, "", pressed=down)
            o = 1 if down else 0
            mx, my = b.x + 6 + o, b.y + 5 + o
            if kind == "play":
                for k in range(5):
                    self.d.line([(mx + 1 + k, my + k), (mx + 1 + k, my + 8 - k)], fill=BLACK)
            elif kind == "pause":
                self.d.rectangle([mx, my, mx + 2, my + 8], fill=BLACK)
                self.d.rectangle([mx + 5, my, mx + 7, my + 8], fill=BLACK)
            else:
                self.d.rectangle([mx, my, mx + 7, my + 7], fill=BLACK)
        tw = self.width(clock, "mono") + 10
        tb = Box(c.r - tw - 2, by, tw, 19)
        self.sunken(tb, BLACK)
        self.text(tb.x + 5, tb.y + 3, clock, "mono", GREEN)
        g = Box(c.x + 2 + 3 * 21 + 8, by + 8, tb.x - (c.x + 2 + 3 * 21 + 8) - 8, 4)
        self._edge(g, SHADOW, WHITE)
        self.d.line([(g.x + 1, g.y + 1), (g.r - 2, g.y + 1)], fill=BLACK)
        for i in range(0, 11):
            tx = g.x + 4 + i * (g.w - 9) // 10
            self.d.line([(tx, by + 15), (tx, by + 17)], fill=SHADOW)
        kx = g.x + int(round(max(0.0, min(1.0, frac)) * (g.w - 9)))
        self.raised(Box(kx, by + 1, 9, 13))
        return pic

    # desktop ----------------------------------------------------------------
    def taskbar(self, items, clock="23:59", start="Start", active=0):
        b = Box(0, self.h - 28, self.w, 28)
        self.rect(b, GRAY)
        self.d.line([(0, b.y), (self.w, b.y)], fill=LIGHT)
        self.d.line([(0, b.y + 1), (self.w, b.y + 1)], fill=WHITE)
        sb = Box(3, b.y + 4, 62, 22)
        self.raised(sb)
        self.icon("cebularz", sb.x + 4, sb.y + 3, 16)
        self.text(sb.x + 24, sb.y + 4, start, "uib")
        cw = self.width(clock, "ui") + 18
        cb = Box(self.w - cw - 3, b.y + 4, cw, 22)
        self.rect(cb, GRAY)
        self._edge(cb, SHADOW, WHITE)
        self.text(cb.x + 9, cb.y + 4, clock, "ui")
        x = sb.r + 6
        room = cb.x - 6 - x
        iw = min(158, room // max(1, len(items)) - 4)
        for i, (icon, label) in enumerate(items):
            bb = Box(x, b.y + 4, iw, 22)
            self.button(bb, "", pressed=(i == active))
            o = 1 if i == active else 0
            self.icon(icon, bb.x + 5 + o, bb.y + 3 + o, 16)
            f = "uib" if i == active else "ui"
            while self.width(label, f) > iw - 32:
                label = label[:-1]
            self.text(bb.x + 25 + o, bb.y + 4 + o, label, f)
            x += iw + 4

    def desktop_icon(self, name, cx, y, label, selected=False):
        self.icon(name, cx - 16, y, 32)
        rows = label.split("\n")
        for i, row in enumerate(rows):
            w = self.width(row, "small")
            yy = y + 36 + i * 13
            if selected:
                self.d.rectangle([cx - w // 2 - 2, yy - 1, cx + w // 2 + 2, yy + 11], fill=NAVY)
            self.text(cx - w // 2, yy, row, "small", WHITE)

    def cursor(self, x, y):
        shape = ["#", "##", "#.#", "#..#", "#...#", "#....#", "#.....#", "#......#", "#.......#", "#........#",
                 "#.....#####", "#..#..#", "#.# #..#", "##  #..#", "#    #..#", "     #..#", "      ##"]
        for j, row in enumerate(shape):
            for i, c in enumerate(row):
                if c == "#":
                    self.d.point((x + i, y + j), fill=BLACK)
                elif c == ".":
                    self.d.point((x + i, y + j), fill=WHITE)

    # pictures ---------------------------------------------------------------
    def icon(self, name, x, y, size=32):
        from ikony import icon as make
        im = make(name, size)
        self.im.paste(im, (x, y), im)

    def photo(self, b: Box, im: Image.Image):
        if im.size != (b.w, b.h):
            im = fit(im, b.w, b.h) if min(im.width / b.w, im.height / b.h) > 1.5 else im.crop((0, 0, b.w, b.h))
        self.im.paste(im, (b.x, b.y))

    def scope_grid(self, b: Box, nx=10, ny=6, bg=SCOPE, grid=GRID):
        self.rect(b, bg)
        for i in range(1, nx):
            x = b.x + i * b.w // nx
            for y in range(b.y, b.b, 3):
                self.d.point((x, y), fill=grid)
        for j in range(1, ny):
            y = b.y + j * b.h // ny
            for x in range(b.x, b.r, 3):
                self.d.point((x, y), fill=grid)

    def plot(self, b: Box, ys, color, lo=None, hi=None, width=1):
        ys = np.asarray(ys, float)
        lo = float(ys.min()) if lo is None else lo
        hi = float(ys.max()) if hi is None else hi
        xs = np.linspace(b.x, b.r - 1, len(ys))
        yy = b.b - 1 - (ys - lo) / (hi - lo or 1) * (b.h - 1)
        pts = [(int(round(a)), int(round(min(max(c, b.y), b.b - 1)))) for a, c in zip(xs, yy)]
        self.d.line(pts, fill=color, width=width)

    # export -----------------------------------------------------------------
    def big(self, k=2) -> Image.Image:
        return self.im.resize((self.w * k, self.h * k), Image.NEAREST)

    def save(self, path, k=2):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.big(k).save(path)


BAYER = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
                  [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                  [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64.0 - 0.5


def fit(im: Image.Image, w: int, h: int, cx=0.5, cy=0.5) -> Image.Image:
    """Crop to the w:h ratio around (cx, cy) and resize."""
    im = im.convert("RGB")
    k = max(w / im.width, h / im.height)
    cw, ch = w / k, h / k
    x = min(max(im.width * cx - cw / 2, 0), im.width - cw)
    y = min(max(im.height * cy - ch / 2, 0), im.height - ch)
    return im.resize((w, h), Image.LANCZOS, box=(x, y, x + cw, y + ch))


def dither(im: Image.Image, colors=16, strength=34, fixed=()) -> Image.Image:
    """Ordered dithering to a small palette taken from the picture itself."""
    im = im.convert("RGB")
    pal = im.quantize(colors - len(fixed), method=Image.MEDIANCUT, kmeans=2).getpalette()[: 3 * (colors - len(fixed))]
    pal = np.array(pal, float).reshape(-1, 3)
    if len(fixed):
        pal = np.vstack([pal, np.array(fixed, float)])
    a = np.asarray(im, float)
    t = np.tile(BAYER, (a.shape[0] // 8 + 1, a.shape[1] // 8 + 1))[: a.shape[0], : a.shape[1], None]
    a = np.clip(a + t * strength, 0, 255)
    w = np.array([0.30, 0.59, 0.11])
    out = np.empty(a.shape[:2], int)
    for i in range(a.shape[0]):
        d = ((a[i][:, None, :] - pal[None]) ** 2 * w).sum(-1)
        out[i] = d.argmin(1)
    return Image.fromarray(pal[out].astype(np.uint8))


def save_gif(frames, path, ms, k=2, colors=128):
    """Frames are Screen objects; ms is one duration or a list."""
    ims = [f.im if isinstance(f, Screen) else f for f in frames]
    w, h = ims[0].size
    step = max(1, len(ims) // 8)
    strip = Image.new("RGB", (w, h * len(ims[::step])))
    for i, im in enumerate(ims[::step]):
        strip.paste(im, (0, i * h))
    pal = strip.quantize(colors, method=Image.MEDIANCUT, kmeans=1)
    out = [im.quantize(palette=pal, dither=Image.Dither.NONE).resize((w * k, h * k), Image.NEAREST) for im in ims]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    out[0].save(path, save_all=True, append_images=out[1:], duration=ms, loop=0, optimize=False, disposal=1)
