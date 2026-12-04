"""Rozszerzenie R1 – dobór obrazów wariantu A do N = 550 na klasę (ZADANIE_PREZENTACJA p. 6.1).

Stare 450 na klasę zostają bez zmian (qc/wybor_A_lab1.csv = kopia qc/wybor_A.csv z lab 1). Dokładamy po 100 nowych
według reguł lab 1 (funkcje z 06_selekcja.py, bez zmian): kandydaci dostępni przy etapie drabiny klasy
(qc/etapy_A_r1.json, start = qc/etapy_A.json z lab 1), jeden plik na zmianę, ranking `score` (przycięcia z karą 0,05),
najpierw już zaakceptowani w rundzie 2, potem nieocenieni; limit 3 zmian na pacjenta liczony RAZEM ze starymi 450;
pHash ≤ 6 względem wariantu B, starych A wszystkich klas i nowych; czerniak in situ ≥ 30 % z 550 (≥ 165).

  python r1_dobor.py pobierz 1 4 3i   – źródło 2: niepobrane zmiany puli lab 1, których pacjent ma wolne miejsce → cache
                                        („3i” – tylko czerniak in situ)
  python r1_dobor.py metryki          – metryki nowych obrazów (05_metryki.metryki + cache) → dopisane do qc/metryki_A.csv
  python r1_dobor.py lista            – lista robocza (zaakceptowane + nieocenione = cel z qc/r1_cel_roboczy.json, domyślnie 105) → qc/r1_robocze.csv
  python r1_dobor.py arkusze [filtr]  – arkusze 8×8 (kafel 190 px) dla nieocenionych z listy: qc/arkusze/R1/<folder>_NN.png
  python r1_dobor.py wynik            – wybór końcowy po 100 nowych z zaakceptowanych → qc/r1_wybor_nowe.csv,
                                        A_rozszerzony.csv, podsumowanie_rozszerzenia.json
  python r1_dobor.py zbior            – zbiory/A_wariant_glowny tylko z nowymi obrazami (wejście lab 2)
Decyzje (ta sama rubryka i kody co runda 2 lab 1):  python 07_weryfikacja.py decyzja R1/<folder>_NN id:KOD ...
"""
import importlib
import json
import math
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
from wspolne import KLASA_PO_ID, KLASY_A, LIMIT_NA_PACJENTA, QC, ROOT, SUROWE  # noqa: E402

sel = importlib.import_module("06_selekcja")

N_STARE, N_NOWE = 450, 550
DO_DOLOZENIA = N_NOWE - N_STARE
# DECYZJE 31 (STOP 10.2, wariant b – decyzja użytkownika): SCC po krokach 1–4 ma 86 nowych – bierzemy tyle, ile jest
CEL_NOWE = {k: DO_DOLOZENIA for k in KLASY_A} | {4: 86}
ZAPAS_R1 = math.ceil(DO_DOLOZENIA * 1.05)  # 105 – jak N_ZAPAS w lab 1 (450 + 5 %)
INSITU_MIN = math.ceil(sel.INSITU_UDZIAL * N_NOWE)  # 165
BAZA = QC / "wybor_A_lab1.csv"
ETAPY_R1 = QC / "etapy_A_r1.json"
CEL_ROB = QC / "r1_cel_roboczy.json"  # szersza lista robocza per klasa – odpowiednik ZAPAS_k w 06_selekcja
ROBOCZE = QC / "r1_robocze.csv"
WYBOR_R1 = QC / "r1_wybor_nowe.csv"
DOP_R1 = SUROWE / "do_pobrania_r1.csv"
POB_R1 = SUROWE / "pobrane_r1.csv"


def baza():
    if not BAZA.exists():
        shutil.copy2(QC / "wybor_A.csv", BAZA)
    b = pd.read_csv(BAZA, low_memory=False)
    return b[b.klasa_id.isin(KLASY_A)]


def etapy():
    if not ETAPY_R1.exists():
        shutil.copy2(QC / "etapy_A.json", ETAPY_R1)
    return {int(k): v for k, v in json.loads(ETAPY_R1.read_text()).items()}


