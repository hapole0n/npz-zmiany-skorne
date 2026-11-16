r"""09_zbuduj.py – kontrola końcowa, wyniki\README.md i archiwum wyniki_lab5.zip → „WSZYSTKO OK”.

  python 09_zbuduj.py [--bez-zip]

Sprawdza: konfiguracja zatwierdzona; 36 serii kompletnych; 05 (kontrola_uczenia.json) – WSZYSTKO OK i aktualna
(nowsza niż wyniki); 06 (najlepsze.json) aktualne, NAJLEPSZE MODELE = dokładnie najlepsze modele metod (kopie bajt
w bajt); 36 wierszy najlepsze_modele.csv; 6 wykresów prowadzącego; rysunki sprawozdania i dane.json aktualne;
dokument wyników; pliki zbioru testowego niezmienione (sha256 = lab 4) i nieużyte.
ZIP: pliki UCZENIE wszystkich serii, NAJLEPSZE MODELE, WYKRESY UCZENIA, najlepsze_modele.csv, dokument wyników,
README, konfiguracja, qc (*.json, *.csv, *.md), sprawozdanie (PDF, dane.json, rysunki) – BEZ pełnego zestawu modeli.
"""
from __future__ import annotations

import argparse
import importlib
import zipfile

import wspolne as W

Q = importlib.import_module("04_kolejka")
D = importlib.import_module("08_dokument_wynikow")
RYS = ["schemat.png", "krzywe_przeglad.png", "mapa_acc.png", "mapa_k.png", "czasy.png"] + \
      [f"krzywe_{m}.png" for m in W.METODY]


