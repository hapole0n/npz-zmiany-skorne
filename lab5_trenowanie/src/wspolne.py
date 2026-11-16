"""Wspólne ścieżki, parametry i funkcje pomocnicze – laboratorium 5 (trenowanie modeli klasyfikacyjnych).

Lab 5: 6 par plików DATA_<METODA>_TRAIN/TEST.csv z lab 4 (22 cechy uporządkowane wg rankingu metody selekcji + F)
→ skrypt prowadzącego uczenieModeli.py: dla każdej metody selekcji i każdego z 6 klasyfikatorów (LDA, SVM, RF, MLP,
KNN, DT) GridSearchCV (10-krotna walidacja krzyżowa) dla k = 2…d pierwszych cech rankingu → modele MODEL_<k>_<M>_<K>.sav
i pliki UCZENIE_<M>_<K>.csv (N, ACC, hiperparametry) → wybór najlepszych modeli (max ACC, przy remisie mniej cech).
Zbiór testowy NIE jest używany (ewaluacja – następne zajęcia).
"""
from __future__ import annotations

import ast
import csv
import gc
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
WYKRESY_QC = QC / "wykresy"
MATERIALY = ROOT / "materialy"                    # kopia materiałów prowadzącego (tylko odczyt)
PROGRAMY = MATERIALY / "PROGRAMY"
DANE = ROOT / "dane"                              # 12 plików DATA_<M>_TRAIN/TEST.csv z lab 4 (tylko odczyt)
PRACA = ROOT / "praca"
PRACA_UCZ = PRACA / "uczenie"                     # kopie uczenieModeli_<K>.py + bieżący DATA_<M>_TRAIN.csv
PRACA_WYK = PRACA / "wykres"                      # kopia wykresUczenia.py + 6 plików UCZENIE bieżącej metody
PRACA_POM = PRACA / "pomiar"                      # pomiar czasu (03) na danych przyciętych do kilku cech
WYNIKI = ROOT / "wyniki"
WYNIKI_UM = WYNIKI / "WYNIKI UCZENIA MODELI"      # nazwy folderów jak w materiałach prowadzącego
NAJLEPSZE = WYNIKI / "NAJLEPSZE MODELE"           # najlepsze modele serii (jak w przykładzie prowadzącego)
WYKRESY = WYNIKI / "WYKRESY UCZENIA"              # wykresy ze skryptu wykresUczenia.py
TABELA_NAJLEPSZYCH = WYNIKI / "najlepsze_modele.csv"
SPRAW = ROOT / "sprawozdanie"
RYSUNKI = SPRAW / "rysunki"
KONFIG = ROOT / "konfiguracja.json"               # ustalenia o skryptach prowadzącego (01 → sprawdza dyrektor)
STAN_KOLEJKI = QC / "kolejka_stan.json"
STOP_KOLEJKI = QC / "STOP_KOLEJKI"
KOLEJKA_CSV = QC / "kolejka.csv"

METODY = ["FISHER", "ANOVA", "RELIEF", "SFS", "SBS", "RFE"]
NAZWY_METOD = {"FISHER": "Fisher", "ANOVA": "ANOVA", "RELIEF": "ReliefF", "SFS": "SFS", "SBS": "SBS", "RFE": "RFE"}
FOLDERY_METOD = {"FISHER": "01 Fisher", "ANOVA": "02 Anova", "RELIEF": "03 Relief", "SFS": "04 Sfs",
                 "SBS": "05 Sbs", "RFE": "06 Rfe"}             # domyślnie; 01 odczytuje nazwy z materiałów
KLASYFIKATORY = ["LDA", "SVM", "KNN", "DT", "MLP", "RF"]       # kolejność jak w skrypcie i na wykresie prowadzącego
NAZWY_KLAS = {"LDA": "liniowa analiza dyskryminacyjna", "SVM": "maszyna wektorów nośnych",
              "RF": "las losowy", "MLP": "perceptron wielowarstwowy", "KNN": "k najbliższych sąsiadów",
              "DT": "drzewo decyzyjne"}
