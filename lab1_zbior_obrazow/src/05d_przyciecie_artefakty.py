"""Etap 5d (runda 2, krok 4b): przycięcie artefaktów na obrzeżach kadru (linijka, tekst/naklejka, marker).

Kandydaci: pliki A odrzucone w weryfikacji wizualnej z przyczyną linijka / tekst/naklejka / znaczniki/marker
(ostatnia decyzja), w podanych klasach. Kwadrat wycentrowany na zmianie:
  - bok = max(szer., wys.) bbox maski zmiany × 1,4 (marginesy 20%); wariant ciaśniejszy × 1,24,
  - bok ≥ 450 px w rozdzielczości oryginału, kwadrat przesunięty tak, by leżał w całości w kadrze,
  - ≥ 99,5% pola kwadratu w jasnym polu widzenia (bez czarnych narożników),
  - bbox zmiany mieści się w kwadracie z zapasem ≥ 5% boku.
Oba warianty (1,4 i 1,24) są zapisywane jako osobne kandydaty (_crop2.jpg, _crop2b.jpg); to, czy artefakt
pozostał w kadrze, rozstrzyga weryfikacja wizualna (wcześniej ranking preferuje wariant 1,4).
Metryki dopisywane do qc/metryki_A.csv: plik_zrodlowy, przyciecie = 1, przyciecie_powod, crop_box.

  python 05d_przyciecie_artefakty.py 4        # klasy (id robocze)
"""
import hashlib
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
POWODY = {"linijka": "linijka", "tekst/naklejka": "tekst", "znaczniki/marker": "marker"}
WSPOLCZYNNIKI = {"_crop2": 1.4, "_crop2b": 1.24}
ZAPAS = 0.05
MIN_BOK = 450


def kwadrat_na_zmianie(x0, y0, x1, y1, wsp, w, h):
    bok = max(x1 - x0, y1 - y0) * wsp
    bok = max(bok, MIN_BOK)
    if bok > min(w, h):
        return None
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    lx = int(round(np.clip(cx - bok / 2, 0, w - bok)))
    ly = int(round(np.clip(cy - bok / 2, 0, h - bok)))
    return lx, ly, int(bok)


def przytnij(args):
    plik, isic_id, powod = args
    with Image.open(CACHE / f"{isic_id}.jpg") as im:
        im = im.convert("RGB")
    W, H = im.size
    rgb, _ = m.wczytaj(CACHE / f"{isic_id}.jpg")
    s = W / rgb.shape[1]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    pole = m.pole_widzenia(gray, m.ma_ramke(gray))
    maska, _ = m.segmentuj(rgb, pole)
    if maska.sum() < 50:
        return []
    ys, xs = np.nonzero(maska)
    bx0, by0, bx1, by1 = xs.min() * s, ys.min() * s, (xs.max() + 1) * s, (ys.max() + 1) * s
    jasne = cv2.resize((cv2.GaussianBlur(gray, (15, 15), 0) > 35).astype(np.uint8), (W, H),
                       interpolation=cv2.INTER_NEAREST)
    wyniki = []
    for suf, wsp in WSPOLCZYNNIKI.items():
        k = kwadrat_na_zmianie(bx0, by0, bx1, by1, wsp, W, H)
        if k is None:
            continue
        lx, ly, b = k
        z = ZAPAS * b
        if bx0 < lx + z or by0 < ly + z or bx1 > lx + b - z or by1 > ly + b - z:
            continue
        if jasne[ly:ly + b, lx:lx + b].mean() < 0.995:
            continue
        cel = CROP / f"{isic_id}{suf}.jpg"
        im.crop((lx, ly, lx + b, ly + b)).save(cel, quality=95)
        w = m.metryki(isic_id, cel)
        w.update(plik_zrodlowy=cel.name, przyciecie=1, ramka_przycieta=0, przyciecie_powod=powod,
                 crop_box=f"{lx},{ly},{lx + b},{ly + b}", sha256=hashlib.sha256(cel.read_bytes()).hexdigest())
        wyniki.append(w)
    return wyniki


def main():
    klasy = [int(k) for k in sys.argv[1:]]
    CROP.mkdir(exist_ok=True)
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    a = a[~(a.plik_zrodlowy.str.contains("_crop2") & a.klasa_id.isin(klasy))]
    w = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    ost = w[w.wariant == "A"].drop_duplicates("plik", keep="last")
    ost = ost[(ost.decyzja == "odrzuć") & ost.powod.isin(POWODY)]
    oryg = a[(a.przyciecie == 0) & a.klasa_id.isin(klasy) & (a.w_B == 0)].merge(
        ost[["plik", "powod"]], left_on="plik_zrodlowy", right_on="plik")
    print("kandydaci do przycięcia:", len(oryg))
    zadania = [(r.plik_zrodlowy, r.isic_id, POWODY[r.powod]) for r in oryg.itertuples()]
    with Pool(8) as p:
        wyn = [x for lista in p.map(przytnij, zadania) for x in lista]
    nowe = pd.DataFrame(wyn)
    if nowe.empty:
        print("przycięto: 0")
        return
    meta = oryg.drop(columns=[c for c in nowe.columns if c != "isic_id" and c in oryg.columns] + ["plik", "powod"])
    nowe = meta.merge(nowe, on="isic_id")
    pd.concat([a, nowe], ignore_index=True).to_csv(QC / "metryki_A.csv", index=False)
    print("przycięto:", len(nowe), nowe.przyciecie_powod.value_counts().to_dict())


if __name__ == "__main__":
    main()
