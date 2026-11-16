r"""01_przygotuj.py – faza 0–1: materiały prowadzącego, dane z lab 4, struktura folderów, automatyczna analiza skryptów
prowadzącego, propozycja konfiguracji, kopie robocze uczenieModeli_<K>.py i sonda menu.

  python 01_przygotuj.py [--materialy "ŚCIEŻKA\Lab06 – …"] [--nadpisz-konfiguracje] [--bez-sondy]
  python 01_przygotuj.py --kopie          # tylko odtworzenie 6 kopii roboczych z bieżącej konfiguracji
  python 01_przygotuj.py --sonda          # tylko sonda menu (6 metod) z bieżącą konfiguracją

1. Materiały prowadzącego (folder „Lab06 – Zmiany skórne – Trenowanie modeli klasyfikacyjnych”: Pulpit/Desktop,
   OneDrive, Pobrane/Downloads; albo --materialy) → kopia w materialy\ (oryginał bez zmian).
2. Lab 4: ..\NPZ_lab4\wyniki\WYNIKI SELEKCJI CECH\ – 12 plików DATA_<M>_TRAIN/TEST.csv (te same cechy, F ostatnia,
   jednakowa liczba wierszy) → kopie bajt w bajt w dane\ (zbioru testowego nie czytamy – tylko nagłówek i liczba wierszy).
3. Foldery: wyniki\WYNIKI UCZENIA MODELI\<NN Metoda>\<K>\ (nazwy jak w materiałach), wyniki\NAJLEPSZE MODELE\, …
4. Analiza AST skryptów (bez uruchamiania): funkcje klasyfikatorów (wg klasy estymatora), siatki hiperparametrów
   i liczba kombinacji, GridSearchCV (cv, scoring, n_jobs), pętla po k, wzorce nazw plików, pytania input() menu
   → qc\analiza_automatyczna.json / .md; przykłady prowadzącego (nazwy folderów i modeli, plik UCZENIE, model .sav).
5. konfiguracja.json – propozycja ("zatwierdzone": false; zatwierdza dyrektor po fazie 2). Istniejącej nie nadpisuje.
6. Kopie robocze praca\uczenie\uczenieModeli_<K>.py – w main() aktywne tylko wywołanie funkcji klasyfikatora K
   (pozostałe zakomentowane, jak pokazał prowadzący); diff → qc\kopie_skryptu.md.
7. Sonda menu: dla każdej metody kopia LDA w pustym katalogu z odpowiedziami z konfiguracji – skrypt przechodzi przez
   menu i zatrzymuje się na braku pliku danych; nazwa brakującego pliku potwierdza wybór metody (bez uczenia).
8. Przykładowy dokument prowadzącego (.doc) → qc\przyklad_wynikow.md (Word przez COM albo LibreOffice; awaryjnie olefile).
"""
from __future__ import annotations

import argparse
import ast
import difflib
import itertools
import os
import re
import shutil
import subprocess
import sys
import warnings
from pathlib import Path

import wspolne as W

IGNOROWANE_KATALOGI = {"__pycache__", ".ipynb_checkpoints", ".spyproject"}


# ----------------------------------------------------------------------------------------------- 1. materiały
def kandydaci_materialow(jawna: str | None) -> list[Path]:
    kand = []
    if jawna:
        kand.append(Path(jawna))
    if os.environ.get("NPZ_MATERIALY_LAB5"):
        kand.append(Path(os.environ["NPZ_MATERIALY_LAB5"]))
    dom = Path.home()
    bazy = [dom / "Desktop", dom / "Pulpit", dom / "OneDrive" / "Desktop", dom / "OneDrive" / "Pulpit",
            dom / "Downloads", dom / "Pobrane"]
    for b in bazy:
        if b.is_dir():
            for p in sorted(b.iterdir()):
                n = p.name.lower()
                if p.is_dir() and (n.startswith("lab06") or "trenowanie modeli" in n):
                    kand.append(p)
    return kand


def kopiuj_materialy(jawna: str | None, raport: dict) -> None:
    if (W.MATERIALY / "PROGRAMY" / "uczenieModeli.py").exists() or list(W.MATERIALY.rglob("uczenieModeli.py")):
        raport["materialy"] = dict(stan="już skopiowane", katalog=W.wzgl(W.MATERIALY))
        print(f"materiały: już są w {W.wzgl(W.MATERIALY)} (pomijam kopiowanie)")
        return
    for kand in kandydaci_materialow(jawna):
        if not kand.is_dir():
            continue
        skrypty = [p for p in kand.rglob("uczenieModeli.py")]
        if not skrypty:
            continue
        rozmiar = sum(p.stat().st_size for p in kand.rglob("*") if p.is_file())
        pomin_sav = rozmiar > 2 * 1024 ** 3
        W.MATERIALY.mkdir(parents=True, exist_ok=True)
        skopiowane, pominiete = 0, []
        for p in kand.rglob("*"):
            if not p.is_file() or set(p.relative_to(kand).parts) & IGNOROWANE_KATALOGI:
                continue
            if pomin_sav and p.suffix.lower() == ".sav":
                pominiete.append(str(p.relative_to(kand)))
                continue
            cel = W.MATERIALY / p.relative_to(kand)
            cel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, cel)
            skopiowane += 1
        raport["materialy"] = dict(stan="skopiowane", zrodlo=str(kand), plikow=skopiowane,
                                   rozmiar_MB=round(rozmiar / 1024 ** 2, 1), pominiete_sav=pominiete[:50])
        print(f"materiały: skopiowano {skopiowane} plików z „{kand}” ({rozmiar / 1024 ** 2:.1f} MB)"
              + (f"; pominięto {len(pominiete)} plików .sav (> 2 GB)" if pominiete else ""))
        return
    raise SystemExit("STOP: nie znaleziono materiałów prowadzącego (folder „Lab06 – … Trenowanie modeli "
                     "klasyfikacyjnych” z PROGRAMY\\uczenieModeli.py). Podaj --materialy \"ŚCIEŻKA\".")