ESTYMATORY = {                                                # klasa scikit-learn → kod klasyfikatora
    "LinearDiscriminantAnalysis": "LDA", "SVC": "SVM", "LinearSVC": "SVM", "NuSVC": "SVM",
    "RandomForestClassifier": "RF", "MLPClassifier": "MLP", "KNeighborsClassifier": "KNN",
    "DecisionTreeClassifier": "DT"}
KOLEJNOSC_DOMYSLNA = ["LDA", "KNN", "DT", "RF", "SVM", "MLP"]   # szybkie najpierw (03 może ją zmienić)
ETYKIETA = "F"
KLASY = {
    0: dict(pl="Znamię barwnikowe", skrot="Znamię"),
    1: dict(pl="Brodawka łojotokowa", skrot="Brodawka łoj."),
    2: dict(pl="Czerniak złośliwy", skrot="Czerniak"),
    3: dict(pl="Rak kolczystokomórkowy", skrot="SCC"),
    4: dict(pl="Rak podstawnokomórkowy", skrot="BCC"),
}
TOL = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"]   # Paul Tol „bright”
KOL_KLAS = {"LDA": TOL[0], "SVM": TOL[1], "RF": TOL[2], "MLP": TOL[3], "KNN": TOL[4], "DT": TOL[5]}
ZNACZNIKI = {"LDA": "o", "SVM": "s", "RF": "^", "MLP": "D", "KNN": "v", "DT": "P"}
KOD_BRAK_ODPOWIEDZI = 75                                      # skrypt zapytał o kolejną odpowiedź menu
TOL_ACC = 1e-12                                               # remis ACC (wartości z pliku UCZENIE)

DOMYSLNA_KONFIGURACJA = {
    "zatwierdzone": False,
    "skrypt_uczenia": "uczenieModeli.py",
    "skrypt_wykresu": "wykresUczenia.py",
    "sha256_skryptu_uczenia": None,
    "funkcje": {k: k.lower() for k in KLASYFIKATORY},          # nazwa funkcji klasyfikatora wywoływanej w main()
    "odpowiedzi_uczenie": {m: [str(i), "t"] for i, m in enumerate(METODY, 1)},
    "odpowiedzi_wykres": {m: [str(i)] for i, m in enumerate(METODY, 1)},
    "plik_danych": "DATA_{M}_TRAIN.csv",                       # ścieżka względem katalogu roboczego skryptu
    "kopiuj_test": False,                                      # True tylko gdy skrypt wymaga obecności pliku TEST
    "kopiuj_wszystkie_dane": False,                            # True gdy skrypt wczytuje pliki TRAIN wszystkich metod
    "plik_danych_test": "DATA_{M}_TEST.csv",
    "wzorzec_modelu": "MODEL_{k}_{M}_{K}.sav",
    "wzorzec_uczenia": "UCZENIE_{M}_{K}.csv",
    "kody_metod_w_nazwach": {m: m for m in METODY},
    "kody_klasyfikatorow_w_nazwach": {k: k for k in KLASYFIKATORY},
    "pliki_wykresu": "UCZENIE_{M}_{K}.csv",                   # pliki czytane przez wykresUczenia.py (obok skryptu)
    "k_min": 2,
    "k_max_przesuniecie": 0,                                   # k_max = d − przesunięcie (d = liczba cech)
    "cv": 10,
    "scoring": "accuracy",
    "wycisz_ostrzezenia": True,
    "limit_serii_h": 12.0,
    "kolejnosc_klasyfikatorow": KOLEJNOSC_DOMYSLNA,
    "foldery_metod": FOLDERY_METOD,
    "foldery_klasyfikatorow": {k: k for k in KLASYFIKATORY},
    "najlepsze_modele_zakres": "serie",                        # "serie": najlepszy model każdej z 36 serii (wiersze
                                                               # 6 tabel – jak w przykładowym folderze prowadzącego);
                                                               # "metody": tylko najlepsze modele metod (≥ 6)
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
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        time.sleep(0.5)                                        # zapis w toku (stan kolejki) – druga próba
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
    for _ in range(20):                                        # Windows: plik chwilowo otwarty przez czytelnika
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.25)
    os.replace(tmp, p)


