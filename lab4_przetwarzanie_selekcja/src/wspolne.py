"""Wspólne ścieżki, parametry i funkcje pomocnicze – laboratorium 4.

Lab 4: data_full.csv z lab 3 (cechy MaZda) → czyszczenie strukturalne → skrypt prowadzącego „przetwarzanie wstępne”
(podział 70/30, random_state = 100, standaryzacja dopasowana do zbioru treningowego) → skrypty prowadzącego
selekcji cech: filtry (Fisher, ANOVA, Relief) i metody opakowujące (SFS, SBS, RFE) → 6 par plików train/test
z cechami uporządkowanymi wg rankingu + 3 pliki rankingu (dane wejściowe klasyfikacji w lab 5).
"""
from __future__ import annotations

import csv
import importlib
import json
import os
import re
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:  # pragma: no cover
        pass

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
QC = ROOT / "qc"
LOGI = QC / "logi"
DANE = ROOT / "dane"                                     # data_full.csv po czyszczeniu = wejście skryptu prowadzącego
MATERIALY = ROOT / "materialy"                           # oryginały skryptów prowadzącego (tylko odczyt)
PRACA = ROOT / "praca"                                   # kopie robocze skryptów prowadzącego (jak w Spyderze)
PRACA_PW = PRACA / "1_przetwarzanie"
PRACA_SC = PRACA / "2_selekcja"
PRACA_POPR = PRACA / "3_filtry_poprawione"
WYNIKI = ROOT / "wyniki"
WYNIKI_PW = WYNIKI / "WYNIKI PRZETWARZANIA WSTĘPNEGO"    # nazwy folderów jak w materiałach prowadzącego
WYNIKI_SC = WYNIKI / "WYNIKI SELEKCJI CECH"              # dokładnie 15 plików (6 par train/test + 3 rankingi)
WYNIKI_POPR = WYNIKI / "WYNIKI SELEKCJI CECH - POPRAWIONE FILTRY"   # wariant dodatkowy (ZADANIE p. 7.5)
POPRAWKI = ROOT / "poprawki"                             # przygotowana kopia selekcja_Filter.py z poprawkami
SPRAW = ROOT / "sprawozdanie"
RYSUNKI = SPRAW / "rysunki"
PARAMETRY = QC / "parametry_skryptow.json"               # parametry odczytane ze skryptów prowadzącego (faza 1)

# parametry z zajęć (prowadzący) – kontrole sprawdzają, czy skrypty prowadzącego dały taki wynik
TEST_SIZE = 0.30
RANDOM_STATE = 100
ETYKIETA = "F"
METODY_FILTR = ["fisher", "anova", "relief"]
METODY_WRAPPER = ["sfs", "sbs", "rfe"]
METODY = METODY_FILTR + METODY_WRAPPER
NAZWY_METOD = {"fisher": "Fisher", "anova": "ANOVA", "relief": "ReliefF", "sfs": "SFS", "sbs": "SBS", "rfe": "RFE",
               "fisher_popr": "Fisher (popr.)", "relief_popr": "ReliefF (popr.)"}
METODY_POPR = ["fisher_popr", "relief_popr"]            # wariant poprawiony filtrów (ZADANIE p. 7.5)
LICZBA_PLIKOW_SC = 15                                    # 6 par train/test + 3 rankingi (SFS, SBS, RFE)

# selekcja opakowująca – limit czasu i wariant awaryjny (ZADANIE_LAB4.md p. 7)
LIMIT_WRAPPER_H = 12.0                                   # łączny przewidywany czas SFS + SBS + RFE
PROGI_REDUKCJI = [0.99, 0.98, 0.95]                      # |r| na zbiorze treningowym – usuwanie cech nadmiarowych

KLASY = {
    0: dict(pl="Znamię barwnikowe", skrot="Znamię"),
    1: dict(pl="Brodawka łojotokowa", skrot="Brodawka łoj."),
    2: dict(pl="Czerniak złośliwy", skrot="Czerniak"),
    3: dict(pl="Rak kolczystokomórkowy", skrot="SCC"),
    4: dict(pl="Rak podstawnokomórkowy", skrot="BCC"),
    5: dict(pl="Plama soczewicowata", skrot="Lentigo"),
}
TOL = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"]   # Paul Tol „bright”
KOL_METODY = {"fisher": TOL[0], "anova": TOL[4], "relief": TOL[2], "sfs": TOL[1], "sbs": TOL[5], "rfe": TOL[3],
              "fisher_popr": "#1F3A93", "relief_popr": "#0B5D1E"}


