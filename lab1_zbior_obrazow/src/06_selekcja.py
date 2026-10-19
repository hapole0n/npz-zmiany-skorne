"""Etap 6: selekcja wariantu A (runda 2: N = 400–450 na klasę).

Wariant B jest zamrożony: wybór czytany z qc/wybor_B1.csv / qc/wybor_B2.csv (nie jest przeliczany),
a jego zmiany (lesion_id) są wykluczane z A.

Kandydaci A = pliki z qc/metryki_A.csv (oryginały, przycięcia ramki *_crop.jpg, przycięcia artefaktów
*_crop2*.jpg). Dostępność kandydatów zależy od etapu klasy (qc/etapy_A.json, ZADANIE_2 p. 4):
  1 – doszukanie przy progach rundy 1; blokują odrzucenia rundy 1 (A i B1),
  2 – + rewizja odrzuceń „zmiana słabo widoczna” (S),
  3 – + złagodzone progi automatycznej QC (PROGI_A_R2),
  4 – + przycięcia (ramka, linijka, tekst, marker),
  5 – + rewizja odrzuceń „owłosienie” (W),
  6 – limit pacjenta 3 → 5.
Decyzje wizualne: qc/weryfikacja_wizualna.csv, klucz (plik, wariant), obowiązuje ostatnia decyzja.
Do zbioru końcowego trafiają wyłącznie pliki zaakceptowane w rundzie 2 (wspólna rubryka, ZADANIE_2 p. 5).

Wyniki: qc/metryki_A.csv (flagi QC, score), qc/wybor_A_robocze.csv (do weryfikacji), qc/wybor_A.csv (końcowy),
qc/selekcja_podsumowanie.json.
"""
import json
import math
import os

import imagehash
import numpy as np
import pandas as pd

from wspolne import (KLASY_A, LIMIT_LENTIGO, LIMIT_NA_PACJENTA, N_DOCELOWE, N_MIN, N_ZAPAS, QC)

# --- progi rundy 1 (kalibracja: DECYZJE.md, qc/kalibracja/) ---
PROGI = dict(
    ostrosc_min=20.0,
    jasnosc=(40.0, 220.0),
    przeswietlenie_max=0.03,
    niedoswietlenie_max=0.03,
    rogi_min=40.0,              # drugi najciemniejszy narożnik jaśniejszy niż próg (brak ramki i silnej winiety)
    wlosy_kadr_max=0.020,
    wlosy_zmiana_max=0.020,
    wlosy_kara=0.010,
    znaczniki_flaga=0.003,      # tylko flaga + kara w rankingu, decyzja w weryfikacji wizualnej
    wielkosc=(0.05, 0.75),
    wielkosc_ideal=(0.15, 0.60),
    przesuniecie_max=0.25,
    brzeg_max=0.08,             # udział brzegu kadru pokrytego maską zmiany (zmiana ucięta)
    kontrast_seg_min=30.0,      # poniżej – segmentacja niepewna: bez twardych progów kształtu
)
# --- runda 2, krok 3: złagodzone progi tylko dla A (ZADANIE_2 p. 4, tabela) ---
PROGI_A_R2 = dict(PROGI, ostrosc_min=12.0, wlosy_kadr_max=0.040, wlosy_zmiana_max=0.025, brzeg_max=0.20,
                  wielkosc=(0.03, 0.90), przeswietlenie_max=0.05, niedoswietlenie_max=0.05)
WAGI = dict(ostrosc=0.35, wlosy=0.25, wielkosc=0.15, polozenie=0.15, potwierdzenie=0.10)
KARA_ZNACZNIKI = 0.15
KARA_PRZYCIECIE = 0.05
PHASH_PROG = 6
INSITU_UDZIAL = 0.30
ETAPY = QC / "etapy_A.json"