# ----------------------------------------------------------------------------------------------- 2. lab 4
def sprawdz_lab4(raport: dict) -> int:
    lab4 = W.znajdz_lab4()
    sc = lab4 / "wyniki" / "WYNIKI SELEKCJI CECH"
    problemy, info = [], {}
    pliki = sorted(p.name for p in sc.iterdir() if p.is_file())
    if len(pliki) != 15:
        problemy.append(f"w {sc} jest {len(pliki)} plików (oczekiwano 15)")
    naglowki = {}
    for m in W.METODY:
        for rola in ("TRAIN", "TEST"):
            p = sc / f"DATA_{m}_{rola}.csv"
            if not p.exists():
                problemy.append(f"brak {p.name}")
                continue
            with open(p, encoding="utf-8-sig") as f:
                nagl = f.readline().rstrip("\r\n").split(";")
                wierszy = sum(1 for l in f if l.strip())
            naglowki[(m, rola)] = nagl
            info[f"{m}_{rola}"] = dict(cech=len(nagl) - 1, wierszy=wierszy)
            if nagl[-1] != W.ETYKIETA:
                problemy.append(f"{p.name}: ostatnia kolumna {nagl[-1]!r} (oczekiwano 'F')")
    zbiory = {frozenset(n[:-1]) for n in naglowki.values()}
    if len(zbiory) != 1:
        problemy.append("pliki DATA_* mają różne zbiory cech")
    for m in W.METODY:
        if (m, "TRAIN") in naglowki and (m, "TEST") in naglowki and naglowki[(m, "TRAIN")] != naglowki[(m, "TEST")]:
            problemy.append(f"DATA_{m}: różne kolumny train/test")
    wiersze_tr = {v["wierszy"] for k, v in info.items() if k.endswith("TRAIN")}
    wiersze_te = {v["wierszy"] for k, v in info.items() if k.endswith("TEST")}
    if len(wiersze_tr) != 1 or len(wiersze_te) != 1:
        problemy.append(f"różne liczby wierszy: train {wiersze_tr}, test {wiersze_te}")
    kk = W.czytaj_json(lab4 / "qc" / "kontrola_koncowa.json")
    if kk is not None and not kk.get("wszystko_ok", kk.get("WSZYSTKO_OK", True)):
        problemy.append("..\\NPZ_lab4\\qc\\kontrola_koncowa.json: wszystko_ok = false")
    if problemy:
        raise SystemExit("STOP: lab 4 niekompletne:\n  - " + "\n  - ".join(problemy))
    W.DANE.mkdir(parents=True, exist_ok=True)
    skroty = {}
    for m in W.METODY:
        for rola in ("TRAIN", "TEST"):
            src = sc / f"DATA_{m}_{rola}.csv"
            dst = W.DANE / src.name
            if not dst.exists() or W.sha256(dst) != W.sha256(src):
                shutil.copy2(src, dst)
            skroty[src.name] = W.sha256(dst)
    d = len(next(iter(naglowki.values()))) - 1
    import pandas as pd
    y = pd.read_csv(W.plik_train("ANOVA"), sep=";")[W.ETYKIETA]
    raport["lab4"] = dict(katalog=str(lab4), plikow=len(pliki), liczba_cech=d,
                          wierszy_train=next(iter(wiersze_tr)), wierszy_test=next(iter(wiersze_te)),
                          klasy_train={int(k): int(v) for k, v in y.value_counts().sort_index().items()},
                          kontrola_koncowa_lab4=kk.get("wszystko_ok") if kk else "brak pliku",
                          sha256=skroty, rankingi={m: naglowki[(m, "TRAIN")][:-1] for m in W.METODY})
    print(f"lab 4: OK – 12 plików DATA_* → dane\\ ({d} cech, train {next(iter(wiersze_tr))} wierszy, "
          f"test {next(iter(wiersze_te))} – testu nie używamy)")
    return d


# ----------------------------------------------------------------------------------------------- 3. foldery
def foldery_z_materialow(konf: dict, raport: dict) -> None:
    wzorcowe = [p for p in W.MATERIALY.rglob("WYNIKI UCZENIA MODELI") if p.is_dir()]
    if not wzorcowe:
        return
    fm, fk = {}, {}
    for p in sorted(wzorcowe[0].iterdir()):
        if not p.is_dir():
            continue
        n = p.name.lower()
        for m in W.METODY:
            if m.lower() in n or (m == "RELIEF" and "relief" in n):
                fm[m] = p.name
        for q in p.iterdir():
            if q.is_dir():
                for k in W.KLASYFIKATORY:
                    if q.name.strip().lower() == k.lower():
                        fk[k] = q.name
    if len(fm) == 6:
        konf["foldery_metod"] = fm
    if len(fk) == 6:
        konf["foldery_klasyfikatorow"] = fk
    raport["foldery_z_materialow"] = dict(metody=fm, klasyfikatory=fk)


def utworz_foldery(konf: dict) -> None:
    for p in [W.QC, W.LOGI, W.WYKRESY_QC, W.PRACA_UCZ, W.PRACA_WYK, W.PRACA_POM, W.WYNIKI_UM, W.NAJLEPSZE,
              W.WYKRESY, W.RYSUNKI, W.QC / "tabele"]:
        p.mkdir(parents=True, exist_ok=True)
    for m in W.METODY:
        for k in W.KLASYFIKATORY:
            W.folder_serii(konf, m, k).mkdir(parents=True, exist_ok=True)


# ----------------------------------------------------------------------------------------------- 4. analiza AST
def czytaj_zrodlo(p: Path) -> tuple[str, str]:
    """Tekst skryptu + kodowanie do zapisu kopii bajt w bajt (BOM tylko, jeśli był w oryginale)."""
    b = Path(p).read_bytes()
    if b.startswith(b"\xef\xbb\xbf"):
        return b[3:].decode("utf-8"), "utf-8-sig"
    for kod in ("utf-8", "cp1250"):
        try:
            return b.decode(kod), kod
        except UnicodeDecodeError:
            continue
    return b.decode("latin-1"), "latin-1"


def nazwa_wywolania(n: ast.AST) -> str | None:
    if isinstance(n, ast.Call):
        n = n.func
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        return n.attr
    return None


def wzorzec_z_wyrazenia(n: ast.AST, zmienne_k: set[str], stale: dict | None = None) -> str | None:
    """'MODEL_' + str(ILE_CECH) + '_' + METODA + '_SVM.sav' → 'MODEL_{k}_{M}_SVM.sav' (best effort);
    os.path.join(KATALOG, 'DATA_' + METODA + '_TRAIN.csv') → 'WYNIKI SELEKCJI CECH/DATA_{M}_TRAIN.csv'."""
    stale = stale or {}
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        a, b = wzorzec_z_wyrazenia(n.left, zmienne_k, stale), wzorzec_z_wyrazenia(n.right, zmienne_k, stale)
        return None if a is None or b is None else a + b
    if isinstance(n, ast.Call) and nazwa_wywolania(n) == "str" and n.args:
        return wzorzec_z_wyrazenia(n.args[0], zmienne_k, stale)
    if isinstance(n, ast.Call) and nazwa_wywolania(n) == "join" and isinstance(n.func, ast.Attribute) and n.args:
        czesci = [wzorzec_z_wyrazenia(x, zmienne_k, stale) for x in n.args]
        return None if None in czesci else "/".join(czesci)
    if isinstance(n, ast.JoinedStr):
        s = ""
        for v in n.values:
            if isinstance(v, ast.Constant):
                s += str(v.value)
            elif isinstance(v, ast.FormattedValue):
                t = wzorzec_z_wyrazenia(v.value, zmienne_k, stale)
                if t is None:
                    return None
                s += t
        return s
    if isinstance(n, ast.Name):
        if n.id in zmienne_k:
            return "{k}"
        if re.search(r"metod|selek", n.id, re.I):
            return "{M}"
        if isinstance(stale.get(n.id), str):
            return stale[n.id]
        return "{" + n.id + "}"
    return None


def literal(n: ast.AST, mod_stale: dict):
    try:
        return ast.literal_eval(n)
    except Exception:
        pass
    if isinstance(n, ast.Name) and n.id in mod_stale:
        return mod_stale[n.id]
    try:
        import numpy as np
        kod = compile(ast.Expression(n), "<siatka>", "eval")
        return eval(kod, {"np": np, "numpy": np, "range": range, "list": list, "tuple": tuple, "None": None,
                          "True": True, "False": False, "__builtins__": {}, **{k: v for k, v in mod_stale.items()
                                                                             if isinstance(v, (int, float))}})
    except Exception:
        return None


def kombinacje(siatka) -> int | None:
    if isinstance(siatka, dict):
        try:
            return int(__import__("math").prod(len(list(v)) for v in siatka.values()))
        except TypeError:
            return None
    if isinstance(siatka, (list, tuple)) and siatka and all(isinstance(s, dict) for s in siatka):
        cz = [kombinacje(s) for s in siatka]
        return None if None in cz else sum(cz)
    return None


