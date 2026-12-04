"""r3_kontrola_starych.py – kontrola R3: wiersze starych 1999 kadrów w nowym data_full.csv = wiersze data_full.csv z lab 3.

Kolejność wierszy data_full.csv: klasami (F), w klasie rosnąco wg numeru 1..n – nowe kadry są na końcu każdej klasy.
Dla każdej klasy porównywane są pierwsze n_stare wierszy nowego pliku z wierszami starego, pole po polu jako TEKST
(identyczny zapis, bez tolerancji) przy tych samych kolumnach. Wynik: qc/r3_kontrola_starych.json, kod wyjścia 1 przy różnicy.

Użycie: python r3_kontrola_starych.py
"""
import sys

import pandas as pd

import wspolne as W

STARY = W.ROOT / "stare" / "data_full_lab3.csv"
NOWY = W.katalog_zbioru("A") / "data_full.csv"


def czytaj(p):
    return pd.read_csv(p, sep=";", dtype=str, keep_default_na=False)


s, n = czytaj(STARY), czytaj(NOWY)
wynik = dict(stary=str(STARY), nowy=str(NOWY), wiersze_stary=len(s), wiersze_nowy=len(n),
             kolumny_identyczne=list(s.columns) == list(n.columns), klasy={})
ok = wynik["kolumny_identyczne"]
for k, gs in s.groupby("F", sort=True):
    gn = n[n["F"] == k]
    pierwsze = gn.iloc[:len(gs)].reset_index(drop=True)
    rowne = ok and len(gn) >= len(gs) and pierwsze.equals(gs.reset_index(drop=True))
    rozne = 0 if rowne else int((pierwsze.values != gs.reset_index(drop=True).values).any(axis=1).sum()) \
        if pierwsze.shape == gs.shape else -1
    wynik["klasy"][str(k)] = dict(stare=len(gs), nowe_razem=len(gn), dodane=len(gn) - len(gs), identyczne=rowne,
                                  wiersze_rozne=rozne)
    ok &= rowne
# blok klas nie może się przeplatać (nowe na końcu klasy, klasy po kolei)
wynik["klasy_ciagle"] = bool((n["F"] != n["F"].shift()).sum() == n["F"].nunique())
ok &= wynik["klasy_ciagle"]
wynik["wszystko_ok"] = bool(ok)
W.zapisz_json(W.QC / "r3_kontrola_starych.json", wynik)
print(pd.DataFrame(wynik["klasy"]).T.to_string())
print("KONTROLA R3:", "OK – stare wiersze identyczne" if ok else "RÓŻNICE – STOP")
sys.exit(0 if ok else 1)
