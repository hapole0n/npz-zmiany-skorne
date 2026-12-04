"""Rozszerzenie R1 – audyt rezerwy kandydatów wariantu A (ZADANIE_PREZENTACJA p. 6.1).

Tylko odczyt: qc/metryki_A.csv (stan po ostatnim uruchomieniu 06_selekcja.py w lab 1), qc/wybor_A.csv (450 na klasę),
qc/weryfikacja_wizualna.csv, qc/arkusze/indeks.csv, dane_surowe/pula_A.csv, dane_surowe/do_pobrania.csv.
Wynik: qc/r1_audyt.csv + tabela na ekranie. Niczego nie zmienia w plikach lab 1.

Dla każdej klasy liczy (w zmianach = lesion_id, po limicie pacjenta 3 liczonym razem ze starymi 450
i po kontroli pHash względem starych 450 wszystkich klas oraz wariantu B):
  1) zaakceptowane w rundzie 2, ale niewybrane do 450,
  2) nieocenione, dostępne przy etapie klasy z lab 1 oraz przy kolejnych etapach drabiny (2, 3, 4),
  3) zmiany puli lab 1, których obrazów nie pobrano,
oraz udział akceptacji w rundzie 2 (nowi kandydaci / rewizja S) do oszacowania spodziewanej liczby akceptacji.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pandas as pd

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
from wspolne import KLASA_PO_ID, KLASY_A, LIMIT_NA_PACJENTA, QC, SUROWE  # noqa: E402

spec = importlib.util.spec_from_file_location("selekcja", SRC / "06_selekcja.py")
sel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sel)

N_STARE, N_NOWE = 450, 550


def wczytaj():
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    a["przyciecie"] = a.przyciecie.fillna(0).astype(int)
    a["przyciecie_powod"] = a.przyciecie_powod.fillna("")
    wyb = pd.read_csv(QC / "wybor_A.csv", low_memory=False)
    wyb = wyb[wyb.klasa_id.isin(KLASY_A)]
    return a, wyb


def rejestr_startowy(wyb):
    """pHash: wariant B + stare 450 wszystkich klas A (nowy obraz nie może ich dublować)."""
    dup = sel.dup_B()
    for r in wyb.itertuples():
        dup.dodaj(r.phash, r.plik_zrodlowy)
    return dup


def mozliwe(kand, wyb_k, dup, limit=LIMIT_NA_PACJENTA):
    """Zachłannie wg kolejności kand: ile zmian da się dołożyć przy limicie pacjenta (ze starymi) i pHash."""
    pac = wyb_k.pacjent.value_counts().to_dict()
    ok = []
    for r in kand.itertuples():
        if pac.get(r.pacjent, 0) >= limit:
            continue
        if dup.kolizja(r.phash):
            continue
        ok.append(r.Index)
        pac[r.pacjent] = pac.get(r.pacjent, 0) + 1
        dup.dodaj(r.phash, r.plik_zrodlowy)
    return kand.loc[ok]


def udzialy_akceptacji():
    """Udział akceptacji w rundzie 2 wg typu arkusza (nowi kandydaci, rewizja S) i klasy."""
    wer = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    idx = pd.read_csv(QC / "arkusze" / "indeks.csv")
    wer = wer[(wer.runda == 2) & (wer.wariant == "A")].drop_duplicates("plik", keep="last")
    idx = idx[idx.arkusz.str.startswith("A2")].drop_duplicates("plik", keep="last")
    idx["typ"] = idx.arkusz.str.split("/").str[0]
    m = wer.merge(idx[["plik", "typ", "arkusz"]], on="plik", how="left")
    m["typ"] = m.typ.fillna("bez arkusza")
    t = m.groupby(["klasa", "typ"]).decyzja.agg(ocenione="size", akc=lambda x: (x == "akceptuj").sum())
    t["udzial"] = (t.akc / t.ocenione).round(3)
    return t, m


def main():
    a, wyb = wczytaj()
    etap = {int(k): v for k, v in json.loads((QC / "etapy_A.json").read_text()).items()}
    pula = pd.read_csv(SUROWE / "pula_A.csv", low_memory=False)
    dop = pd.read_csv(SUROWE / "do_pobrania.csv", low_memory=False)
    dop = dop[dop.wariant_pobrania == "A"]
    ud, m = udzialy_akceptacji()
    print(ud.to_string(), "\n")

    wiersze = []
    for k in KLASY_A:
        info = KLASA_PO_ID[k]
        wk = wyb[wyb.klasa_id == k]
        assert len(wk) == N_STARE, (k, len(wk))
        ak = a[(a.klasa_id == k) & ~a.zmiana.isin(wk.zmiana)]
        w = dict(klasa_id=k, id_k=info["id_k"], klasa=info["pl"], stare=len(wk), etap_lab1=etap[k],
                 brakuje=N_NOWE - N_STARE)
        # 1) zaakceptowane w rundzie 2, niewybrane
        akc = ak[(ak.r2_akc == 1) & (ak.w_B == 0)]
        akc = akc.sort_values(["przyciecie", "score"], ascending=[True, False]).drop_duplicates("zmiana")
        dup = rejestr_startowy(wyb)
        akc_ok = mozliwe(akc, wk, dup)
        w["akc_niewybrane"] = len(akc)
        w["akc_niewybrane_po_limitach"] = len(akc_ok)
        wk2 = pd.concat([wk, akc_ok])
        # 2) nieocenione przy kolejnych etapach drabiny (narastająco)
        poprz = set(akc.zmiana)
        for e in range(etap[k], 5):
            et = dict(etap)
            et[k] = e
            d = a[(a.klasa_id == k) & (sel.dostepny(a, et))]
            d = d[~d.zmiana.isin(wk.zmiana) & ~d.zmiana.isin(akc.zmiana)]
            d = d[d.dec_runda != 2]
            kand = d.sort_values("score", ascending=False).drop_duplicates("zmiana")
            nowe = kand[~kand.zmiana.isin(poprz)]
            dup_e = rejestr_startowy(wyb)
            for r in akc_ok.itertuples():
                dup_e.dodaj(r.phash, r.plik_zrodlowy)
            ok = mozliwe(kand, wk2, dup_e)
            w[f"nieocenione_etap{e}"] = len(kand)
            w[f"nieocenione_etap{e}_po_limitach"] = len(ok)
            w[f"etap{e}_w_tym_przyciecia"] = int(ok.przyciecie.sum())
            w[f"etap{e}_w_tym_odrz_r1_S"] = int((ok.r1_powod.fillna("") == "zmiana słabo widoczna").sum())
            poprz |= set(nowe.zmiana)
        # 3) pula lab 1 bez pobranych obrazów
        pk = pula[pula.klasa_id == k]
        niepobr = pk[~pk.zmiana.isin(dop[dop.klasa_id == k].zmiana)]
        w["pula_zmiany"] = pk.zmiana.nunique()
        w["pula_niepobrane_zmiany"] = niepobr.zmiana.nunique()
        # udział akceptacji rundy 2 (nowi kandydaci)
        for typ in ("A2", "A2rewizjaS"):
            try:
                r = ud.loc[(info["folder"], typ)]
                w[f"udzial_akc_{typ}"] = r.udzial
                w[f"ocenione_{typ}"] = int(r.ocenione)
            except KeyError:
                w[f"udzial_akc_{typ}"] = None
                w[f"ocenione_{typ}"] = 0
        wiersze.append(w)
    t = pd.DataFrame(wiersze)
    t.to_csv(QC / "r1_audyt.csv", index=False)
    pd.set_option("display.width", 250)
    print(t.T.to_string())


if __name__ == "__main__":
    main()
