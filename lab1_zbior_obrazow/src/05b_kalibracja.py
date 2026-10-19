"""Etap 5b: arkusze kalibracyjne 5×10 – obrazy o wartościach metryki w pobliżu progu.

Każdy arkusz: 50 obrazów posortowanych rosnąco wg metryki (podpis: wartość); dla metryk
opartych na segmentacji nałożono kontur maski (zielony) i maskę włosów (czerwony).
Wynik: qc/kalibracja/<nazwa>.png
"""
import importlib

import cv2
import numpy as np
import pandas as pd
from PIL import Image

from arkusze import arkusz
from wspolne import CACHE, QC, SEED

m = importlib.import_module("05_metryki")


def nakladka(isic_id):
    rgb, _ = m.wczytaj(CACHE / f"{isic_id}.jpg")
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    pole = m.pole_widzenia(g, m.ma_ramke(g))
    wl = m.wlosy(g, pole)
    maska, _ = m.segmentuj(rgb, pole)
    o = rgb.copy()
    o[wl] = [255, 0, 0]
    k, _ = cv2.findContours(maska.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(o, k, -1, (0, 255, 0), 2)
    return Image.fromarray(o)


def okno(d, kol, lo, hi, n=50):
    w = d[d[kol].between(lo, hi)]
    if len(w) > n:
        w = w.sample(n, random_state=SEED)
    return w.sort_values(kol)


def main():
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    b2 = pd.read_csv(QC / "metryki_B2.csv", low_memory=False)
    a0 = a[a.ramka == 0]
    a["wlosy_max"] = a[["wlosy_kadr", "wlosy_zmiana"]].max(axis=1)
    pewne = a0[a0.kontrast_seg >= 25]
    zestawy = {
        "ostrosc_A_15-40": (okno(a0, "ostrosc", 15, 40), "ostrosc", False),
        "ostrosc_B2_0-80": (okno(b2, "ostrosc", 0, 80), "ostrosc", False),
        "przeswietlenie_A_0.02-0.15": (okno(a0, "przeswietlenie", 0.02, 0.15), "przeswietlenie", False),
        "niedoswietlenie_A_0.02-0.15": (okno(a0, "niedoswietlenie", 0.02, 0.15), "niedoswietlenie", False),
        "rogi_min_A_15-80": (okno(a0, "rogi_min", 15, 80), "rogi_min", False),
        "wlosy_A_0.006-0.016": (okno(a[a.ramka == 0], "wlosy_max", 0.006, 0.016), "wlosy_max", True),
        "wlosy_A_0.02-0.045": (okno(a[a.ramka == 0], "wlosy_max", 0.02, 0.045), "wlosy_max", True),
        "znaczniki_A_0.003-1": (okno(a0, "znaczniki_fiolet", 0.003, 1), "znaczniki_fiolet", False),
        "kontrast_seg_A_10-40": (okno(a0, "kontrast_seg", 10, 40), "kontrast_seg", True),
        "udzial_brzegu_A_0.001-0.15": (okno(pewne, "udzial_brzegu", 0.001, 0.15), "udzial_brzegu", True),
        "wielkosc_A_0.04-0.12": (okno(pewne, "wielkosc", 0.04, 0.12), "wielkosc", True),
        "wielkosc_A_0.65-0.9": (okno(pewne, "wielkosc", 0.65, 0.9), "wielkosc", True),
        "przesuniecie_A_0.15-0.35": (okno(pewne, "przesuniecie", 0.15, 0.35), "przesuniecie", True),
        "wielkosc_B2_0.005-0.05": (okno(b2, "wielkosc", 0.005, 0.05), "wielkosc", True),
    }
    for nazwa, (d, kol, nakl) in zestawy.items():
        poz = [(nakladka(r.isic_id) if nakl else r.isic_id, f"{r.isic_id[5:]} {getattr(r, kol):.4g}")
               for r in d.itertuples()]
        arkusz(poz, QC / "kalibracja" / f"{nazwa}.png", kol=10, wier=5, bok=180, tytul=nazwa)
        print(nazwa, len(d))


if __name__ == "__main__":
    main()