def zapisz_csv(df, p: Path, **kw) -> None:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(p, index=False, encoding="utf-8", **kw)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def znacznik_czasu() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def archiwizuj(pliki, powod: str) -> Path | None:
    """Przenosi pliki do qc/archiwum_<czas>/<powod>/ (nic nie jest usuwane)."""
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


# ----------------------------------------------------------------------------------------------- konfiguracja
def wczytaj_konfiguracje(wymagaj_zatwierdzenia: bool = False) -> dict:
    k = json.loads(json.dumps(DOMYSLNA_KONFIGURACJA))
    k.update(czytaj_json(KONFIG, {}) or {})
    if wymagaj_zatwierdzenia and not k.get("zatwierdzone"):
        raise SystemExit(f"{wzgl(KONFIG)}: \"zatwierdzone\": false – najpierw faza 1–2 (analiza skryptu i przebieg "
                         f"próbny), potem ustaw \"zatwierdzone\": true (ZADANIE_LAB5.md p. 7.1).")
    return k


def kod_m(konf: dict, m: str) -> str:
    return konf["kody_metod_w_nazwach"].get(m, m)


def kod_k(konf: dict, k: str) -> str:
    return konf["kody_klasyfikatorow_w_nazwach"].get(k, k)


def nazwa_modelu(konf: dict, m: str, kl: str, k: int) -> str:
    return konf["wzorzec_modelu"].format(k=k, M=kod_m(konf, m), K=kod_k(konf, kl))


def nazwa_uczenia(konf: dict, m: str, kl: str) -> str:
    return konf["wzorzec_uczenia"].format(M=kod_m(konf, m), K=kod_k(konf, kl))


def wzorzec_regex(wzorzec: str, **stale) -> re.Pattern:
    """„MODEL_{k}_{M}_{K}.sav” → wyrażenie regularne (k – liczba; podane stałe wstawione dosłownie)."""
    czesci = re.split(r"(\{[A-Za-z]+\})", wzorzec)
    wynik = ""
    for c in czesci:
        m = re.fullmatch(r"\{([A-Za-z]+)\}", c)
        if not m:
            wynik += re.escape(c)
        elif m.group(1) == "k":
            wynik += r"(?P<k>\d+)"
        elif m.group(1) in stale:
            wynik += re.escape(str(stale[m.group(1)]))
        else:
            wynik += r"(?P<%s>[^\\/]+?)" % m.group(1)
    return re.compile("^" + wynik + "$", re.IGNORECASE)


def folder_serii(konf: dict, m: str, kl: str) -> Path:
    return WYNIKI_UM / konf["foldery_metod"].get(m, FOLDERY_METOD[m]) / konf["foldery_klasyfikatorow"].get(kl, kl)


def zakres_k(konf: dict, d: int) -> list[int]:
    return list(range(int(konf.get("k_min", 2)), d - int(konf.get("k_max_przesuniecie", 0)) + 1))


def skrypt_kopii(kl: str) -> Path:
    return PRACA_UCZ / f"uczenieModeli_{kl}.py"


# ----------------------------------------------------------------------------------------------- dane z lab 4
def znajdz_lab4() -> Path:
    kand = [Path(os.environ["NPZ_LAB4"])] if os.environ.get("NPZ_LAB4") else []
    kand.append(ROOT.parent / "NPZ_lab4")
    for p in kand:
        if (p / "wyniki" / "WYNIKI SELEKCJI CECH").is_dir():
            return p.resolve()
    raise SystemExit("Nie znaleziono projektu lab 4 (wyniki/WYNIKI SELEKCJI CECH). Ustaw zmienną NPZ_LAB4.")


