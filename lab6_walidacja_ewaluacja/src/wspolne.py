"""Wspólne ścieżki, parametry i funkcje pomocnicze – laboratorium 6 (podsumowanie walidacji i ewaluacja modeli).

Lab 6 (u prowadzącego „Lab07”): wyniki lab 5 (najlepsze modele 6 metod selekcji, walidacja krzyżowa na zbiorze
treningowym) → wykres zbiorczy walidacji (skrypt prowadzącego „wykresy walidacji”) → wybór najlepszego modelu ogółem
(max ACC; remis → mniej cech; remis ACC i N → wszystkie) → ewaluacja na zbiorze testowym (skrypt prowadzącego
„ewaluacja modeli”: raport klasyfikacji + macierz pomyłek) → przy kilku modelach tabela i wybór (dokładność →
czułość → F1; agregacja macro albo ważona wg zrównoważenia klas) → model docelowy na lab 7 (predykcja nowych obrazów).
Ewaluacja na zbiorze testowym – JEDEN raz, tylko dla modeli wybranych walidacją.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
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
WYKRESY_QC = QC / "wykresy"                       # rysunki przechwycone przy plt.show() skryptów prowadzącego
MATERIALY = ROOT / "materialy"                    # kopia materiałów prowadzącego (tylko odczyt)
DANE = ROOT / "dane"                              # kopie z lab 5: DATA_<M>_TEST/TRAIN.csv, najlepsze_modele_lab5.csv …
MODELE = ROOT / "modele"                          # kopie najlepszych modeli metod z lab 5 (.sav, bajt w bajt)
PRACA = ROOT / "praca"
PRACA_WAL = PRACA / "walidacja"                   # kopia skryptu „wykresy walidacji” (wypełnione listy)
PRACA_EW = PRACA / "ewaluacja"                    # kopia skryptu „ewaluacja modeli” + modele + zbiory testowe
WYNIKI = ROOT / "wyniki"
WYNIKI_WAL = WYNIKI / "WYNIKI WALIDACJI"          # jak u prowadzącego: najlepszy model (.sav), wykres, dokument
WYNIKI_EW = WYNIKI / "WYNIKI EWALUACJI"           # jak u prowadzącego: Evaluation_results.txt, macierze (.png), dokument
ZBIORY_TESTOWE = WYNIKI / "ZBIORY TESTOWE"        # jak u prowadzącego: DATA_<M>_TEST.csv użyte w ewaluacji
MODEL_DOCELOWY = WYNIKI / "model_docelowy.json"   # opis modelu docelowego (cechy, klasy, metryki, wersje) – lab 7
SPRAW = ROOT / "sprawozdanie"
RYSUNKI = SPRAW / "rysunki"
KONFIG = ROOT / "konfiguracja.json"               # ustalenia o skryptach prowadzącego (01 → sprawdza dyrektor)

METODY = ["FISHER", "ANOVA", "RELIEF", "SFS", "SBS", "RFE"]
NAZWY_METOD = {"FISHER": "Fisher", "ANOVA": "ANOVA", "RELIEF": "ReliefF", "SFS": "SFS", "SBS": "SBS", "RFE": "RFE"}
KLASYFIKATORY = ["LDA", "SVM", "KNN", "DT", "MLP", "RF"]
NAZWY_KLASYFIKATOROW = {"LDA": "liniowa analiza dyskryminacyjna", "SVM": "maszyna wektorów nośnych",
                        "RF": "las losowy", "MLP": "perceptron wielowarstwowy", "KNN": "k najbliższych sąsiadów",
                        "DT": "drzewo decyzyjne"}
ETYKIETA = "F"                                    # ostatnia kolumna plików DATA_* – klasa
KLASY = {
    0: dict(pl="Znamię barwnikowe", skrot="Znamię", lac="naevus pigmentosus"),
    1: dict(pl="Brodawka łojotokowa", skrot="Brodawka łoj.", lac="keratosis seborrhoica"),
    2: dict(pl="Czerniak złośliwy", skrot="Czerniak", lac="melanoma malignum"),
    3: dict(pl="Rak kolczystokomórkowy", skrot="SCC", lac="carcinoma spinocellulare"),
    4: dict(pl="Rak podstawnokomórkowy", skrot="BCC", lac="carcinoma basocellulare"),
}
SYMBOLE_KLAS = ["N", "SK", "MM", "SCC", "BCC"]   # skróty jak u prowadzącego (N, SK, MM, SCC) + BCC (u nas 5 klas);
                                                  # 01 przejmuje skróty ze skryptu prowadzącego (synonimy niżej)
SYNONIMY_KLAS = {                                 # skrót/nazwa (wielkie litery, bez znaków diakrytycznych) → klasa
    0: {"NV", "NEV", "NEVUS", "NAEVUS", "N", "ZN", "ZB", "ZNAMIE", "ZNAMIEBARWNIKOWE", "NEVI", "MOLE"},
    1: {"SK", "SEB", "SEBK", "BKL", "BK", "BL", "BLOJ", "BRODAWKA", "BRODAWKALOJOTOKOWA", "KS", "VS", "KERATOSIS",
        "SEBORRHEICKERATOSIS"},
    2: {"MEL", "MM", "CZ", "CZERNIAK", "CZERNIAKZLOSLIWY", "MELANOMA", "MELANOMAMALIGNUM", "M"},
    3: {"SCC", "RKK", "RK", "AKIEC", "RAKKOLCZYSTOKOMORKOWY", "CSC"},
    4: {"BCC", "RPK", "RP", "RAKPODSTAWNOKOMORKOWY", "CBC"},
}
TOL = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"]   # Paul Tol „bright”
KOL_KLASYFIKATOROW = {"LDA": TOL[0], "SVM": TOL[1], "RF": TOL[2], "MLP": TOL[3], "KNN": TOL[4], "DT": TOL[5]}
KOD_BRAK_ODPOWIEDZI = 75                          # skrypt zapytał o kolejną odpowiedź menu (lista się skończyła)
TOL_ACC = 1e-12                                   # remis ACC (wartości z pliku UCZENIE – 2 miejsca)
WZORZEC_MODELU = re.compile(r"^MODEL_(?P<N>\d+)_(?P<M>[A-Za-z]+)_(?P<K>[A-Za-z]+)$")

DOMYSLNA_KONFIGURACJA = {
    "zatwierdzone": False,                        # dyrektor: true po sprawdzeniu wypełnienia i zgodności (faza 1–3)
    "skrypt_walidacji": None,                     # ścieżka względem materialy\
    "skrypt_ewaluacji": None,
    "sha256_skryptu_walidacji": None,
    "sha256_skryptu_ewaluacji": None,
    "odpowiedzi_walidacja": [],                   # odpowiedzi na input() (jeśli skrypt ma menu)
    "odpowiedzi_ewaluacja": [],
    # podstawienia: nazwa zmiennej w skrypcie → rola wartości (01 proponuje z analizy AST; dyrektor sprawdza)
    #   walidacja: symbole | acc | etykiety;   ewaluacja: slownik_modeli | nazwy_modeli | liczby_cech |
    #   pliki_testowe | klasy | symbole_klas
    "podstawienia_walidacja": {},
    "podstawienia_wywolan_walidacja": {},         # wywołanie → rola, np. {"plt.ylim": "zakres_y"} (oś Y na sztywno)
    "podstawienia_ewaluacja": {},
    "klucze_slownika_modeli": {},                 # klucz słownika (np. "model_name") → rola (nazwy_modeli, …)
    "ksztalt_wartosci": "lista",                  # "lista" albo "skalar" (jeden model – pojedyncza wartość)
    "format_symbolu": "{N}_{M}_{K}",              # symbol modelu na wykresie walidacji (jak u prowadzącego: 12_RFE_RF)
    "kolejnosc_wykresu": "liczba_cech",           # kolejność słupków: "liczba_cech" (jak w przykładzie prowadzącego –
                                                  # rosnąco N, potem nazwa) albo "metody" (FISHER … RFE)
    "format_acc": "int",                          # "int" (45), "float" (45.0), "ulamek" (0.45)
    "format_etykiety": "{acc}",                   # etykieta nad słupkiem (u prowadzącego '79')
    "zakres_y_marginesy": [1, 1],                 # oś Y: min(ACC) − 1 … max(ACC) + 1 (u prowadzącego 77–82 dla 78–81)
    "zakres_y_min_szerokosc": 5,                  # … ale nie węższy niż 5 p.p. (jak u prowadzącego: podziałka co 1 %)
    "format_nazwy_modelu": "MODEL_{N}_{M}_{K}",   # nazwa modelu w słowniku skryptu ewaluacji (+ rozszerzenie?)
    "format_pliku_testowego": "DATA_{M}_TEST.csv",
    "rozszerzenia_modeli": [".sav"],              # kopie modelu w praca\ewaluacja (bajt w bajt) – jak w nazwach
                                                  # w skrypcie prowadzącego (MODEL_23_ANOVA_RF.sav)
    "podkatalog_modeli": "",                      # gdy skrypt czyta modele z podfolderu katalogu roboczego
    "podkatalog_danych": "",                      # gdy skrypt czyta zbiory testowe z podfolderu
    "podkatalog_modeli_w_nazwie": "",             # gdy katalog jest częścią nazwy modelu w słowniku (przykład)
    "podkatalog_danych_w_nazwie": "",             # gdy katalog jest częścią nazwy pliku testowego w słowniku
    "kopia_reczna_walidacji": None,               # awaryjnie: ręcznie przygotowana kopia (ścieżka względem ROOT)
    "kopia_reczna_ewaluacji": None,
    "symbole_klas": SYMBOLE_KLAS,
    "regula_walidacji": "acc_n",                  # "acc_n": max ACC → mniej cech → remis: wszystkie (lab 5)
                                                  # "acc": max ACC → remis: wszystkie
    "agregacja": "auto",                          # "auto" (reguła 10 p.p.), "macro", "weighted"
    "prog_nierownowagi_pp": 10.0,                 # różnica udziałów klas (max − min) w punktach procentowych
    "wycisz_ostrzezenia": True,
    "rysunki_dpi": 144,                           # jak wykres w Spyderze (rysunki prowadzącego: 144 dpi)
    "rysunki_rozmiar": [8.0, 6.0],                # jak w środowisku prowadzącego: jego wykres walidacji (1067×1087 px
                                                  # przy 144 dpi) odtwarza się dokładnie przy 8 × 6 cali
    "nazwa_wydruku_ewaluacji": "Evaluation_results.txt",   # jak u prowadzącego
    "uwagi": [],
}


# ----------------------------------------------------------------------------------------------- pliki, json
def wzgl(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(p)


def czytaj_json(p: Path, domyslnie=None):
    p = Path(p)
    if not p.exists():
        return domyslnie
    return json.loads(p.read_text(encoding="utf-8"))


def _dom(o):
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
    if isinstance(o, (set, tuple)):
        return list(o)
    return str(o)


def zapisz_json(p: Path, obj) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=_dom), encoding="utf-8")
    for _ in range(20):                           # Windows: plik chwilowo otwarty przez czytelnika
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.25)
    os.replace(tmp, p)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def znacznik_czasu() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def archiwizuj(pliki, powod: str) -> Path | None:
    """Przenosi pliki/katalogi do qc/archiwum_<czas>/<powod>/ (nic nie jest usuwane)."""
    pliki = [Path(p) for p in pliki if Path(p).exists()]
    if not pliki:
        return None
    cel = QC / f"archiwum_{znacznik_czasu()}" / powod
    cel.mkdir(parents=True, exist_ok=True)
    for p in pliki:
        dst = cel / p.name
        i = 1
        while dst.exists():
            dst = cel / f"{p.stem}__{i}{p.suffix}"
            i += 1
        shutil.move(str(p), str(dst))
    return cel


def dz(x, n: int = 2) -> str:
    """Liczba z przecinkiem dziesiętnym (teksty po polsku)."""
    return f"{x:.{n}f}".replace(".", ",")


def bez_ogonkow(t: str) -> str:
    tab = str.maketrans("ĄĆĘŁŃÓŚŹŻąćęłńóśźż", "ACELNOSZZacelnoszz")
    return str(t).translate(tab)


# ----------------------------------------------------------------------------------------------- konfiguracja
def wczytaj_konfiguracje(wymagaj_zatwierdzenia: bool = False) -> dict:
    k = json.loads(json.dumps(DOMYSLNA_KONFIGURACJA))
    k.update(czytaj_json(KONFIG, {}) or {})
    if wymagaj_zatwierdzenia and not k.get("zatwierdzone"):
        raise SystemExit(f"{wzgl(KONFIG)}: \"zatwierdzone\": false – najpierw fazy 1–3 (sprawdzenie wypełnienia "
                         f"skryptów prowadzącego i zgodności z kontrolą niezależną), potem \"zatwierdzone\": true "
                         f"(ZADANIE_LAB6.md p. 7).")
    return k


def sciezka_skryptu(konf: dict, rola: str) -> Path | None:
    """rola: "walidacji" | "ewaluacji" → oryginał skryptu prowadzącego (ścieżka względem materialy\\)."""
    rel = konf.get(f"skrypt_{rola}")
    if not rel:
        return None
    p = Path(rel)
    if p.is_absolute():
        return p
    for baza in (MATERIALY, ROOT, SRC):
        if (baza / p).exists():
            return baza / p
    return MATERIALY / p


# ----------------------------------------------------------------------------------------------- lab 5
def znajdz_lab5() -> Path:
    kand = [Path(os.environ["NPZ_LAB5"])] if os.environ.get("NPZ_LAB5") else []
    kand.append(ROOT.parent / "NPZ_lab5")
    for p in kand:
        if (p / "wyniki" / "najlepsze_modele.csv").is_file():
            return p.resolve()
    raise SystemExit("STOP: nie znaleziono projektu lab 5 (wyniki/najlepsze_modele.csv). Ustaw zmienną NPZ_LAB5.")


def czytaj_najlepsze_lab5():
    """dane/najlepsze_modele_lab5.csv (kopia wyniki/najlepsze_modele.csv z lab 5) → DataFrame."""
    import pandas as pd
    p = DANE / "najlepsze_modele_lab5.csv"
    if not p.exists():
        raise SystemExit(f"Brak {wzgl(p)} – najpierw 01_przygotuj.py.")
    df = pd.read_csv(p, sep=";", dtype={"ACC": float, "N": int}, keep_default_na=False)
    for c in ("najlepszy_dla_metody", "najlepszy_ogolnie"):
        df[c] = df[c].astype(str).str.strip().str.lower().isin(["true", "1", "tak", "yes"])
    return df


def rozbierz_model(nazwa: str) -> dict:
    """„MODEL_12_SBS_RF(.sav)” → {N: 12, M: "SBS", K: "RF"}."""
    s = Path(str(nazwa)).name
    for r in (".sav", ".pkl", ".joblib"):
        if s.lower().endswith(r):
            s = s[: -len(r)]
    m = WZORZEC_MODELU.match(s)
    if not m:
        raise ValueError(f"Nazwa modelu spoza wzorca MODEL_<N>_<METODA>_<KLASYFIKATOR>: {nazwa}")
    return dict(N=int(m["N"]), M=m["M"].upper(), K=m["K"].upper())


def symbol(model: str) -> str:
    """Symbol modelu jak w dokumentach prowadzącego: nazwa pliku bez „MODEL_” i rozszerzenia (12_SBS_RF)."""
    s = Path(str(model)).stem if str(model).lower().endswith((".sav", ".pkl")) else str(model)
    return s[len("MODEL_"):] if s.upper().startswith("MODEL_") else s


def plik_test(m: str) -> Path:
    return DANE / f"DATA_{m}_TEST.csv"


def plik_train(m: str) -> Path:
    return DANE / f"DATA_{m}_TRAIN.csv"


def wczytaj_zbior(p: Path, n: int | None = None):
    """(X – pierwsze n kolumn cech, y – kolumna F, nazwy wszystkich cech) z pliku DATA_*.csv (';', kropka)."""
    import pandas as pd
    df = pd.read_csv(p, sep=";", decimal=".")
    if df.columns[-1] != ETYKIETA:
        raise SystemExit(f"{p.name}: ostatnia kolumna to „{df.columns[-1]}”, oczekiwano „{ETYKIETA}”.")
    cechy = list(df.columns[:-1])
    X = df.iloc[:, : (n if n else len(cechy))]
    return X, df.iloc[:, -1].astype(int), cechy


def wczytaj_model(p: Path):
    import pickle
    try:
        with open(p, "rb") as f:
            return pickle.load(f)
    except Exception:
        import joblib
        return joblib.load(p)


def wersja_pakietu(nazwa: str) -> str | None:
    from importlib import metadata
    try:
        return metadata.version(nazwa)
    except metadata.PackageNotFoundError:
        return None


def wersje_lab5() -> dict:
    """Wersje pakietów z dane/requirements-lock-lab5.txt (kopia src/requirements-lock.txt z lab 5)."""
    p = DANE / "requirements-lock-lab5.txt"
    if not p.exists():
        return {}
    w = {}
    for linia in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_.\-]+)\s*==\s*([^\s;#]+)", linia)
        if m:
            w[m.group(1).lower().replace("_", "-")] = m.group(2)
    return w


# ----------------------------------------------------------------------------------------------- reguły
def najlepsze_walidacja(wiersze: list[dict], regula: str = "acc_n") -> list[dict]:
    """Reguła prowadzącego (lab 5 i 6): max ACC (wartość z pliku UCZENIE, 2 miejsca); przy remisie – mniejsza
    liczba cech („bo jest prostszy”); remis ACC i N → wszystkie. regula="acc": tylko max ACC (remis → wszystkie)."""
    mx = max(w["ACC"] for w in wiersze)
    kand = [w for w in wiersze if abs(mx - w["ACC"]) <= TOL_ACC]
    if regula == "acc_n":
        mn = min(w["N"] for w in kand)
        kand = [w for w in kand if w["N"] == mn]
    return kand


def decyzja_agregacji(udzialy: dict, prog_pp: float, tryb: str = "auto") -> dict:
    """Zapis zajęć: klasy zrównoważone → średnia makro; istotna nierównowaga („co najmniej 10% różnicy”) → ważona.
    Interpretacja: różnica udziałów najliczniejszej i najmniej licznej klasy w punktach procentowych."""
    u = [100.0 * v for v in udzialy.values()]
    roznica = max(u) - min(u)
    iloraz = max(u) / min(u) if min(u) > 0 else float("inf")
    if tryb in ("macro", "weighted"):
        wybor, powod = tryb, "ustawione w konfiguracja.json"
    elif roznica >= prog_pp:
        wybor, powod = "weighted", f"różnica udziałów {dz(roznica, 1)} p.p. ≥ {prog_pp:g} p.p."
    else:
        wybor, powod = "macro", f"różnica udziałów {dz(roznica, 1)} p.p. < {prog_pp:g} p.p."
    return dict(agregacja=wybor, roznica_pp=roznica, iloraz_max_min=iloraz, prog_pp=prog_pp, powod=powod,
                udzial_max_proc=max(u), udzial_min_proc=min(u))


def ranking_ewaluacji(wiersze: list[dict], miejsca: int = 2) -> list[dict]:
    """Zapis zajęć: dokładność → czułość → F1 (wartości z raportu klasyfikacji – 2 miejsca, jak czyta prowadzący).
    Zwraca wiersze posortowane; pole „miejsce” (remis we wszystkich trzech → to samo miejsce)."""
    def klucz(w):
        return (round(w["dokladnosc"], miejsca), round(w["czulosc"], miejsca), round(w["f1"], miejsca))
    s = sorted(wiersze, key=klucz, reverse=True)
    poprz, miejsce = None, 0
    for i, w in enumerate(s, 1):
        if klucz(w) != poprz:
            miejsce = i
            poprz = klucz(w)
        w["miejsce"] = miejsce
    return s


# ----------------------------------------------------------------------------------------------- raport klasyfikacji
_LICZBA = r"(\d+(?:\.\d+)?)"


def parsuj_raporty(tekst: str) -> list[dict]:
    """Wydruk classification_report (jeden lub kilka raportów, np. kolejne modele) → lista słowników:
    {klasy: {etykieta: {precision, recall, f1, support}}, accuracy, macro, weighted, miejsca, poczatek, koniec}.
    Raport kończy wiersz „weighted avg”. Etykiety klas mogą mieć spacje (target_names)."""
    raporty, biez = [], None
    for nr, linia in enumerate(tekst.splitlines()):
        s = linia.rstrip()
        if re.match(r"^\s*precision\s+recall\s+f1-score\s+support\s*$", s):
            biez = dict(klasy={}, accuracy=None, macro=None, weighted=None, miejsca=None, poczatek=nr)
            continue
        if biez is None:
            continue
        m = re.match(r"^\s*accuracy\s+" + _LICZBA + r"\s+(\d+)\s*$", s)
        if m:
            biez["accuracy"] = float(m.group(1))
            biez["support"] = int(m.group(2))
            continue
        m = re.match(r"^\s*(macro avg|weighted avg)\s+" + _LICZBA + r"\s+" + _LICZBA + r"\s+" + _LICZBA
                     + r"\s+(\d+)\s*$", s)
        if m:
            d = dict(precision=float(m.group(2)), recall=float(m.group(3)), f1=float(m.group(4)),
                     support=int(m.group(5)))
            biez["macro" if m.group(1) == "macro avg" else "weighted"] = d
            if m.group(1) == "weighted avg":
                biez["koniec"] = nr
                dzies = [len(x.split(".")[1]) for x in m.groups()[1:4] if "." in x]
                biez["miejsca"] = max(dzies) if dzies else 0
                raporty.append(biez)
                biez = None
            continue
        m = re.match(r"^\s*(.+?)\s+" + _LICZBA + r"\s+" + _LICZBA + r"\s+" + _LICZBA + r"\s+(\d+)\s*$", s)
        if m:
            biez["klasy"][m.group(1).strip()] = dict(precision=float(m.group(2)), recall=float(m.group(3)),
                                                     f1=float(m.group(4)), support=int(m.group(5)))
    return raporty


def parsuj_macierze(tekst: str, k: int) -> list[list[list[int]]]:
    """Macierze pomyłek wypisane przez numpy ([[ 73  20 …] [ …]]) – k × k liczb całkowitych."""
    wynik = []
    for blok in re.finditer(r"\[\s*\[[\d\s\[\],]+\]\s*\]", tekst):
        liczby = [int(x) for x in re.findall(r"\d+", blok.group(0))]
        if len(liczby) == k * k:
            wynik.append([liczby[i * k:(i + 1) * k] for i in range(k)])
    return wynik


# ----------------------------------------------------------------------------------------------- matplotlib
def czcionka_matplotlib():
    import logging
    import matplotlib
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    matplotlib.rcParams["font.family"] = "serif"
    matplotlib.rcParams["font.serif"] = ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    matplotlib.rcParams["axes.formatter.use_locale"] = False


# ----------------------------------------------------------------------------------------------- system
def nie_usypiaj(wlacz: bool = True) -> None:
    """Windows: komputer i ekran nie zasną, dopóki działa proces (ustawienia systemu bez zmian)."""
    if os.name != "nt":
        return
    import ctypes
    flagi = 0x80000000 | (0x00000001 | 0x00000002 if wlacz else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flagi)


def zabij_drzewo(p: subprocess.Popen) -> None:
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    else:
        import signal
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except Exception:
            p.kill()


# ----------------------------------------------------------------------------------------------- uruchamianie
# Skrypt prowadzącego wykonywany przez runpy (jak „Run file” w Spyderze) z podmienionym input(): odpowiedzi menu
# z listy (każde pytanie i odpowiedź trafiają do dziennika). Gdy odpowiedzi się skończą – koniec procesu z kodem 75,
# więc skrypt nigdy nie zawiśnie na input(). Z wykresami: plt.show() zapisuje otwarte rysunki do PNG (jak „Zapisz
# rysunek” w panelu Plots Spydera), backend Agg – żadne okno się nie otwiera.
BOOTSTRAP = r'''
import builtins, gc, io, json, os, runpy, sys
_cfg = json.loads(sys.argv[1])
_odp = list(_cfg.get("odpowiedzi") or [])
_kat_wyk = _cfg.get("wykresy")
_prefiks = _cfg.get("prefiks") or "wykres"
_zapisane = set()
_nr = [0]
_brak = [0]

def _zapisz_rysunki():
    if not _kat_wyk:
        return
    try:
        import matplotlib.pyplot as plt
    except Exception:
        return
    for n in plt.get_fignums():
        f = plt.figure(n)
        if id(f) in _zapisane:
            continue
        _zapisane.add(id(f))
        _nr[0] += 1
        os.makedirs(_kat_wyk, exist_ok=True)
        p = os.path.join(_kat_wyk, "%s_%d.png" % (_prefiks, _nr[0]))
        try:
            f.savefig(p, dpi=_cfg.get("dpi") or 144, bbox_inches="tight")   # jak wykres w panelu Plots Spydera
            print("[02_uruchom] zapisano rysunek skryptu: " + p, flush=True)
        except Exception as e:
            print("[02_uruchom] nie zapisano rysunku: %r" % (e,), flush=True)
        try:
            plt.close(f)
        except Exception:
            pass

if _kat_wyk:
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["figure.figsize"] = _cfg.get("rozmiar") or [8.0, 6.0]
    import matplotlib.pyplot as _plt
    def _show(*a, **k):
        _zapisz_rysunki()
    _plt.show = _show

def _input(prompt=""):
    sys.stdout.write(str(prompt))
    sys.stdout.flush()
    if _odp:
        a = _odp.pop(0)
        print(a + "    [02_uruchom: odpowiedź z listy]", flush=True)
        return a
    _brak[0] += 1
    print("\n[02_uruchom] skrypt czeka na kolejną odpowiedź menu – brak na liście; koniec procesu (kod 75)",
          flush=True)
    _zapisz_rysunki()
    if _brak[0] == 1:
        raise SystemExit(75)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(75)

builtins.input = _input
sys.argv = [_cfg["skrypt"]]
try:
    runpy.run_path(_cfg["skrypt"], run_name="__main__")
finally:
    _zapisz_rysunki()
'''


def migawka(kat: Path) -> dict:
    return {str(p.relative_to(kat)): (p.stat().st_mtime, p.stat().st_size) for p in Path(kat).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts}


RE_ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")         # np. print("\033[2J") – czyszczenie konsoli w skryptach


def uruchom_skrypt(skrypt: Path, katalog: Path, nazwa: str, odpowiedzi: list[str] | None = None,
                   wykresy: bool = False, limit_h: float = 2.0, wycisz_ostrzezenia: bool = False,
                   surowy: Path | None = None, echo: bool = True, dpi: int = 144,
                   rozmiar: list | None = None) -> dict:
    """Uruchamia skrypt prowadzącego (kopia robocza) w katalogu roboczym; dziennik qc/logi/<nazwa>.txt (każdy
    wiersz z czasem); surowy – czysty wydruk konsoli (bez czasów i wierszy uruchamiacza), np. wyniki ewaluacji
    do pliku tekstowego. Rysunki przy plt.show() → qc/wykresy/<nazwa>_<n>.png. Zwraca kod, czas, nowe pliki."""
    katalog = Path(katalog).resolve()
    skrypt = Path(skrypt)
    skrypt = (skrypt if skrypt.is_absolute() else katalog / skrypt).resolve()
    if not skrypt.exists():
        raise SystemExit(f"Brak skryptu {skrypt}")
    LOGI.mkdir(parents=True, exist_ok=True)
    log = LOGI / f"{nazwa}.txt"
    for stary in WYKRESY_QC.glob(f"{nazwa}_*.png") if WYKRESY_QC.exists() else []:
        archiwizuj([stary], f"wykresy_{nazwa}")
    przed = migawka(katalog)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", MPLBACKEND="Agg")
    if wycisz_ostrzezenia:
        env["PYTHONWARNINGS"] = "ignore"
    cfg = dict(skrypt=str(skrypt), odpowiedzi=list(odpowiedzi or []),
               wykresy=str(WYKRESY_QC) if wykresy else None, prefiks=nazwa, dpi=dpi, rozmiar=rozmiar or [8.0, 6.0])
    cmd = [sys.executable, "-u", "-c", BOOTSTRAP, json.dumps(cfg, ensure_ascii=False)]
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000 | 0x00000200           # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    start = datetime.now()
    if echo:
        print(f"[{start:%H:%M:%S}] start: {skrypt.name} (katalog {wzgl(katalog)}) → dziennik {wzgl(log)}"
              + (f"; odpowiedzi menu: {odpowiedzi}" if odpowiedzi else ""), flush=True)
    t0 = time.time()
    przerwany = False
    g = open(surowy, "w", encoding="utf-8", newline="") if surowy else None
    with open(log, "w", encoding="utf-8", newline="") as f:
        f.write(f"# {skrypt} | katalog {katalog} | start {start:%Y-%m-%d %H:%M:%S} | odpowiedzi {odpowiedzi}\n")
        f.flush()
        blokada = threading.Lock()
        p = subprocess.Popen(cmd, cwd=str(katalog), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1, **kw)

        def przepisuj():
            try:
                for wiersz in p.stdout:
                    w = RE_ANSI.sub("", wiersz.rstrip("\r\n"))
                    with blokada:
                        if f.closed:
                            return
                        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {w}\n")
                        f.flush()
                        if g is not None and "[02_uruchom" not in w:
                            g.write(w + "\n")
                            g.flush()
            except Exception:
                return

        watek = threading.Thread(target=przepisuj, daemon=True)
        watek.start()
        while p.poll() is None:
            time.sleep(0.5)
            if time.time() - t0 > limit_h * 3600:
                zabij_drzewo(p)
                przerwany = True
                break
        kod = p.wait()
        watek.join(timeout=20)
        with blokada:
            if przerwany:
                f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] [02_uruchom] PRZEKROCZONY LIMIT {limit_h} h – "
                        f"proces przerwany\n")
            f.write(f"# koniec {datetime.now():%Y-%m-%d %H:%M:%S} | kod {kod}\n")
    if g is not None:
        g.close()
    czas = time.time() - t0
    po = migawka(katalog)
    nowe = sorted(k for k, m in po.items() if k not in przed or przed[k] != m)
    rysunki = sorted(WYKRESY_QC.glob(f"{nazwa}_*.png"), key=lambda q: int(re.findall(r"_(\d+)\.png$", q.name)[0])) \
        if WYKRESY_QC.exists() else []
    nowy = not (LOGI / "czasy.csv").exists()
    with open(LOGI / "czasy.csv", "a", encoding="utf-8", newline="") as h:
        w = csv.writer(h)
        if nowy:
            w.writerow(["etykieta", "skrypt", "start", "koniec", "czas_s", "kod_wyjscia", "nowe_lub_zmienione_pliki"])
        w.writerow([nazwa, skrypt.name, f"{start:%Y-%m-%d %H:%M:%S}", f"{datetime.now():%Y-%m-%d %H:%M:%S}",
                    round(czas, 1), kod, " | ".join(nowe)[:2000]])
    return dict(nazwa=nazwa, kod=kod, czas_s=czas, start=start, nowe=nowe, log=log, przerwany=przerwany,
                rysunki=rysunki, surowy=surowy)


def ogon_dziennika(log: Path, n: int = 25) -> list[str]:
    try:
        return Path(log).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []
