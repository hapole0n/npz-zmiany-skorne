"""Wspólne parametry, ścieżki, definicje klas i narzędzia – laboratorium 2 (kadrowanie zmian).

Wszystkie parametry, które wolno zmieniać, są w sekcji PARAMETRY. Każda zmiana → wpis w DECYZJE.md.
"""
import os
import sys
from pathlib import Path

# ---------------------------------------------------------------- konsola: UTF-8 także na Windows
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent          # katalog NPZ_lab2
SRC = ROOT / "src"
QC = ROOT / "qc"
DANE = ROOT / "dane"                                     # wyniki pośrednie (maski, kandydaci)
MASKI = DANE / "maski"
ZBIORY = ROOT / "zbiory"
SPRAW = ROOT / "sprawozdanie"
ARKUSZE = QC / "arkusze"

# ---------------------------------------------------------------- PARAMETRY
SEED = 2026
DL = 512                 # dłuższy bok obrazu roboczego (segmentacja, maski)
MARGINES = 0.10          # margines kadru Z z każdej strony, jako ułamek dłuższego boku bbox zmiany
MIN_BOK = 64             # minimalny bok kadru [px oryginału]; mniejszy kadr Z jest powiększany do MIN_BOK
MAKS_BOK = 1024          # kadry o boku > MAKS_BOK zmniejszane do MAKS_BOK (LANCZOS); None = bez ograniczenia
MIN_ZMIANA_PX = 40       # dłuższy bok bbox zmiany [px oryginału]; mniejsza zmiana → „zmiana bardzo mała”
PROG_DOTYKU = 0.04       # udział obwodu maski na krawędzi kadru, powyżej którego zmiana jest „ucięta” → tryb T
POKRYCIE_T = 0.97        # tryb T: minimalny udział pikseli zmiany w kwadracie tekstury
PROG_ZGODNOSCI = 0.75    # IoU wybranej maski z inną metodą (obrazy dermoskopowe)
PROG_KONTRASTU = 7.0     # ΔE76 między pasem wewnątrz i na zewnątrz granicy (granica „widoczna”)
CENTRAL_FRAKCJA = 0.60   # kandydat C: kwadrat w środku obrazu, bok = 60% krótszego boku
FORMAT = "png"           # kadry: PNG, tryb „L” = 8 bitów na piksel (256 poziomów szarości)

# ---------------------------------------------------------------- położenie danych z lab 1
def znajdz_lab1():
    """Katalog projektu lab 1 (zawiera zbiory/A_wariant_glowny/metadane.csv).
    Kolejność: zmienna środowiskowa NPZ_LAB1, ../NPZ_lab1/NPZ_lab1, ../NPZ_lab1."""
    kand = []
    if os.environ.get("NPZ_LAB1"):
        kand.append(Path(os.environ["NPZ_LAB1"]))
    kand += [ROOT.parent / "NPZ_lab1" / "NPZ_lab1", ROOT.parent / "NPZ_lab1"]
    for k in kand:
        if (k / "zbiory" / "A_wariant_glowny" / "metadane.csv").exists():
            return k.resolve()
    raise FileNotFoundError("Nie znaleziono projektu lab 1 (zbiory/A_wariant_glowny/metadane.csv). "
                            "Ustaw zmienną NPZ_LAB1 na katalog projektu lab 1.")


# ---------------------------------------------------------------- klasy
# id – identyfikator klasy (jak w lab 1: 0–4; plama soczewicowata – klasa dodatkowa 5)
KLASY = [
    dict(id=0, folder="0_znamie_barwnikowe_nevus", pl="Znamię barwnikowe", en="melanocytic nevus",
         typ="łagodna", binarna=0),
    dict(id=1, folder="1_brodawka_lojotokowa_seborrheic_keratosis", pl="Brodawka łojotokowa",
         en="seborrheic keratosis", typ="łagodna", binarna=0),
    dict(id=2, folder="2_czerniak_zlosliwy_melanoma", pl="Czerniak złośliwy", en="malignant melanoma",
         typ="złośliwa", binarna=1),
    dict(id=3, folder="3_rak_kolczystokomorkowy_scc", pl="Rak kolczystokomórkowy",
         en="squamous cell carcinoma", typ="złośliwa", binarna=1),
    dict(id=4, folder="4_rak_podstawnokomorkowy_bcc", pl="Rak podstawnokomórkowy",
         en="basal cell carcinoma", typ="złośliwa", binarna=1),
    dict(id=5, folder="5_plama_soczewicowata_lentigo", pl="Plama soczewicowata", en="lentigo",
         typ="łagodna", binarna=0),
]
KLASA = {k["id"]: k for k in KLASY}
KLASA_PO_PL = {k["pl"]: k for k in KLASY}

