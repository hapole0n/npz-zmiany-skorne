"""Rozszerzenie R1 – szacunek kroków 5–6 drabiny (ZADANIE_2_N450 p. 4) dla klasy z brakiem; decyzji i etapów nie zmienia
(przygotuj() nadpisuje kolumnę dostepny w qc/metryki_A.csv – na końcu przywracana dla bieżących etapów).

  python r1_drabina_56.py 4
Krok 5: odrzucenia „owłosienie” z rundy 1 lab 1 wracają do oceny → ile nowych zmian do obejrzenia (etap 5 vs bieżący).
Krok 6: limit pacjenta 3 → 5 → ile już przyjętych plików dochodzi w wyborze końcowym (etap 6 vs bieżący)
oraz ile zmian dochodzi do oceny przy limicie 5.
"""
import sys

import r1_dobor as r

k = int(sys.argv[1])
etap = r.etapy()
b = r.baza()
wyn = {}
for e in sorted({etap[k], 5, 6}):
    et = {**etap, k: e}
    a = r.przygotuj(et)
    kand = r.kandydaci(a, b, k)
    nowe, braki = r.wybor_koncowy(a, b, et)
    wyn[e] = dict(dostepne_zmiany=int(kand.zmiana.nunique()),
                  nieocenione=int(((kand.r2_akc != 1) & (kand.dec_runda != 2)).sum()),
                  przyjete_uzyte=int((nowe.klasa_id == k).sum()), brak=int(braki[k]))
    print(e, wyn[e], flush=True)
r.przygotuj(etap)  # przywrócenie kolumny dostepny dla etapów z qc/etapy_A_r1.json
