"""Wykresy slajdów 08 i 10 w proporcjach okna rysunku (950 × 764 px w polu 980 × 788) i rysunek slajdu 12.

Te same funkcje i dane co rysunki sprawozdań: rys_krzywe z src/07_wykresy.py kopii lab 5 i rys_wal_test z src/05_rysunki.py
kopii lab 6 – zmienia się tylko rozmiar rysunku (w sprawozdaniach format poziomy zostawiał w oknie slajdu puste pasy).

Użycie (z folderu prezentacja; Python z .venv kopii lab – jej matplotlib, pandas i moduł wspolne):
    ..\\rozszerzenie\\NPZ_lab5\\.venv\\Scripts\\python.exe narzedzia\\wykresy_slajdy.py krzywe
    ..\\rozszerzenie\\NPZ_lab6\\.venv\\Scripts\\python.exe narzedzia\\wykresy_slajdy.py wal-test
    ..\\rozszerzenie\\NPZ_lab6\\.venv\\Scripts\\python.exe narzedzia\\wykresy_slajdy.py predykcja
Zapisuje tylko rysunki\\krzywe_<METODA>.png, rysunki\\walidacja_vs_test.png i rysunki\\predykcja_przyklad.png;
w kopiach lab niczego nie zapisuje.
"""
import importlib.util
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

PREZ = Path(__file__).resolve().parents[1]
ROZ = PREZ.parent / "rozszerzenie"
PROPORCJA = 950 / 764
DPI = 340


def modul(lab, plik):
    src = ROZ / f"NPZ_lab{lab}" / "src"
    sys.path.insert(0, str(src))
    spec = importlib.util.spec_from_file_location(f"lab{lab}_{Path(plik).stem.lstrip('0123456789_')}", src / plik)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)  # tylko definicje i styl czcionek (main() pod __name__ == "__main__")
    return m


def zapisz(rysuj, szer, cel):
    """rysuj(figsize) -> fig; wysokość dobierana, aż PNG po bbox_inches="tight" ma proporcję okna."""
    h = szer / PROPORCJA
    for _ in range(4):
        fig = rysuj((szer, h))
        fig.savefig(cel, bbox_inches="tight", facecolor="white", dpi=DPI)
        plt.close(fig)
        w, hh = Image.open(cel).size
        h += (w / PROPORCJA - hh) / DPI
    assert abs(w / hh - PROPORCJA) < 0.01, (w, hh)
    print(f"{cel.name}: {w} × {hh} px (proporcja {w / hh:.3f})")


def krzywe():
    m5 = modul(5, "07_wykresy.py")
    nj = m5.W.czytaj_json(m5.W.QC / "najlepsze.json")
    ew = json.loads((ROZ / "NPZ_lab6" / "qc" / "ewaluacja.json").read_text(encoding="utf-8"))
    metoda = ew["ewaluacja"][0]["metoda"]

    def rysuj(rozm):
        fig, ax = plt.subplots(figsize=rozm)
        m5.rys_krzywe(metoda, nj, ax=ax)  # z ax: rysuje jak w sprawozdaniu, bez zapisu
        return fig

    zapisz(rysuj, 5.6, PREZ / "rysunki" / f"krzywe_{metoda}.png")


def wal_test():
    m6 = modul(6, "05_rysunki.py")
    W = m6.W
    wal, ew = W.czytaj_json(W.QC / "walidacja.json"), W.czytaj_json(W.QC / "ewaluacja.json")
    _, y_tr, _ = W.wczytaj_zbior(W.plik_train("SBS"))  # dane wejściowe jak w main() 05_rysunki.py
    _, y_te, _ = W.wczytaj_zbior(W.plik_test("SBS"))
    poziom_maj = max(int((y_te == k).sum()) for k in W.KLASY) / len(y_te)
    figury = []
    m6.zapisz = lambda fig, nazwa: figury.append(fig)  # bez zapisu w kopii lab 6

    class Plt:  # pyplot z innym figsize – funkcja lab 6 sama tworzy rysunek
        def __init__(self, rozm):
            self.rozm = rozm

        def __getattr__(self, nazwa):
            return getattr(plt, nazwa)

        def subplots(self, *a, **k):
            return plt.subplots(*a, **{**k, "figsize": self.rozm})

    def rysuj(rozm):
        m6.plt, figury[:] = Plt(rozm), []
        m6.rys_wal_test(wal, ew, 1 / len(W.KLASY), poziom_maj, len(y_tr))
        return figury[0]

    zapisz(rysuj, 6.2, PREZ / "rysunki" / "walidacja_vs_test.png")


def predykcja():
    """Slajd 12: dwa rysunki prognozowanie.py prowadzącego (predict, probabilityPlot) dla pierwszego obrazu klasy
    czerniak (2_0001 – bez wyboru), zapisane przez predykcja/src/p8_04_lab8.py prognozuj; jeden pod drugim, bez skalowania."""
    pr = PREZ.parent / "predykcja" / "wyniki" / "prognozy"
    a, b = (Image.open(pr / f"2_0001_{n}.png").convert("RGB") for n in ("diagnoza", "pewnosc"))
    c = Image.new("RGB", (max(a.width, b.width), a.height + b.height), "white")
    c.paste(a, (0, 0))
    c.paste(b, (0, a.height))
    c.save(PREZ / "rysunki" / "predykcja_przyklad.png")
    print(f"predykcja_przyklad.png: {c.width} × {c.height} px")


if __name__ == "__main__":
    {"krzywe": krzywe, "wal-test": wal_test, "predykcja": predykcja}[sys.argv[1]]()
