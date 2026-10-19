"""Pomocniczo: zapis decyzji dla arkusza, gdy łatwiej wskazać zaakceptowane niż odrzucone.
   python dec_reszta.py <arkusz> "<akceptowane id (7 cyfr)>" [id:KOD ...]  (pozostałe → S)"""
import subprocess
import sys

import pandas as pd

from wspolne import QC

n, akc = sys.argv[1], {"ISIC_" + x for x in sys.argv[2].split()}
spec = dict(a.split(":") for a in sys.argv[3:])
idx = pd.read_csv(QC / "arkusze" / "indeks.csv")
ids = set(idx[idx.arkusz == n].isic_id)
assert akc <= ids, akc - ids
args = [f"{i[5:]}:{spec.get(i[5:], 'S')}" for i in sorted(ids - akc)]
subprocess.run([sys.executable, "07_weryfikacja.py", "decyzja", n] + args, check=True)