def podstaw_stale(wyr: str | None, mod_stale: dict) -> str | None:
    """'StratifiedKFold(n_splits=LICZBA_FOLDOW)' → 'StratifiedKFold(n_splits=10)'; 'CV' → '10'."""
    if wyr is None:
        return None
    if wyr in mod_stale:
        return repr(mod_stale[wyr])
    return re.sub(r"(?<![\w.])([A-Z_][A-Za-z0-9_]*)\b(?!\s*=)", lambda m: repr(mod_stale[m.group(1)])
                  if isinstance(mod_stale.get(m.group(1)), (int, float, str)) else m.group(0), wyr)


def analizuj_skrypt(p: Path) -> dict:
    src, kod = czytaj_zrodlo(p)
    drzewo = ast.parse(src)
    mod_stale = {}
    for n in drzewo.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                mod_stale[n.targets[0].id] = ast.literal_eval(n.value)
            except Exception:
                pass
    nazwy_funkcji = {n.name for n in drzewo.body if isinstance(n, ast.FunctionDef)}
    # zmienne globalne ustawiane w funkcjach (np. PLIK_WYJSCIOWY = 'UCZENIE_' + METODA_SELEKCJI) → wzorce nazw
    globalne = {}
    for n in drzewo.body:
        if isinstance(n, ast.FunctionDef):
            gl = {x for w in ast.walk(n) if isinstance(w, ast.Global) for x in w.names}
            for w in ast.walk(n):
                if isinstance(w, ast.Assign) and len(w.targets) == 1 and isinstance(w.targets[0], ast.Name) \
                        and w.targets[0].id in gl:
                    t = wzorzec_z_wyrazenia(w.value, set(), mod_stale)
                    if isinstance(t, str) and not re.search(r"\{(?!M\})[^}]*\}", t):
                        globalne[w.targets[0].id] = t
    stale_i_globalne = {**mod_stale, **globalne}
    # liczba kolumn z .shape: (_, LICZBA_KOLUMN) = df.shape albo X = df.shape[1]; df z read_csv = cała tabela z etykietą
    z_read_csv = set()
    ksztalty = {}
    for w in ast.walk(drzewo):
        if isinstance(w, ast.Assign) and len(w.targets) == 1:
            cel, wart = w.targets[0], w.value
            if isinstance(cel, ast.Name) and isinstance(wart, ast.Call) and nazwa_wywolania(wart) == "read_csv":
                z_read_csv.add(cel.id)
            baza = None
            if isinstance(wart, ast.Attribute) and wart.attr == "shape" and isinstance(cel, ast.Tuple) \
                    and len(cel.elts) == 2 and isinstance(cel.elts[1], ast.Name):
                baza, nazwa = wart.value, cel.elts[1].id
            elif isinstance(wart, ast.Subscript) and isinstance(wart.value, ast.Attribute) \
                    and wart.value.attr == "shape" and isinstance(cel, ast.Name):
                baza, nazwa = wart.value.value, cel.id
            if baza is not None:
                ksztalty[nazwa] = ast.get_source_segment(src, baza)
    importy = set()
    for n in ast.walk(drzewo):
        if isinstance(n, ast.Import):
            importy |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            importy.add(n.module.split(".")[0])
    funkcje = {}
    for n in drzewo.body:
        if not isinstance(n, ast.FunctionDef):
            continue
        przypisania = {}
        for w in ast.walk(n):
            if isinstance(w, ast.Assign) and len(w.targets) == 1 and isinstance(w.targets[0], ast.Name):
                przypisania[w.targets[0].id] = w.value
        zmienne_k = set()
        petle = []
        for w in ast.walk(n):
            if isinstance(w, ast.For) and isinstance(w.iter, ast.Call) and nazwa_wywolania(w.iter) == "range":
                if isinstance(w.target, ast.Name):
                    zmienne_k.add(w.target.id)
                petle.append(dict(zmienna=getattr(w.target, "id", None),
                                  range=ast.get_source_segment(src, w.iter)))
        estymatory = sorted({nazwa_wywolania(w) for w in ast.walk(n) if isinstance(w, ast.Call)
                             and nazwa_wywolania(w) in W.ESTYMATORY})
        konstruktory = [ast.get_source_segment(src, w) for w in ast.walk(n) if isinstance(w, ast.Call)
                        and nazwa_wywolania(w) in W.ESTYMATORY]
        gridy = []
        for w in ast.walk(n):
            if isinstance(w, ast.Call) and nazwa_wywolania(w) in ("GridSearchCV", "RandomizedSearchCV"):
                kw = {k.arg: ast.get_source_segment(src, k.value) for k in w.keywords if k.arg}
                wezel = w.args[1] if len(w.args) > 1 else next((k.value for k in w.keywords
                                                                 if k.arg == "param_grid"), None)
                siatka = None
                if isinstance(wezel, ast.Name) and wezel.id in przypisania:
                    siatka = literal(przypisania[wezel.id], mod_stale)
                elif wezel is not None and not (isinstance(wezel, ast.Name) and wezel.id in
                                                 [a.arg for a in n.args.args]):
                    siatka = literal(wezel, mod_stale)
                gridy.append(dict(klasa=nazwa_wywolania(w), cv=podstaw_stale(kw.get("cv"), mod_stale),
                                  scoring=kw.get("scoring"), n_jobs=podstaw_stale(kw.get("n_jobs"), mod_stale),
                                  inne={k: v for k, v in kw.items() if k not in ("cv", "scoring", "n_jobs")},
                                  siatka=repr(siatka) if siatka is not None else None,
                                  kombinacje=kombinacje(siatka)))
        # siatki „luzem” – słowniki parametrów przekazywane do wspólnej funkcji uczenia
        siatki_luzem = []
        for w in ast.walk(n):
            if isinstance(w, ast.Dict) and w.keys and all(isinstance(k, ast.Constant) and isinstance(k.value, str)
                                                         for k in w.keys):
                v = literal(w, mod_stale)
                if isinstance(v, dict) and all(isinstance(x, (list, tuple)) for x in v.values()):
                    siatki_luzem.append(dict(siatka=repr(v), kombinacje=kombinacje(v)))
        pliki = []
        for w in ast.walk(n):
            if isinstance(w, (ast.BinOp, ast.JoinedStr, ast.Constant, ast.Call)):
                t = wzorzec_z_wyrazenia(w, zmienne_k, stale_i_globalne)
                if t and re.search(r"\.(sav|csv|pkl|joblib|png|jpg|pdf)\b", t, re.I) and t not in pliki:
                    pliki.append(t)
        pliki = [t for t in pliki if not any(t != u and t in u for u in pliki)]
        zapis = sorted({nazwa_wywolania(w) + ("(joblib)" if isinstance(w.func, ast.Attribute) and
                                              getattr(w.func.value, "id", "") == "joblib" else "")
                        for w in ast.walk(n) if isinstance(w, ast.Call) and nazwa_wywolania(w) == "dump"})
        wywoluje = []
        for w in ast.walk(n):
            if isinstance(w, ast.Call) and isinstance(w.func, ast.Name) and w.func.id in nazwy_funkcji:
                wywoluje.append(dict(funkcja=w.func.id, linia=w.lineno,
                                     args=[a.value if isinstance(a, ast.Constant) and isinstance(a.value, str)
                                           else None for a in w.args]))
        pytania = []
        for w in ast.walk(n):
            if isinstance(w, ast.Call) and nazwa_wywolania(w) == "input":
                pytania.append(dict(linia=w.lineno, tekst=ast.get_source_segment(src, w.args[0]) if w.args else ""))
        napisy = []
        for w in ast.walk(n):
            if isinstance(w, ast.Constant) and isinstance(w.value, str) and w.value.strip():
                napisy.append(w.value)
        porownania = []
        for w in ast.walk(n):
            if isinstance(w, ast.Compare):
                for c in [w.left] + list(w.comparators):
                    for e in ([c] if not isinstance(c, (ast.List, ast.Tuple, ast.Set)) else c.elts):
                        if isinstance(e, ast.Constant) and isinstance(e.value, (str, int)):
                            porownania.append(e.value)
        funkcje[n.name] = dict(linie=[n.lineno, n.end_lineno], argumenty=[a.arg for a in n.args.args],
                               estymatory=estymatory, konstruktory=konstruktory, gridsearch=gridy,
                               siatki_luzem=siatki_luzem, petle=petle, pliki=pliki, zapis_modelu=zapis,
                               wywoluje=wywoluje, pytania=pytania, napisy=napisy[:80], porownania=porownania[:80])
    main = next((n for n in drzewo.body if isinstance(n, ast.FunctionDef) and n.name == "main"), None)
    wywolania_main = []
    koniec_main = None
    if main is not None:
        linie = src.splitlines()
        # zakomentowane wywołania po ostatniej instrukcji main() nie należą do węzła AST – zakres tekstowy funkcji
        # kończy się tuż przed następną instrukcją najwyższego poziomu (np. if __name__ == "__main__":)
        nast = [n.lineno for n in drzewo.body if n.lineno > main.lineno]
        koniec_main = (min(nast) - 1) if nast else len(linie)
        for i in range(main.lineno, koniec_main + 1):
            mm = re.match(r"^(\s*)(#\s*)?([A-Za-z_]\w*)\s*\((.*)\)\s*(#.*)?$", linie[i - 1])
            if mm and mm.group(3) in nazwy_funkcji:
                wywolania_main.append(dict(linia=i, funkcja=mm.group(3), aktywne=mm.group(2) is None))
    ksztalty = {k: dict(zrodlo=v, cala_tabela=v in z_read_csv) for k, v in ksztalty.items()}
    return dict(plik=W.wzgl(p), kodowanie=kod, sha256=W.sha256(p), importy=sorted(importy), funkcje=funkcje,
                ksztalty=ksztalty, globalne=globalne,
                main=dict(linie=[main.lineno, koniec_main] if main else None, wywolania=wywolania_main),
                stale_modulu={k: v for k, v in mod_stale.items() if isinstance(v, (str, int, float, list, tuple))})


