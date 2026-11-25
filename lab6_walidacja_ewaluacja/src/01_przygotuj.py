r"""01_przygotuj.py – faza 0: materiały prowadzącego, dane i modele z lab 5, wersje pakietów, analiza AST skryptów
prowadzącego i propozycja konfiguracji.

  python 01_przygotuj.py [--materialy "ŚCIEŻKA"] [--skrypt-walidacji PLIK] [--skrypt-ewaluacji PLIK]
                         [--nadpisz-konfiguracje]

1. Materiały prowadzącego do tych zajęć (u niego „Lab07 – …”; skrypty „wykresy walidacji” i „ewaluacja modeli”):
   --materialy (folder albo .zip), zmienna NPZ_MATERIALY_LAB6 albo wyszukiwanie: Pulpit/Desktop (też OneDrive),
   Pobrane/Downloads, Dokumenty/Documents – foldery i archiwa .zip o nazwach Lab07…, *ewaluac*, *walidac*, *testowanie*
   oraz pliki .py *walidac* / *ewaluac* / *evaluat* (do 3 poziomów). Kopia w materialy\ (oryginał bez zmian).
   --skrypt-walidacji / --skrypt-ewaluacji – pojedyncze pliki → materialy\PROGRAMY\.
   Materiały (Lab07) są już w materialy\ – użytkownik je tam skopiował; wtedy wyszukiwanie jest pomijane.
2. Lab 5 (..\NPZ_lab5, tylko odczyt): kontrola końcowa OK; wyniki\najlepsze_modele.csv → dane\najlepsze_modele_lab5.csv;
   qc\najlepsze.json → dane\najlepsze_lab5.json; najlepsze modele metod selekcji (wiersze „najlepszy_dla_metody”)
   z wyniki\NAJLEPSZE MODELE\ → modele\ (bajt w bajt); 12 plików dane\DATA_<M>_TRAIN/TEST.csv → dane\;
   src\requirements-lock.txt → dane\requirements-lock-lab5.txt; sprawozdanie\ (generator, uklad.py) → sprawozdanie\wzor_lab5\
   i uklad.py → sprawozdanie\ (bez zmian).
3. Wersje: scikit-learn MUSI być ta sama co w lab 5 (modele .sav = pickle); pandas 2.x; próbne wczytanie modeli.
4. Analiza AST obu skryptów (bez uruchamiania) → qc\analiza_automatyczna.json/.md; propozycja konfiguracja.json
   ("zatwierdzone": false). Istniejącej konfiguracji nie nadpisuje (propozycja → qc\konfiguracja_propozycja.json).
5. Przykładowe dokumenty prowadzącego (Wyniki walidacji.docx, Wyniki ewaluacji.docx) → qc\przyklad_dokumentu_<n>.md
   (+ obrazy).
6. Odtworzenie przykładu prowadzącego (sonda): jego ewaluacjaModeli.py BEZ ZMIAN na jego modelach i zbiorach
   testowych z materiałów → porównanie z jego Evaluation_results.txt (raporty klasyfikacji); jego wykresyWalidacji.py
   bez zmian → qc\odtworzenie_wykres_walidacji.png (do porównania z rysunkiem z jego dokumentu)
   → qc\odtworzenie_prowadzacego.json. Potwierdza, że środowisko i uruchamiacz dają jego wyniki.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import warnings
import zipfile
from pathlib import Path

import wspolne as W
import wypelnianie as P

IGNOROWANE = {"__pycache__", ".ipynb_checkpoints", ".spyproject", ".git"}
RE_FOLDER = re.compile(r"^lab\s*0?7\b|^lab0?7|ewaluac|walidac|testowani|ocena\s*model|evaluat", re.I)
RE_WAL = re.compile(r"walidac|validat", re.I)
RE_EW = re.compile(r"ewaluac|evaluat", re.I)
DOC_LAB5 = "Przykładowe wyniki uczenia modeli"                 # przykład z lab 5 (Lab06) – nie dotyczy tych zajęć


# ----------------------------------------------------------------------------------------------- 1. materiały
def bazy_wyszukiwania() -> list[Path]:
    dom = Path.home()
    b = [dom / "Desktop", dom / "Pulpit", dom / "OneDrive" / "Desktop", dom / "OneDrive" / "Pulpit",
         dom / "Downloads", dom / "Pobrane", dom / "Documents", dom / "Dokumenty", dom / "OneDrive" / "Documents",
         dom / "OneDrive" / "Dokumenty"]
    for p in dom.glob("OneDrive*"):
        b += [p / "Desktop", p / "Pulpit", p / "Documents", p / "Dokumenty"]
    wynik = []
    for p in b:
        if p.is_dir() and p.resolve() not in [q.resolve() for q in wynik]:
            wynik.append(p)
    return wynik


def skrypty_w(kat: Path, glebokosc: int = 4) -> tuple[list[Path], list[Path]]:
    wal, ew = [], []
    if not kat.is_dir():
        return wal, ew
    for p in kat.rglob("*.py"):
        try:
            rel = p.relative_to(kat)
        except ValueError:
            continue
        if len(rel.parts) > glebokosc or set(rel.parts) & IGNOROWANE:
            continue
        if RE_EW.search(p.stem):
            ew.append(p)
        elif RE_WAL.search(p.stem):
            wal.append(p)
    return wal, ew


def kandydaci(jawna: str | None) -> list[Path]:
    kand = []
    if jawna:
        kand.append(Path(jawna))
    if os.environ.get("NPZ_MATERIALY_LAB6"):
        kand.append(Path(os.environ["NPZ_MATERIALY_LAB6"]))
    for b in bazy_wyszukiwania():
        try:
            for p in sorted(b.iterdir()):
                if p.name.lower().startswith("lab06") or p.name.lower().startswith("npz_lab"):
                    continue
                if (p.is_dir() or p.suffix.lower() == ".zip") and RE_FOLDER.search(p.stem):
                    kand.append(p)
        except OSError:
            continue
    for b in bazy_wyszukiwania():                                # pojedyncze skrypty (do 3 poziomów)
        try:
            for p in b.glob("*.py"):
                if RE_WAL.search(p.stem) or RE_EW.search(p.stem):
                    kand.append(p.parent)
            for p in b.glob("*/*.py"):
                if (RE_WAL.search(p.stem) or RE_EW.search(p.stem)) and "npz_lab" not in str(p).lower():
                    kand.append(p.parent)
            for p in b.glob("*/*/*.py"):
                if (RE_WAL.search(p.stem) or RE_EW.search(p.stem)) and "npz_lab" not in str(p).lower():
                    kand.append(p.parent.parent if p.parent.name.upper() == "PROGRAMY" else p.parent)
        except OSError:
            continue
    uniq = []
    for k in kand:
        if k not in uniq:
            uniq.append(k)
    return uniq


def kopiuj_katalog(zrodlo: Path, cel: Path) -> tuple[int, int, list[str]]:
    rozmiar = sum(p.stat().st_size for p in zrodlo.rglob("*") if p.is_file())
    pomin_binarne = rozmiar > 2 * 1024 ** 3
    n, pominiete = 0, []
    for p in zrodlo.rglob("*"):
        if not p.is_file() or set(p.relative_to(zrodlo).parts) & IGNOROWANE:
            continue
        if pomin_binarne and p.suffix.lower() in (".sav", ".pkl", ".joblib"):
            pominiete.append(str(p.relative_to(zrodlo)))
            continue
        d = cel / p.relative_to(zrodlo)
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, d)
        n += 1
    return n, rozmiar, pominiete


def materialy(a, raport: dict) -> None:
    W.MATERIALY.mkdir(parents=True, exist_ok=True)
    for opcja, podkat in ((a.skrypt_walidacji, "PROGRAMY"), (a.skrypt_ewaluacji, "PROGRAMY")):
        if opcja:
            p = Path(opcja)
            if not p.is_file():
                raise SystemExit(f"STOP: brak pliku {p}")
            (W.MATERIALY / podkat).mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, W.MATERIALY / podkat / p.name)
            print(f"materiały: skopiowano {p} → materialy/{podkat}/")
    wal, ew = skrypty_w(W.MATERIALY)
    if wal and ew:
        raport["materialy"] = dict(stan="już w materialy/", walidacja=[W.wzgl(p) for p in wal],
                                   ewaluacja=[W.wzgl(p) for p in ew])
        print("materiały: skrypty prowadzącego już są w materialy/ (pomijam wyszukiwanie)")
        return
    for k in kandydaci(a.materialy):
        if k.is_file() and k.suffix.lower() == ".zip":
            with zipfile.ZipFile(k) as z:
                nazwy = [n for n in z.namelist() if n.lower().endswith(".py")]
                if not any(RE_WAL.search(Path(n).stem) or RE_EW.search(Path(n).stem) for n in nazwy):
                    continue
                cel = W.MATERIALY / k.stem
                z.extractall(cel)
            raport["materialy"] = dict(stan="rozpakowane", zrodlo=str(k), katalog=W.wzgl(cel))
            print(f"materiały: rozpakowano „{k}” → {W.wzgl(cel)}")
            break
        if k.is_dir():
            w2, e2 = skrypty_w(k)
            if not (w2 or e2):
                continue
            n, rozmiar, pom = kopiuj_katalog(k, W.MATERIALY / k.name)
            raport["materialy"] = dict(stan="skopiowane", zrodlo=str(k), plikow=n, rozmiar_MB=round(rozmiar / 2 ** 20, 1),
                                       pominiete_binarne=pom[:50])
            print(f"materiały: skopiowano {n} plików z „{k}” → materialy/{k.name}/ ({rozmiar / 2 ** 20:.1f} MB)")
            if w2 and e2:
                break
    wal, ew = skrypty_w(W.MATERIALY)
    raport.setdefault("materialy", {})
    raport["materialy"].update(walidacja=[W.wzgl(p) for p in wal], ewaluacja=[W.wzgl(p) for p in ew])


def wybierz(lista: list[Path]) -> Path | None:
    if not lista:
        return None
    return sorted(lista, key=lambda p: (0 if "PROGRAMY" in p.parts else 1, len(p.parts), p.name.lower()))[0]


# ----------------------------------------------------------------------------------------------- 2. lab 5
def kopiuj(src: Path, dst: Path) -> str:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not (dst.exists() and W.sha256(dst) == W.sha256(src)):
        shutil.copy2(src, dst)
    h1, h2 = W.sha256(src), W.sha256(dst)
    if h1 != h2:
        raise SystemExit(f"STOP: kopia {dst} różni się od {src}")
    return h1


def lab5(raport: dict) -> dict:
    import pandas as pd
    l5 = W.znajdz_lab5()
    info = dict(katalog=str(l5))
    kk = W.czytaj_json(l5 / "qc" / "kontrola_koncowa.json", {}) or {}
    info["kontrola_koncowa"] = kk
    if not (kk.get("wszystko_ok") or kk.get("WSZYSTKO_OK") or str(kk.get("wynik", "")).upper().startswith("WSZYSTKO")):
        print(f"UWAGA: {l5 / 'qc' / 'kontrola_koncowa.json'} nie potwierdza „WSZYSTKO OK” – sprawdź lab 5: {kk}")
        info["uwaga"] = "kontrola końcowa lab 5 bez potwierdzenia"
    hashe = {}
    hashe["najlepsze_modele_lab5.csv"] = kopiuj(l5 / "wyniki" / "najlepsze_modele.csv", W.DANE / "najlepsze_modele_lab5.csv")
    if (l5 / "qc" / "najlepsze.json").exists():
        hashe["najlepsze_lab5.json"] = kopiuj(l5 / "qc" / "najlepsze.json", W.DANE / "najlepsze_lab5.json")
    for p in ("src/requirements-lock.txt", "konfiguracja.json", "sprawozdanie/dane.json"):
        if (l5 / p).exists():
            cel = {"src/requirements-lock.txt": "requirements-lock-lab5.txt", "konfiguracja.json":
                   "konfiguracja_lab5.json", "sprawozdanie/dane.json": "dane_sprawozdania_lab5.json"}[p]
            hashe[cel] = kopiuj(l5 / p, W.DANE / cel)
    df = W.czytaj_najlepsze_lab5()
    info["serii"] = len(df)
    najl = df[df["najlepszy_dla_metody"]]
    brak = [m for m in W.METODY if m not in set(najl["metoda_selekcji"])]
    if brak:
        raise SystemExit(f"STOP: w najlepsze_modele.csv lab 5 brak najlepszego modelu metod {brak}")
    modele = {}
    for _, w in najl.iterrows():
        src = l5 / "wyniki" / "NAJLEPSZE MODELE" / f"{w['model']}.sav"
        if not src.exists():
            raise SystemExit(f"STOP: brak modelu {src}")
        modele[w["model"]] = kopiuj(src, W.MODELE / src.name)
    info["modele"] = modele
    dane = {}
    for m in W.METODY:
        for cz in ("TRAIN", "TEST"):
            src = l5 / "dane" / f"DATA_{m}_{cz}.csv"
            if not src.exists():
                raise SystemExit(f"STOP: brak {src}")
            dane[src.name] = kopiuj(src, W.DANE / src.name)
    info["pliki_danych"] = dane
    info["kopie"] = hashe
    wz = W.SPRAW / "wzor_lab5"
    for p in ("generuj_sprawozdanie.py", "uklad.py"):
        if (l5 / "sprawozdanie" / p).exists():
            kopiuj(l5 / "sprawozdanie" / p, wz / p)
    if (l5 / "sprawozdanie" / "uklad.py").exists():
        kopiuj(l5 / "sprawozdanie" / "uklad.py", W.SPRAW / "uklad.py")
    # zbiory testowe: liczba wierszy, klasy, zgodność cech TRAIN/TEST
    t = pd.read_csv(W.plik_test("SBS"), sep=";")
    info["test_wierszy"] = len(t)
    info["test_klasy"] = {int(k): int(v) for k, v in t[W.ETYKIETA].value_counts().sort_index().items()}
    for m in W.METODY:
        h1 = open(W.plik_train(m), encoding="utf-8-sig").readline().strip()
        h2 = open(W.plik_test(m), encoding="utf-8-sig").readline().strip()
        if h1 != h2:
            raise SystemExit(f"STOP: różne nagłówki TRAIN/TEST metody {m}")
    print(f"lab 5: OK – {len(df)} serii w najlepsze_modele.csv; {len(modele)} najlepszych modeli metod → modele/; "
          f"12 plików DATA_* → dane/ (test {len(t)} wierszy, klasy {info['test_klasy']})")
    raport["lab5"] = info
    return info


# ----------------------------------------------------------------------------------------------- 3. wersje
def wersje(raport: dict) -> None:
    import pandas
    import sklearn
    w5 = W.wersje_lab5()
    info = dict(python=sys.version.split()[0], scikit_learn=sklearn.__version__, pandas=pandas.__version__,
                numpy=W.wersja_pakietu("numpy"), matplotlib=W.wersja_pakietu("matplotlib"),
                lab5=dict(scikit_learn=w5.get("scikit-learn"), pandas=w5.get("pandas"), numpy=w5.get("numpy")))
    problemy = []
    if w5.get("scikit-learn") and w5["scikit-learn"] != sklearn.__version__:
        problemy.append(f"scikit-learn {sklearn.__version__} ≠ {w5['scikit-learn']} (lab 5) – modele .sav to pickle; "
                        f"zainstaluj: PY -m pip install scikit-learn=={w5['scikit-learn']}")
    if int(pandas.__version__.split(".")[0]) >= 3:
        problemy.append(f"pandas {pandas.__version__} – wymagane 2.x (jak w lab 5)")
    if w5.get("numpy") and w5["numpy"] != info["numpy"]:
        print(f"uwaga: numpy {info['numpy']} ≠ {w5['numpy']} (lab 5) – zalecana ta sama wersja (src/requirements.txt)")
    ostrz = []
    for p in sorted(W.MODELE.glob("*.sav")):
        with warnings.catch_warnings(record=True) as lst:
            warnings.simplefilter("always")
            model = W.wczytaj_model(p)
        ostrz += [f"{p.name}: {x.category.__name__}: {str(x.message)[:160]}" for x in lst
                  if "Version" in x.category.__name__ or "version" in str(x.message).lower()]
        if not hasattr(model, "predict"):
            problemy.append(f"{p.name}: obiekt bez predict()")
    if ostrz:
        problemy += ostrz
    info["problemy"] = problemy
    raport["wersje"] = info
    print(f"wersje: Python {info['python']}, scikit-learn {info['scikit_learn']} (lab 5: {w5.get('scikit-learn')}), "
          f"pandas {info['pandas']}, numpy {info['numpy']}")
    if problemy:
        for p in problemy:
            print("  PROBLEM:", p)
        raise SystemExit("STOP: niezgodne wersje pakietów (ZADANIE_LAB6.md p. 4)")


# ----------------------------------------------------------------------------------------------- 4. analiza
def raport_md(an: dict, rola: str, podst: dict, klucze: dict, formaty: dict, uwagi: list[str],
              wywolania: dict | None = None) -> list[str]:
    L = [f"## Skrypt {rola}: `{W.wzgl(Path(an['plik']))}`", "",
         f"- sha256 `{an['sha256']}`, kodowanie {an['kodowanie']}{' (BOM)' if an['bom'] else ''}, {an['wierszy']} wierszy",
         f"- importy: {', '.join(an['importy']) or '–'}",
         f"- funkcje: {', '.join(f['nazwa'] + '(' + ', '.join(f['argumenty']) + ')' for f in an['funkcje']) or '–'}",
         f"- pętle for: {an['petle_for']}; klucze odczytywane `x['…']`: {', '.join(an['klucze_odczytywane']) or '–'}",
         f"- input(): {[i['pytanie'] for i in an['inputy']] or 'brak (bez menu)'}",
         f"- stałe z nazwami plików/katalogów: {[s['tekst'] for s in an['stale_plikowe']] or '–'}", "",
         "### Przypisania literałów (kandydaci do wypełnienia)", "",
         "| Wiersz | Zasięg | Zmienna | Rodzaj | Wartość w przykładzie prowadzącego | Rola (propozycja) |",
         "|---|---|---|---|---|---|"]
    for a in an["przypisania"]:
        if a["rodzaj"] == "wyrazenie":
            continue
        if a["rodzaj"] == "slownik":
            w = {k: v.get("wartosc") if v.get("wartosc") is not None else v["rodzaj"] for k, v in a["wartosci"].items()}
        else:
            w = a.get("wartosc")
        t = json.dumps(w, ensure_ascii=False, default=str)
        L.append(f"| {a['wiersz']} | {a['zasieg']} | `{a['nazwa']}` | {a['rodzaj']} | `{t[:140]}` | "
                 f"{podst.get(a['nazwa'], '')} |")
    L += ["", "### Wywołania (wybrane)", ""]
    for c in an["wywolania"]:
        L.append(f"- w. {c['wiersz']} ({c['zasieg']}): `{c['funkcja']}` {c['argumenty_stale'] or ''}")
    if an.get("wywolania_liczbowe"):
        L += ["", "### Wywołania z liczbami (zakres osi)", ""]
        L += [f"- w. {c['wiersz']}: `{c['funkcja']}{tuple(c['wartosci'])}`" for c in an["wywolania_liczbowe"]]
    L += ["", f"**Propozycja podstawień:** `{json.dumps(podst, ensure_ascii=False)}`"]
    if klucze:
        L.append(f"**Klucze słownika modeli:** `{json.dumps(klucze, ensure_ascii=False)}`")
    if wywolania:
        L.append(f"**Podstawienia w wywołaniach:** `{json.dumps(wywolania, ensure_ascii=False)}`")
    if formaty:
        L.append(f"**Formaty (z przykładu prowadzącego):** `{json.dumps(formaty, ensure_ascii=False)}`")
    L += ["", "**Uwagi:** " + ("; ".join(uwagi) if uwagi else "brak"), ""]
    return L


def analiza(konf_stara: dict, a, raport: dict) -> dict:
    wal = wybierz([Path(p) for p in skrypty_w(W.MATERIALY)[0]])
    ew = wybierz([Path(p) for p in skrypty_w(W.MATERIALY)[1]])
    prop = json.loads(json.dumps(W.DOMYSLNA_KONFIGURACJA))
    md = ["# Analiza automatyczna skryptów prowadzącego (01_przygotuj.py, AST – bez uruchamiania)", ""]
    an_json, uwagi_all = {}, []
    if wal:
        an = P.analizuj(wal)
        podst, wyw, formaty, uw = P.proponuj_walidacja(an)
        prop.update(skrypt_walidacji=str(wal.relative_to(W.MATERIALY)).replace("\\", "/"),
                    sha256_skryptu_walidacji=an["sha256"], podstawienia_walidacja=podst,
                    podstawienia_wywolan_walidacja=wyw, **formaty)
        if an["inputy"]:
            uw.append(f"skrypt pyta input() {len(an['inputy'])}× – ustaw odpowiedzi_walidacja")
        if not any("show" in c["funkcja"] for c in an["wywolania"]):
            uw.append("skrypt nie wywołuje plt.show() (Spyder pokazuje rysunek po zakończeniu) – uruchamiacz zapisuje "
                      "otwarte rysunki na końcu skryptu")
        md += raport_md(an, "„wykresy walidacji”", podst, {}, formaty, uw, wyw)
        an_json["walidacja"] = an
        uwagi_all += [f"walidacja: {u}" for u in uw]
    else:
        uwagi_all.append("BRAK skryptu „wykresy walidacji”")
    if ew:
        an = P.analizuj(ew)
        podst, klucze, formaty, uw = P.proponuj_ewaluacja(an)
        prop.update(skrypt_ewaluacji=str(ew.relative_to(W.MATERIALY)).replace("\\", "/"),
                    sha256_skryptu_ewaluacji=an["sha256"], podstawienia_ewaluacja=podst, klucze_slownika_modeli=klucze)
        for k, v in formaty.items():
            if k != "symbole_klas_prowadzacego":
                prop[k] = v
        if an["inputy"]:
            uw.append(f"skrypt pyta input() {len(an['inputy'])}× – ustaw odpowiedzi_ewaluacja")
        md += raport_md(an, "„ewaluacja modeli”", podst, klucze, formaty, uw)
        an_json["ewaluacja"] = an
        uwagi_all += [f"ewaluacja: {u}" for u in uw]
    else:
        uwagi_all.append("BRAK skryptu „ewaluacja modeli”")
    prop["uwagi"] = uwagi_all
    W.zapisz_json(W.QC / "analiza_automatyczna.json", an_json)
    (W.QC / "analiza_automatyczna.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    if W.KONFIG.exists() and not a.nadpisz_konfiguracje:
        W.zapisz_json(W.QC / "konfiguracja_propozycja.json", prop)
        rozne = sorted(k for k in prop if prop.get(k) != konf_stara.get(k) and k not in ("uwagi",))
        print(f"konfiguracja.json istnieje – NIE nadpisano; propozycja → qc/konfiguracja_propozycja.json"
              + (f" (różnice: {', '.join(rozne)})" if rozne else " (bez różnic)"))
    else:
        W.zapisz_json(W.KONFIG, prop)
        print(f"konfiguracja.json – propozycja zapisana (\"zatwierdzone\": false)")
    raport["analiza"] = dict(walidacja=W.wzgl(wal) if wal else None, ewaluacja=W.wzgl(ew) if ew else None,
                             uwagi=uwagi_all)
    print(f"analiza AST → qc/analiza_automatyczna.md; skrypt walidacji: {W.wzgl(wal) if wal else 'BRAK'}; "
          f"skrypt ewaluacji: {W.wzgl(ew) if ew else 'BRAK'}")
    for u in uwagi_all:
        print("  uwaga:", u)
    return prop


# ----------------------------------------------------------------------------------------------- 5. przykład .doc
def przyklad_dokumentu(raport: dict) -> None:
    docs = sorted(p for p in list(W.MATERIALY.rglob("*.doc")) + list(W.MATERIALY.rglob("*.docx"))
                  if DOC_LAB5 not in p.stem and not p.name.startswith("~$"))
    if not docs:
        print("przykładowy dokument prowadzącego: brak w materiałach")
        return
    wyniki = []
    for nr, src in enumerate(docs, 1):
        dst = W.QC / f"przyklad_dokumentu_{nr}.docx"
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
                    w = next(tmp.glob("*.docx"), None)
                    if w:
                        shutil.move(str(w), str(dst))
                        metoda = "LibreOffice"
                except Exception:
                    pass
                shutil.rmtree(tmp, ignore_errors=True)
        md = [f"# Przykładowy dokument prowadzącego: {src.name}", ""]
        if metoda:
            import docx
            d = docx.Document(str(dst))
            wns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

            def w_tabeli(e):
                return any(x.tag == wns + "tbl" for x in e.iterancestors())

            def tekst_p(p_el):
                return "".join(t.text or "" for t in p_el.iter(wns + "t")
                               if next(t.iterancestors(wns + "p"), None) is p_el)

            md += [f"(konwersja: {metoda}; obrazy: qc/przyklad_dokumentu_{nr}_obrazy/)", ""]
            for el in d.element.body.iter():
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
                    if any(True for _ in el.iter(wns + "drawing")) or any(
                            True for _ in el.iter("{urn:schemas-microsoft-com:vml}imagedata")):
                        t += "  [RYSUNEK]"
                    if t.strip():
                        md.append(t)
            kat = W.QC / f"przyklad_dokumentu_{nr}_obrazy"
            kat.mkdir(parents=True, exist_ok=True)
            n = 0
            for rel in d.part.rels.values():
                if "image" in rel.reltype:
                    n += 1
                    (kat / f"obraz_{n}{Path(rel.target_ref).suffix}").write_bytes(rel.target_part.blob)
            wyniki.append(dict(plik=W.wzgl(src), konwersja=metoda, obrazow=n))
        else:
            try:
                import olefile
                ole = olefile.OleFileIO(str(src))
                b = ole.openstream("WordDocument").read()
                utf16 = re.findall(r"(?:[\x20-\x7e\u00a0-\u017f]\x00?){6,}", b.decode("utf-16-le", errors="ignore"))
                md += ["(Word i LibreOffice niedostępne – surowy tekst z olefile)", "", *utf16[:400]]
                wyniki.append(dict(plik=W.wzgl(src), konwersja="olefile (surowy tekst)"))
            except Exception as e:
                md.append(f"Nie udało się odczytać: {e!r}")
                wyniki.append(dict(plik=W.wzgl(src), konwersja=None, blad=repr(e)[:200]))
        (W.QC / f"przyklad_dokumentu_{nr}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        print(f"przykładowy dokument: {src.name} → qc/przyklad_dokumentu_{nr}.md ({metoda or 'surowy tekst'})")
    raport["przyklady_dokumentow"] = wyniki


# ----------------------------------------------------------------------------------------------- 6. odtworzenie
def _rap_rowne(a: dict, b: dict) -> bool:
    return (a.get("accuracy") == b.get("accuracy") and a.get("macro") == b.get("macro")
            and a.get("weighted") == b.get("weighted") and a.get("klasy") == b.get("klasy"))


def odtworzenie(prop: dict, raport: dict) -> None:
    """Skrypty prowadzącego BEZ ZMIAN na jego danych z materiałów → czy wychodzą jego wyniki (jak sonda w lab 5)."""
    wynik = {}
    ew = W.sciezka_skryptu(prop, "ewaluacji")
    ref = sorted(W.MATERIALY.rglob("Evaluation_results*.txt"))
    modele = sorted(W.MATERIALY.rglob("*.sav")) + sorted(W.MATERIALY.rglob("*.pkl"))
    testy = sorted(W.MATERIALY.rglob("DATA_*_TEST.csv"))
    if ew is None or not ew.exists() or not ref or not modele or not testy:
        wynik["ewaluacja"] = dict(stan="POMINIĘTE", powod="brak skryptu, modeli, zbiorów testowych albo wyników "
                                                           "prowadzącego (Evaluation_results.txt) w materiałach")
    else:
        kat = W.PRACA / "odtworzenie"
        W.archiwizuj(list(kat.iterdir()) if kat.exists() else [], "praca_odtworzenie")
        kat.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ew, kat / ew.name)
        for p in modele + testy:
            shutil.copy2(p, kat / p.name)
        r = W.uruchom_skrypt(kat / ew.name, kat, "odtworzenie_ewaluacji", wykresy=True, wycisz_ostrzezenia=True,
                             surowy=kat / "wydruk.txt", dpi=prop.get("rysunki_dpi", 144),
                             rozmiar=prop.get("rysunki_rozmiar"), echo=False)
        nasze = W.parsuj_raporty((kat / "wydruk.txt").read_text(encoding="utf-8", errors="replace"))
        jego = W.parsuj_raporty(ref[0].read_text(encoding="utf-8-sig", errors="replace"))
        zgodne = bool(jego) and len(nasze) == len(jego) and all(_rap_rowne(x, y) for x, y in zip(nasze, jego))
        wynik["ewaluacja"] = dict(stan="IDENTYCZNE" if zgodne else "RÓŻNE", wzorzec=W.wzgl(ref[0]),
                                  raportow_prowadzacego=len(jego), raportow_odtworzonych=len(nasze), kod=r["kod"],
                                  dziennik=W.wzgl(r["log"]), rysunki=[W.wzgl(x) for x in r["rysunki"]],
                                  modele=[p.name for p in modele], zbiory=[p.name for p in testy])
    wal = W.sciezka_skryptu(prop, "walidacji")
    if wal is not None and wal.exists():
        kat = W.PRACA / "odtworzenie_wykresu"
        W.archiwizuj(list(kat.iterdir()) if kat.exists() else [], "praca_odtworzenie_wykresu")
        kat.mkdir(parents=True, exist_ok=True)
        shutil.copy2(wal, kat / wal.name)
        r = W.uruchom_skrypt(kat / wal.name, kat, "odtworzenie_walidacji", wykresy=True, wycisz_ostrzezenia=True,
                             dpi=prop.get("rysunki_dpi", 144), rozmiar=prop.get("rysunki_rozmiar"), echo=False)
        if r["rysunki"]:
            shutil.copy2(r["rysunki"][0], W.QC / "odtworzenie_wykres_walidacji.png")
        wynik["wykres_walidacji"] = dict(stan="OK" if r["rysunki"] and r["kod"] == 0 else "BŁĄD", kod=r["kod"],
                                         rysunek="qc/odtworzenie_wykres_walidacji.png" if r["rysunki"] else None,
                                         porownaj_z="qc/przyklad_dokumentu_*_obrazy/ (rysunek z dokumentu prowadzącego)")
    W.zapisz_json(W.QC / "odtworzenie_prowadzacego.json", wynik)
    raport["odtworzenie"] = wynik
    e = wynik.get("ewaluacja", {})
    print(f"odtworzenie przykładu prowadzącego: ewaluacja – {e.get('stan')}"
          + (f" ({e.get('raportow_odtworzonych')}/{e.get('raportow_prowadzacego')} raportów = {e.get('wzorzec')})"
             if e.get("stan") != "POMINIĘTE" else f" ({e.get('powod')})")
          + (f"; wykres walidacji – {wynik['wykres_walidacji']['stan']} → qc/odtworzenie_wykres_walidacji.png"
             if "wykres_walidacji" in wynik else ""))


# ----------------------------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--materialy", default=None, help="folder albo .zip z materiałami prowadzącego do tych zajęć")
    ap.add_argument("--skrypt-walidacji", default=None)
    ap.add_argument("--skrypt-ewaluacji", default=None)
    ap.add_argument("--nadpisz-konfiguracje", action="store_true")
    a = ap.parse_args()
    for k in (W.QC, W.LOGI, W.DANE, W.MODELE, W.PRACA_WAL, W.PRACA_EW, W.WYNIKI_WAL, W.WYNIKI_EW, W.ZBIORY_TESTOWE,
              W.RYSUNKI):
        k.mkdir(parents=True, exist_ok=True)
    konf_stara = W.czytaj_json(W.KONFIG, {}) or {}
    raport = dict(czas=W.znacznik_czasu())
    materialy(a, raport)
    lab5(raport)
    wersje(raport)
    prop = analiza(konf_stara, a, raport)
    przyklad_dokumentu(raport)
    brak = [r for r in ("walidacji", "ewaluacji") if not prop.get(f"skrypt_{r}")]
    if not brak:
        odtworzenie(W.wczytaj_konfiguracje() if W.KONFIG.exists() else prop, raport)
    raport["stan"] = ("BRAK SKRYPTÓW PROWADZĄCEGO: " + ", ".join(brak)) if brak else "OK"
    W.zapisz_json(W.QC / "przygotowanie.json", raport)
    print()
    if brak:
        print("=" * 100)
        print(f"BRAK SKRYPTÓW PROWADZĄCEGO ({', '.join('„wykresy walidacji”' if b == 'walidacji' else '„ewaluacja modeli”' for b in brak)}).")
        print("→ zapytaj użytkownika o ścieżkę do materiałów („Lab07 – …”) i uruchom:")
        print('   PY 01_przygotuj.py --materialy "ŚCIEŻKA"   (albo --skrypt-walidacji PLIK --skrypt-ewaluacji PLIK)')
        print("=" * 100)
    else:
        print("01: OK – dalej faza 1 (agent «skrypty»: qc/analiza_automatyczna.md + oryginały) i 03_walidacja.py")


if __name__ == "__main__":
    main()
