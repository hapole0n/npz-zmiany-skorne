"""Narzędzia do arkuszy kontaktowych (kontrola wizualna)."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from wspolne import CACHE

CZCIONKA = "C:/Windows/Fonts/arial.ttf"  # rozszerzenie: Windows (w lab 1 – ścieżka macOS)


def miniatura(sciezka, bok, kwadrat=False):
    with Image.open(sciezka) as im:
        im.draft("RGB", (bok * 2, bok * 2))
        im = im.convert("RGB")
        if kwadrat:
            s = min(im.size)
            l, g = (im.size[0] - s) // 2, (im.size[1] - s) // 2
            im = im.crop((l, g, l + s, g + s))
        im.thumbnail((bok, bok), Image.LANCZOS)
        return im


def arkusz(pozycje, wyjscie, kol=10, wier=10, bok=150, tytul=None):
    """pozycje: lista (isic_id lub ścieżka/obraz PIL, podpis). Zapisuje PNG."""
    pas = 16
    gora = 22 if tytul else 0
    font = ImageFont.truetype(CZCIONKA, 11)
    ftyt = ImageFont.truetype(CZCIONKA, 14)
    ark = Image.new("RGB", (kol * bok, gora + wier * (bok + pas)), "white")
    d = ImageDraw.Draw(ark)
    if tytul:
        d.text((4, 3), tytul, fill="black", font=ftyt)
    for i, (src, podpis) in enumerate(pozycje[: kol * wier]):
        r, c = divmod(i, kol)
        if isinstance(src, Image.Image):
            im = src.copy()
            im.thumbnail((bok, bok))
        else:
            p = Path(src) if str(src).endswith(".jpg") else CACHE / f"{src}.jpg"
            im = miniatura(p, bok)
        x = c * bok + (bok - im.size[0]) // 2
        y = gora + r * (bok + pas) + (bok - im.size[1]) // 2
        ark.paste(im, (x, y))
        d.text((c * bok + 2, gora + r * (bok + pas) + bok + 1), str(podpis), fill="black", font=font)
    Path(wyjscie).parent.mkdir(parents=True, exist_ok=True)
    ark.save(wyjscie)
    return wyjscie
