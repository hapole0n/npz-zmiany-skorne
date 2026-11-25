r"""07_zbuduj.py – kontrola końcowa, wyniki\README.md i archiwum wyniki_lab6.zip → „WSZYSTKO OK”.

  python 07_zbuduj.py [--bez-zip]

Sprawdza: konfiguracja zatwierdzona; oryginały skryptów prowadzącego niezmienione (sha256), kopie robocze różnią się
od nich wyłącznie podstawionymi danymi (AST); kopie modeli i zbiorów testowych = lab 5 (sha256); walidacja: 6 metod,
reguła przeliczona ponownie, wykres skryptu, najlepszy model w WYNIKI WALIDACJI (bajt w bajt); ewaluacja: tylko modele
wybrane walidacją, Evaluation_results.txt i macierze pomyłek skryptu, kontrola niezależna ZGODNA, ponowne przeliczenie
modelu docelowego, ZBIORY TESTOWE, model_docelowy.json; odtworzenie przykładu prowadzącego; rysunki i dane.json
aktualne; dwa dokumenty wyników; sprawozdanie PDF (przy budowie ZIP).
ZIP: wyniki\ (cały), sprawozdanie\ (PDF, generator, uklad.py, dane.json, rysunki), qc\ (bez archiwów),
kopie robocze skryptów, konfiguracja.json, README.md, DECYZJE.md, POSTEP.md.
"""
from __future__ import annotations

import argparse
import importlib
import zipfile

import wspolne as W
import wypelnianie as P

D = importlib.import_module("06_dokument_wynikow")
R = importlib.import_module("05_rysunki")


def nowszy(a, b) -> bool:
    return W.Path(a).exists() and W.Path(b).exists() and W.Path(a).stat().st_mtime >= W.Path(b).stat().st_mtime - 1