def readme(konf: dict, nj: dict, dane: dict) -> str:
    L = ["# Wyniki laboratorium 5 – trenowanie modeli klasyfikacyjnych (walidacja)", "",
         "Naukowy projekt zespołowy, Politechnika Lubelska – Oleh Kropyva, Illia Lipsha (IZIwE IP 2.3); "
         "prowadzący: dr hab. inż. Zbigniew Omiotek.", "",
         "## Zawartość", "",
         "| Ścieżka | Co zawiera |", "|---|---|",
         "| `WYNIKI UCZENIA MODELI/<NN Metoda>/<Klasyfikator>/` | 36 serii (6 metod selekcji × 6 klasyfikatorów): "
         f"modele `MODEL_<N>_<METODA>_<KLASYFIKATOR>.sav` dla N = {dane['k_min']}…{dane['k_max']} i plik "
         "`UCZENIE_<METODA>_<KLASYFIKATOR>.csv` (N – liczba cech, ACC – średnia dokładność walidacji krzyżowej, "
         "hiperparametry) – wynik skryptu prowadzącego `uczenieModeli.py` |",
         f"| `NAJLEPSZE MODELE/` | {len(nj['najlepsze_modele_folder'])} modeli: "
         + ("najlepszy model każdej serii (metoda selekcji × klasyfikator) – wiersze tabel wyników"
            if nj.get("najlepsze_modele_zakres", "serie") == "serie" else
            "najlepszy model każdej metody selekcji (przy remisie – wszystkie)")
         + " – do ewaluacji na zbiorze testowym |",
         "| `najlepsze_modele.csv` | najlepszy model każdej z 36 serii (separator `;`), kolumny `najlepszy_dla_metody`, "
         "`najlepszy_ogolnie` |",
         "| `WYKRESY UCZENIA/WYKRES_<METODA>.png` | wykresy skryptu prowadzącego `wykresUczenia.py` |",
         f"| `{D.PLIK.name}` | dokument wyników: 6 stron (wykres + tabela, najlepszy model wyróżniony) + zestawienie |",
         "", "## Reguła wyboru", "",
         "W serii: największa dokładność ACC (wartość z pliku UCZENIE); przy równej dokładności – mniejsza liczba cech. "
         "Dla metody selekcji: ta sama reguła wśród 6 najlepszych modeli serii; przy remisie ACC i liczby cech – "
         "wszystkie.", "", "## Najlepsze modele metod selekcji", "",
         "| Metoda selekcji | Model | Klasyfikator | ACC | N | Hiperparametry |", "|---|---|---|---|---|---|"]
    for m in W.METODY:
        for w in nj["serie"]:
            if w["metoda_selekcji"] == m and w["najlepszy_dla_metody"]:
                L.append(f"| {W.NAZWY_METOD[m]} | {'**' if w['najlepszy_ogolnie'] else ''}{w['model']}"
                         f"{'**' if w['najlepszy_ogolnie'] else ''} | {w['klasyfikator']} | {W.dz(w['ACC'])} | "
                         f"{w['N']} | {w['hiperparametry_czytelnie']} |")
    w_ = dane.get("wersje", {})
    L += ["", "## Wczytanie modelu", "",
          f"Modele zapisano biblioteką scikit-learn {w_.get('scikit_learn')} (Python {w_.get('python')}); "
          "wczytywać tą samą wersją:", "", "```python", "import pickle, pandas as pd",
          "model = pickle.load(open('NAJLEPSZE MODELE/MODEL_<N>_<METODA>_<KLASYFIKATOR>.sav', 'rb'))",
          "X = pd.read_csv('DATA_<METODA>_TEST.csv', sep=';').iloc[:, :N]   # pierwsze N cech rankingu metody",
          "pred = model.predict(X)", "```", "",
          "Zbiór testowy nie był używany w tym laboratorium (ewaluacja – następne zajęcia).", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-zip", action="store_true")
    a = ap.parse_args()
    konf = W.wczytaj_konfiguracje()
    d = W.liczba_cech(W.METODY[0])
    problemy, info = [], {}
    if not konf.get("zatwierdzone"):
        problemy.append("konfiguracja.json: zatwierdzone = false")
    ucz = []
    for m in W.METODY:
        for kl in W.KLASYFIKATORY:
            oc = Q.ocen_serie(konf, m, kl, W.folder_serii(konf, m, kl), d)
            if not oc["gotowa"]:
                problemy.append(f"seria {m} × {kl}: {'; '.join(oc['problemy'])}")
            else:
                ucz.append(W.ROOT / oc["uczenie"])
    najnowszy = max((p.stat().st_mtime for p in ucz), default=0)
    ku_p = W.QC / "kontrola_uczenia.json"
    ku = W.czytaj_json(ku_p)
    if not ku or not ku.get("wszystko_ok"):
        problemy.append("05_kontrola_uczenia.py: brak WSZYSTKO OK")
    elif ku_p.stat().st_mtime < najnowszy or ku.get("tryb") == "szybki":
        problemy.append("05_kontrola_uczenia.py: nieaktualna albo tryb szybki – uruchom ponownie (bez --szybko)")
    nj_p = W.QC / "najlepsze.json"
    nj = W.czytaj_json(nj_p)
    if not nj:
        problemy.append("brak qc/najlepsze.json (06)")
        nj = dict(najlepsze_modele_folder=[], serie=[])
    elif nj_p.stat().st_mtime < najnowszy:
        problemy.append("06_najlepsze.py: nieaktualne – uruchom ponownie")
    w_folderze = sorted(p.name for p in W.NAJLEPSZE.iterdir() if p.is_file()) if W.NAJLEPSZE.exists() else []
    if w_folderze != sorted(nj["najlepsze_modele_folder"]):
        problemy.append(f"NAJLEPSZE MODELE: {w_folderze} ≠ {sorted(nj['najlepsze_modele_folder'])}")
    oczek = 36 if nj.get("najlepsze_modele_zakres", "serie") == "serie" else 6
    if len(nj["najlepsze_modele_folder"]) < oczek:
        problemy.append(f"NAJLEPSZE MODELE: {len(nj['najlepsze_modele_folder'])} modeli (oczekiwano ≥ {oczek})")
    for w in nj["serie"]:
        if w["plik"] in nj["najlepsze_modele_folder"]:
            src, dst = W.ROOT / w["sciezka"], W.NAJLEPSZE / w["plik"]
            if dst.exists() and src.exists() and W.sha256(src) != W.sha256(dst):
                problemy.append(f"NAJLEPSZE MODELE/{w['plik']} ≠ oryginał serii")
    if W.TABELA_NAJLEPSZYCH.exists():
        import pandas as pd
        if len(pd.read_csv(W.TABELA_NAJLEPSZYCH, sep=";")) != 36:
            problemy.append("najlepsze_modele.csv: nie 36 wierszy")
    else:
        problemy.append("brak wyniki/najlepsze_modele.csv")
    brak_wyk = [m for m in W.METODY if not (W.WYKRESY / f"WYKRES_{m}.png").exists()]
    if brak_wyk:
        problemy.append(f"brak wykresów prowadzącego (07): {brak_wyk}")
    brak_rys = [r for r in RYS if not (W.RYSUNKI / r).exists()]
    if brak_rys:
        problemy.append(f"brak rysunków (07): {brak_rys}")
    dane_p = W.SPRAW / "dane.json"
    dane = W.czytaj_json(dane_p) or {}
    if not dane:
        problemy.append("brak sprawozdanie/dane.json (07)")
    elif nj_p.exists() and dane_p.stat().st_mtime < nj_p.stat().st_mtime:
        problemy.append("sprawozdanie/dane.json starsze niż najlepsze.json – uruchom 07 ponownie")
    if not D.PLIK.exists():
        problemy.append(f"brak dokumentu wyników (08): {W.wzgl(D.PLIK)}")
    pk = W.czytaj_json(W.QC / "przygotowanie.json") or {}
    skroty = (pk.get("lab4") or {}).get("sha256", {})
    for m in W.METODY:
        p = W.DANE / f"DATA_{m}_TEST.csv"
        if skroty and (not p.exists() or W.sha256(p) != skroty.get(p.name)):
            problemy.append(f"{p.name}: zmieniony lub brak")
    if konf.get("kopiuj_test"):
        info["zbior_testowy"] = "plik TEST kopiowany obok skryptu (wymaga go skrypt) – uczenie na TRAIN (DECYZJE)"
    else:
        info["zbior_testowy"] = "nieużywany"
    pdf = sorted(W.SPRAW.glob("Sprawozdanie_lab5_*.pdf"))
    info["sprawozdanie_pdf"] = [W.wzgl(p) for p in pdf]
    if dane and nj["serie"]:
        (W.WYNIKI / "README.md").write_text(readme(konf, nj, dane), encoding="utf-8")
    zip_p = W.ROOT / "wyniki_lab5.zip"
    if not a.bez_zip and not problemy:
        pliki = [*ucz, *W.NAJLEPSZE.glob("*.sav"), *W.WYKRESY.glob("*"), W.TABELA_NAJLEPSZYCH, D.PLIK,
                 W.WYNIKI / "README.md", W.KONFIG, *W.QC.glob("*.json"), *W.QC.glob("*.csv"), *W.QC.glob("*.md"),
                 *(W.QC / "tabele").glob("*.csv"), *W.LOGI.glob("czasy.csv"), *W.LOGI.glob("kolejka.txt"),
                 *pdf, dane_p, *W.RYSUNKI.glob("*.png"), *[W.ROOT / n for n in ("README.md", "DECYZJE.md",
                                                                                  "POSTEP.md")]]
        pliki = [p for p in dict.fromkeys(pliki) if p.exists() and p.is_file()]
        with zipfile.ZipFile(zip_p, "w", zipfile.ZIP_DEFLATED) as z:
            for p in pliki:
                z.write(p, W.wzgl(p))
        info["zip"] = dict(plik=W.wzgl(zip_p), plikow=len(pliki), MiB=round(zip_p.stat().st_size / 1024 ** 2, 2))
    ok = not problemy
    W.zapisz_json(W.QC / "kontrola_koncowa.json", dict(czas=W.znacznik_czasu(), wszystko_ok=ok, problemy=problemy,
                                                      **info))
    for p in problemy:
        print("  -", p)
    if info.get("zip"):
        print(f"ZIP: {info['zip']['plik']} – {info['zip']['plikow']} plików, {info['zip']['MiB']} MiB")
    print("WSZYSTKO OK" if ok else f"PROBLEMY: {len(problemy)}")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
