"""r3_scal_legende.py – rozszerzenie: legenda zbioru = stara legenda lab 3 (1999, bez zmian) + nowe kadry z 01_bmp.py.

Po 01_bmp.py (który zapisuje legendę tylko nowych kadrów): legenda nowych → qc/legenda_nowe_A.csv,
zbiory/A_mazda/legenda.csv = stare + nowe, legenda_klas.csv przeliczona tak jak w 01_bmp.py (liczebności dla ekstrakcji).
Uruchomienie powtórne jest bezpieczne (nowe czytane z qc/legenda_nowe_A.csv).

Użycie: python r3_scal_legende.py
"""
import pandas as pd

import wspolne as W

kod = "A"
stara = W.czytaj_csv(W.ROOT / "stare" / "legenda_lab3.csv")
kopia_nowych = W.QC / "legenda_nowe_A.csv"
if not kopia_nowych.exists():
    W.zapisz_csv(W.czytaj_csv(W.plik_legendy(kod)), kopia_nowych)
nowe = W.czytaj_csv(kopia_nowych)
assert list(nowe.columns) == list(stara.columns), "kolumny legend różne"
assert not set(stara["isic_id"]) & set(nowe["isic_id"]), "nowe isic_id już są w starej legendzie"

leg = pd.concat([stara, nowe], ignore_index=True)
leg = leg.astype({"klasa": int, "nr": int}).sort_values(["klasa", "nr"]).reset_index(drop=True)
for k, g in leg.groupby("klasa"):
    assert g["nr"].tolist() == list(range(1, len(g) + 1)), f"klasa {k}: numery nie są ciągłe 1..n"
for c in ["szer_px", "rozmiar_bmp_B"]:
    leg[c] = leg[c].astype(int)
W.zapisz_csv(leg, W.plik_legendy(kod))

klasy = (leg.groupby("klasa").agg(liczba=("nr", "size"), bok_min=("szer_px", "min"),
                                   bok_mediana=("szer_px", "median"), bok_max=("szer_px", "max"),
                                   MB_bmp=("rozmiar_bmp_B", lambda s: round(s.sum() / 2**20, 1)))
         .reset_index())
klasy.insert(1, "katalog_bmp", [W.WZOR_KAT_BMP.format(k=k) for k in klasy["klasa"]])
klasy.insert(2, "katalog_par", [W.WZOR_KAT_PAR.format(k=k) for k in klasy["klasa"]])
klasy.insert(3, "nazwa_pl", [W.KLASY[int(k)]["pl"] for k in klasy["klasa"]])
klasy.insert(4, "nazwa_en", [W.KLASY[int(k)]["en"] for k in klasy["klasa"]])
W.zapisz_csv(klasy, W.katalog_zbioru(kod) / "legenda_klas.csv")
print(klasy[["klasa", "liczba"]].to_string(index=False), f"\nrazem {len(leg)} (stare {len(stara)} + nowe {len(nowe)})")