# ----------------------------------------------------------------------------------------------- ścieżki
def znajdz_lab3() -> Path:
    kand = []
    if os.environ.get("NPZ_LAB3"):
        kand.append(Path(os.environ["NPZ_LAB3"]))
    kand += [ROOT.parent / "NPZ_lab3"]
    for p in kand:
        if (p / "zbiory" / "A_mazda" / "data_full.csv").exists():
            return p.resolve()
    raise SystemExit("Nie znaleziono projektu lab 3 (zbiory/A_mazda/data_full.csv). Ustaw NPZ_LAB3.")


def wzgl(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p)


# ----------------------------------------------------------------------------------------------- pliki
def czytaj_json(p: Path, domyslnie=None):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else domyslnie


def zapisz_json(p: Path, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)

    def dom(o):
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
        raise TypeError(type(o))

    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=dom), encoding="utf-8")


def zapisz_csv(df, p: Path, **kw) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False, encoding="utf-8", **kw)


def wykryj_format(p: Path) -> dict:
    """Separator, znak dziesiętny, nagłówek, kolumna indeksu, kodowanie, BOM i koniec wiersza pliku CSV/TXT."""
    surowy = Path(p).read_bytes()[:400_000]
    bom = surowy.startswith(b"\xef\xbb\xbf")
    for kod in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            tekst = surowy.decode(kod)
            break
        except UnicodeDecodeError:
            continue
    eol = "\r\n" if "\r\n" in tekst[:20000] else "\n"
    linie = [l for l in tekst.splitlines()[:60] if l.strip()]
    if len(tekst) >= 400_000 and len(linie) > 1:
        linie = linie[:-1]                                   # ostatnia linia fragmentu może być ucięta
    naj = None
    for sep in [";", ",", "\t", " "]:
        dl = [len(w) for w in csv.reader(linie, delimiter=sep, skipinitialspace=(sep == " "))]
        if not dl or max(dl) < 2:
            continue
        moda = max(set(dl), key=dl.count)
        ocena = (dl.count(moda) / len(dl), moda)
        if naj is None or ocena > naj[0]:
            naj = (ocena, sep)
    sep = naj[1] if naj else ","
    wiersze = list(csv.reader(linie, delimiter=sep, skipinitialspace=(sep == " ")))
    tok = [t for w in wiersze[1:] for t in w]
    dz = "," if sep != "," and sum(bool(re.match(r"^\s*-?\d+,\d+", t)) for t in tok) > len(tok) * 0.2 else "."
    pierwszy = wiersze[0] if wiersze else []
    liczbowe = sum(bool(re.match(r"^\s*[-+]?\d*[.,]?\d+([eE][-+]?\d+)?\s*$", t)) for t in pierwszy)
    naglowek = liczbowe < len(pierwszy) / 2
    # kolumna indeksu: zapis pandas z index=True (pusta pierwsza nazwa) albo „Unnamed: 0” / „index”
    indeks = bool(naglowek and pierwszy and pierwszy[0].strip() in ("", "Unnamed: 0", "index"))
    return dict(sep=sep, decimal=dz, naglowek=naglowek, kodowanie=kod, bom=bom, eol=eol, kolumna_indeksu=indeks)


def czytaj_tabele(p: Path, jako_tekst: bool = False):
    """CSV dowolnego z formatów skryptów prowadzącego → (DataFrame, format); kolumna indeksu pomijana."""
    import pandas as pd
    f = wykryj_format(p)
    kw = dict(sep=f["sep"], header=0 if f["naglowek"] else None, encoding=f["kodowanie"], low_memory=False)
    if f["sep"] == " ":
        kw.update(sep=r"\s+", engine="python")
        kw.pop("low_memory")
    if jako_tekst:
        df = pd.read_csv(p, dtype=str, keep_default_na=False, **kw)
    else:
        df = pd.read_csv(p, decimal=f["decimal"], **kw)
    if f["kolumna_indeksu"]:
        df = df.iloc[:, 1:]
    df.columns = [str(c).strip() for c in df.columns]
    return df, f


def przepisz_kolumny(zrodlo: Path, cel: Path, kolumny: list[str]) -> int:
    """Kopia pliku CSV z wybranymi kolumnami (w podanej kolejności) – bez zmiany zapisu liczb, separatora,
    kodowania, końców wierszy i ewentualnej kolumny indeksu. Zwraca liczbę wierszy danych."""
    f = wykryj_format(zrodlo)
    if not f["naglowek"]:
        raise SystemExit(f"{zrodlo}: brak nagłówka – nie da się wybrać kolumn po nazwach.")
    tekst = Path(zrodlo).read_bytes().decode(f["kodowanie"])
    wiersze = list(csv.reader(tekst.splitlines(), delimiter=f["sep"]))
    wiersze = [w for w in wiersze if w]
    nagl = [c.strip() for c in wiersze[0]]
    start = 1 if f["kolumna_indeksu"] else 0
    pozycje = list(range(start)) + [nagl.index(k) for k in kolumny]
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    with open(cel, "w", encoding="utf-8-sig" if f["bom"] else ("utf-8" if f["kodowanie"].startswith("utf")
                                                                   else f["kodowanie"]), newline="") as g:
        w = csv.writer(g, delimiter=f["sep"], lineterminator=f["eol"])
        for r in wiersze:
            w.writerow([r[i] for i in pozycje])
    return len(wiersze) - 1


