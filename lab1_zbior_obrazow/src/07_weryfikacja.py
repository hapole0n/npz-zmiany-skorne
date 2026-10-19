"""Etap 7: weryfikacja wizualna (runda 2 – wspólna rubryka ZADANIE_2 p. 5).

Decyzje: qc/weryfikacja_wizualna.csv (plik, isic_id, wariant, klasa, decyzja, powod, runda);
klucz (plik, wariant), obowiązuje ostatnia decyzja.

  python 07_weryfikacja.py arkusze [filtr] [--kol 8 --wier 8 --bok 190] [--audyt]
      – arkusze dla plików z qc/wybor_A_robocze.csv bez decyzji rundy 2:
        nowi kandydaci (domyślnie 8×8, kafel 190 px) albo z --audyt tylko pliki zaakceptowane
        w rundzie 1 (domyślnie 10×10, kafel 150 px); podpis: ✂ przycięcie, * znaczniki, ~ niepewna segmentacja
  python 07_weryfikacja.py rewizja <powód> <filtr> [--kol 6 --wier 6 --bok 250]
      – arkusze ponownej oceny odrzuceń rundy 1 o danym powodzie (kody S, W) dla kandydatów A
  python 07_weryfikacja.py decyzja <arkusz> id:KOD ... [--akc id ...]
      – zapis decyzji rundy 2: pliki arkusza „akceptuj”, poza wymienionymi („odrzuć”, kody KODY);
        id = 7 cyfr isic_id (jednoznaczne w arkuszu)
  python 07_weryfikacja.py powieksz <nazwa> ISIC_x ...
      – arkusz 4×4 po 400 px dla przypadków granicznych: qc/arkusze/powiekszenia/<nazwa>.png
"""
import argparse
import sys

import pandas as pd

from arkusze import arkusz
from wspolne import KLASA_PO_ID, QC, SUROWE

ARK = QC / "arkusze"
WER = QC / "weryfikacja_wizualna.csv"
IDX = ARK / "indeks.csv"
KODY = dict(W="owłosienie", M="znaczniki/marker", L="linijka", S="zmiana słabo widoczna",
            P="pęcherzyki powietrza/żelu", R="rozmycie", C="zmiana ucięta krawędzią", E="ekspozycja/odblask",
            T="tekst/naklejka", D="duplikat", I="niewłaściwa treść", F="ramka/winieta", K="krew/opatrunek")
ZBIORCZO = "odrzucone zbiorczo (artefakt: linijka/marker/tekst/ramka lub słaba widoczność)"
KOL_WER = ["plik", "isic_id", "wariant", "klasa", "decyzja", "powod", "runda"]
KOL_IDX = ["arkusz", "poz", "plik", "isic_id", "wariant", "klasa"]


def wczytaj(p, kolumny):
    return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=kolumny)


def sciezka(plik):
    """Ścieżka pliku kandydata: przycięcia (_crop, _crop2*) w obrazy_crop, oryginały w cache."""
    if "_crop" in plik:
        return str(SUROWE / "obrazy_crop" / plik)
    return str(SUROWE / "obrazy" / plik)


def podpis(r):
    return (r.isic_id + ("✂" if r.przyciecie == 1 else "") + ("*" if r.znaczniki_flaga else "")
            + ("~" if r.seg_niepewna else ""))


def _zapisz_arkusze(d, prefiks, kol, wier, bok, idx):
    na_ark = kol * wier
    istn = idx[idx.arkusz.str.startswith(prefiks + "_")].arkusz.nunique()
    nowe = []
    for j in range(0, len(d), na_ark):
        cz = d.iloc[j:j + na_ark]
        nazwa = f"{prefiks}_{istn + j // na_ark + 1:02d}"
        arkusz([(sciezka(r.plik_zrodlowy), podpis(r)) for r in cz.itertuples()], ARK / f"{nazwa}.png",
               kol=kol, wier=wier, bok=bok, tytul=f"{nazwa}  ({len(cz)} obrazów)")
        nowe += [dict(arkusz=nazwa, poz=i, plik=r.plik_zrodlowy, isic_id=r.isic_id, wariant="A",
                      klasa=KLASA_PO_ID[r.klasa_id]["folder"]) for i, r in enumerate(cz.itertuples())]
        print("arkusz", nazwa, len(cz))
    return nowe


