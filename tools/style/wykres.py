"""Charts and screenshots inside a desktop window, so matplotlib figures and photos match the banners.

from wykres import plt, okno, KOLORY, animacja
fig, ax = plt.subplots(figsize=(7.6, 3.6)); ax.plot(x, y); okno(fig, "docs/assets/loss.png", "loss.csv", "chart", status=["12 epochs", "best 0.91"])
"""
from __future__ import annotations

import io
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from PIL import Image

import film
import okna as o
from okna import Box, Screen

for f in (o.FONTS).glob("Liberation*.ttf"):
    font_manager.fontManager.addfont(str(f))
NAVY, TEAL, GOLD, RED, GREEN, CRUST, PURPLE, GRAY = "#000080", "#008080", "#f2b233", "#d02020", "#1a9850", "#c47622", "#7a3b96", "#808080"
KOLORY = [NAVY, TEAL, GOLD, RED, GREEN, CRUST, PURPLE, GRAY]
plt.rcParams.update({
    "font.family": "Liberation Sans", "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "figure.facecolor": "#ffffff", "axes.facecolor": "#ffffff", "savefig.facecolor": "#ffffff", "axes.edgecolor": "#000000", "axes.linewidth": 0.8,
    "axes.grid": True, "grid.color": "#d4d4d4", "grid.linewidth": 0.6, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
    "xtick.direction": "out", "ytick.direction": "out", "legend.frameon": True, "legend.edgecolor": "#808080", "legend.fancybox": False,
    "figure.constrained_layout.use": True, "legend.framealpha": 1.0, "axes.prop_cycle": plt.cycler(color=KOLORY), "lines.linewidth": 1.8, "image.interpolation": "nearest",
})


def _obraz(src, szer: int) -> Image.Image:
    if isinstance(src, Image.Image):
        im = src.convert("RGB")
    elif hasattr(src, "savefig"):
        buf = io.BytesIO()
        w = src.get_size_inches()[0]
        src.savefig(buf, dpi=szer / w, format="png")
        plt.close(src)
        im = Image.open(buf).convert("RGB")
    else:
        im = Image.open(src).convert("RGB")
    return im if im.width == szer else im.resize((szer, round(im.height * szer / im.width)), Image.LANCZOS)


def okno(src, path, tytul, ikona="chart", status=None, szer=1640, tlo=o.TEAL):
    """Any figure, picture or file inside a window. The frame is pixel art at 2x, the content stays smooth and sharp."""
    im = _obraz(src, szer)
    w, h = szer // 2, -(-im.height // 2)
    s = Screen(w + 20 + 8, h + 8 + 12 + 26 + (21 if status else 0), tlo)
    c = s.window(8, 8, w + 12, s.h - 16, tytul, ikona, status=status)
    b = Box(c.x + 2, c.y + 1, w, h)
    s.rect(Box(b.x - 1, b.y - 1, b.w + 2, b.h + 2), o.BLACK)
    big = s.big(2)
    big.paste(im, (b.x * 2, b.y * 2))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    big.save(path)
    return big.size


def animacja(kadry, path, tytul, ikona="chart", fps=8, status=None, kolory=48, szer=640, sila=0, lossy=30):
    """GIF of figures or pictures inside a window. kadry: list of figures/images/files, all the same size. szer: width of the picture in 1x pixels."""
    ims = [_obraz(k, szer) for k in kadry]
    import numpy as np
    a = np.stack([np.asarray(i) for i in ims])
    ims = film.dither_all(a, kolory, sila)
    w, h = ims[0].size
    out = []
    for i, im in enumerate(ims):
        s = Screen(w + 24, h + 41 + (21 if status else 0), o.TEAL)
        st = status(i) if callable(status) else status
        c = s.window(6, 6, w + 12, s.h - 12, tytul, ikona, status=st)
        s.photo(Box(c.x + 2, c.y + 1, w, h), im)
        out.append(s)
    return film.save_gif(out, path, 1000 // fps if isinstance(fps, (int, float)) else fps, k=2 if szer <= 420 else 1, lossy=lossy)
