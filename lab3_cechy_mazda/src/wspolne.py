"""Wspólne ścieżki, parametry i funkcje pomocnicze – laboratorium 3.

Lab 3: kadry kwadratowe z lab 2 (PNG, 8 bit) → BMP 8 bit z numeracją 1..n w klasach (klasaK/N.bmp)
→ raporty programu MaZda (klasaK-par/klasaK-N.par) → skrypt prowadzącego ekstrakcjaDanych → data_full.csv.
Jedyne miejsce na zmianę nazw katalogów/plików i parametrów uruchamiania MaZda.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

for _strumien in (sys.stdout, sys.stderr):
    try:
        _strumien.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover
        pass

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
QC = ROOT / "qc"
ZBIORY = ROOT / "zbiory"
MAZDA = ROOT / "mazda"
MAKRA = MAZDA / "makra"
MATERIALY = ROOT / "materialy"
SPRAW = ROOT / "sprawozdanie"
RYSUNKI = SPRAW / "rysunki"

SEED = 2026

# --- nazewnictwo (zmień TYLKO jeśli skrypt prowadzącego wymaga innych nazw; zapisz to w DECYZJE.md) ---
WZOR_KAT_BMP = "klasa{k}"          # katalog z obrazami BMP klasy k
WZOR_KAT_PAR = "klasa{k}-par"      # katalog z raportami MaZda (.par) klasy k
WZOR_BMP = "{n}.bmp"               # obraz nr n w klasie (n = 1, 2, …)
WZOR_PAR = "klasa{k}-{n}.par"      # raport MaZda dla obrazu nr n klasy k (jak w makrach prowadzącego: KLASA0-PAR\klasa0-$i.par)
NAZWA_DATA_FULL = "data_full.csv"  # wynik skryptu prowadzącego

# --- zbiory wejściowe z lab 2 → zbiory lab 3 ---
ZBIORY_LAB2 = {
    "A": dict(wej="A_wariant_glowny_crop", wyj="A_mazda", opis="wariant główny, klasy 0–4"),
    "L": dict(wej="A_uzupelnienie_lentigo_crop", wyj="L_mazda", opis="uzupełnienie: plama soczewicowata (klasa 5)"),
}

# --- MaZda (uruchamianie makr) ---
PARTIA = 250                  # liczba obrazów w jednym makrze (jedno uruchomienie MaZda)
LIMIT_STARTU_S = 90           # czas na pojawienie się głównego okna MaZda
LIMIT_BEZ_POSTEPU_S = 300     # brak nowego pliku .par przez tyle sekund = zawieszenie partii
PLIK_SCIEZKI_MAZDA = MAZDA / "sciezka_mazda.txt"
PLIK_OPCJI = MAZDA / "opcje_lab3.ini"          # opcje analizy wczytywane w makrze (LoadOptions), jeśli istnieje
PLIK_OPCJI_DOMYSLNYCH = MAZDA / "opcje_domyslne.ini"
PLIK_CECH_WZORCOWYCH = MAZDA / "cechy_wzorcowe.txt"  # lista nazw cech z testu (kolejność jak w .par)

# Oczekiwana liczba cech 2D w MaZda 4.x przy włączonych wszystkich grupach tekstury (FeaturerList.pdf):
OCZEKIWANE_GRUPY = {"histogram": 9, "gradient": 5, "RLM": 20, "COM": 220, "AR": 5, "falkowe": 20}

KLASY = {
    0: dict(pl="Znamię barwnikowe", en="melanocytic nevus", typ="łagodna", binarna=0),
    1: dict(pl="Brodawka łojotokowa", en="seborrheic keratosis", typ="łagodna", binarna=0),
    2: dict(pl="Czerniak złośliwy", en="malignant melanoma", typ="złośliwa", binarna=1),
    3: dict(pl="Rak kolczystokomórkowy", en="squamous cell carcinoma", typ="złośliwa", binarna=1),
    4: dict(pl="Rak podstawnokomórkowy", en="basal cell carcinoma", typ="złośliwa", binarna=1),
    5: dict(pl="Plama soczewicowata", en="solar lentigo", typ="łagodna", binarna=0),
}
SKROT = {0: "Znamię", 1: "Brodawka łoj.", 2: "Czerniak", 3: "SCC", 4: "BCC", 5: "Lentigo"}


# ----------------------------------------------------------------------------------------------- ścieżki
def znajdz_lab2() -> Path:
    """Katalog projektu lab 2 (z gotowymi zbiorami *_crop)."""
    kandydaci = []
    if os.environ.get("NPZ_LAB2"):
        kandydaci.append(Path(os.environ["NPZ_LAB2"]))
    kandydaci += [ROOT.parent / "NPZ_lab2", ROOT.parent / "NPZ_lab2" / "NPZ_lab2"]
    for p in kandydaci:
        if (p / "zbiory" / "A_wariant_glowny_crop" / "legenda.csv").exists():
            return p.resolve()
    raise SystemExit("Nie znaleziono projektu lab 2 (zbiory/A_wariant_glowny_crop/legenda.csv). "
                     "Ustaw zmienną środowiskową NPZ_LAB2.")


def katalog_zbioru(kod: str) -> Path:
    return ZBIORY / ZBIORY_LAB2[kod]["wyj"]


def kat_bmp(kod: str, k: int) -> Path:
    return katalog_zbioru(kod) / WZOR_KAT_BMP.format(k=k)


def kat_par(kod: str, k: int) -> Path:
    return katalog_zbioru(kod) / WZOR_KAT_PAR.format(k=k)


def plik_legendy(kod: str) -> Path:
    return katalog_zbioru(kod) / "legenda.csv"


def sprawdz_sciezke_dla_mazda(p: Path) -> None:
    """MaZda (2008, program ANSI) i jej interpreter makr: ścieżki tylko ASCII, bez spacji."""
    s = str(p)
    if not s.isascii() or " " in s:
        raise SystemExit(
            f"Ścieżka nieodpowiednia dla makr MaZda (spacje lub znaki spoza ASCII): {s}\n"
            "Rozwiązanie: podmapuj katalog projektu na literę dysku, np. `subst N: \"<katalog NPZ_lab3>\"`, "
            "i ustaw zmienną NPZ_LAB3_ALIAS=N:\\ (patrz ZADANIE_LAB3.md, p. 4).")


def sciezka_w_makrze(p: Path) -> str:
    """Ścieżka zapisywana w makrze MaZda (opcjonalnie przez alias dysku NPZ_LAB3_ALIAS)."""
    p = Path(p).resolve()
    alias = os.environ.get("NPZ_LAB3_ALIAS")
    if alias:
        try:
            p = Path(alias) / p.relative_to(ROOT)
        except ValueError:
            pass
    s = str(p)
    if os.name == "nt" or alias:
        s = s.replace("/", "\\")
    sprawdz_sciezke_dla_mazda(Path(s))
    return s


# ----------------------------------------------------------------------------------------------- pliki
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def czytaj_json(p: Path, domyslnie=None):
    p = Path(p)
    if not p.exists():
        return domyslnie
    return json.loads(p.read_text(encoding="utf-8"))


def zapisz_json(p: Path, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=_json_dom), encoding="utf-8")


def _json_dom(o):
    try:
        import numpy as np
        if isinstance(o, np.integer):
            return int(o)
        if isinstance(o, np.floating):
            return None if not np.isfinite(o) else float(o)
        if isinstance(o, np.bool_):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
    except Exception:  # pragma: no cover
        pass
    if isinstance(o, Path):
        return str(o)
    raise TypeError(f"Nie można zapisać {type(o)} w JSON")


def czytaj_csv(p: Path):
    import pandas as pd
    return pd.read_csv(p, encoding="utf-8", keep_default_na=False, na_values=[""], low_memory=False)


def zapisz_csv(df, p: Path) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False, encoding="utf-8")


def zapisz_txt(p: Path, tekst: str, kodowanie: str = "utf-8", crlf: bool = False) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if crlf:
        tekst = tekst.replace("\r\n", "\n").replace("\n", "\r\n")
    with open(p, "w", encoding=kodowanie, newline="") as f:
        f.write(tekst)


# ----------------------------------------------------------------------------------------------- raport .par
_LICZBA = re.compile(r"^[+-]?(\d+([.,]\d*)?|[.,]\d+)([eE][+-]?\d+)?$")
_NAZWA = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.()%+,\-]*$")
_NIESKONCZONE = ("NAN", "+NAN", "-NAN", "INF", "+INF", "-INF", "1.#INF", "-1.#INF", "1.#IND", "-1.#IND",
                 "1.#QNAN", "-1.#QNAN")


def liczba(tok: str):
    """Liczba z tekstu raportu MaZda (kropka lub przecinek dziesiętny); None, jeśli to nie liczba."""
    t = tok.strip()
    if _LICZBA.match(t):
        return float(t.replace(",", "."))
    u = t.upper()
    if u in _NIESKONCZONE or "#IND" in u or "#INF" in u or "#QNAN" in u:
        return -math.inf if u.startswith("-") and "INF" in u else (math.inf if "INF" in u else math.nan)
    return None


def _to_nazwa(tok: str) -> bool:
    return bool(_NAZWA.match(tok)) and any(c.isalpha() for c in tok) and liczba(tok) is None \
        and not tok.endswith(":")


def czytaj_par(sciezka: Path) -> dict:
    """Odczyt raportu MaZda (*.par, tekst): nagłówek (opcje analizy) + cechy pierwszego ROI.

    Odporny na: tabulatory/spacje, przecinek dziesiętny, wartości dla kilku ROI (bierze pierwszą; kolumny_roi =
    liczba kolumn z wartością ≠ 0 – MaZda 4.6 zawsze zapisuje 16 kolumn, nieużyte ROI mają zera),
    wiersze opisowe „klucz: wartość” i „klucz = wartość”. Zwraca dict(naglowek, cechy, kolumny_roi,
    duplikaty, nierozpoznane). Format rzeczywisty sprawdź na pierwszym pliku z testu (ZADANIE p. 6).
    """
    surowy = Path(sciezka).read_bytes()
    try:
        tekst = surowy.decode("utf-8")
    except UnicodeDecodeError:
        tekst = surowy.decode("cp1250", errors="replace")
    naglowek: dict[str, str] = {}
    cechy: dict[str, float] = {}
    duplikaty: list[str] = []
    nierozpoznane: list[str] = []
    niezerowe: set[int] = set()     # MaZda zapisuje 16 kolumn ROI; liczą się kolumny z wartościami ≠ 0
    for wiersz in tekst.splitlines():
        s = wiersz.strip()
        if not s:
            continue
        tok = [t.strip() for t in (s.split("\t") if "\t" in s else s.split())]
        tok = [t for t in tok if t != ""]
        nazwa, wartosci = None, None
        if len(tok) >= 2 and _to_nazwa(tok[0]) and all(liczba(t) is not None for t in tok[1:]):
            nazwa, wartosci = tok[0], tok[1:]
        elif len(tok) >= 3 and liczba(tok[0]) is not None and _to_nazwa(tok[1]) \
                and all(liczba(t) is not None for t in tok[2:]):
            nazwa, wartosci = tok[1], tok[2:]          # wariant z numerem/znacznikiem przed nazwą
        if nazwa is not None:
            niezerowe.update(i for i, t in enumerate(wartosci) if liczba(t) != 0)
            if nazwa in cechy:
                duplikaty.append(nazwa)
            else:
                cechy[nazwa] = liczba(wartosci[0])
            continue
        m = re.match(r"^([^:=]+?)\s*[:=]\s*(.*)$", s)
        if m and len(m.group(1)) <= 60:
            naglowek.setdefault(m.group(1).strip(), m.group(2).strip())
        else:
            nierozpoznane.append(s[:120])
    return dict(naglowek=naglowek, cechy=cechy, kolumny_roi=len(niezerowe), duplikaty=duplikaty,
                nierozpoznane=nierozpoznane)


def grupa_cechy(nazwa: str) -> str:
    """Grupa cechy MaZda wg nazwy (FeaturerList.pdf)."""
    n = nazwa
    if n.startswith("_"):
        return "pomocnicze"
    if n.startswith("S(") or re.match(r"^[A-Z]{1,2}_?S\(", n):
        return "COM"
    if re.match(r"^(Horzl|Vertl|45dgr|135dr)_", n):
        return "RLM"
    if n.startswith("Gr"):
        return "gradient"
    if n in ("Mean", "Variance", "Skewness", "Kurtosis") or n.startswith("Perc."):
        return "histogram"
    if n in ("Teta1", "Teta2", "Teta3", "Teta4", "Sigma"):
        return "AR"
    if n.startswith("WavEn"):
        return "falkowe"
    if n.startswith("Geo"):
        return "geometria"
    return "inne"


NAZWY_GRUP = {"histogram": "histogram", "gradient": "gradient bezwzględny", "RLM": "macierz długości serii (RLM)",
              "COM": "macierz współwystępowania (COM)", "AR": "model autoregresji (AR)",
              "falkowe": "transformata falkowa Haara", "geometria": "geometria ROI",
              "pomocnicze": "pomocnicze (pole, zakres normalizacji)", "inne": "inne"}


def lista_cech_zgodna(cechy: list[str], wzorcowe: list[str]) -> bool:
    """Lista cech raportu zgodna z wzorcową. MaZda liczy tyle skal transformaty falkowej, na ile pozwala
    rozmiar obrazu (test fazy 4: 107 px → 3 skale, 377–500 px → 5, 987–1024 px → 6; po 4 cechy WavEn na skalę),
    dlatego cechy WavEn raportu mają być początkiem cech WavEn listy wzorcowej (najdłuższej), a pozostałe
    cechy – identyczne i w tej samej kolejności."""
    fal = [n for n in cechy if n.startswith("WavEn")]
    fal_wz = [n for n in wzorcowe if n.startswith("WavEn")]
    return ([n for n in cechy if not n.startswith("WavEn")] == [n for n in wzorcowe if not n.startswith("WavEn")]
            and len(fal) >= 4 and len(fal) % 4 == 0 and fal == fal_wz[:len(fal)])


def skale_falkowe(cechy) -> int:
    """Liczba skal transformaty falkowej w raporcie (4 cechy WavEn na skalę)."""
    return sum(1 for n in cechy if n.startswith("WavEn")) // 4


def cechy_wzorcowe() -> list[str] | None:
    if PLIK_CECH_WZORCOWYCH.exists():
        return [w.strip() for w in PLIK_CECH_WZORCOWYCH.read_text(encoding="utf-8").splitlines() if w.strip()]
    return None


# ----------------------------------------------------------------------------------------------- inne
def czcionka_matplotlib():
    """Times New Roman (jak w sprawozdaniu) z zapasowymi; wycisza ostrzeżenia findfont."""
    import logging
    import matplotlib
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    matplotlib.rcParams["font.family"] = "serif"
    matplotlib.rcParams["font.serif"] = ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"]
    matplotlib.rcParams["axes.unicode_minus"] = False


TOL = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"]  # paleta Paul Tol (bright)