# ----------------------------------------------------------------------------------------------- pliki wynikowe
def metoda_z_nazwy(nazwa: str) -> str | None:
    n = Path(nazwa).stem.lower()
    for m in ["relief", "fisher", "anova", "sfs", "sbs", "rfe"]:
        if m in n:
            return m
    return None


def rola_z_nazwy(nazwa: str) -> str | None:
    n = Path(nazwa).stem.lower()
    if "rank" in n:
        return "ranking"
    if "train" in n or "trening" in n or "ucz" in n:
        return "train"
    if "test" in n:
        return "test"
    return None


def pliki_danych(katalog: Path) -> list[Path]:
    return sorted(p for p in Path(katalog).glob("*") if p.is_file() and p.suffix.lower() in (".csv", ".txt", ".tsv",
                                                                                                ".dat", ".xlsx"))


def znajdz_pare(katalog: Path, wzor_wykl=("mean", "var", "std", "odchyl", "rank", "sredn", "średn", "warian")):
    """Plik treningowy i testowy w katalogu (pomija pliki parametrów i rankingi)."""
    tr, te = [], []
    for p in pliki_danych(katalog):
        n = p.stem.lower()
        if any(w in n for w in wzor_wykl) or metoda_z_nazwy(p.name):
            continue
        r = rola_z_nazwy(p.name)
        (tr if r == "train" else te if r == "test" else []).append(p)
    return tr, te


def czytaj_ranking(p: Path, cechy: list[str]) -> tuple[list[str], str]:
    """Plik rankingu → (lista nazw cech od najważniejszej, opis rozpoznanego zapisu).
    Obsługiwane: jedna nazwa w wierszu (np.savetxt, zapis ręczny, ew. „1. nazwa”), CSV z kolumną nazw
    (pandas, z indeksem lub bez; nazwy COM zawierają przecinki – „S(1,0)…” – więc tylko parser CSV),
    kolumna pozycji/oceny (sortowanie), ranking w nagłówku, indeksy kolumn zamiast nazw.
    Duplikatów nie usuwa – zgłasza je kontrola."""
    zbior = set(cechy)
    tekst = Path(p).read_bytes().decode("utf-8-sig", errors="replace")
    linie = [l.strip() for l in tekst.splitlines() if l.strip()]
    if not linie:
        return [], "pusty plik"
    prog = lambda n: n >= max(1, int(0.9 * (len(linie) - 1)))           # noqa: E731 (dopuszcza wiersz nagłówka)
    # A) cały wiersz = nazwa (ew. w cudzysłowie albo z numerem porządkowym)
    a = []
    for l in linie:
        for k in (l.strip('"'), re.sub(r"^\d+\s*[.):]\s*", "", l).strip('"')):
            if k in zbior:
                a.append(k)
                break
    if prog(len(a)):
        return a, "jedna nazwa w wierszu"
    # B) CSV – pole z nazwą + ew. kolumna pozycji/oceny
    for sep in [";", ",", "\t"]:
        wiersze = list(csv.reader(linie, delimiter=sep))
        nazwy, poz_nazwy, wiersze_n = [], None, []
        for w in wiersze:
            for i, f in enumerate(w):
                if f.strip() in zbior:
                    nazwy.append(f.strip())
                    wiersze_n.append(w)
                    poz_nazwy = i if poz_nazwy is None else poz_nazwy
                    break
        if len(wiersze) <= 2:                                                   # ranking zapisany w jednym wierszu
            pola = [f.strip() for f in wiersze[0]]
            trafione = [f for f in pola if f in zbior]
            if len(trafione) >= 2 and len(trafione) >= 0.9 * (len(pola) - 1):
                return trafione, f"nazwy w jednym wierszu (separator {sep!r})"
        if not prog(len(nazwy)):
            continue
        nagl = [f.strip().lower() for f in wiersze[0]] if wiersze[0] not in wiersze_n else []
        for j, h in enumerate(nagl):
            if j == poz_nazwy:
                continue
            klucz = None
            if any(t in h for t in ("rank", "pozyc", "miejsc", "lp")):
                klucz = 1
            elif any(t in h for t in ("score", "wynik", "ocen", "wazn", "ważn", "importance", "wart", "acc")):
                klucz = -1
            if klucz is None:
                continue
            try:
                v = [float(w[j].replace(",", ".")) for w in wiersze_n]
            except (ValueError, IndexError):
                continue
            kol = sorted(range(len(nazwy)), key=lambda i: (klucz * v[i], i))
            return [nazwy[i] for i in kol], f"CSV (separator {sep!r}), sortowanie wg kolumny „{wiersze[0][j]}”"
        return nazwy, f"CSV (separator {sep!r}), kolejność wierszy"
    # C) indeksy kolumn (0…d−1)
    try:
        liczby = [int(float(re.split(r"[;,\t ]+", l)[-1])) for l in linie if re.search(r"\d", l)]
        if prog(len(liczby)) and all(0 <= i < len(cechy) for i in liczby):
            return [cechy[i] for i in liczby], "indeksy kolumn (0…d−1)"
    except ValueError:
        pass
    raise SystemExit(f"{p}: nie rozpoznano zapisu rankingu – opisz go w qc/analiza_skryptow.md i popraw "
                     f"czytaj_ranking() w wspolne.py.")