def plik_train(m: str) -> Path:
    return DANE / f"DATA_{m}_TRAIN.csv"


def wczytaj_train(m: str):
    """(X, y, nazwy cech) z dane/DATA_<M>_TRAIN.csv – tylko zbiór treningowy."""
    import pandas as pd
    df = pd.read_csv(plik_train(m), sep=";", decimal=".")
    return df.iloc[:, :-1], df.iloc[:, -1], list(df.columns[:-1])


def liczba_cech(m: str) -> int:
    with open(plik_train(m), encoding="utf-8-sig") as f:
        return len(f.readline().rstrip("\r\n").split(";")) - 1


# ----------------------------------------------------------------------------------------------- pliki UCZENIE
def wykryj_format(p: Path) -> dict:
    surowy = Path(p).read_bytes()[:200_000]
    for kod in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            tekst = surowy.decode(kod)
            break
        except UnicodeDecodeError:
            continue
    linie = [l for l in tekst.splitlines() if l.strip()][:50]
    naj = None
    for sep in [";", "\t", ","]:
        dl = [len(w) for w in csv.reader(linie, delimiter=sep)]
        if not dl or max(dl) < 2:
            continue
        moda = max(set(dl), key=dl.count)
        ocena = (dl.count(moda) / len(dl), -[";", "\t", ","].index(sep), moda)
        if naj is None or ocena > naj[0]:
            naj = (ocena, sep)
    sep = naj[1] if naj else ";"
    wiersze = list(csv.reader(linie, delimiter=sep))
    pierwszy = wiersze[0] if wiersze else []
    liczbowe = sum(bool(re.match(r"^\s*[-+]?\d*[.,]?\d+([eE][-+]?\d+)?\s*$", t)) for t in pierwszy)
    return dict(sep=sep, kodowanie=kod, naglowek=liczbowe < max(1, len(pierwszy)) / 2 and not
                re.match(r"^\s*\d+\s*$", pierwszy[0] if pierwszy else ""))


def _liczba(t: str):
    t = str(t).strip().replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def czytaj_uczenie(p: Path, konf: dict | None = None):
    """Plik UCZENIE_<M>_<K>.csv → DataFrame [N, ACC, PARAMS, ACC_TEKST] + opis rozpoznanego zapisu.
    Rozpoznaje separator, nagłówek, kolumnę liczby cech (całkowite, rosnące), kolumnę dokładności (ułamki 0–1
    lub procenty), resztę kolumn traktuje jako hiperparametry (jeden słownik albo kolumny „nazwa=wartość”)."""
    import pandas as pd
    f = wykryj_format(p)
    df = pd.read_csv(p, sep=f["sep"], header=0 if f["naglowek"] else None, dtype=str, keep_default_na=False,
                     encoding=f["kodowanie"])
    df = df.loc[:, [c for c in df.columns if not str(c).startswith("Unnamed")] or list(df.columns)]
    kol = list(df.columns)
    nazwy = [str(c).strip().lower() for c in kol]

    def calkowite(c):
        v = [_liczba(x) for x in df[c]]
        return all(x is not None and float(x).is_integer() for x in v) and len(v) > 0

    def ulamki(c):
        v = [_liczba(x) for x in df[c]]
        return all(x is not None for x in v) and len(v) > 0 and not calkowite(c)

    kol_n = next((c for c, n in zip(kol, nazwy) if re.fullmatch(r"n|k|liczba[ _]?cech|ile[ _]?cech|n[ _]?cech|cechy",
                                                                    n) and calkowite(c)), None)
    if kol_n is None:
        kol_n = next((c for c in kol if calkowite(c)), None)
    kol_acc = next((c for c, n in zip(kol, nazwy) if c != kol_n and re.search(r"acc|dok[lł]|score|wynik|trafn", n)
                    and all(_liczba(x) is not None for x in df[c])), None)
    if kol_acc is None:
        kol_acc = next((c for c in kol if c != kol_n and ulamki(c)), None)
    if kol_n is None or kol_acc is None:
        raise ValueError(f"{p.name}: nie rozpoznano kolumn N i ACC (kolumny: {kol})")
    reszta = [c for c in kol if c not in (kol_n, kol_acc)]
    if len(reszta) == 1:
        params = df[reszta[0]].astype(str).str.strip()
    elif reszta:
        params = df[reszta].astype(str).apply(lambda w: ", ".join(f"{c}={w[c]}" for c in reszta), axis=1)
    else:
        params = pd.Series([""] * len(df))
    acc = df[kol_acc].map(_liczba).astype(float)
    procent = bool(acc.max() > 1.5)
    if procent:
        acc = acc / 100.0
    dec = max((len(str(t).strip().replace(",", ".").split(".")[1]) if "." in str(t).replace(",", ".") else 0)
              for t in df[kol_acc])
    wynik = pd.DataFrame({"N": df[kol_n].map(_liczba).astype(int), "ACC": acc, "PARAMS": params.values,
                          "ACC_TEKST": df[kol_acc].astype(str).str.strip().values})
    opis = dict(separator=f["sep"], naglowek=f["naglowek"], kolumna_n=str(kol_n), kolumna_acc=str(kol_acc),
                kolumny_parametrow=[str(c) for c in reszta], acc_w_procentach=procent, miejsca_po_przecinku=dec)
    return wynik, opis


