"""p8_01_dobor.py – etap 8 (predykcja nowych obrazów): wybór obrazów, których model nie widział.

Podstawa: wariant B1 z lab 1 (obrazy dermoskopowe, 100 na klasę; zmiany i pacjenci rozłączni ze zbiorem A),
stan kadrów z lab 2 (oryginał NPZ_lab2 – tylko odczyt):
  kadr_lab2        – kadr w zbiorze B (para przyjęta),
  kadr_odtworzony  – obraz odrzucony tylko dlatego, że odrzucono drugi obraz pary; jego własny kadr przyjęto
                     w weryfikacji lab 2 → kadr odtwarzany z tym samym polem (p8_02_kadry.py),
  odrzucony_lab2   – kadr odrzucony w weryfikacji wizualnej lab 2 (pomijany).
Dobór do 100 w klasie kryteriami lab 1: pula A (dostepny = 1 w stanie końcowym R1) i reszta puli B1 (qc_ok = 1);
wykluczone: zmiany 2736 obrazów zbioru A i 500 obrazów B1, pacjenci zbioru A, odrzucenia wizualne, pHash ≤ 6
względem obrazów A, wyboru B1/B2 i już dobranych; jeden obraz na zmianę, limit pacjenta 3; kolejność:
zaakceptowane w weryfikacji wizualnej, potem score. Kandydaci: do 2 × brak w klasie (zapas na straty lab 2);
--limit K=N[,K=N] – N kandydatów w klasie K, gdy po weryfikacji nadal brakuje (kolejni z tego samego rankingu).

Tylko odczyt danych lab 1 (kopia rozszerzenia) i lab 2 (oryginał); zapis wyłącznie w predykcja/qc.
Uruchomienie (venv kopii lab 1 – imagehash):  <kopia lab 1>/.venv/Scripts/python.exe src/p8_01_dobor.py [--limit 1=12]
Wynik: qc/p8_baza_B1.csv, qc/p8_dobor_kandydaci.csv, qc/p8_dobor.json.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import imagehash
import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent.parent            # predykcja
NPZ = P.parent                                         # NPZ_prezentacja
LAB1 = NPZ / "rozszerzenie" / "NPZ_lab1" / "NPZ_lab1"  # kopia lab 1 (stan po R1)
LAB2 = NPZ.parent / "NPZ_lab2"                         # oryginał lab 2 – tylko odczyt (kadry wariantu B)
B_CROP = LAB2 / "zbiory" / "B_dermatoskop_vs_klinika_crop"
QC = P / "qc"
CEL = 100
LIMIT = {int(k): int(n) for k, n in (x.split("=") for x in sys.argv[sys.argv.index("--limit") + 1].split(","))} \
    if "--limit" in sys.argv else {}

sys.path.insert(0, str(LAB1 / "src"))
W1 = importlib.import_module("wspolne")
sel = importlib.import_module("06_selekcja")
Q1 = W1.QC
KL = {k: v["id_k"] for k, v in W1.KLASA_PO_ID.items() if v["id_k"] is not None}  # id robocze lab 1 → klasa 0–4


def baza_b1() -> pd.DataFrame:
    b1 = pd.read_csv(Q1 / "wybor_B1.csv", low_memory=False)
    b1["klasa"] = b1.klasa_id.map(KL)
    leg = pd.read_csv(B_CROP / "legenda.csv", low_memory=False)
    leg = leg[leg.wariant == "B1"].set_index("isic_id")
    odrz = pd.read_csv(B_CROP / "odrzucone.csv")
    odrz = odrz[odrz.wariant == "B1"].set_index("isic_id")
    wk = pd.read_csv(LAB2 / "qc" / "weryfikacja_kadrow.csv", low_memory=False)
    wk = wk[wk.wariant == "B1"].drop_duplicates("id_obrazu", keep="last").set_index("id_obrazu")
    w = []
    for r in b1.itertuples():
        if r.isic_id in leg.index:
            l = leg.loc[r.isic_id]
            w.append(dict(stan="kadr_lab2", box=f"{l.x0},{l.y0},{l.x1},{l.y1}", tryb=l.tryb_kadru,
                          weryfikacja_lab2=l.weryfikacja, plik_lab1=l.plik_lab1, plik_kadr_lab2=l.plik,
                          sha256_png_lab2=l.sha256_png, bok_px_lab2=int(l.bok_px)))
        elif r.isic_id in odrz.index and odrz.loc[r.isic_id, "etap"] == "para niekompletna":
            d = wk.loc[f"B1:{r.isic_id}"]
            assert d.decyzja == "akceptuj" and isinstance(d.box, str), r.isic_id
            w.append(dict(stan="kadr_odtworzony", box=d.box, tryb=d.tryb, weryfikacja_lab2=f"{d.arkusz}:{int(d.poz)}",
                          plik_lab1=odrz.loc[r.isic_id, "plik_lab1"]))
        elif r.isic_id in odrz.index:
            w.append(dict(stan="odrzucony_lab2", weryfikacja_lab2=odrz.loc[r.isic_id, "powod"],
                          plik_lab1=odrz.loc[r.isic_id, "plik_lab1"]))
        else:
            raise SystemExit(f"{r.isic_id}: brak w legendzie i w odrzuconych lab 2")
    kol = ["isic_id", "klasa", "zmiana", "pacjent", "phash", "score", "diagnosis_3"]
    return pd.concat([b1[kol].reset_index(drop=True), pd.DataFrame(w)], axis=1)


def odl_min(ph: str, macierz: np.ndarray) -> int:
    return int((macierz != imagehash.hex_to_hash(ph).hash.ravel()).sum(axis=1).min())


def main() -> None:
    QC.mkdir(parents=True, exist_ok=True)
    a = pd.read_csv(Q1 / "metryki_A.csv", low_memory=False)
    uz = pd.read_csv(LAB1 / "A_rozszerzony.csv", sep=";")
    ua = a[a.isic_id.isin(uz.isic_id)]
    assert set(ua.isic_id) == set(uz.isic_id) and len(uz) == 2736, "zbiór A niezgodny z metryki_A"
    zm_A, pac_A = set(ua.zmiana), set(ua.pacjent)

    baza = baza_b1()
    assert len(baza) == 500 and not baza.zmiana.isin(zm_A).any() and not baza.pacjent.isin(pac_A).any()
    # kontrola przecieku: pHash każdego obrazu bazy względem wszystkich plików 2736 obrazów A
    mac_A = np.array([imagehash.hex_to_hash(h).hash.ravel() for h in ua.phash.dropna()])
    baza["phash_odl_min_A"] = [odl_min(h, mac_A) for h in baza.phash]
    przyjete = baza[baza.stan != "odrzucony_lab2"]
    licz = przyjete.groupby("klasa").size().reindex(range(5), fill_value=0)
    baza.to_csv(QC / "p8_baza_B1.csv", index=False, encoding="utf-8")

    # --- dobór: pula A + reszta puli B1 ---
    pa = a[(a.dostepny == 1) & ~a.zmiana.isin(zm_A)].copy()
    pa["akc"], pa["zrodlo"] = pa.r2_akc.astype(int), "pula A"
    mb = pd.read_csv(Q1 / "metryki_B1.csv", low_memory=False)
    wer = pd.read_csv(Q1 / "weryfikacja_wizualna.csv")
    wb = wer[wer.wariant == "B1"].drop_duplicates("isic_id", keep="last").set_index("isic_id").decyzja
    pb = mb[(mb.qc_ok == 1) & ~mb.zmiana.isin(zm_A) & ~mb.zmiana.isin(baza.zmiana) & ~mb.zmiana.isin(a.zmiana)].copy()
    pb["dec"] = pb.isic_id.map(wb)
    pb = pb[pb.dec != "odrzuć"]
    pb["akc"], pb["zrodlo"], pb["plik_zrodlowy"] = (pb.dec == "akceptuj").astype(int), "pula B1", pb.isic_id + ".jpg"
    kol = ["isic_id", "klasa_id", "zmiana", "pacjent", "phash", "score", "akc", "zrodlo", "plik_zrodlowy", "diagnosis_3"]
    kand = pd.concat([pa[kol], pb[kol]], ignore_index=True)
    kand["klasa"] = kand.klasa_id.map(KL)
    kand["pacjent_w_A"] = kand.pacjent.isin(pac_A).astype(int)
    kand = kand.sort_values(["akc", "score"], ascending=False).drop_duplicates("zmiana")

    dup = sel.dup_B()                                   # wybór B1 i B2 (lab 1)
    for r in ua.dropna(subset=["phash"]).itertuples():
        dup.dodaj(r.phash, f"A:{r.plik_zrodlowy}")
    pac = przyjete.pacjent.value_counts().to_dict()
    wiersze, podsum = [], {}
    for k in range(5):
        brak = CEL - int(licz[k])
        ck = kand[kand.klasa == k]
        st = dict(baza=int(licz[k]), brak=max(brak, 0), kandydaci_zmian=len(ck),
                  kandydaci_akc=int(ck.akc.sum()), pacjent_w_A=int(ck.pacjent_w_A.sum()))
        if brak <= 0:
            podsum[k] = st
            continue
        wyb = 0
        for r in ck.itertuples():
            stan = ""
            if wyb >= LIMIT.get(k, 2 * brak):
                break
            if r.pacjent_w_A:
                stan = "pominięty: pacjent ze zbioru A"
            elif pac.get(r.pacjent, 0) >= W1.LIMIT_NA_PACJENTA:
                stan = "pominięty: limit pacjenta"
            elif (kol_ := dup.kolizja(r.phash)):
                stan = f"pominięty: pHash ≤ {sel.PHASH_PROG} z {kol_}"
            else:
                stan = "wybrany" if r.akc else "wybrany – do weryfikacji wizualnej (lab 1)"
                wyb += 1
                pac[r.pacjent] = pac.get(r.pacjent, 0) + 1
                dup.dodaj(r.phash, f"P8:{r.plik_zrodlowy}")
            wiersze.append(dict(r._asdict(), stan=stan))
        ws = pd.DataFrame([x for x in wiersze if x["klasa"] == k])
        st.update(wybrane_akc=int((ws.stan == "wybrany").sum()) if len(ws) else 0,
                  wybrane_do_weryfikacji=int(ws.stan.str.contains("do weryfikacji").sum()) if len(ws) else 0,
                  pominiete=int(ws.stan.str.startswith("pominięty").sum()) if len(ws) else 0)
        podsum[k] = st
    pd.DataFrame(wiersze).drop(columns=["Index"], errors="ignore").to_csv(
        QC / "p8_dobor_kandydaci.csv", index=False, encoding="utf-8")
    wynik = dict(baza_B1={s: baza[baza.stan == s].groupby("klasa").size().reindex(range(5), fill_value=0).tolist()
                          for s in ("kadr_lab2", "kadr_odtworzony", "odrzucony_lab2")},
                 baza_przyjete=licz.tolist(), phash_baza_vs_A_min=int(baza.phash_odl_min_A.min()),
                 phash_baza_vs_A_le_prog=int((baza.phash_odl_min_A <= sel.PHASH_PROG).sum()),
                 dobor={int(k): v for k, v in podsum.items()})
    (QC / "p8_dobor.json").write_text(json.dumps(wynik, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(wynik, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
