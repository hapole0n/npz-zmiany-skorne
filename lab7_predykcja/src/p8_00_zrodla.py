"""p8_00_zrodla.py – etap 8: czy obrazy B1 (kandydaci) pochodzą z tego samego rozkładu co zbiór A (uczący + testowy).

Porównanie legend lab 2: zbiór A = stare 1999 kadrów (oryginał NPZ_lab2) + 418 nowych (kopia rozszerzenia),
wariant B1 (oryginał NPZ_lab2). Tylko odczyt. Wynik: qc/p8_zrodla.json.
Uruchomienie: <kopia lab 1>/.venv/Scripts/python.exe src/p8_00_zrodla.py
"""
import json
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parent.parent
NPZ = P.parent
STARA = NPZ.parent / "NPZ_lab2" / "zbiory" / "A_wariant_glowny_crop" / "legenda.csv"
NOWA = NPZ / "rozszerzenie" / "NPZ_lab2" / "zbiory" / "A_wariant_glowny_crop" / "legenda.csv"
B = NPZ.parent / "NPZ_lab2" / "zbiory" / "B_dermatoskop_vs_klinika_crop" / "legenda.csv"


def opis(l: pd.DataFrame) -> dict:
    wym = l.szer_oryg.astype(int).astype(str) + "x" + l.wys_oryg.astype(int).astype(str)
    return dict(kadry=len(l), attribution_top=l.attribution.value_counts().head(3).to_dict(),
                oryginal_600x450=int((wym == "600x450").sum()),
                bok_kadru_min_mediana_max=[int(l.bok_px.min()), float(l.bok_px.median()), int(l.bok_px.max())])


def main() -> None:
    a = pd.concat([pd.read_csv(STARA, low_memory=False), pd.read_csv(NOWA, low_memory=False)])
    assert len(a) == 2417
    b1 = pd.read_csv(B, low_memory=False).query("wariant == 'B1'")
    milk = a[a.attribution.astype(str).str.contains("MILK")]
    w = dict(A=opis(a), A_MILK=opis(milk), A_MILK_na_klase=milk.groupby("klasa_id").size().to_dict(),
             B1=opis(b1), wspolne_lesion_id=len(set(a.lesion_id.dropna()) & set(b1.lesion_id.dropna())),
             wspolne_isic_id=len(set(a.isic_id) & set(b1.isic_id)))
    w = json.loads(json.dumps(w, default=int))
    (P / "qc" / "p8_zrodla.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(w, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