def najlepszy_wiersz(df):
    """Reguła prowadzącego: maksymalna dokładność; przy równej dokładności – mniejsza liczba cech."""
    mx = df["ACC"].max()
    kand = df[(mx - df["ACC"]).abs() <= TOL_ACC]
    return kand.sort_values("N").iloc[0]


def parsuj_parametry(tekst: str) -> dict | None:
    t = str(tekst).strip()
    if not t:
        return {}
    try:
        v = ast.literal_eval(t)
        return v if isinstance(v, dict) else None
    except Exception:
        pass
    wynik = {}
    for c in re.split(r",\s*(?=[A-Za-z_0-9][\w]*\s*[=:])", t):
        if "=" in c or ":" in c:
            k, v = re.split(r"\s*[=:]\s*", c, maxsplit=1)
            try:
                wynik[k.strip().strip("'\"")] = ast.literal_eval(v.strip())
            except Exception:
                wynik[k.strip().strip("'\"")] = v.strip().strip("'\"")
    return wynik or None


def parametry_bez_nazw(d: dict | None) -> bool:
    """Plik UCZENIE bez nagłówka z hiperparametrami w osobnych kolumnach → klucze to numery kolumn."""
    return bool(d) and all(str(k).strip().isdigit() for k in d)


def parametry_z_modelu(model, klucze=None) -> dict:
    """Hiperparametry wybrane przez GridSearchCV odczytane z modelu (.sav): best_params_ albo get_params()
    dla kluczy siatki (gdy zapisano best_estimator_)."""
    bp = getattr(model, "best_params_", None)
    if bp:
        return dict(bp)
    if not klucze:
        return {}
    p = model.get_params(deep=True)
    return {k: p[k] for k in klucze if k in p}


def slownik_czytelnie(d: dict) -> str:
    return "; ".join(f"{str(k).split('__')[-1]} = {v}" for k, v in d.items())


def parametry_czytelnie(tekst: str) -> str:
    """{'klasyfikator__C': 10, 'klasyfikator__kernel': 'rbf'} → „C = 10; kernel = rbf” (do tabel)."""
    d = parsuj_parametry(tekst)
    if not d or parametry_bez_nazw(d):
        return str(tekst)
    return slownik_czytelnie(d)


# ----------------------------------------------------------------------------------------------- modele
def wczytaj_model(p: Path):
    import pickle
    try:
        with open(p, "rb") as f:
            return pickle.load(f)
    except Exception:
        import joblib
        return joblib.load(p)