def cele():
    c = json.loads(CEL_ROB.read_text()) if CEL_ROB.exists() else {}
    return {k: int(c.get(str(k), ZAPAS_R1)) for k in KLASY_A}


def rejestr_phash(b):
    dup = sel.dup_B()
    for r in b.itertuples():
        dup.dodaj(r.phash, r.plik_zrodlowy)
    return dup


def kandydaci(a, b, k):
    """Ranking lab 1 (jeden plik na zmianę) – dostępne pliki klasy k bez zmian ze starych 450."""
    return sel.ranking(a[(a.klasa_id == k) & (a.dostepny == 1) & ~a.zmiana.isin(b[b.klasa_id == k].zmiana)])


def wybierz_r1(kand, cel, dup, pac, limit, n_in=0):
    """sel.wybierz z licznikiem pacjentów i rejestrem pHash zasilonymi starymi 450;
    najpierw n_in czerniaków in situ (gwarantowane, by w 550 było ≥ 165), potem kolejność kand."""
    wyb, dubl = [], []

    def probuj(r):
        if r.Index in wyb or pac.get(r.pacjent, 0) >= limit:
            return
        kol = dup.kolizja(r.phash)
        if kol:
            dubl.append((r.plik_zrodlowy, kol))
            return
        wyb.append(r.Index)
        pac[r.pacjent] = pac.get(r.pacjent, 0) + 1
        dup.dodaj(r.phash, r.plik_zrodlowy)

    for r in kand[kand.diagnosis_3 == "Melanoma in situ"].itertuples():
        if len(wyb) >= n_in:
            break
        probuj(r)
    for r in kand.itertuples():
        if len(wyb) >= cel:
            break
        probuj(r)
    return kand.loc[wyb], dubl


def pobierz(klasy):
    m04 = importlib.import_module("04_pobierz_obrazy")
    pula = pd.read_csv(SUROWE / "pula_A.csv", low_memory=False)
    dop = pd.read_csv(SUROWE / "do_pobrania.csv", low_memory=False)
    dop = dop[dop.wariant_pobrania == "A"]
    b = baza()
    czesci = []
    for tok in klasy:
        # „3i” = tylko czerniak in situ (do udziału in situ ≥ 30 %, krok 1 drabiny na niepobranej części puli)
        k, tylko_in_situ = int(str(tok).rstrip("i")), str(tok).endswith("i")
        pk = pula[pula.klasa_id == k]
        if tylko_in_situ:
            pk = pk[pk.diagnosis_3 == "Melanoma in situ"]
        niep = pk[~pk.zmiana.isin(dop[dop.klasa_id == k].zmiana)]
        zaj = b[b.klasa_id == k].pacjent.value_counts()
        niep = niep[niep.pacjent.map(zaj).fillna(0) < LIMIT_NA_PACJENTA]
        czesci.append(niep.assign(wariant_pobrania="A", zrodlo_r1="pula lab 1 – niepobrana"))
        print(f"klasa {k}: {niep.zmiana.nunique()} zmian, {len(niep)} obrazów")
    lista = pd.concat(czesci, ignore_index=True)
    if DOP_R1.exists():
        lista = pd.concat([pd.read_csv(DOP_R1, low_memory=False), lista]).drop_duplicates("isic_id")
    lista.to_csv(DOP_R1, index=False)
    with ThreadPoolExecutor(max_workers=8) as ex:
        wyn = list(ex.map(lambda r: m04.pobierz(r.isic_id, r.url_full), lista.itertuples()))
    w = pd.DataFrame(wyn)
    w.to_csv(POB_R1, index=False)
    print("ok:", int(w.ok.sum()), "błędy:", int((~w.ok).sum()), "MB:", round(w.bajty.sum() / 1e6, 1))