def readme(wal: dict, ew: dict, dane: dict, konf: dict) -> str:
    agr = ew["agregacja"]
    L = ["# Wyniki laboratorium 6 – podsumowanie walidacji i ewaluacja modelu", "",
         "Naukowy projekt zespołowy, Politechnika Lubelska – Oleh Kropyva, Illia Lipsha (IZIwE IP 2.3); "
         "prowadzący: dr hab. inż. Zbigniew Omiotek. U prowadzącego: „Lab07 – Zmiany skórne – ewaluacja modeli”.", "",
         "Układ folderów jak w materiałach prowadzącego.", "",
         "## Zawartość", "", "| Ścieżka | Co zawiera |", "|---|---|",
         "| `WYNIKI WALIDACJI/WYKRES_WALIDACJI.png` | wykres skryptu prowadzącego `wykresyWalidacji.py`: najlepsze "
         "modele 6 metod selekcji i ich dokładność walidacji [%] |",
         f"| `WYNIKI WALIDACJI/<MODEL>.sav` | najlepszy model wg walidacji ({', '.join(wal['do_ewaluacji'])}) – kopia "
         "z lab 5 (bajt w bajt) |",
         f"| `WYNIKI WALIDACJI/{D.PLIK_WAL.name}` | dokument „Wyniki walidacji” (układ prowadzącego) |",
         "| `WYNIKI WALIDACJI/najlepsze_modele_metod.csv` | najlepsze modele metod: ACC, liczba cech, hiperparametry |",
         f"| `WYNIKI EWALUACJI/{konf.get('nazwa_wydruku_ewaluacji', 'Evaluation_results.txt')}` | wydruk skryptu "
         "prowadzącego `ewaluacjaModeli.py`: raport klasyfikacji na zbiorze testowym (+ uwaga o agregacji) |",
         "| `WYNIKI EWALUACJI/<MODEL>.png` | macierz pomyłek (rysunek skryptu prowadzącego) |",
         f"| `WYNIKI EWALUACJI/{D.PLIK_EW.name}` | dokument „Wyniki ewaluacji”: tabela metryk i macierz pomyłek |",
         "| `WYNIKI EWALUACJI/metryki_ewaluacji.csv` | dokładność, precyzja, czułość, F1 |",
         "| `ZBIORY TESTOWE/` | zbiory testowe użyte w ewaluacji (kopie z lab 5 = lab 4) |",
         "| `model_docelowy.json` | model docelowy: plik, cechy (kolejność), klasy, metryki, wersje – do lab 7 |", "",
         "## Walidacja (lab 5, walidacja krzyżowa na zbiorze treningowym)", "",
         "| Metoda selekcji | Model | Klasyfikator | ACC | N |", "|---|---|---|---|---|"]
    for w in wal["najlepsze_metod"]:
        b = "**" if w["najlepszy_ogolnie"] else ""
        L.append(f"| {W.NAZWY_METOD[w['metoda_selekcji']]} | {b}{w['model']}{b} | {w['klasyfikator']} | "
                 f"{W.dz(w['ACC'])} | {w['N']} |")
    L += ["", f"Reguła: {wal['opis_reguly']}. Do ewaluacji: {', '.join(wal['do_ewaluacji'])}.", "",
          "## Ewaluacja (zbiór testowy – jeden raz)", "",
          "| Model | Dokładność | Precyzja | Czułość | F1 |", "|---|---|---|---|---|"]
    for t in ew["tabela"]:
        L.append(f"| {t['symbol']} | {W.dz(t['dokladnosc'])} | {W.dz(t['precyzja'])} | {W.dz(t['czulosc'])} | "
                 f"{W.dz(t['f1'])} |")
    L += ["", f"Agregacja: {agr['agregacja']} ({agr['powod']}). Model docelowy: **{', '.join(ew['model_docelowy'])}**.",
          f"Kontrola niezależna (przeliczenie scikit-learn = wydruk skryptu prowadzącego): {ew.get('kontrola')}.", "",
          "## Wczytanie modelu docelowego", "",
          f"scikit-learn {dane['wersje']['scikit_learn']} (tą wersją zapisano modele w lab 5):", "", "```python",
          "import pickle, pandas as pd"]
    for m in ew["model_docelowy"]:
        r = W.rozbierz_model(m)
        L += [f"model = pickle.load(open('WYNIKI WALIDACJI/{m}.sav', 'rb'))",
              f"X = pd.read_csv('ZBIORY TESTOWE/DATA_{r['M']}_TEST.csv', sep=';').iloc[:, :{r['N']}]   "
              f"# pierwsze {r['N']} cech rankingu {r['M']}",
              "klasy = model.predict(X)   # 0 znamię (N), 1 brodawka łojotokowa (SK), 2 czerniak (MM), 3 SCC, 4 BCC"]
    L += ["```", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-zip", action="store_true")
    a = ap.parse_args()
    problemy, uwagi, info = [], [], {}
    konf = W.wczytaj_konfiguracje()
    if not konf.get("zatwierdzone"):
        problemy.append("konfiguracja.json: \"zatwierdzone\": false")
    # skrypty prowadzącego i kopie
    for rola, kat in (("walidacji", W.PRACA_WAL), ("ewaluacji", W.PRACA_EW)):
        org = W.sciezka_skryptu(konf, rola)
        if org is None or not org.exists():
            problemy.append(f"brak oryginału skryptu {rola}")
            continue
        if konf.get(f"sha256_skryptu_{rola}") and W.sha256(org) != konf[f"sha256_skryptu_{rola}"]:
            problemy.append(f"oryginał skryptu {rola} zmieniony (sha256 ≠ konfiguracja)")
        kop = kat / org.name
        if not kop.exists():
            problemy.append(f"brak kopii roboczej {W.wzgl(kop)}")
            continue
        if not konf.get(f"kopia_reczna_{rola}"):
            t1, _, _ = P.czytaj_zrodlo(org)
            t2, _, _ = P.czytaj_zrodlo(kop)
            if rola == "walidacji":
                ok = P.porownaj_struktury(t1, t2, konf.get("podstawienia_walidacja") or {}, {},
                                          konf.get("podstawienia_wywolan_walidacja") or {})
            else:
                ok = P.porownaj_struktury(t1, t2, konf.get("podstawienia_ewaluacja") or {},
                                          konf.get("klucze_slownika_modeli") or {})
            if not ok:
                problemy.append(f"kopia {W.wzgl(kop)} różni się od oryginału nie tylko danymi")
            elif t1 == t2:
                problemy.append(f"kopia {W.wzgl(kop)} identyczna z oryginałem – dane nie zostały podstawione")
        else:
            uwagi.append(f"kopia ręczna skryptu {rola}: {konf[f'kopia_reczna_{rola}']}")
    # dane i modele = lab 5
    prz = W.czytaj_json(W.QC / "przygotowanie.json", {}) or {}
    l5 = prz.get("lab5", {})
    if not l5:
        problemy.append("brak qc/przygotowanie.json (01)")
    for nazwa, h in (l5.get("pliki_danych") or {}).items():
        if not (W.DANE / nazwa).exists() or W.sha256(W.DANE / nazwa) != h:
            problemy.append(f"dane/{nazwa} ≠ lab 5")
    for nazwa, h in (l5.get("modele") or {}).items():
        if not (W.MODELE / f"{nazwa}.sav").exists() or W.sha256(W.MODELE / f"{nazwa}.sav") != h:
            problemy.append(f"modele/{nazwa}.sav ≠ lab 5")
    odt = (prz.get("odtworzenie") or {}).get("ewaluacja", {})
    if odt.get("stan") not in ("IDENTYCZNE", "POMINIĘTE"):
        problemy.append(f"odtworzenie przykładu prowadzącego: {odt.get('stan')} (qc/odtworzenie_prowadzacego.json)")
    elif odt.get("stan") == "POMINIĘTE":
        uwagi.append("odtworzenie przykładu prowadzącego pominięte (brak jego modeli/wyników w materiałach)")
    # walidacja
    wal = W.czytaj_json(W.QC / "walidacja.json")
    if not wal:
        problemy.append("brak qc/walidacja.json (03)")
    else:
        if sorted({w["metoda_selekcji"] for w in wal["najlepsze_metod"]}) != sorted(W.METODY):
            problemy.append("walidacja: nie wszystkie metody selekcji")
        S3 = importlib.import_module("03_walidacja")
        ponownie = [w["model"] for w in W.najlepsze_walidacja(S3.wiersze_metod(W.czytaj_najlepsze_lab5()),
                                                              wal["regula"])]
        if sorted(ponownie) != sorted(wal["do_ewaluacji"]):
            problemy.append(f"walidacja: reguła przeliczona ponownie daje {ponownie}, w pliku {wal['do_ewaluacji']}")
        if not wal.get("zgodne_z_lab5"):
            uwagi.append(f"najlepszy ogółem ≠ kolumna najlepszy_ogolnie z lab 5 ({wal.get('najlepszy_ogolnie_lab5')})")
        if not (W.WYNIKI_WAL / "WYKRES_WALIDACJI.png").exists():
            problemy.append("brak wyniki/WYNIKI WALIDACJI/WYKRES_WALIDACJI.png (skrypt prowadzącego)")
        if wal.get("skrypt", {}).get("stan") != "OK":
            problemy.append("walidacja: skrypt prowadzącego nie został uruchomiony poprawnie (03)")
        for m in wal["do_ewaluacji"]:
            p = W.WYNIKI_WAL / f"{m}.sav"
            if not p.exists() or W.sha256(p) != W.sha256(W.MODELE / f"{m}.sav"):
                problemy.append(f"WYNIKI WALIDACJI/{m}.sav – brak albo ≠ model z lab 5")
        zbedne = [p.name for p in W.WYNIKI_WAL.glob("*.sav") if p.stem not in wal["do_ewaluacji"]]
        if zbedne:
            problemy.append(f"WYNIKI WALIDACJI zawiera modele spoza wyboru walidacji: {zbedne}")
    # ewaluacja
    ew = W.czytaj_json(W.QC / "ewaluacja.json")
    if not ew:
        problemy.append("brak qc/ewaluacja.json (04)")
    else:
        if wal and sorted(ew["modele"]) != sorted(wal["do_ewaluacji"]):
            problemy.append(f"ewaluacja: oceniono {ew['modele']}, a walidacja wybrała {wal['do_ewaluacji']}")
        if ew.get("kontrola") != "ZGODNE":
            problemy.append(f"ewaluacja: kontrola niezależna {ew.get('kontrola')}")
        wyd = W.WYNIKI_EW / (konf.get("nazwa_wydruku_ewaluacji") or "Evaluation_results.txt")
        if not wyd.exists() or len(W.parsuj_raporty(wyd.read_text(encoding="utf-8"))) != len(ew["modele"]):
            problemy.append(f"{W.wzgl(wyd)}: brak albo inna liczba raportów niż modeli")
        for m in ew["modele"]:
            if not (W.WYNIKI_EW / f"{m}.png").exists():
                problemy.append(f"brak macierzy pomyłek WYNIKI EWALUACJI/{m}.png (skrypt prowadzącego)")
            t = W.plik_test(W.rozbierz_model(m)["M"])
            z = W.ZBIORY_TESTOWE / t.name
            if not z.exists() or W.sha256(z) != W.sha256(t):
                problemy.append(f"ZBIORY TESTOWE/{t.name} – brak albo ≠ dane/")
        if wal and not nowszy(W.QC / "ewaluacja.json", W.QC / "walidacja.json"):
            problemy.append("qc/ewaluacja.json starszy niż qc/walidacja.json – powtórz 04")
        S4 = importlib.import_module("04_ewaluacja")
        for m in ew["model_docelowy"]:
            e = S4.ewaluuj(m)
            stare = next(x for x in ew["ewaluacja"] if x["model"] == m)
            if abs(e["accuracy"] - stare["accuracy"]) > 1e-12 or e["macierz"] != stare["macierz"]:
                problemy.append(f"{m}: ponowne przeliczenie ≠ qc/ewaluacja.json")
        md = W.czytaj_json(W.MODEL_DOCELOWY)
        if not md:
            problemy.append("brak wyniki/model_docelowy.json")
        info["agregacja"] = ew["agregacja"]["agregacja"]
        info["model_docelowy"] = ew["model_docelowy"]
    # rysunki, dane.json, dokumenty, PDF
    dane = W.czytaj_json(W.SPRAW / "dane.json")
    for r in R.RYS:
        if not (W.RYSUNKI / r).exists():
            problemy.append(f"brak rysunku sprawozdanie/rysunki/{r}")
    if not dane:
        problemy.append("brak sprawozdanie/dane.json (05)")
    elif ew and not nowszy(W.SPRAW / "dane.json", W.QC / "ewaluacja.json"):
        problemy.append("sprawozdanie/dane.json starszy niż qc/ewaluacja.json – powtórz 05")
    for plik in (D.PLIK_WAL, D.PLIK_EW):
        if not plik.exists():
            problemy.append(f"brak dokumentu {W.wzgl(plik)} (06)")
        elif ew and not nowszy(plik, W.QC / "ewaluacja.json"):
            problemy.append(f"{W.wzgl(plik)} starszy niż qc/ewaluacja.json – powtórz 06")
    pdf = sorted(W.SPRAW.glob("Sprawozdanie_lab6_*.pdf"))
    if not pdf:
        (uwagi if a.bez_zip else problemy).append("brak sprawozdania PDF (sprawozdanie/Sprawozdanie_lab6_*.pdf)")
    elif dane and not nowszy(pdf[0], W.SPRAW / "dane.json"):
        problemy.append("sprawozdanie PDF starsze niż dane.json – wygeneruj ponownie")
    if wal and ew and dane:
        (W.WYNIKI / "README.md").write_text(readme(wal, ew, dane, konf), encoding="utf-8")
    zip_p = W.ROOT / "wyniki_lab6.zip"
    if not a.bez_zip and not problemy:
        pliki = [p for p in W.WYNIKI.rglob("*") if p.is_file()]
        pliki += [p for p in W.SPRAW.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        pliki += [p for p in W.QC.rglob("*") if p.is_file() and not any(c.startswith("archiwum_") for c in
                                                                         p.relative_to(W.QC).parts)
                  and p.suffix.lower() in (".json", ".md", ".csv", ".txt", ".png")]
        pliki += [f for k in (W.PRACA_WAL, W.PRACA_EW) for f in k.glob("*.py")]
        pliki += [W.ROOT / n for n in ("konfiguracja.json", "README.md", "DECYZJE.md", "POSTEP.md") if (W.ROOT / n).exists()]
        with zipfile.ZipFile(zip_p, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(set(pliki)):
                z.write(p, p.relative_to(W.ROOT).as_posix())
        info["zip"] = dict(plik=W.wzgl(zip_p), plikow=len(set(pliki)), MiB=round(zip_p.stat().st_size / 2 ** 20, 2))
    wynik = dict(czas=W.znacznik_czasu(), wszystko_ok=not problemy, problemy=problemy, uwagi=uwagi,
                 sprawozdanie_pdf=[W.wzgl(p) for p in pdf], **info)
    W.zapisz_json(W.QC / "kontrola_koncowa.json", wynik)
    for u in uwagi:
        print("uwaga:", u)
    for p in problemy:
        print("PROBLEM:", p)
    if info.get("zip"):
        print(f"ZIP: {info['zip']['plik']} – {info['zip']['plikow']} plików, {info['zip']['MiB']} MiB")
    print("WSZYSTKO OK" if not problemy else f"PROBLEMY: {len(problemy)}")
    if problemy:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