def efektywne(an: dict, f: str, glebokosc: int = 2) -> dict:
    """Informacje o funkcji klasyfikatora łącznie z wywoływanymi funkcjami pomocniczymi (np. wspólna funkcja
    uczenia z GridSearchCV i pętlą po k); parametry wzorców nazw podstawione wartościami z wywołania."""
    v = an["funkcje"].get(f)
    if not v:
        return dict(gridsearch=[], petle=[], pliki=[], zapis_modelu=[], siatki=[], konstruktory=[])
    wynik = dict(gridsearch=[dict(g) for g in v["gridsearch"]], petle=list(v["petle"]), pliki=list(v["pliki"]),
                 zapis_modelu=list(v["zapis_modelu"]), siatki=list(v.get("siatki_luzem", [])),
                 konstruktory=list(v["konstruktory"]))
    if glebokosc > 0:
        for w in v.get("wywoluje", []):
            g = an["funkcje"].get(w["funkcja"])
            if not g or w["funkcja"] == f:
                continue
            sub = efektywne(an, w["funkcja"], glebokosc - 1)
            mapa = {g["argumenty"][i]: a for i, a in enumerate(w["args"]) if a is not None and i < len(g["argumenty"])}
            for t in sub["pliki"]:
                for par, wart in mapa.items():
                    t = t.replace("{" + par + "}", wart)
                if t not in wynik["pliki"]:
                    wynik["pliki"].append(t)
            for klucz in ("gridsearch", "petle", "zapis_modelu"):
                wynik[klucz] += [x for x in sub[klucz] if x not in wynik[klucz]]
    if wynik["gridsearch"] and wynik["gridsearch"][0].get("siatka") is None and wynik["siatki"]:
        wynik["gridsearch"][0].update(siatka=wynik["siatki"][0]["siatka"], kombinacje=wynik["siatki"][0]["kombinacje"])
    return wynik


def odpowiedzi_menu(an: dict) -> tuple[dict, list[str]]:
    """Heurystyka: numer pozycji menu dla każdej metody + ewentualne potwierdzenie."""
    uwagi = []
    fun_menu = [f for f, v in an["funkcje"].items() if v["pytania"]]
    if not fun_menu:
        return {m: [] for m in W.METODY}, ["skrypt nie zawiera input() – brak menu"]
    v = an["funkcje"][fun_menu[0]]
    numer = {}
    teksty = list(v["napisy"]) + [str(x) for x in an["stale_modulu"].values() if isinstance(x, str)]
    for t in teksty:
        for mm in re.finditer(r"(\d+)\s*[-–.):\]]*\s*(fisher|anova|relief|sfs|sbs|rfe)", t, re.I):
            numer.setdefault(mm.group(2).upper(), mm.group(1))
    if len(numer) < 6:
        for nazwa, wart in an["stale_modulu"].items():
            if isinstance(wart, (list, tuple)) and len(wart) >= 6 and all(isinstance(x, str) for x in wart):
                kody = [str(x).upper() for x in wart]
                if set(W.METODY) <= set(kody):
                    for m in W.METODY:
                        numer.setdefault(m, str(kody.index(m) + 1))
                    uwagi.append(f"numery menu z listy {nazwa} (indeks + 1)")
                    break
    if len(numer) < 6:
        for i, m in enumerate(W.METODY, 1):
            numer.setdefault(m, str(i))
        uwagi.append("numery menu przyjęte domyślnie (Fisher 1, ANOVA 2, Relief 3, SFS 4, SBS 5, RFE 6) – SPRAWDŹ "
                     "(sonda potwierdza je dla skryptu uczenia)")
    potw = []
    if len(v["pytania"]) >= 2:
        stale = [x for x in v["porownania"] if isinstance(x, str)]
        for kand in ["t", "T", "tak", "TAK", "y", "Y", "yes", "1"]:
            if kand in stale:
                potw = [kand]
                break
        if not potw:
            wyjscia = [x for x in stale if x.lower() in ("q", "n", "nie", "0", "k", "x", "e")]
            potw = ["t"]
            if not wyjscia:
                uwagi.append("potwierdzenie menu przyjęte jako „t” – SPRAWDŹ")
        if len(v["pytania"]) > 2:
            uwagi.append(f"menu ma {len(v['pytania'])} pytania input() – SPRAWDŹ kolejność odpowiedzi")
    return {m: [numer[m]] + potw for m in W.METODY}, uwagi


