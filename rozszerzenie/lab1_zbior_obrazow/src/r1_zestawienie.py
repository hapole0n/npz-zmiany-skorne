"""Rozszerzenie R1 – zestawienie wierszy decyzji przed zapisem (kontrola zgodności z rubryką).

  python r1_zestawienie.py <plik z wierszami>
Dla każdego arkusza R1: kafle, odrzucone, przyjęte; odrzucenia wyłącznie z kodem F z podziałem na oryginały i przycięcia
(_crop = ramka 05c, _crop2/_crop2b = artefakty 05d); stan klas: przyjęte wcześniej w lab 1 + przyjęte teraz vs 100 potrzebnych.
Zapisuje qc/r1_tylko_F.csv (kafle do obejrzenia w powiększeniu).
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
QC = ROOT / "qc"


def wiersze(plik):
    out = {}
    for w in Path(plik).read_text(encoding="utf-8").split("\n"):
        if w.strip():
            ark, *odrz = w.split()
            out[ark] = dict(o.split(":") for o in odrz)
    return out


def main(plik):
    dec = wiersze(plik)
    idx = pd.read_csv(QC / "arkusze" / "indeks.csv")
    idx = idx[idx.arkusz.isin(dec)].copy()
    idx["id"] = idx.isic_id.str[5:]
    idx["typ"] = idx.plik.str.extract(r"(_crop2b|_crop2|_crop)\.jpg$")[0].fillna("oryg")
    idx["kod"] = [dec[a].get(i, "") for a, i in zip(idx.arkusz, idx.id)]
    for a, g in idx.groupby("arkusz"):
        brak = set(dec[a]) - set(g.id)
        assert not brak, f"{a}: id spoza arkusza {brak}"
    idx["klasa"] = idx.arkusz.str.split("/").str[1].str.rsplit("_", n=1).str[0]
    t = idx.groupby("arkusz").agg(kafle=("id", "size"), odrz=("kod", lambda s: (s != "").sum()),
                                  tylko_F=("kod", lambda s: (s == "F").sum()))
    t["przyj"] = t.kafle - t.odrz
    print(t.to_string())
    f = idx[idx.kod == "F"]
    print("\ntylko F wg typu:", f.groupby(["klasa", "typ"]).size().to_dict())
    f[["arkusz", "isic_id", "plik", "typ"]].to_csv(QC / "r1_tylko_F.csv", index=False)
    rob = pd.read_csv(QC / "r1_robocze.csv")
    juz = rob[rob.status == "zaakceptowany"].groupby("klasa_id").size()
    print("\nprzyjęte wcześniej (lab 1) na liście roboczej:", juz.to_dict())
    print("przyjęte teraz wg klasy:", idx[idx.kod == ""].groupby("klasa").size().to_dict())


if __name__ == "__main__":
    main(sys.argv[1])
