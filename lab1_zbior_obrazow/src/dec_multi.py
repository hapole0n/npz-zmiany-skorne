"""Pomocniczo: decyzje dla kilku arkuszy naraz (odrzucenia id:KOD; reszta pozycji z tych arkuszy – akceptuj).
   python dec_multi.py "<wzorzec nazwy arkusza>" id:KOD ..."""
import subprocess
import sys

import numpy as np
import pandas as pd

from wspolne import QC

wz, odrz = sys.argv[1], dict(a.split(":") for a in sys.argv[2:])
idx = pd.read_csv(QC / "arkusze" / "indeks.csv")
w = pd.read_csv(QC / "weryfikacja_wizualna.csv")
oc = set(zip(w.isic_id, w.wariant))
nieoc = idx[np.array([(i, v) not in oc for i, v in zip(idx.isic_id, idx.wariant)]) & idx.arkusz.str.contains(wz).values]
uzyte = set()
for ark, d in nieoc.groupby("arkusz"):
    args = [f"{i[5:]}:{odrz[i[5:]]}" for i in d.isic_id if i[5:] in odrz]
    uzyte |= {a.split(":")[0] for a in args}
    subprocess.run([sys.executable, "07_weryfikacja.py", "decyzja", ark] + args, check=True)
assert uzyte == set(odrz), set(odrz) - uzyte