def proponuj_konfiguracje(an_u: dict, an_w: dict | None, konf: dict, d: int) -> dict:
    uwagi = []
    uwagi_info = []
    kand = {}
    for f, v in an_u["funkcje"].items():
        kody = {W.ESTYMATORY[e] for e in v["estymatory"]}
        if len(kody) == 1:
            kand.setdefault(kody.pop(), []).append(f)
    w_main = {w["funkcja"] for w in an_u["main"]["wywolania"]}
    funkcje = {}
    for k, lista in kand.items():
        pref = [f for f in lista if f in w_main] or [f for f in lista if efektywne(an_u, f)["gridsearch"]] or lista
        funkcje[k] = pref[0]
    brak = [k for k in W.KLASYFIKATORY if k not in funkcje]
    if brak:
        uwagi.append(f"nie rozpoznano funkcji klasyfikatorów: {brak} – uzupełnij \"funkcje\"")
        for k in brak:
            funkcje[k] = konf["funkcje"].get(k, k.lower())
    konf["funkcje"] = {k: funkcje[k] for k in W.KLASYFIKATORY}
    for k, f in konf["funkcje"].items():
        if f not in w_main:
            uwagi.append(f"funkcja {f} ({k}) nie występuje w main() jako osobny wiersz „{f}(…)” – kopie trzeba "
                         f"przygotować ręcznie")
    ef = {k: efektywne(an_u, f) for k, f in konf["funkcje"].items()}
    odp, u = odpowiedzi_menu(an_u)
    konf["odpowiedzi_uczenie"] = odp
    uwagi += u
    if an_w:
        odp_w, u = odpowiedzi_menu(an_w)
        konf["odpowiedzi_wykres"] = odp_w
        uwagi += [f"wykres: {x}" for x in u]
    # wzorce nazw plików (z funkcji klasyfikatorów i wywoływanych przez nie funkcji pomocniczych)
    modele, uczenie, kody_k = set(), set(), {}
    for k, e in ef.items():
        for t in e["pliki"]:
            if re.search(r"TRAIN|TEST", t, re.I):
                continue
            if t.lower().endswith(".sav") or "model" in t.lower():
                mm = re.fullmatch(r"(.*\{k\}.*\{M\}[_\- ]?)([A-Za-z0-9]+)(\.\w+)", t)
                if mm:
                    modele.add(mm.group(1) + "{K}" + mm.group(3))
                    kody_k[k] = mm.group(2)
            elif "{M}" in t and "{k}" not in t:
                mm = re.fullmatch(r"(.*\{M\}[_\- ]?)([A-Za-z0-9]+)(\.\w+)", t)
                if mm:
                    uczenie.add(mm.group(1) + "{K}" + mm.group(3))
                    kody_k.setdefault(k, mm.group(2))
    if len(modele) == 1:
        konf["wzorzec_modelu"] = modele.pop()
    else:
        uwagi.append(f"wzorzec nazwy modelu nierozpoznany jednoznacznie ({sorted(modele)}) – zostaje "
                     f"{konf['wzorzec_modelu']!r}, SPRAWDŹ")
    if len(uczenie) == 1:
        konf["wzorzec_uczenia"] = uczenie.pop()
    else:
        wsp = {t for v in an_u["funkcje"].values() for t in v["pliki"] if "{M}" in t and t.lower().endswith(".csv")
               and "{k}" not in t and not re.search(r"TRAIN|TEST|^DATA", t, re.I)}
        wsp = {re.sub(r"\{(?!M\})[A-Za-z_]\w*\}", "{K}", t) for t in wsp}
        if len(wsp) == 1:
            konf["wzorzec_uczenia"] = wsp.pop()
        else:
            uwagi.append(f"wzorzec pliku UCZENIE nierozpoznany jednoznacznie ({sorted(uczenie | wsp)}) – zostaje "
                         f"{konf['wzorzec_uczenia']!r}, SPRAWDŹ")
    if kody_k:
        konf["kody_klasyfikatorow_w_nazwach"] = {k: kody_k.get(k, k) for k in W.KLASYFIKATORY}
    # pętla po k
    zakresy = {p["range"] for e in ef.values() for p in e["petle"]}
    if len(zakresy) == 1:
        r = zakresy.pop()
        mm = re.match(r"range\(\s*(\d+)\s*,\s*(.+?)\s*\)$", r.replace("\n", " "))
        if mm:
            konf["k_min"] = int(mm.group(1))
            gora = mm.group(2).strip()
            plus1 = bool(re.search(r"\+\s*1\s*$", gora))
            nazwa = re.sub(r"\s*\+\s*1\s*$", "", gora)
            ksz = an_u.get("ksztalty", {}).get(nazwa)
            if ksz and ksz["cala_tabela"]:
                # liczba kolumn całej tabeli (d cech + etykieta F) = d + 1; range(2, d + 1) → k = 2…d
                konf["k_max_przesuniecie"] = 0
                uwagi_info.append(f"pętla {r}: {nazwa} = liczba kolumn tabeli z etykietą (d + 1) → k = "
                                  f"{konf['k_min']}…d")
            elif plus1 or re.search(r"shape\s*\[\s*1\s*\]\s*\+\s*1$", gora):
                konf["k_max_przesuniecie"] = 0
            else:
                konf["k_max_przesuniecie"] = 1
                uwagi.append(f"pętla {r}: górna granica bez +1 (k = {konf['k_min']}…d−1?) – SPRAWDŹ k_max "
                             f"(przebieg próbny poprawi to automatycznie)")
    else:
        uwagi.append(f"pętle po k: {sorted(zakresy)} – SPRAWDŹ k_min / k_max_przesuniecie")
    cvs = {g["cv"] for e in ef.values() for g in e["gridsearch"]}
    if len(cvs) == 1:
        cv = cvs.pop()
        konf["cv"] = int(cv) if cv and re.fullmatch(r"\d+", cv) else cv
    else:
        uwagi.append(f"różne cv w funkcjach: {sorted(map(str, cvs))} – SPRAWDŹ")
    sc = {g["scoring"] for e in ef.values() for g in e["gridsearch"]}
    if len(sc) == 1 and sc != {None}:
        konf["scoring"] = sc.pop().strip("'\"")
    # plik danych (ostatecznie potwierdza sonda)
    tr = [t for v in an_u["funkcje"].values() for t in v["pliki"] if "TRAIN" in t.upper()]
    if tr:
        konf["plik_danych"] = tr[0]
    tst = [t for v in an_u["funkcje"].values() for t in v["pliki"] if "TEST" in t.upper()]
    konf["kopiuj_test"] = bool(tst)
    if tst:
        uwagi.append("skrypt odwołuje się do pliku TEST – kopiowany obok (czy uczenie go nie używa? SPRAWDŹ w kodzie)")
        konf["plik_danych_test"] = tst[0]
    konf["sha256_skryptu_uczenia"] = an_u["sha256"]
    konf["skrypt_uczenia"] = an_u["plik"].split("materialy/", 1)[-1]
    if an_w:
        konf["skrypt_wykresu"] = an_w["plik"].split("materialy/", 1)[-1]
        pl = [t for v in an_w["funkcje"].values() for t in v["pliki"] if t.lower().endswith(".csv")]
        kody_nazw = {v.upper(): k for k, v in konf["kody_klasyfikatorow_w_nazwach"].items()}
        wz = set()
        for t in pl:
            t = re.sub(r"\{(?!M\})[A-Za-z_]\w*\}", "{K}", t)
            mm = re.fullmatch(r"(.*\{M\}[_\- ]?)([A-Za-z0-9]+)(\.csv)", t, re.I)
            if mm and mm.group(2).upper() in kody_nazw:
                t = mm.group(1) + "{K}" + mm.group(3)
            wz.add(t)
        if len(wz) == 1:
            konf["pliki_wykresu"] = wz.pop()
        elif pl:
            uwagi.append(f"pliki czytane przez wykresUczenia.py: {sorted(wz)} – SPRAWDŹ \"pliki_wykresu\"")
    konf["uwagi"] = uwagi
    konf["ustalenia"] = uwagi_info
    konf["liczba_cech_d"] = d
    return konf


