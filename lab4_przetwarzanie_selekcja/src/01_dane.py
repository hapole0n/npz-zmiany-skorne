"""01_dane.py – dane wejściowe lab 4: data_full.csv z lab 3 → czyszczenie strukturalne → dane/data_full.csv.

Czyszczenie strukturalne (bez etykiet i bez statystyk zależnych od podziału – nie powoduje przecieku danych):
  1. kolumny pomocnicze MaZda `_Area…` – liczba pikseli / par pikseli w ROI; to nie są cechy tekstury
     (MaZda User's Manual, p. 1.5), zależą wyłącznie od rozmiaru kadru (różnego w klasach) – zostawione dałyby
     klasyfikatorom „skrót” przez rozmiar zdjęcia;
  2. kolumny z brakami – skale falkowe 4–6, których MaZda nie liczy dla mniejszych kadrów (puste pola w data_full.csv);
     skrypty selekcji (Fisher, ANOVA, ReliefF, SFS, SBS, RFE) nie przyjmują wartości NaN;
  3. kolumny stałe (wariancja 0) – bez informacji, a standaryzacja dzieliłaby przez 0.
Zapis w formacie data_full.csv ze skryptu ekstrakcjaDanych (separator „;”, kropka, nagłówek, etykieta F na końcu);
wartości przepisywane jako tekst – liczby identyczne z lab 3.

Wyjście: dane/data_full.csv, dane/legenda_wierszy.csv (wiersz → obraz, ISIC, pacjent), qc/czyszczenie.json,
         qc/usuniete_cechy.csv
Użycie: python 01_dane.py [--bez-czyszczenia] [--sep ";"] [--dziesietny "."]
  (--sep / --dziesietny – tylko gdy skrypt prowadzącego czyta data_full.csv w innym zapisie; wpis w DECYZJE.md)
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

import wspolne as W


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-czyszczenia", action="store_true", help="kopia 1:1 (np. gdy skrypty prowadzącego same "
                                                                   "obsługują braki – zapisz to w DECYZJE.md)")
    ap.add_argument("--sep", default=";", help="separator zapisu (domyślnie „;” – jak data_full.csv z lab 3)")
    ap.add_argument("--dziesietny", default=".", choices=[".", ","], help="znak dziesiętny zapisu")
    a = ap.parse_args()
    if a.sep == a.dziesietny:
        raise SystemExit("Separator kolumn i znak dziesiętny nie mogą być takie same.")
    lab3 = W.znajdz_lab3()
    zr = lab3 / "zbiory" / "A_mazda"
    surowe = pd.read_csv(zr / "data_full.csv", sep=";", dtype=str, keep_default_na=False)
    if surowe.columns[-1] != W.ETYKIETA:
        raise SystemExit(f"Ostatnia kolumna data_full.csv to {surowe.columns[-1]!r}, oczekiwano 'F'.")
    lw = pd.read_csv(zr / "legenda_wierszy.csv", encoding="utf-8")
    leg = pd.read_csv(zr / "legenda.csv", encoding="utf-8")
    y = surowe[W.ETYKIETA].astype(int)
    if len(lw) != len(surowe) or not (lw["klasa"].astype(int).to_numpy() == y.to_numpy()).all():
        raise SystemExit("legenda_wierszy.csv z lab 3 nie zgadza się z data_full.csv (liczba wierszy / klasy).")

    cechy = list(surowe.columns[:-1])
    usuniete = []
    if not a.bez_czyszczenia:
        for c in cechy:
            if c.startswith("_"):
                usuniete.append(dict(cecha=c, powod="pomocnicza MaZda (_Area…) – nie cecha tekstury, zależy od rozmiaru kadru"))
                continue
            puste = int((surowe[c].str.strip() == "").sum())
            if puste:
                usuniete.append(dict(cecha=c, powod=f"braki wartości ({puste} kadrów – skala falkowa niepoliczona)"))
                continue
            v = pd.to_numeric(surowe[c], errors="coerce")
            if v.isna().any():
                usuniete.append(dict(cecha=c, powod="wartości nieliczbowe"))
            elif float(v.var()) == 0.0:
                usuniete.append(dict(cecha=c, powod="cecha stała (wariancja 0)"))
    pominiete = {u["cecha"] for u in usuniete}
    zostaja = [c for c in cechy if c not in pominiete]
    wynik = surowe[zostaja + [W.ETYKIETA]]
    W.DANE.mkdir(parents=True, exist_ok=True)
    zapis = wynik if a.dziesietny == "." else wynik.assign(
        **{c: wynik[c].str.replace(".", ",", regex=False) for c in zostaja})
    zapis.to_csv(W.DANE / "data_full.csv", sep=a.sep, index=False, encoding="utf-8", lineterminator="\r\n")

    dod = leg[["klasa", "nr", "patient_id", "lesion_id", "szer_px", "image_type"]]
    lw2 = lw.merge(dod, on=["klasa", "nr"], how="left")
    W.zapisz_csv(lw2, W.DANE / "legenda_wierszy.csv")
    W.zapisz_csv(pd.DataFrame(usuniete, columns=["cecha", "powod"]), W.QC / "usuniete_cechy.csv")

    grupy = pd.Series([W.grupa_cechy(c) for c in zostaja]).value_counts().to_dict()
    pods = dict(zrodlo=str(zr / "data_full.csv"), wiersze=len(wynik), cechy_lab3=len(cechy),
                usuniete=len(usuniete),
                usuniete_wg_powodu=pd.Series([u["powod"].split(" (")[0].split(" –")[0] for u in usuniete])
                .value_counts().to_dict() if usuniete else {},
                cechy_po_czyszczeniu=len(zostaja), grupy=grupy,
                klasy={int(k): int(v) for k, v in y.value_counts().sort_index().items()},
                braki_po_czyszczeniu=int((wynik.iloc[:, :-1] == "").to_numpy().sum()),
                bez_czyszczenia=a.bez_czyszczenia, separator=a.sep, znak_dziesietny=a.dziesietny)
    W.zapisz_json(W.QC / "czyszczenie.json", pods)
    for k, v in pods.items():
        print(f"  {k}: {v}")
    if pods["braki_po_czyszczeniu"]:
        raise SystemExit("W danych zostały braki – skrypty selekcji ich nie przyjmą.")
    x = wynik.iloc[:, :-1].apply(pd.to_numeric).to_numpy()
    if not np.isfinite(x).all():
        raise SystemExit("W danych są wartości nieskończone.")
    print(f"OK: dane/data_full.csv – {len(wynik)} wierszy × {len(zostaja)} cech + {W.ETYKIETA}")


if __name__ == "__main__":
    main()
