"""Rozszerzenie R1 – arkusz z WSZYSTKIMI nieocenionymi kandydatami klasy (bieżący etap drabiny), także tymi, których lista robocza
chwilowo nie bierze z powodu limitu pacjenta; limit i pHash i tak stosuje wybór końcowy (`wynik`). Domyka kroki 1–4 jedną rundą.

  python r1_reszta.py 4
"""
import importlib
import sys

import pandas as pd

import r1_dobor as r

k = int(sys.argv[1])
m07 = importlib.import_module("07_weryfikacja")
a = r.przygotuj(r.etapy())
kand = r.kandydaci(a, r.baza(), k)
idx = m07.wczytaj(m07.IDX, m07.KOL_IDX)
juz = set(idx[idx.arkusz.str.startswith("R1/")].plik)
d = kand[(kand.r2_akc != 1) & (kand.dec_runda != 2) & ~kand.plik_zrodlowy.isin(juz)].sort_values("score", ascending=False)
nowe = m07._zapisz_arkusze(d, f"R1/{r.KLASA_PO_ID[k]['folder']}", 8, 8, 190, idx) if len(d) else []
if nowe:
    pd.concat([idx, pd.DataFrame(nowe)]).to_csv(m07.IDX, index=False)
    m07.powieksz(f"dyr_{nowe[0]['arkusz'].rsplit('_', 1)[1]}", [x["plik"].removesuffix(".jpg") for x in nowe][:16])
print("nowe pozycje:", len(nowe))