def flagi_qc(d, progi):
    """Kolumny qc_* i lista przyczyn odrzucenia automatycznego (A: ramka / ciemne rogi zawsze odrzuca)."""
    d = d.copy()
    d["seg_niepewna"] = (d.kontrast_seg < progi["kontrast_seg_min"]).astype(int)
    pewna = d.seg_niepewna == 0
    d["znaczniki_flaga"] = ((d.znaczniki_fiolet + d.znaczniki_naklejka) > progi["znaczniki_flaga"]).astype(int)
    wmin, wmax = progi["wielkosc"]
    warunki = {
        "ostrość": d.ostrosc < progi["ostrosc_min"],
        "ekspozycja": (~d.jasnosc_L.between(*progi["jasnosc"]))
        | (d.przeswietlenie > progi["przeswietlenie_max"]) | (d.niedoswietlenie > progi["niedoswietlenie_max"]),
        "owłosienie": (d.wlosy_kadr > progi["wlosy_kadr_max"]) | (d.wlosy_zmiana > progi["wlosy_zmiana_max"]),
        # odrzucenie tylko, gdy obie segmentacje (zwykła i z korekcją winiety) są zgodne
        "wielkość zmiany": pewna & ~d.wielkosc.between(wmin, wmax) & ~d.wielkosc_ff.between(wmin, wmax),
        "zmiana ucięta krawędzią": pewna & (np.minimum(d.udzial_brzegu, d.udzial_brzegu_ff) > progi["brzeg_max"]),
        "ramka / ciemne rogi": (d.ramka == 1) | (d.rogi_min < progi["rogi_min"]),
    }
    for nazwa, w in warunki.items():
        d[f"qc_{nazwa}"] = w.astype(int)
    d["qc_odrzucenie"] = d.apply(lambda r: "; ".join(n for n in warunki if r[f"qc_{n}"]), axis=1)
    d["qc_ok"] = (d.qc_odrzucenie == "").astype(int)
    return d


def wynik(d, progi=PROGI):
    """Wynik złożony (wyższy = lepszy), ostrość jako ranga percentylowa w klasie."""
    s_ostr = d.groupby("klasa_id").ostrosc.transform(lambda x: np.log1p(x).rank(pct=True))
    wl = np.maximum(d.wlosy_kadr, d.wlosy_zmiana)
    s_wl = 1 - np.clip((wl - progi["wlosy_kara"] / 2) / (PROGI["wlosy_kadr_max"] - progi["wlosy_kara"] / 2), 0, 1)
    lo, hi = progi["wielkosc_ideal"]
    s_wlk = np.where(d.wielkosc < lo, d.wielkosc / lo, np.where(d.wielkosc > hi, 1 - (d.wielkosc - hi) / (1 - hi), 1))
    s_pol = (1 - np.clip(d.przesuniecie / progi["przesuniecie_max"], 0, 1)) \
        * (1 - np.clip(d.udzial_brzegu / PROGI["brzeg_max"], 0, 1) / 2)
    niepewna = d.seg_niepewna == 1
    s_wlk = np.where(niepewna, 0.5, np.clip(s_wlk, 0, 1))
    s_pol = np.where(niepewna, 0.5, s_pol)
    s_potw = (d.diagnosis_confirm_type == "histopathology").astype(float)
    return (WAGI["ostrosc"] * s_ostr + WAGI["wlosy"] * s_wl + WAGI["wielkosc"] * s_wlk
            + WAGI["polozenie"] * s_pol + WAGI["potwierdzenie"] * s_potw
            - KARA_ZNACZNIKI * d.znaczniki_flaga - KARA_PRZYCIECIE * d.przyciecie).round(4)


class Duplikaty:
    """Rejestr pHash wybranych obrazów (wewnątrz klasy, między klasami i z wariantem B)."""

    def __init__(self):
        self.h, self.ids = [], []

    def kolizja(self, ph):
        if not self.h:
            return None
        x = imagehash.hex_to_hash(ph).hash.ravel()
        odl = (self.macierz != x).sum(axis=1)
        i = int(np.argmin(odl))
        return self.ids[i] if odl[i] <= PHASH_PROG else None

    def dodaj(self, ph, ident):
        self.h.append(imagehash.hex_to_hash(ph).hash.ravel())
        self.ids.append(ident)
        self.macierz = np.array(self.h)


def decyzje():
    """Pełny dziennik oraz ostatnia decyzja dla każdego (plik, wariant)."""
    w = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    w["kolejnosc"] = range(len(w))
    return w, w.drop_duplicates(["plik", "wariant"], keep="last")


