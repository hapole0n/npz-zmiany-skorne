"""Rozszerzenie R1 – zapis decyzji z arkuszy R1 (wiersze z weryfikacji wizualnej, po kontroli zgodności z rubryką).

  python r1_decyzje.py <plik.txt>
Plik: jeden wiersz na arkusz, np. „R1/0_znamie_barwnikowe_nevus_01 0012345:W 0023456:LT” (odrzucone; reszta arkusza = akceptuj).
Sprawdza, czy id są na arkuszu i kody istnieją w 07_weryfikacja.KODY, potem woła 07_weryfikacja.decyzja (runda 2, ta sama rubryka).
Wiersze dopisywane do qc/r1_decyzje_weryfikacja.txt (ślad zapisanych decyzji).
"""
import importlib
import sys
from pathlib import Path

import pandas as pd

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
m07 = importlib.import_module("07_weryfikacja")


def main(plik):
    wiersze = [w.split() for w in Path(plik).read_text(encoding="utf-8").splitlines() if w.strip()]
    idx = pd.read_csv(m07.IDX)
    bledy = []
    for w in wiersze:
        ark = idx[idx.arkusz == w[0]]
        if ark.empty:
            bledy.append(f"brak arkusza {w[0]}")
            continue
        ids = {i[5:] for i in ark.isic_id}
        for o in w[1:]:
            i, _, kod = o.partition(":")
            if i not in ids:
                bledy.append(f"{w[0]}: {i} nie ma na arkuszu")
            if not kod or any(c not in m07.KODY for c in kod):
                bledy.append(f"{w[0]}: zły kod {o}")
    assert not bledy, "\n".join(bledy)
    for w in wiersze:
        m07.decyzja(w[0], w[1:])
    with open(m07.QC / "r1_decyzje_weryfikacja.txt", "a", encoding="utf-8") as f:
        f.write("\n".join(" ".join(w) for w in wiersze) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