# warianty wejściowe (z lab 1) → warianty wyjściowe (lab 2, sufiks _crop)
WARIANTY = {
    "A": dict(wej="A_wariant_glowny", wyj="A_wariant_glowny_crop", opis="wariant główny (dermoskopia)"),
    "L": dict(wej="A_uzupelnienie_lentigo", wyj="A_uzupelnienie_lentigo_crop",
              opis="uzupełnienie – plama soczewicowata (dermoskopia)"),
    "B1": dict(wej="B_dermatoskop_vs_klinika", wyj="B_dermatoskop_vs_klinika_crop", podkat="B1_z_dermatoskopem",
               opis="pary – obraz z dermatoskopem"),
    "B2": dict(wej="B_dermatoskop_vs_klinika", wyj="B_dermatoskop_vs_klinika_crop", podkat="B2_bez_dermatoskopu",
               opis="pary – zdjęcie kliniczne bez dermatoskopu"),
}

# kody przyczyn odrzucenia w weryfikacji wizualnej
KODY = dict(
    G="granica zmiany niejednoznaczna (nie da się określić, gdzie zaczyna się zmiana)",
    L="linijka/podziałka przy zmianie lub w kadrze",
    M="marker/znaczniki chirurgiczne w kadrze",
    X="tekst/data/naklejka w kadrze",
    N="żaden kandydat nie daje poprawnego kadru",
    W="włosy zasłaniają zmianę",
    F="ciemna ramka/winieta w kadrze",
    R="rozmycie/nieostrość",
    S="zmiana zbyt mała lub słabo widoczna",
    I="kadr obejmuje inną strukturę niż zmiana (odblask, zmarszczka, sąsiednia zmiana)",
    E="odblask/prześwietlenie zasłania zmianę",
    P="pęcherzyki powietrza/żelu zasłaniają zmianę",
    K="krew/strup/opatrunek zasłania zmianę",
)
KANDYDACI = ["1", "2", "3", "4", "T", "C"]
OPIS_KANDYDATOW = {
    "1": "K1 – ciemność: Otsu na min(L*, B)",
    "2": "K2 – kolor: ΔE od skóry z pierścienia brzegowego",
    "3": "K3 – GrabCut globalny",
    "4": "K4 – od środka kadru (wyrównanie oświetlenia + GrabCut lokalny)",
    "T": "T – kwadrat tekstury wewnątrz wybranej maski",
    "C": "C – kwadrat centralny (60% krótszego boku)",
}


def czytaj_csv(p, **kw):
    import pandas as pd
    return pd.read_csv(p, encoding="utf-8", low_memory=False, **kw)


TEKSTOWE = {c: str for c in ["kandydat", "kody", "tryb", "box", "powod", "powody", "wybor", "wybor_auto",
                             "decyzja", "arkusz", "id_obrazu", "isic_id"]}


def czytaj_decyzje(p):
    """qc/weryfikacja_kadrow.csv (lub inny dziennik decyzji) – kolumny tekstowe jako str, puste = ''."""
    import pandas as pd
    if not Path(p).exists():
        return None
    d = pd.read_csv(p, encoding="utf-8", low_memory=False, dtype=TEKSTOWE, keep_default_na=False)
    for c in ("kandydat", "wybor", "wybor_auto"):
        if c in d:
            d[c] = d[c].str.replace(r"\.0$", "", regex=True)
    return d


def zapisz_csv(df, p):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False, encoding="utf-8")


def czytaj_txt(p):
    return Path(p).read_text(encoding="utf-8")


def zapisz_txt(p, t):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(t, encoding="utf-8")


def liczba_procesow():
    return max(1, (os.cpu_count() or 2) - 1)


def czcionka(rozmiar=12, pogrubiona=False):
    """Czcionka TTF do arkuszy (Windows / macOS / Linux) – w razie braku domyślna PIL."""
    from PIL import ImageFont
    nazwy = (["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"] if pogrubiona
             else ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"])
    katalogi = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", Path("/System/Library/Fonts/Supplemental"),
                Path("/Library/Fonts"), Path("/usr/share/fonts/truetype/dejavu"),
                Path("/usr/share/fonts/truetype/liberation")]
    for k in katalogi:
        for n in nazwy:
            if (k / n).exists():
                return ImageFont.truetype(str(k / n), rozmiar)
    return ImageFont.load_default()