def metryki():
    m05 = importlib.import_module("05_metryki")
    lista = pd.read_csv(DOP_R1, low_memory=False)
    pob = pd.read_csv(POB_R1)
    ok = set(pob[pob.ok].isic_id)
    plik_cache = QC / "metryki_cache.csv"
    cache = pd.read_csv(plik_cache)
    nowe = sorted(ok - set(cache.isic_id))
    print("do obliczenia:", len(nowe))
    if nowe:
        with Pool(8) as p:
            wyn = p.map(m05.metryki, nowe, chunksize=4)
        bledy = [x for x in wyn if "blad" in x]
        assert not bledy, bledy[:3]
        cache = pd.concat([cache, pd.DataFrame(wyn)], ignore_index=True)
        cache.to_csv(plik_cache, index=False)
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    d = lista.drop_duplicates("isic_id").merge(cache, on="isic_id").merge(pob[["isic_id", "sha256"]], on="isic_id")
    d = d[~(d.isic_id + ".jpg").isin(set(a.plik_zrodlowy))].assign(przyciecie=0, przyciecie_powod="")
    d["plik_zrodlowy"] = d.isic_id + ".jpg"
    a = pd.concat([a, d[[c for c in d.columns if c in a.columns]]], ignore_index=True)
    a.to_csv(QC / "metryki_A.csv", index=False)
    print("dopisano do metryki_A:", len(d), d.groupby("klasa_id").size().to_dict())


def przygotuj(etap):
    """Flagi QC, score, decyzje i dostępność – dokładnie jak 06_selekcja.main() (bez wyboru)."""
    pelny, w = sel.decyzje()
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    a["przyciecie"] = a.przyciecie.fillna(0).astype(int)
    a["przyciecie_powod"] = a.przyciecie_powod.fillna("")
    a = sel.flagi_qc(a, sel.PROGI)
    a["qc_ok_r1"] = a.qc_ok
    a2 = sel.flagi_qc(a, sel.PROGI_A_R2)
    a["qc_ok_r2"] = a2.qc_ok
    a["qc_odrzucenie_r2"] = a2.qc_odrzucenie
    a["score"] = sel.wynik(a)
    zmiany_b = set(pd.read_csv(QC / "wybor_B1.csv", low_memory=False).zmiana)
    a["w_B"] = a.zmiana.isin(zmiany_b).astype(int)
    a = sel.stan_plikow(a, w, pelny)
    a["dostepny"] = sel.dostepny(a, etap).astype(int)
    a.to_csv(QC / "metryki_A.csv", index=False)
    return a


def in_situ_brak(bk):
    return max(0, INSITU_MIN - int((bk.diagnosis_3 == "Melanoma in situ").sum()))  # 165 − in situ w starych 450


def lista():
    etap, cel = etapy(), cele()
    a = przygotuj(etap)
    b = baza()
    dup = rejestr_phash(b)
    czesci, stan = [], {}
    for k in KLASY_A:
        bk = b[b.klasa_id == k]
        # tryb roboczy 06_selekcja: najpierw już zaakceptowane, potem nieocenione wg rankingu, aż razem = cel
        kand = kandydaci(a, b, k).sort_values(["r2_akc", "score"], ascending=False)
        limit = 5 if etap[k] >= 6 else LIMIT_NA_PACJENTA
        # in situ na liście roboczej: 30 % celu (jak 06_selekcja), nie mniej niż brak do 165
        n_in = max(in_situ_brak(bk), math.ceil(sel.INSITU_UDZIAL * cel[k])) if k == 3 else 0
        s, dubl = wybierz_r1(kand, cel[k], dup, bk.pacjent.value_counts().to_dict(), limit, n_in)
        s = s.assign(ranga=range(len(s)))
        s["status"] = s.r2_akc.map({1: "zaakceptowany"}).fillna("do oceny")
        czesci.append(s)
        stan[k] = dict(etap=etap[k], cel=cel[k], dostepne_zmiany=int(kand.zmiana.nunique()), wybrane=len(s),
                       zaakceptowane=int(s.r2_akc.sum()), do_oceny=int((s.r2_akc != 1).sum()),
                       brakuje=cel[k] - len(s), in_situ=int((s.diagnosis_3 == "Melanoma in situ").sum()),
                       przyciecia=int(s.przyciecie.sum()), duplikaty_pHash=len(dubl))
    kol = ["klasa_id", "ranga", "status", "plik_zrodlowy", "isic_id", "zmiana", "pacjent", "diagnosis_3", "score",
           "przyciecie", "przyciecie_powod", "znaczniki_flaga", "seg_niepewna", "r2_akc", "dec_runda", "dec", "dec_powod",
           "r1_dec", "r1_powod", "phash"]
    pd.concat(czesci)[kol].to_csv(ROBOCZE, index=False)
    print(pd.DataFrame(stan).T.to_string())


