"""Przygotowanie rysunków do prezentacji NPZ z rysunków sprawozdań lab 1–6.

Użycie (z folderu prezentacja):
    python narzedzia/przygotuj_rysunki.py --npz "C:/Users/cebularz/Documents/npz_omiotek"
Po rozszerzeniu zbioru krzywe i wykres „walidacja vs test” bierzemy z nowego przebiegu:
    ... --krzywe "<nowy przebieg>/krzywe_<METODA>.png" --walidacja-vs-test "<nowy przebieg>/walidacja_vs_test.png"

Wynik: rysunki/*.png. Rysunki źródłowe są tylko czytane.
"""
import argparse
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

PROG = 245  # piksel jaśniejszy niż PROG we wszystkich kanałach = tło (białe)

# Wybór miniatur na slajd 01: klasa -> numer kolumny (1..5) w przyklady_klas.png z lab 1
KOLUMNA_KLASY = {0: 1, 1: 4, 2: 2, 3: 2, 4: 3}


def tlo(a):
    return a.min(axis=2) > PROG


def biegi(maska, minimum=1):
    """Przedziały [s, e] kolejnych wartości True."""
    wynik, s = [], None
    for i, v in enumerate(maska):
        if v and s is None:
            s = i
        if not v and s is not None:
            if i - s >= minimum:
                wynik.append((s, i - 1))
            s = None
    if s is not None and len(maska) - s >= minimum:
        wynik.append((s, len(maska) - 1))
    return wynik


def przytnij(im):
    """Przycina obraz do ramki pikseli innych niż tło."""
    a = np.asarray(im.convert("RGB")).astype(int)
    ys, xs = np.where(~tlo(a))
    return im.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))


def miniatury_klas(src, cel):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(int)
    niebiale = ~tlo(a)
    # wiersze: pasy, w których prawa część (obrazy) nie jest biała
    wiersze = biegi(niebiale[:, im.width // 3:].any(axis=1), minimum=150)
    pas = niebiale[wiersze[0][0]:wiersze[0][1] + 1, :]
    kolumny = [k for k in biegi(pas.mean(axis=0) > 0.6) if k[1] - k[0] > 50]
    assert len(kolumny) == 5 and len(wiersze) >= 5, (kolumny, wiersze)
    for klasa in range(5):
        y0, y1 = wiersze[klasa]
        x0, x1 = kolumny[KOLUMNA_KLASY[klasa] - 1]
        przytnij(im.crop((x0, y0, x1 + 1, y1 + 1))).save(cel / f"klasa{klasa}.png")


def kafle_artefaktow(src, cel):
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(int)
    niebiale = ~tlo(a)
    kolumny = [k for k in biegi(niebiale.any(axis=0)) if k[1] - k[0] > 200]
    assert len(kolumny) == 6, kolumny
    for i, (x0, x1) in enumerate(kolumny, start=1):
        kol = niebiale[:, x0:x1 + 1]
        # najwyższy pas w kolumnie = sam obraz (nad nim podpis, pod nim numer ISIC)
        pasy = biegi(kol.mean(axis=1) > 0.5, minimum=100)
        y0, y1 = max(pasy, key=lambda p: p[1] - p[0])
        im.crop((x0, y0, x1 + 1, y1 + 1)).save(cel / f"art_{i}.png")


def tryby_kadru(src, cel):
    """tryb Z: para 2 w pierwszym wierszu; tryb T: para 1 w drugim wierszu."""
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(int)
    niebiale = ~tlo(a)
    kolumny = [k for k in biegi(niebiale.any(axis=0)) if k[1] - k[0] > 200]
    wiersze = [w for w in biegi(niebiale.any(axis=1)) if w[1] - w[0] > 200]
    assert len(kolumny) == 6 and len(wiersze) == 2, (kolumny, wiersze)
    wybor = {
        "tryb_Z_kolor": (wiersze[0], kolumny[2]),
        "tryb_Z_szary": (wiersze[0], kolumny[3]),
        "tryb_T_kolor": (wiersze[1], kolumny[0]),
        "tryb_T_szary": (wiersze[1], kolumny[1]),
    }
    for nazwa, ((y0, y1), (x0, x1)) in wybor.items():
        przytnij(im.crop((x0, y0, x1 + 1, y1 + 1))).save(cel / f"{nazwa}.png")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--npz", required=True, help="folder npz_omiotek z NPZ_lab1 … NPZ_lab6")
    p.add_argument("--cel", default="rysunki")
    p.add_argument("--krzywe", help="krzywe_<METODA>.png z nowego przebiegu (domyślnie krzywe_SBS.png z lab 5)")
    p.add_argument("--walidacja-vs-test", dest="wvt", help="walidacja_vs_test.png z nowego przebiegu (domyślnie z lab 6)")
    arg = p.parse_args()
    npz, cel = Path(arg.npz), Path(arg.cel)
    cel.mkdir(parents=True, exist_ok=True)
    lab1 = npz / "NPZ_lab1" / "NPZ_lab1" / "sprawozdanie" / "rysunki"
    rys = {n: npz / f"NPZ_lab{n}" / "sprawozdanie" / "rysunki" for n in range(2, 7)}

    miniatury_klas(lab1 / "przyklady_klas.png", cel)
    kafle_artefaktow(lab1 / "artefakty.png", cel)
    tryby_kadru(rys[2] / "tryby.png", cel)
    # zrzut MaZdy bez ramki Windows i bez fragmentów pulpitu (do okna w stylu macOS na slajdzie 05)
    with Image.open(rys[3] / "mazda_raport.png") as im:
        im.convert("RGB").crop((10, 91, 705, 646)).save(cel / "mazda_raport_mac.png")
    krzywe = Path(arg.krzywe) if arg.krzywe else rys[5] / "krzywe_SBS.png"
    wvt = Path(arg.wvt) if arg.wvt else rys[6] / "walidacja_vs_test.png"
    for src, nazwa in [
        (rys[3] / "mazda_raport.png", "mazda_raport.png"),
        (krzywe, krzywe.name),
        (rys[6] / "walidacja_slupki.png", "walidacja_slupki.png"),
        (wvt, "walidacja_vs_test.png"),
    ]:
        shutil.copy2(src, cel / nazwa)
    for f in sorted(cel.glob("*.png")):
        with Image.open(f) as im:
            print(f"{f.name:28s} {im.width}x{im.height}")


if __name__ == "__main__":
    main()