def stan_plikow(a, w, pelny):
    """Dla każdego pliku A: status w rundzie 2 (akceptuj/odrzuć/brak) i decyzja z rundy 1
    (z pełnego dziennika – ostatnia decyzja mogła już zostać nadpisana w rundzie 2)."""
    wa = w[w.wariant == "A"].set_index("plik")
    # runda 1: decyzje A oraz B1 (te same obrazy dermoskopowe) – liczy się późniejsza z nich
    r1 = pelny[(pelny.runda == 1) & pelny.wariant.isin(["A", "B1"])].sort_values("kolejnosc").drop_duplicates("plik", keep="last")
    r1 = r1.set_index("plik")
    a = a.copy()
    ost = wa.reindex(a.plik_zrodlowy)
    a["dec_runda"] = ost.runda.values
    a["dec"] = ost.decyzja.values
    a["dec_powod"] = ost.powod.values
    a["r2_akc"] = ((a.dec_runda == 2) & (a.dec == "akceptuj")).astype(int)
    a["r2_odrz"] = ((a.dec_runda == 2) & (a.dec == "odrzuć")).astype(int)
    p1 = r1.reindex(a.plik_zrodlowy)
    a["r1_dec"] = p1.decyzja.values
    a["r1_powod"] = p1.powod.fillna("").values
    a["r1_akc_A"] = [int(x == "akceptuj" and v == "A") for x, v in zip(p1.decyzja.values, p1.wariant.values)]
    return a


def dostepny(a, etap):
    """Czy plik może być kandydatem przy danym etapie klasy (bez decyzji rundy 2 o odrzuceniu)."""
    e = a.klasa_id.map(etap)
    qc = np.where(e >= 3, a.qc_ok_r2, a.qc_ok_r1) == 1
    przyc = (a.przyciecie == 0) | ((a.przyciecie_powod == "ramka") & (a.klasa_id == 2)) | (e >= 4)
    p1 = a.r1_powod.fillna("")
    blok_r1 = (a.r1_dec == "odrzuć") & ~(((e >= 2) & (p1 == "zmiana słabo widoczna"))
                                         | ((e >= 5) & (p1 == "owłosienie")))
    blok = np.where(a.dec_runda == 2, a.r2_odrz == 1, blok_r1)
    return qc & przyc & ~blok & (a.w_B == 0)


def ranking(d):
    """Jeden plik na zmianę: zaakceptowany w rundzie 2 (najlepszy), a gdy brak – najlepszy dostępny."""
    d = d.sort_values(["r2_akc", "score"], ascending=False)
    return d.drop_duplicates("zmiana").sort_values("score", ascending=False)


def wybierz(kand, cel, dup, limit, insitu=False, tylko_akc=False, oryginaly_najpierw=False):
    """Zachłanny wybór wg rankingu z limitem pacjenta i kontrolą pHash.
    Tryb roboczy: zatrzymanie, gdy zaakceptowane + nieocenione osiągną cel."""
    if tylko_akc:
        kand = kand[kand.r2_akc == 1]
    else:  # roboczy: najpierw już zaakceptowane, potem nieocenione wg rankingu
        kand = kand.sort_values(["r2_akc", "score"], ascending=False)
    if oryginaly_najpierw:
        kand = kand.sort_values(["przyciecie", "score"], ascending=[True, False])
    kolejnosc = kand
    if insitu:
        k_in = kand[kand.diagnosis_3 == "Melanoma in situ"]
        kolejnosc = pd.concat([k_in.head(math.ceil(INSITU_UDZIAL * cel)), kand])
    wyb, dubl, pac = [], [], {}
    for r in kolejnosc[~kolejnosc.index.duplicated()].itertuples():
        if len(wyb) >= cel:
            break
        if pac.get(r.pacjent, 0) >= limit:
            continue
        kol = dup.kolizja(r.phash)
        if kol:
            dubl.append((r.plik_zrodlowy, kol))
            continue
        wyb.append(r.Index)
        pac[r.pacjent] = pac.get(r.pacjent, 0) + 1
        dup.dodaj(r.phash, r.plik_zrodlowy)
    return kand.loc[wyb], dubl


def dup_B():
    dup = Duplikaty()
    for nazwa in ("B1", "B2"):
        for r in pd.read_csv(QC / f"wybor_{nazwa}.csv", low_memory=False).itertuples():
            dup.dodaj(r.phash, f"B:{r.isic_id}")
    return dup


