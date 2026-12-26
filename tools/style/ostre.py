"""Sharp pictures in 1995 windows.

The frame of a window, the text and the icons are pixel art (1 unit = 2 px). Photos and footage are drawn at the full 2x size,
without coarse dithering, so faces and robots stay readable. Everything drawn later covers a picture as usual: a picture is a
hole filled with a key colour, and the hole is filled when the frame is exported.

s = Ostry(840, 460); c = s.window(...); s.foto(Box(...), kadr(Image.open(p), w, h, cx, cy, zoom)); klatka = s.gotowa()
zapisz([klatka, ...], "header.webp", ms=125)   # animated WebP, works in a README on GitHub
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

import film
from okna import Box, Screen


def kadr(im: Image.Image, w: int, h: int, cx=.5, cy=.5, zoom=1.0) -> Image.Image:
    """Crop of a photo for a box of w x h units: the result has 2w x 2h pixels."""
    im = ImageOps.exif_transpose(im).convert("RGB")
    k = max(2 * w / im.width, 2 * h / im.height) * zoom
    kw, kh = 2 * w / k, 2 * h / k
    x = max(0.0, min(im.width * cx - kw / 2, im.width - kw))
    y = max(0.0, min(im.height * cy - kh / 2, im.height - kh))
    return im.resize((2 * w, 2 * h), Image.LANCZOS, box=(x, y, min(im.width, x + kw), min(im.height, y + kh)))


def klip(path, t0, dur, fps, w, h, cx=.5, cy=.5, zoom=1.0, eq="contrast=1.06:saturation=1.12", denoise="hqdn3d=2:2:4:4", ostrosc=.6, wolniej=1.0) -> list[Image.Image]:
    """Frames of a film for a box of w x h units, 2w x 2h pixels, scaled with a good filter. wolniej=1.5: a short film lasts 1.5 times longer."""
    vw, vh = film._size(path)
    W, H = 2 * w, 2 * h
    k = max(W / vw, H / vh) * zoom
    sw, sh = int(np.ceil(vw * k / 2)) * 2, int(np.ceil(vh * k / 2)) * 2
    x, y = int(min(max(sw * cx - W / 2, 0), sw - W)), int(min(max(sh * cy - H / 2, 0), sh - H))
    vf = f"setpts={wolniej}*PTS,fps={fps},{denoise},eq={eq},scale={sw}:{sh}:flags=lanczos,unsharp=5:5:{ostrosc},crop={W}:{H}:{x}:{y}"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t0), "-t", str(dur / wolniej), "-i", str(path), "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return [Image.fromarray(a) for a in np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)]


class Ostry(Screen):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.dziury = []

    def copy(self):
        s = super().copy()
        s.__class__ = Ostry
        s.dziury = list(self.dziury)
        return s

    def foto(self, b: Box, im: Image.Image):
        """im has exactly 2w x 2h pixels (see kadr and klip)."""
        assert im.size == (2 * b.w, 2 * b.h), (im.size, b)
        klucz = (1, 254, len(self.dziury) + 1)
        self.dziury.append((b, im, klucz))
        self.rect(b, klucz)

    def photo(self, b: Box, im: Image.Image):
        if im.size == (2 * b.w, 2 * b.h):
            self.foto(b, im)
        else:
            super().photo(b, im)

    def gotowa(self) -> np.ndarray:
        maly = np.asarray(self.im)
        duzy = maly.repeat(2, 0).repeat(2, 1).copy()
        for b, im, klucz in self.dziury:
            m = (maly[b.y:b.b, b.x:b.r] == klucz).all(-1).repeat(2, 0).repeat(2, 1)
            wyc = duzy[2 * b.y:2 * b.b, 2 * b.x:2 * b.r]
            wyc[m] = np.asarray(im)[m]
        return duzy


def zapisz(klatki, path, ms, quality=82, method=4):
    """Animated WebP. ms: one number or a list. Keep it under 6 MB for a README."""
    ims = [Image.fromarray(k) for k in klatki]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=ms, loop=0, quality=quality, method=method, minimize_size=False, kmax=30, sharp_yuv=True)
    return Path(path).stat().st_size