def arkusze(filtr=None, tylko_in_situ=False):
    m07 = importlib.import_module("07_weryfikacja")
    idx = m07.wczytaj(m07.IDX, m07.KOL_IDX)
    w_idx = set(idx[idx.arkusz.str.startswith("R1/")].plik)
    rob = pd.read_csv(ROBOCZE, low_memory=False).sort_values(["klasa_id", "ranga"])
    nowe = []
    for k, d in rob.groupby("klasa_id"):
        folder = KLASA_PO_ID[k]["folder"]
        if filtr and filtr not in folder:
            continue
        d = d[(d.r2_akc != 1) & (d.dec_runda != 2) & ~d.plik_zrodlowy.isin(w_idx)]
        if tylko_in_situ:  # brak do progu in situ ≥ 165 (ZADANIE 6.1) – arkusz tylko z nieocenionych in situ
            d = d[d.diagnosis_3 == "Melanoma in situ"]
        if len(d):
            nowe += m07._zapisz_arkusze(d, f"R1/{folder}", 8, 8, 190, idx)
    if nowe:
        pd.concat([idx, pd.DataFrame(nowe)]).to_csv(m07.IDX, index=False)
    print("nowe pozycje na arkuszach:", len(nowe))


def wybor_koncowy(a, b, etap):
    """Wybór końcowy jak 06_selekcja (tylko_akc, oryginaly_najpierw, in situ): CEL_NOWE[k] z zaakceptowanych w rundzie 2."""
    dup, czesci, braki = rejestr_phash(b), [], {}
    for k in KLASY_A:
        bk = b[b.klasa_id == k]
        kand = kandydaci(a, b, k)
        kand = kand[kand.r2_akc == 1].sort_values(["przyciecie", "score"], ascending=[True, False])
        limit = 5 if etap[k] >= 6 else LIMIT_NA_PACJENTA
        s, _ = wybierz_r1(kand, CEL_NOWE[k], dup, bk.pacjent.value_counts().to_dict(), limit,
                          in_situ_brak(bk) if k == 3 else 0)
        braki[k] = CEL_NOWE[k] - len(s)
        czesci.append(s.sort_values("score", ascending=False).assign(ranga=lambda x: range(len(x))))
    return pd.concat(czesci), braki