def arkusze(filtr, kol, wier, bok, audyt):
    idx = wczytaj(IDX, KOL_IDX)
    w_idx = set(idx[idx.arkusz.str.startswith("A2")].plik)
    wyb = pd.read_csv(QC / "wybor_A_robocze.csv", low_memory=False).sort_values(["klasa_id", "ranga"])
    nowe = []
    for k, d in wyb.groupby("klasa_id"):
        folder = KLASA_PO_ID[k]["folder"]
        if filtr and filtr not in folder:
            continue
        d = d[(d.dec_runda != 2) & ~d.plik_zrodlowy.isin(w_idx)]
        d = d[d.r1_akc_A == 1] if audyt else d[d.r1_akc_A != 1]
        if len(d):
            nowe += _zapisz_arkusze(d, f"A2{'audyt' if audyt else ''}/{folder}", kol, wier, bok, idx)
    if nowe:
        pd.concat([idx, pd.DataFrame(nowe)]).to_csv(IDX, index=False)


def rewizja(kod, filtr, kol, wier, bok):
    """Odrzucenia rundy 1 o danym kodzie (A lub B1) wśród plików kandydatów A spełniających QC."""
    idx = wczytaj(IDX, KOL_IDX)
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    w_idx = set(idx[idx.arkusz.str.startswith("A2")].plik)
    d = a[(a.r1_powod == KODY[kod]) & (a.dec_runda != 2) & (a.w_B == 0) & (a.dostepny == 1)
          & ~a.plik_zrodlowy.isin(w_idx)]
    d = d.sort_values("score", ascending=False).drop_duplicates("zmiana")
    nowe = []
    for k, dk in d.groupby("klasa_id"):
        folder = KLASA_PO_ID[k]["folder"]
        if filtr and filtr not in folder:
            continue
        nowe += _zapisz_arkusze(dk, f"A2rewizja{kod}/{folder}", kol, wier, bok, idx)
    if nowe:
        pd.concat([idx, pd.DataFrame(nowe)]).to_csv(IDX, index=False)


def decyzja(nazwa, odrzuty, akc_lista=None, reszta=None):
    """Bez --akc: wszystkie pliki arkusza akceptowane poza odrzutami.
    Z --akc: akceptowane tylko wymienione, pozostałe odrzucone zbiorczo (ZBIORCZO) lub z podanym kodem."""
    idx = pd.read_csv(IDX)
    ark = idx[idx.arkusz == nazwa]
    assert len(ark), f"brak arkusza {nazwa}"
    po_id = {i[5:]: p for i, p in zip(ark.isic_id, ark.plik)}
    powody = {}
    for o in odrzuty:
        i, kod = o.split(":")
        powody[po_id[i]] = "; ".join(KODY[c] for c in kod)
    if akc_lista is not None:
        akc = {po_id[i] for i in akc_lista}
        assert not (akc & set(powody)), "plik jednocześnie akceptowany i odrzucany"
        for p in ark.plik:
            if p not in akc:
                powody.setdefault(p, "; ".join(KODY[c] for c in reszta) if reszta else ZBIORCZO)
    wer = wczytaj(WER, KOL_WER)
    juz = set(wer[wer.runda == 2].plik) & set(ark.plik)
    assert not juz or "--nadpisz" in sys.argv, f"{nazwa}: {len(juz)} plików ma już decyzję rundy 2 (użyj --nadpisz)"
    nowe = [dict(plik=r.plik, isic_id=r.isic_id, wariant=r.wariant, klasa=r.klasa,
                 decyzja="odrzuć" if r.plik in powody else "akceptuj", powod=powody.get(r.plik, ""), runda=2)
            for r in ark.itertuples()]
    pd.concat([wer, pd.DataFrame(nowe)]).to_csv(WER, index=False)
    print(f"{nazwa}: zapisano {len(nowe)} decyzji, odrzucono {len(powody)}")


def powieksz(nazwa, pliki):
    arkusz([(sciezka(p if p.endswith(".jpg") else p + ".jpg"), p) for p in pliki],
           ARK / "powiekszenia" / f"{nazwa}.png", kol=4, wier=4, bok=400)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("tryb")
    ap.add_argument("arg", nargs="*")
    ap.add_argument("--kol", type=int)
    ap.add_argument("--wier", type=int)
    ap.add_argument("--bok", type=int)
    ap.add_argument("--audyt", action="store_true")
    ap.add_argument("--nadpisz", action="store_true")
    ap.add_argument("--akc", nargs="*")
    ap.add_argument("--reszta", help="kod przyczyny dla plików spoza --akc i spoza listy odrzuceń")
    x = ap.parse_args()
    if x.tryb == "arkusze":
        d = (10, 10, 150) if x.audyt else (8, 8, 190)
        arkusze(x.arg[0] if x.arg else None, x.kol or d[0], x.wier or d[1], x.bok or d[2], x.audyt)
    elif x.tryb == "rewizja":
        rewizja(x.arg[0], x.arg[1] if len(x.arg) > 1 else None, x.kol or 6, x.wier or 6, x.bok or 250)
    elif x.tryb == "decyzja":
        decyzja(x.arg[0], x.arg[1:], x.akc, x.reszta)
    elif x.tryb == "powieksz":
        powieksz(x.arg[0], x.arg[1:])
