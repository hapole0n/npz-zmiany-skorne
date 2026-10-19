"""Etap 5c: „ratowanie” obrazów z czarną ramką / silną winietą w klasach z niedoborem kandydatów (ZADANIE p. 6.3).

Dla obrazu z ramką lub ciemnymi narożnikami wyznaczany jest największy kwadrat (środek w środku
pola widzenia) mieszczący się w całości w jasnym polu widzenia. Obraz jest przycinany tylko wtedy,
gdy zmiana (maska segmentacji) mieści się w kwadracie z zapasem 5% boku i bok ≥ 450 px.
Przycięte pliki: dane_surowe/obrazy_crop/ISIC_xxx_crop.jpg; metryki dopisywane do qc/metryki_A.csv
(kolumny plik_zrodlowy, przyciecie = 1, przyciecie_powod = ramka, crop_box).

  python 05c_przyciecie.py 0 1 2 3 4 5   # klasy (id) do ratowania; inne klasy nie są ruszane
"""
import importlib
import sys
from multiprocessing import Pool

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from wspolne import CACHE, QC, SUROWE

m = importlib.import_module("05_metryki")
CROP = SUROWE / "obrazy_crop"
ZAPAS = 0.05
MIN_BOK = 450


def kwadrat(pole):
    """Największy kwadrat o środku w centroidzie pola widzenia, leżący (≥ 99,5%) wewnątrz pola."""
    ys, xs = np.nonzero(pole)
    cy, cx = ys.mean(), xs.mean()
    lo, hi = 10, min(pole.shape) // 2
    while lo < hi:
        s = (lo + hi + 1) // 2
        y0, y1, x0, x1 = int(cy - s), int(cy + s), int(cx - s), int(cx + s)
        if y0 < 0 or x0 < 0 or y1 > pole.shape[0] or x1 > pole.shape[1] or pole[y0:y1, x0:x1].mean() < 0.995:
            hi = s - 1
        else:
            lo = s
    return int(cx - lo), int(cy - lo), 2 * lo


def przytnij(isic_id):
    rgb, _ = m.wczytaj(CACHE / f"{isic_id}.jpg")
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    jasne = (cv2.GaussianBlur(gray, (15, 15), 0) > 60).astype(np.uint8)
    jasne = cv2.morphologyEx(jasne, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(jasne)
    if n <= 1:
        return None
    pole = lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])
    x, y, s = kwadrat(pole)
    maska, _ = m.segmentuj(rgb, pole)
    if not maska.any():
        return None
    ys, xs = np.nonzero(maska)
    z = ZAPAS * s
    if xs.min() < x + z or xs.max() > x + s - z or ys.min() < y + z or ys.max() > y + s - z:
        return None  # zmiana nie mieści się z zapasem
    with Image.open(CACHE / f"{isic_id}.jpg") as im:
        im = im.convert("RGB")
        k = im.size[0] / rgb.shape[1]
        box = tuple(int(round(v * k)) for v in (x, y, x + s, y + s))
        if box[2] - box[0] < MIN_BOK:
            return None
        cel = CROP / f"{isic_id}_crop.jpg"
        im.crop(box).save(cel, quality=95)
    wynik = m.metryki(isic_id, cel)
    wynik.update(plik_zrodlowy=cel.name, ramka_przycieta=1, przyciecie=1, przyciecie_powod="ramka",
                  crop_box=",".join(map(str, box)))
    return wynik


def main():
    klasy = [int(k) for k in sys.argv[1:]]
    CROP.mkdir(exist_ok=True)
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    a["przyciecie_powod"] = a.get("przyciecie_powod", pd.Series("", index=a.index)).fillna("")
    # usuwane są wyłącznie dotychczasowe przycięcia ramki w przetwarzanych klasach
    a = a[~((a.przyciecie_powod == "ramka") & a.klasa_id.isin(klasy))]
    oryg = a[a.przyciecie.fillna(0) == 0]
    kand = oryg[oryg.klasa_id.isin(klasy) & ((oryg.ramka == 1) | (oryg.rogi_min < 40))]
    print("kandydaci do przycięcia:", len(kand))
    with Pool(8) as p:
        wyn = [w for w in p.map(przytnij, kand.isic_id) if w]
    w = pd.DataFrame(wyn)
    meta = kand.drop(columns=[c for c in w.columns if c != "isic_id" and c in kand.columns])
    nowe = meta.merge(w, on="isic_id")
    # sha256 i wymiary pliku przyciętego
    import hashlib
    nowe["sha256"] = [hashlib.sha256((CROP / p).read_bytes()).hexdigest() for p in nowe.plik_zrodlowy]
    pd.concat([a, nowe], ignore_index=True).to_csv(QC / "metryki_A.csv", index=False)
    print("przycięto:", len(nowe))


if __name__ == "__main__":
    main()