def estymator_koncowy(model):
    """GridSearchCV → best_estimator_; Pipeline zostaje Pipeline (do clone/predict)."""
    return getattr(model, "best_estimator_", model)


def eval_cv(cv):
    """cv z konfiguracji: liczba (StratifiedKFold bez tasowania – jak GridSearchCV) albo wyrażenie
    np. "StratifiedKFold(n_splits=10, shuffle=True, random_state=1)"."""
    if isinstance(cv, int) or cv is None:
        return cv if cv is not None else 5
    s = str(cv).strip()
    if re.fullmatch(r"\d+", s):
        return int(s)
    import sklearn.model_selection as ms
    return eval(s, {k: getattr(ms, k) for k in dir(ms) if not k.startswith("_")})


# ----------------------------------------------------------------------------------------------- matplotlib
def czcionka_matplotlib():
    import logging
    import matplotlib
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    matplotlib.rcParams["font.family"] = "serif"
    matplotlib.rcParams["font.serif"] = ["Times New Roman", "Times", "Liberation Serif", "DejaVu Serif"]
    matplotlib.rcParams["axes.unicode_minus"] = False
    matplotlib.rcParams["axes.formatter.use_locale"] = False


def dz(x, n: int = 4) -> str:
    """Liczba z przecinkiem dziesiętnym (sprawozdanie po polsku)."""
    return f"{x:.{n}f}".replace(".", ",")