def wynik():
    etap = etapy()
    a = przygotuj(etap)
    b = baza()
    nowe, braki = wybor_koncowy(a, b, etap)
    print("brakuje zaakceptowanych:", braki)
    if any(braki.values()):
        sys.exit("za mało zaakceptowanych – kolejna runda: lista → arkusze → decyzje")
    n_in = int((nowe[nowe.klasa_id == 3].diagnosis_3 == "Melanoma in situ").sum())
    assert n_in >= in_situ_brak(b[b.klasa_id == 3]), f"za mało in situ: {n_in}"
    nowe.to_csv(WYBOR_R1, index=False)
    caly = pd.concat([b.assign(nowy=0), nowe.assign(nowy=1)], ignore_index=True)
    caly["klasa"] = caly.klasa_id.map(lambda k: KLASA_PO_ID[k]["id_k"])
    out = pd.DataFrame(dict(isic_id=caly.isic_id, klasa=caly.klasa, nowy=caly.nowy,
                            lesion_id=caly.lesion_id, patient_id=caly.patient_id, diagnoza=caly.diagnosis_3,
                            licencja=caly.copyright_license, atrybucja=caly.attribution))
    out = out.sort_values(["klasa", "nowy", "isic_id"])
    n_klas = {KLASA_PO_ID[k]["id_k"]: N_STARE + CEL_NOWE[k] for k in KLASY_A}
    assert out.groupby("klasa").size().to_dict() == n_klas and out.isic_id.is_unique and caly.zmiana.is_unique
    out.to_csv(ROOT / "A_rozszerzony.csv", sep=";", index=False, encoding="utf-8")
    # dziennik decyzji dla nowych kandydatów (arkusze R1)
    idx = pd.read_csv(QC / "arkusze" / "indeks.csv")
    wer = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    r1 = idx[idx.arkusz.str.startswith("R1/")].drop_duplicates("plik", keep="last")
    dec = wer[wer.plik.isin(r1.plik)].drop_duplicates("plik", keep="last").merge(
        a[["plik_zrodlowy", "klasa_id"]], left_on="plik", right_on="plik_zrodlowy")
    podsum = {"N_na_klase": {str(k): n for k, n in n_klas.items()}, "klasy": {}}
    for k in KLASY_A:
        info = KLASA_PO_ID[k]
        nk, dk = nowe[nowe.klasa_id == k], dec[dec.klasa_id == k]
        odrz = dk[dk.decyzja == "odrzuć"].powod.str.split("; ").explode().value_counts().to_dict()
        podsum["klasy"][str(info["id_k"])] = dict(
            nazwa=info["pl"], N=int((caly.klasa_id == k).sum()), stare=int((b.klasa_id == k).sum()), nowe=len(nk),
            nowe_przyciecia=int(nk.przyciecie.fillna(0).sum()),
            nowe_juz_zaakceptowane_w_lab1=int(len(nk) - dk[dk.decyzja == "akceptuj"].plik.isin(nk.plik_zrodlowy).sum()),
            ocenione_na_arkuszach_R1=len(dk), zaakceptowane_R1=int((dk.decyzja == "akceptuj").sum()),
            odrzucone_R1=int((dk.decyzja == "odrzuć").sum()), odrzucenia_wg_przyczyn=odrz,
            etap_drabiny=etapy()[k])
    cz = caly[caly.klasa_id == 3]
    podsum["czerniak_in_situ"] = dict(liczba=int((cz.diagnosis_3 == "Melanoma in situ").sum()), z=len(cz),
                                      udzial=round(float((cz.diagnosis_3 == "Melanoma in situ").mean()), 3))
    podsum["pobrane_w_R1"] = int(pd.read_csv(POB_R1).ok.sum()) if POB_R1.exists() else 0
    (ROOT / "podsumowanie_rozszerzenia.json").write_text(json.dumps(podsum, indent=1, ensure_ascii=False),
                                                         encoding="utf-8")
    print(json.dumps(podsum, indent=1, ensure_ascii=False))


def zbior():
    """Most R1 → R2: zbiory/A_wariant_glowny tylko z NOWYMI obrazami (kopiuj/podzial/KOL_META z 08_zbuduj, bez zmian);
    lentigo i B – same nagłówki z lab 1 (lab 2 wymaga tych plików, a ma przetworzyć wyłącznie nowe obrazy)."""
    m08 = importlib.import_module("08_zbuduj")
    nowe = pd.read_csv(WYBOR_R1, low_memory=False)
    zb = ROOT / "zbiory"
    shutil.rmtree(zb, ignore_errors=True)
    A = zb / "A_wariant_glowny"
    ma = m08.kopiuj(nowe, A, "A")
    ma["podzial_proponowany"] = m08.podzial(ma)
    ma[m08.KOL_META].to_csv(A / "metadane.csv", index=False)
    lab1 = ROOT.parents[3] / "NPZ_lab1" / "NPZ_lab1" / "zbiory"  # oryginał – tylko odczyt nagłówków
    for p in ("A_uzupelnienie_lentigo/metadane.csv", "B_dermatoskop_vs_klinika/metadane.csv",
              "B_dermatoskop_vs_klinika/pary.csv"):
        (zb / p).parent.mkdir(parents=True, exist_ok=True)
        (zb / p).write_text((lab1 / p).read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    assert len(ma) == len(nowe) == sum(CEL_NOWE.values()) and ma.isic_id.is_unique
    print(ma.groupby(["klasa_id", "przyciecie"]).size().to_string())


if __name__ == "__main__":
    tryb, arg = sys.argv[1], sys.argv[2:]
    if tryb == "zbior":
        zbior()
    if tryb == "pobierz":
        pobierz(arg)
    elif tryb == "metryki":
        metryki()
    elif tryb == "lista":
        lista()
    elif tryb == "arkusze":
        arkusze(arg[0] if arg else None, "insitu" in arg[1:])
    elif tryb == "wynik":
        wynik()