def klasyfikatory_info(an_u: dict, konf: dict) -> dict:
    """Siatki, cv, konstruktory itd. dla każdego klasyfikatora (do raportu, 05–07)."""
    wynik = {}
    for k, f in konf["funkcje"].items():
        e = efektywne(an_u, f)
        g = e["gridsearch"][0] if e["gridsearch"] else {}
        klucze = None
        try:
            s = ast.literal_eval(g.get("siatka")) if g.get("siatka") else None
            klucze = sorted({kk for x in (s if isinstance(s, list) else [s]) for kk in x}) if s else None
        except Exception:
            pass
        wynik[k] = dict(funkcja=f, konstruktor="; ".join(e["konstruktory"]), siatka=g.get("siatka"),
                        klucze_siatki=klucze, kombinacje=g.get("kombinacje"), cv=g.get("cv"),
                        scoring=g.get("scoring"), n_jobs=g.get("n_jobs"), petla="; ".join(p["range"] for p in e["petle"]),
                        pliki=e["pliki"], zapis_modelu=e["zapis_modelu"])
    return wynik


def raport_md(an_u: dict, an_w: dict | None, konf: dict, d: int) -> str:
    L = ["# Automatyczna analiza skryptów prowadzącego (01_przygotuj.py, AST – bez uruchamiania)", "",
         f"- `{an_u['plik']}` – kodowanie {an_u['kodowanie']}, sha256 `{an_u['sha256'][:16]}…`",
         f"- importy: {', '.join(an_u['importy'])}", ""]
    L += ["| Funkcja | Klasyfikator | Estymator (konstruktor) | Siatka hiperparametrów | Kombinacje | cv | scoring | "
          "n_jobs | Pętla | Pliki | Zapis |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    suma = 0
    nk = len(W.zakres_k(konf, d))
    info = klasyfikatory_info(an_u, konf)
    for k, f in konf["funkcje"].items():
        if f not in an_u["funkcje"]:
            L.append(f"| {f} | {k} | – (brak funkcji) | | | | | | | | |")
            continue
        g = info[k]
        kom = g.get("kombinacje")
        if kom:
            suma += kom
        L.append(f"| `{f}` | {k} | `{g['konstruktor']}` | `{g.get('siatka')}` | {kom} | {g.get('cv')} | "
                 f"{g.get('scoring')} | {g.get('n_jobs')} | `{g['petla']}` | `{'; '.join(g['pliki'])}` | "
                 f"{', '.join(g['zapis_modelu'])} |")
    cv = konf["cv"] if isinstance(konf["cv"], int) else 10
    L += ["", (f"Liczba trenowań na jedną metodę selekcji (Σ kombinacje × cv × liczba wartości k = {nk}; bez "
               f"końcowego dopasowania refit): **{suma} × {cv} × {nk} = {suma * cv * nk:,}**; na 6 metod: "
               f"**{6 * suma * cv * nk:,}**").replace(",", " "), "", "## main()", ""]
    for w in an_u["main"]["wywolania"]:
        L.append(f"- linia {w['linia']}: `{w['funkcja']}()` – {'aktywne' if w['aktywne'] else 'zakomentowane'}")
    L += ["", "## Menu (pytania input())", ""]
    for f, v in an_u["funkcje"].items():
        for p in v["pytania"]:
            L.append(f"- `{f}()`, linia {p['linia']}: {p['tekst']}")
    if an_w:
        L += ["", f"## {an_w['plik']}", "", f"- importy: {', '.join(an_w['importy'])}"]
        for f, v in an_w["funkcje"].items():
            for p in v["pytania"]:
                L.append(f"- `{f}()`, linia {p['linia']}: {p['tekst']}")
            if v["pliki"]:
                L.append(f"- `{f}()`: pliki {v['pliki']}")
    L += ["", "## Proponowana konfiguracja (konfiguracja.json)", "", "```json",
          __import__("json").dumps({k: v for k, v in konf.items() if k not in ("uwagi",)}, ensure_ascii=False,
                                   indent=1), "```", "", "## Uwagi (SPRAWDŹ)", ""]
    L += [f"- {u}" for u in konf.get("uwagi", [])] or ["- brak"]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------------------------- przykłady prowadzącego
def przyklady_prowadzacego(konf: dict) -> dict:
    wynik = {}
    sav = sorted(p for p in W.MATERIALY.rglob("*.sav"))
    wynik["modele_przykladowe"] = [W.wzgl(p) for p in sav[:60]]
    rx = W.wzorzec_regex(konf["wzorzec_modelu"])
    wynik["nazwy_zgodne_ze_wzorcem"] = sum(bool(rx.match(p.name)) for p in sav)
    wynik["nazwy_niezgodne"] = [p.name for p in sav if not rx.match(p.name)][:20]
    if sav:
        import warnings as _w
        with _w.catch_warnings(record=True) as ost:
            _w.simplefilter("always")
            try:
                m = W.wczytaj_model(sav[0])
                wynik["przyklad_modelu"] = dict(plik=sav[0].name, typ=type(m).__name__,
                                                kroki=[(n, type(s).__name__) for n, s in getattr(m, "steps", [])],
                                                n_features_in_=getattr(m, "n_features_in_", None))
            except Exception as e:  # pragma: no cover
                wynik["przyklad_modelu"] = dict(plik=sav[0].name, blad=repr(e)[:300])
        wer = [getattr(o.message, "original_sklearn_version", None) for o in ost]
        wynik["wersja_sklearn_prowadzacego"] = next((v for v in wer if v), "taka jak w .venv (brak ostrzeżenia)")
    ucz = sorted(p for p in W.MATERIALY.rglob("UCZENIE_*.csv"))
    wynik["pliki_uczenia_przykladowe"] = [W.wzgl(p) for p in ucz]
    if ucz:
        try:
            df, opis = W.czytaj_uczenie(ucz[0])
            wynik["przyklad_uczenia"] = dict(plik=ucz[0].name, opis=opis, wierszy=len(df),
                                             pierwsze=df.head(3).to_dict("records"))
        except Exception as e:
            wynik["przyklad_uczenia"] = dict(plik=ucz[0].name, blad=repr(e)[:300])
    return wynik


# ----------------------------------------------------------------------------------------------- 6. kopie robocze
def tekst_kopii(konf: dict, kl: str) -> str:
    oryg = W.MATERIALY / konf["skrypt_uczenia"]
    src, _ = czytaj_zrodlo(oryg)
    an = analizuj_skrypt(oryg)
    if not an["main"]["linie"]:
        raise SystemExit("Skrypt nie ma funkcji main() – kopie trzeba przygotować ręcznie (DECYZJE).")
    fun_klas = set(konf["funkcje"].values())
    aktywna = konf["funkcje"][kl]
    linie = src.splitlines(keepends=True)
    a, b = an["main"]["linie"]
    aktywnych = 0
    styl = "#"                                             # styl komentarza jak w oryginale („#” albo „# ”)
    for i in range(a - 1, b):
        mm = re.match(r"^\s*(#\s*)([A-Za-z_]\w*)\s*\(", linie[i])
        if mm and mm.group(2) in fun_klas:
            styl = mm.group(1)
            break
    for i in range(a - 1, b):
        mm = re.match(r"^(\s*)(#\s*)?([A-Za-z_]\w*)(\s*\(.*\).*)$", linie[i], re.S)
        if not mm or mm.group(3) not in fun_klas:
            continue
        wciecie, _, f, reszta = mm.groups()
        if f == aktywna:
            linie[i] = f"{wciecie}{f}{reszta}"
            aktywnych += 1
        else:
            linie[i] = f"{wciecie}{styl}{f}{reszta}"
    if aktywnych != 1:
        raise SystemExit(f"Kopia {kl}: w main() aktywnych wywołań {aktywna}() = {aktywnych} (oczekiwano 1).")
    wynik = "".join(linie)
    ast.parse(wynik)
    return wynik


def utworz_kopie(konf: dict) -> list[str]:
    oryg = W.MATERIALY / konf["skrypt_uczenia"]
    src, kod = czytaj_zrodlo(oryg)
    W.PRACA_UCZ.mkdir(parents=True, exist_ok=True)
    md = ["# Kopie robocze skryptu uczenieModeli.py (01_przygotuj.py)", "",
          "W każdej kopii w `main()` aktywne jest tylko wywołanie funkcji jednego klasyfikatora (pozostałe "
          "zakomentowane – tak jak pokazał prowadzący). Reszta pliku – bez zmian (bajt w bajt).", ""]
    for kl in W.KLASYFIKATORY:
        t = tekst_kopii(konf, kl)
        p = W.skrypt_kopii(kl)
        with open(p, "w", encoding=kod, newline="") as f:
            f.write(t)
        diff = list(difflib.unified_diff(src.splitlines(), t.splitlines(), "materialy/" + konf["skrypt_uczenia"],
                                         W.wzgl(p), lineterm="", n=1))
        md += [f"## {p.name}", "", "```diff", *(diff or ["(bez zmian – w oryginale aktywny jest ten klasyfikator)"]),
               "```", ""]
    (W.QC / "kopie_skryptu.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return [W.skrypt_kopii(k).name for k in W.KLASYFIKATORY]


# ----------------------------------------------------------------------------------------------- 7. sonda menu
def sonda(konf: dict) -> dict:
    """Dla każdej metody: kopia LDA w pustym katalogu → menu z odpowiedziami z konfiguracji → skrypt zatrzymuje
    się na braku pliku danych. Sprawdza, że odpowiedzi wybierają właściwą metodę (bez uczenia modeli)."""
    wyniki = {}
    kat = W.PRACA / "sonda"
    for m in W.METODY:
        if kat.exists():
            shutil.rmtree(kat)
        kat.mkdir(parents=True)
        shutil.copy2(W.skrypt_kopii("LDA"), kat / W.skrypt_kopii("LDA").name)
        r = W.uruchom_skrypt(kat / W.skrypt_kopii("LDA").name, kat, f"sonda_{m}",
                             odpowiedzi=konf["odpowiedzi_uczenie"][m], limit_h=0.05, echo=False)
        tekst = r["log"].read_text(encoding="utf-8", errors="replace")
        brak = re.findall(r"No such file or directory: '([^']+)'", tekst) or \
            re.findall(r"FileNotFoundError: .*?['\"]([^'\"]+\.csv)['\"]", tekst)
        brak = brak[0].replace("\\\\", "\\") if brak else None
        ok = bool(brak) and kod_m_w_nazwie(konf, m, brak)
        wyniki[m] = dict(odpowiedzi=konf["odpowiedzi_uczenie"][m], kod=r["kod"], brakujacy_plik=brak, ok=ok,
                         dziennik=W.wzgl(r["log"]))
        print(f"  sonda {m:7s} odpowiedzi {konf['odpowiedzi_uczenie'][m]} → kod {r['kod']}, brakujący plik: {brak}"
              f"  {'OK' if ok else 'SPRAWDŹ (qc/logi/sonda_' + m + '.txt)'}")
    shutil.rmtree(kat, ignore_errors=True)
    wzorce = set()
    for m, w in wyniki.items():
        if w["brakujacy_plik"]:
            wzorce.add(re.sub(re.escape(W.kod_m(konf, m)), "{M}", w["brakujacy_plik"].replace("\\", "/"),
                              flags=re.I))
    if len(wzorce) == 1 and all(v["ok"] for v in wyniki.values()):
        wz = wzorce.pop()
        if Path(wz).is_absolute() or re.match(r"^[A-Za-z]:", wz):
            print(f"  UWAGA: skrypt czyta dane ze ścieżki bezwzględnej {wz} – patrz ZADANIE p. 11 (STOP)")
        elif wz != konf.get("plik_danych"):
            print(f"  plik danych wg sondy: {wz} (było {konf.get('plik_danych')}) → konfiguracja.json")
            konf["plik_danych"] = wz
            if not konf.get("zatwierdzone"):
                W.zapisz_json(W.KONFIG, konf)
    return wyniki


def kod_m_w_nazwie(konf: dict, m: str, nazwa: str) -> bool:
    kod = W.kod_m(konf, m).upper()
    inne = [W.kod_m(konf, x).upper() for x in W.METODY if x != m]
    n = Path(nazwa).name.upper()
    return kod in n and not any(x in n and x not in kod for x in inne)


# ----------------------------------------------------------------------------------------------- 8. dokument .doc
def przyklad_dokumentu(raport: dict) -> None:
    docs = sorted(list(W.MATERIALY.rglob("*.doc")) + list(W.MATERIALY.rglob("*.docx")))
    if not docs:
        return
    src = docs[0]
    dst = W.QC / "przyklad_wynikow.docx"
    metoda = None
    if src.suffix.lower() == ".docx":
        shutil.copy2(src, dst)
        metoda = "kopia .docx"
    if metoda is None and os.name == "nt":
        ps = ("$ErrorActionPreference='Stop'; $w = New-Object -ComObject Word.Application; $w.Visible = $false; "
              f"try {{ $d = $w.Documents.Open('{src}', $false, $true); $d.SaveAs2('{dst}', 16); $d.Close($false) }} "
              "finally { $w.Quit() }")
        try:
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                           capture_output=True, timeout=240)
            if dst.exists():
                metoda = "Word (COM)"
        except Exception:
            pass
    if metoda is None:
        so = shutil.which("soffice") or shutil.which("libreoffice") or next(
            (str(p) for p in [Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
                              Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe")] if p.exists()), None)
        if so:
            tmp = W.QC / "tmp_doc"
            tmp.mkdir(parents=True, exist_ok=True)
            try:
                subprocess.run([so, "--headless", "--convert-to", "docx", "--outdir", str(tmp), str(src)],
                               capture_output=True, timeout=240)
                wyn = next(tmp.glob("*.docx"), None)
                if wyn:
                    shutil.move(str(wyn), str(dst))
                    metoda = "LibreOffice"
            except Exception:
                pass
            shutil.rmtree(tmp, ignore_errors=True)
    md = [f"# Przykładowy dokument prowadzącego: {src.name}", ""]
    if metoda:
        import docx
        d = docx.Document(str(dst))
        md.append(f"(konwersja: {metoda}; obrazy: qc/przyklad_wynikow_obrazy/)")
        md.append("")
        wns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        body = d.element.body

        def w_tabeli(e):
            return any(a.tag == wns + "tbl" for a in e.iterancestors())

        def tekst_p(p_el):                                      # tylko tekst tego akapitu (bez ramek wewnątrz)
            return "".join(t.text or "" for t in p_el.iter(wns + "t")
                           if next(t.iterancestors(wns + "p"), None) is p_el)

        for el in body.iter():
            if el.tag == wns + "tbl" and not w_tabeli(el):
                wiersze = []
                for tr in el.iter(wns + "tr"):
                    if next(tr.iterancestors(wns + "tbl"), None) is not el:
                        continue
                    kom = [" ".join(tekst_p(pp) for pp in tc.iter(wns + "p")).strip()
                           for tc in tr if tc.tag == wns + "tc"]
                    wiersze.append("| " + " | ".join(kom) + " |")
                if wiersze:
                    md += ["", wiersze[0], "|" + "---|" * (wiersze[0].count("|") - 1), *wiersze[1:], ""]
            elif el.tag == wns + "p" and not w_tabeli(el):
                t = tekst_p(el)
                if any(True for _ in el.iter(wns + "drawing")) or any(True for _ in el.iter(
                        "{urn:schemas-microsoft-com:vml}imagedata")):
                    t += "  [RYSUNEK]"
                if t.strip():
                    md.append(t)
        kat = W.QC / "przyklad_wynikow_obrazy"
        kat.mkdir(parents=True, exist_ok=True)
        n = 0
        for rel in d.part.rels.values():
            if "image" in rel.reltype:
                n += 1
                (kat / f"obraz_{n}{Path(rel.target_ref).suffix}").write_bytes(rel.target_part.blob)
        raport["przyklad_dokumentu"] = dict(plik=W.wzgl(src), konwersja=metoda, obrazow=n)
    else:
        try:
            import olefile
            ole = olefile.OleFileIO(str(src))
            b = ole.openstream("WordDocument").read()
            utf16 = re.findall(r"(?:[\x20-\x7e\u00a0-\u017f]\x00?){6,}", b.decode("utf-16-le", errors="ignore"))
            cp = re.findall(r"[\x20-\x7e\u00a0-\u017f]{6,}", b.decode("cp1250", errors="ignore"))
            md += ["(Word i LibreOffice niedostępne – surowy tekst z olefile; mogą być śmieci)", "", "## UTF-16", "",
                   *utf16[:400], "", "## cp1250", "", *cp[:400]]
            raport["przyklad_dokumentu"] = dict(plik=W.wzgl(src), konwersja="olefile (surowy tekst)")
        except Exception as e:
            md.append(f"Nie udało się odczytać: {e!r}")
            raport["przyklad_dokumentu"] = dict(plik=W.wzgl(src), konwersja=None, blad=repr(e)[:200])
    (W.QC / "przyklad_wynikow.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"przykładowy dokument: {src.name} → qc/przyklad_wynikow.md ({metoda or 'surowy tekst'})")


# ----------------------------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--materialy", default=None, help="folder z materiałami prowadzącego (gdy nie ma na Pulpicie)")
    ap.add_argument("--nadpisz-konfiguracje", action="store_true")
    ap.add_argument("--bez-sondy", action="store_true")
    ap.add_argument("--kopie", action="store_true", help="tylko odtwórz kopie robocze z bieżącej konfiguracji")
    ap.add_argument("--sonda", action="store_true", help="tylko sonda menu z bieżącą konfiguracją")
    a = ap.parse_args()
    if a.kopie or a.sonda:
        konf = W.wczytaj_konfiguracje()
        if a.kopie:
            print("kopie:", ", ".join(utworz_kopie(konf)), "→ qc/kopie_skryptu.md")
        if a.sonda:
            s = sonda(konf)
            W.zapisz_json(W.QC / "sonda_menu.json", s)
            print("SONDA OK" if all(v["ok"] for v in s.values()) else "SONDA – SPRAWDŹ")
        return
    raport = {"czas": W.znacznik_czasu()}
    kopiuj_materialy(a.materialy, raport)
    d = sprawdz_lab4(raport)
    wolne = shutil.disk_usage(W.ROOT).free / 1024 ** 3
    raport["wolne_miejsce_GB"] = round(wolne, 1)
    if wolne < 5:
        print(f"UWAGA: wolne miejsce na dysku {wolne:.1f} GB – modele RF mogą zająć kilka GB")
    oryg_u = next(iter(sorted(W.MATERIALY.rglob("uczenieModeli.py"))), None)
    oryg_w = next(iter(sorted(W.MATERIALY.rglob("wykresUczenia.py"))), None)
    if oryg_u is None:
        raise SystemExit("STOP: brak uczenieModeli.py w materialy\\")
    an_u = analizuj_skrypt(oryg_u)
    an_w = analizuj_skrypt(oryg_w) if oryg_w else None
    istn = W.czytaj_json(W.KONFIG)
    if istn and not a.nadpisz_konfiguracje:
        konf = W.wczytaj_konfiguracje()
        print(f"konfiguracja: istnieje ({W.wzgl(W.KONFIG)}, zatwierdzone = {konf.get('zatwierdzone')}) – bez zmian")
        if konf.get("sha256_skryptu_uczenia") not in (None, an_u["sha256"]):
            print("UWAGA: uczenieModeli.py zmienił się od zapisania konfiguracji – uruchom z --nadpisz-konfiguracje "
                  "i ponów fazę 2")
    else:
        konf = W.wczytaj_konfiguracje()
        foldery_z_materialow(konf, raport)
        konf = proponuj_konfiguracje(an_u, an_w, konf, d)
        konf["zatwierdzone"] = False
        W.zapisz_json(W.KONFIG, konf)
        print(f"konfiguracja: zapisano propozycję → {W.wzgl(W.KONFIG)} (zatwierdzone = false)")
    utworz_foldery(konf)
    raport["przyklady_prowadzacego"] = przyklady_prowadzacego(konf)
    W.zapisz_json(W.QC / "analiza_automatyczna.json", dict(uczenie=an_u, wykres=an_w,
                                                           klasyfikatory=klasyfikatory_info(an_u, konf)))
    (W.QC / "analiza_automatyczna.md").write_text(raport_md(an_u, an_w, konf, d), encoding="utf-8")
    print(f"analiza: qc/analiza_automatyczna.md (funkcje: {konf['funkcje']})")
    print("kopie:", ", ".join(utworz_kopie(konf)), "→ qc/kopie_skryptu.md")
    przyklad_dokumentu(raport)
    if not a.bez_sondy:
        print("sonda menu (6 × kilka sekund, bez uczenia):")
        s = sonda(konf)
        raport["sonda"] = s
        W.zapisz_json(W.QC / "sonda_menu.json", s)
    W.zapisz_json(W.QC / "przygotowanie.json", raport)
    print("\nUwagi do sprawdzenia:" if konf.get("uwagi") else "\nUwagi: brak")
    for u in konf.get("uwagi", []):
        print("  -", u)
    ok_sondy = all(v["ok"] for v in raport.get("sonda", {}).values()) if raport.get("sonda") else None
    print(f"\nPRZYGOTOWANIE ZAKOŃCZONE – sonda menu: {'OK' if ok_sondy else 'SPRAWDŹ' if ok_sondy is False else 'pominięta'}"
          f"; dalej: faza 1 (agent «skrypty» weryfikuje qc/analiza_automatyczna.md i konfiguracja.json), "
          f"faza 2 (przebieg próbny LDA).")


if __name__ == "__main__":
    main()