# ----------------------------------------------------------------------------------------------- cechy MaZda
def grupa_cechy(n: str) -> str:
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
    return "inne"


GRUPY = ["histogram", "gradient", "RLM", "COM", "AR", "falkowe"]
NAZWY_GRUP = {"histogram": "histogram", "gradient": "gradient", "RLM": "RLM", "COM": "COM", "AR": "AR",
              "falkowe": "falkowe (Haar)", "pomocnicze": "pomocnicze", "inne": "inne"}
KOL_GRUPY = {"histogram": TOL[0], "gradient": TOL[1], "RLM": TOL[2], "COM": TOL[3], "AR": TOL[4],
             "falkowe": TOL[5], "pomocnicze": TOL[6], "inne": TOL[6]}


# ----------------------------------------------------------------------------------------------- estymatory
def przestrzen_nazw() -> dict:
    """Nazwy dostępne w wyrażeniach z qc/parametry_skryptow.json (np. "LogisticRegression(max_iter=1000)")."""
    import numpy as np
    ns = {"np": np}
    for m in ["sklearn.linear_model", "sklearn.svm", "sklearn.neighbors", "sklearn.tree", "sklearn.ensemble",
              "sklearn.naive_bayes", "sklearn.discriminant_analysis", "sklearn.neural_network", "sklearn.pipeline",
              "sklearn.preprocessing", "sklearn.model_selection"]:
        try:
            mod = importlib.import_module(m)
        except ImportError:  # pragma: no cover
            continue
        for k in dir(mod):
            if not k.startswith("_"):
                ns.setdefault(k, getattr(mod, k))
    return ns


def wyrazenie(w, ns=None):
    """Liczba / None / tekst z parametrów → obiekt (estymator, cv, …)."""
    if w is None or isinstance(w, (int, float, bool)):
        return w
    s = str(w).strip()
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if s in ("all", "best", "parsimonious"):
        return s
    return eval(s, ns or przestrzen_nazw())


def wczytaj_parametry() -> dict:
    p = czytaj_json(PARAMETRY)
    if not p:
        raise SystemExit(f"Brak {wzgl(PARAMETRY)} – uzupełnij go w fazie 1 (ZADANIE_LAB4.md p. 5, agent «skrypty»).")
    return p


# ----------------------------------------------------------------------------------------------- różne
def czcionka_matplotlib():
    import logging
    import matplotlib
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    matplotlib.rcParams["font.family"] = "serif"
    matplotlib.rcParams["font.serif"] = ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"]
    matplotlib.rcParams["axes.unicode_minus"] = False


def nie_usypiaj(wlacz: bool = True) -> None:
    """Windows: komputer i ekran nie zasną, dopóki działa ten proces (ustawienia systemu bez zmian).
    ES_DISPLAY_REQUIRED – konieczne na laptopach z Modern Standby (lab 3: zgaszony ekran = uśpienie aplikacji)."""
    if os.name != "nt":
        return
    import ctypes
    flagi = 0x80000000 | (0x00000001 | 0x00000002 if wlacz else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flagi)


def redukcja_redundancji(X, nazwy: list[str], prog: float):
    """Zachłanne usuwanie cech nadmiarowych: przegląd w kolejności kolumn, cecha odpada, gdy |r| ≥ prog
    z którąkolwiek cechą już zachowaną. Bez etykiet (nie faworyzuje żadnej metody selekcji).
    Zwraca (zachowane, usuniete[(cecha, zachowana_partnerka, r)])."""
    import numpy as np
    R = np.corrcoef(np.asarray(X, dtype=float), rowvar=False)
    R = np.nan_to_num(R)
    zach, usun = [], []
    for j in range(len(nazwy)):
        if zach:
            r = R[j, zach]
            k = int(np.argmax(np.abs(r)))
            if abs(r[k]) >= prog:
                usun.append((nazwy[j], nazwy[zach[k]], float(r[k])))
                continue
        zach.append(j)
    return [nazwy[j] for j in zach], usun