def main():
    etap = {int(k): v for k, v in json.loads(ETAPY.read_text()).items()} if ETAPY.exists() \
        else {k: 1 for k in KLASY_A + [2]}
    pelny, w = decyzje()
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    a["przyciecie"] = a.przyciecie.fillna(0).astype(int)
    a["przyciecie_powod"] = a.przyciecie_powod.fillna("")
    a = flagi_qc(a, PROGI)
    a["qc_ok_r1"] = a.qc_ok
    a2 = flagi_qc(a, PROGI_A_R2)
    a["qc_ok_r2"] = a2.qc_ok
    a["qc_odrzucenie_r2"] = a2.qc_odrzucenie
    a["score"] = wynik(a)
    zmiany_b = set(pd.read_csv(QC / "wybor_B1.csv", low_memory=False).zmiana)
    a["w_B"] = a.zmiana.isin(zmiany_b).astype(int)
    a = stan_plikow(a, w, pelny)
    a["dostepny"] = dostepny(a, etap).astype(int)
    a.to_csv(QC / "metryki_A.csv", index=False)

    podsum = dict(etapy=etap)
    rob, kon, stan, dubl_all = [], [], {}, []
    dup_rob, dup_kon = dup_B(), dup_B()
    for k in KLASY_A + [2]:
        d = a[(a.klasa_id == k) & (a.dostepny == 1)]
        kand = ranking(d)
        limit = LIMIT_LENTIGO if (k == 2 or etap[k] >= 6) else LIMIT_NA_PACJENTA
        # roboczy: przejście po rankingu, aż zaakceptowane + nieocenione = N_ZAPAS
        cel_rob = int(os.environ.get(f"ZAPAS_{k}", N_ZAPAS))  # opcjonalnie szersza lista robocza
        sel, dubl = wybierz(kand, cel_rob if k != 2 else len(kand), dup_rob, limit, insitu=(k == 3))
        dubl_all += dubl
        rob.append(sel.assign(ranga=range(len(sel))))
        stan[k] = dict(etap=etap[k], dostepne_zmiany=int(kand.zmiana.nunique()), wybrane=len(sel),
                       zaakceptowane=int(sel.r2_akc.sum()), do_oceny=int((sel.dec_runda != 2).sum()),
                       zaakceptowane_ogolem=int(a[(a.klasa_id == k) & (a.r2_akc == 1) & (a.w_B == 0)].zmiana.nunique()))
    N = int(min(N_DOCELOWE, min(stan[k]["zaakceptowane"] for k in KLASY_A)) // 10 * 10)
    for k in KLASY_A + [2]:
        d = a[(a.klasa_id == k) & (a.dostepny == 1)]
        kand = ranking(d)
        limit = LIMIT_LENTIGO if (k == 2 or etap[k] >= 6) else LIMIT_NA_PACJENTA
        cel = N if k != 2 else len(kand)
        sel, _ = wybierz(kand, cel, dup_kon, limit, insitu=(k == 3), tylko_akc=True, oryginaly_najpierw=True)
        kon.append(sel.sort_values("score", ascending=False).assign(ranga=lambda x: range(len(x))))
    rob, kon = pd.concat(rob), pd.concat(kon)
    rob.to_csv(QC / "wybor_A_robocze.csv", index=False)
    kon.to_csv(QC / "wybor_A.csv", index=False)
    podsum.update(N=N, A_stan=stan, A_wybrane=kon.groupby("klasa_id").size().to_dict(),
                  A_czerniak_podtypy=kon[kon.klasa_id == 3].diagnosis_3.value_counts().to_dict(),
                  A_przyciecia=kon.groupby("klasa_id").przyciecie.sum().to_dict(),
                  duplikaty_pHash=[list(x) for x in dubl_all], N_ponizej_min=N < N_MIN)
    (QC / "selekcja_podsumowanie.json").write_text(json.dumps(podsum, indent=1, ensure_ascii=False, default=int))
    print(json.dumps({k: v for k, v in podsum.items() if k != "duplikaty_pHash"}, indent=1, ensure_ascii=False,
                     default=int))
    print("duplikaty pHash (robocze):", len(dubl_all))


if __name__ == "__main__":
    main()