# ----------------------------------------------------------------------------------------------- system
def nie_usypiaj(wlacz: bool = True) -> None:
    """Windows: komputer i ekran nie zasną, dopóki działa ten wątek/proces (ustawienia systemu bez zmian).
    ES_DISPLAY_REQUIRED – konieczne na laptopach z Modern Standby (lab 3: zgaszony ekran = uśpienie aplikacji)."""
    if os.name != "nt":
        return
    import ctypes
    flagi = 0x80000000 | (0x00000001 | 0x00000002 if wlacz else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(flagi)


def proces_zyje(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, int(pid))            # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        kod = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(kod))
        k.CloseHandle(h)
        return bool(ok) and kod.value == 259                 # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    try:                                                     # proces-zombie (Linux) = zakończony
        with open(f"/proc/{int(pid)}/stat") as f:
            return f.read().split()[2] != "Z"
    except OSError:
        return True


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
# z listy (każde pytanie i odpowiedź trafiają do dziennika). Gdy odpowiedzi się skończą – koniec procesu z kodem 75
# (najpierw SystemExit, a gdy skrypt go przechwyci i zapyta ponownie – zapis buforów i os._exit), więc skrypt
# nigdy nie zawiśnie na input() ani nie zapętli się na EOFError. Z --wykresy: plt.show() zapisuje rysunki do PNG.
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
            f.savefig(p, dpi=200, bbox_inches="tight")
            print("[02_uruchom] zapisano rysunek skryptu: " + p, flush=True)
        except Exception as e:
            print("[02_uruchom] nie zapisano rysunku: %r" % (e,), flush=True)

if _kat_wyk:
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams["figure.figsize"] = _cfg.get("rozmiar") or [9.6, 7.2]   # jak powiększone okno wykresu
    import matplotlib.pyplot as _plt
    def _show(*a, **k):
        _zapisz_rysunki()
    _plt.show = _show

def _splucz():
    for o in gc.get_objects():
        try:
            if isinstance(o, io.IOBase) and not o.closed and o.writable():
                o.flush()
        except Exception:
            pass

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
    _splucz()
    try:                                       # procesy robocze joblib (n_jobs = -1) – zamknąć przed os._exit
        from joblib.externals.loky import get_reusable_executor
        get_reusable_executor().shutdown(wait=True, kill_workers=True)
    except Exception:
        pass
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


def uruchom_skrypt(skrypt: Path, katalog: Path, nazwa: str, odpowiedzi: list[str] | None = None,
                   wykresy: bool = False, limit_h: float = 30.0, wycisz_ostrzezenia: bool = False,
                   echo: bool = True) -> dict:
    """Uruchamia skrypt prowadzącego (plik bez zmian) w katalogu roboczym; dziennik qc/logi/<nazwa>.txt
    (każdy wiersz z czasem), wpis w qc/logi/czasy.csv. Zwraca słownik z kodem wyjścia, czasem i listą plików."""
    katalog = Path(katalog).resolve()
    skrypt = Path(skrypt)
    skrypt = (skrypt if skrypt.is_absolute() else katalog / skrypt).resolve()
    if not skrypt.exists():
        raise SystemExit(f"Brak skryptu {skrypt}")
    LOGI.mkdir(parents=True, exist_ok=True)
    log = LOGI / f"{nazwa}.txt"
    przed = migawka(katalog)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", MPLBACKEND="Agg")
    if wycisz_ostrzezenia:
        env["PYTHONWARNINGS"] = "ignore"                       # także w procesach roboczych joblib (n_jobs = −1)
    cfg = dict(skrypt=str(skrypt), odpowiedzi=list(odpowiedzi or []),
               wykresy=str(WYKRESY_QC) if wykresy else None, prefiks=nazwa)
    cmd = [sys.executable, "-u", "-c", BOOTSTRAP, json.dumps(cfg, ensure_ascii=False)]
    kw = {}
    if os.name == "nt":
        kw["creationflags"] = 0x08000000 | 0x00000200           # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    start = datetime.now()
    if echo:
        print(f"[{start:%H:%M:%S}] start: {skrypt.name} (katalog {katalog}) → dziennik {wzgl(log)}"
              + (f"; odpowiedzi menu: {odpowiedzi}" if odpowiedzi else ""), flush=True)
    t0 = time.time()
    kod = None
    przerwany = False
    with open(log, "w", encoding="utf-8", newline="") as f:
        f.write(f"# {skrypt} | katalog {katalog} | start {start:%Y-%m-%d %H:%M:%S} | odpowiedzi {odpowiedzi}\n")
        f.flush()
        blokada = threading.Lock()
        p = subprocess.Popen(cmd, cwd=str(katalog), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1, **kw)

        def przepisuj():
            try:
                for wiersz in p.stdout:
                    with blokada:
                        if f.closed:
                            return
                        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {wiersz.rstrip(chr(10))}\n")
                        f.flush()
            except Exception:
                return

        watek = threading.Thread(target=przepisuj, daemon=True)
        watek.start()
        ostatni = time.time()
        while p.poll() is None:
            time.sleep(1)
            if echo and time.time() - ostatni >= 600:
                ostatni = time.time()
                print(f"  … {(time.time() - t0) / 60:.0f} min, dziennik {log.stat().st_size} B", flush=True)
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
    czas = time.time() - t0
    po = migawka(katalog)
    nowe = sorted(k for k, m in po.items() if k not in przed or przed[k] != m)
    nowy = not (LOGI / "czasy.csv").exists()
    with open(LOGI / "czasy.csv", "a", encoding="utf-8", newline="") as g:
        w = csv.writer(g)
        if nowy:
            w.writerow(["etykieta", "skrypt", "start", "koniec", "czas_s", "kod_wyjscia", "nowe_lub_zmienione_pliki"])
        w.writerow([nazwa, skrypt.name, f"{start:%Y-%m-%d %H:%M:%S}", f"{datetime.now():%Y-%m-%d %H:%M:%S}",
                    round(czas, 1), kod, " | ".join(nowe)[:2000]])
    return dict(nazwa=nazwa, kod=kod, czas_s=czas, start=start, nowe=nowe, log=log, przerwany=przerwany)


def ogon_dziennika(log: Path, n: int = 25) -> list[str]:
    try:
        return Path(log).read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
    except OSError:
        return []
