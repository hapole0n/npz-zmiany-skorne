"""Rozszerzenie R1 – audyt cz. 2: przycięcia (krok 4), niepobrane zmiany puli i nowe obrazy ISIC (ZADANIE_PREZENTACJA p. 6.1).

Tylko odczyt plików lab 1 (kopia) + zapytania liczbowe do API ISIC (limit=1, pole count).
Wynik: qc/r1_audyt_zrodla.csv i qc/r1_przyciecia_lab1.csv.
"""
import json
import sys
from pathlib import Path

import pandas as pd

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
from wspolne import API, KLASA_PO_ID, KLASY_A, LIMIT_NA_PACJENTA, QC, SUROWE, get_json  # noqa: E402

POWODY_05D = {"linijka", "tekst/naklejka", "znaczniki/marker"}


def main():
    a = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    a["przyciecie"] = a.przyciecie.fillna(0).astype(int)
    a["przyciecie_powod"] = a.przyciecie_powod.fillna("")
    wyb = pd.read_csv(QC / "wybor_A.csv", low_memory=False)
    wer = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    ost = wer[wer.wariant == "A"].drop_duplicates("plik", keep="last").set_index("plik")
    r2 = wer[(wer.wariant == "A") & (wer.runda == 2)].drop_duplicates("plik", keep="last").set_index("plik")

    # --- przycięcia w lab 1: ile kandydatów (zmian) → ile plików → ile zaakceptowanych (runda 2) ---
    c = a[a.przyciecie == 1].copy()
    c["dec_r2"] = r2.decyzja.reindex(c.plik_zrodlowy).values
    c["typ"] = c.plik_zrodlowy.str.extract(r"(_crop2b|_crop2|_crop)\.jpg$")[0]
    przyc = c.groupby(["klasa_id", "przyciecie_powod", "typ"]).agg(
        pliki=("plik_zrodlowy", "size"), zmiany=("zmiana", "nunique"),
        ocenione=("dec_r2", lambda x: x.notna().sum()), akc=("dec_r2", lambda x: (x == "akceptuj").sum()))
    przyc.to_csv(QC / "r1_przyciecia_lab1.csv")
    print(przyc.to_string(), "\n")

    pula = pd.read_csv(SUROWE / "pula_A.csv", low_memory=False)
    dop = pd.read_csv(SUROWE / "do_pobrania.csv", low_memory=False)
    dop = dop[dop.wariant_pobrania == "A"]
    akc_all = set(a[(a.r2_akc == 1)].zmiana)

    wiersze = []
    for k in KLASY_A:
        info = KLASA_PO_ID[k]
        wk = wyb[wyb.klasa_id == k]
        zajete = set(wk.zmiana) | (akc_all & set(a[a.klasa_id == k].zmiana))
        ok_ = a[(a.klasa_id == k) & (a.przyciecie == 0) & (a.w_B == 0) & ~a.zmiana.isin(zajete)]
        # 05c: ramka / ciemne rogi (oryginały)
        ramka = ok_[(ok_.ramka == 1) | (ok_.rogi_min < 40)]
        # 05d: ostatnia decyzja = odrzuć z jedną przyczyną: linijka / tekst / marker
        p = ost.reindex(ok_.plik_zrodlowy)
        art = ok_[((p.decyzja == "odrzuć") & p.powod.isin(POWODY_05D)).values]
        juz_przyc = set(a[(a.klasa_id == k) & (a.przyciecie == 1)].zmiana)
        # niepobrane zmiany puli: pacjent ma jeszcze miejsce (limit 3 razem ze starymi 450)
        pk = pula[pula.klasa_id == k]
        niep = pk[~pk.zmiana.isin(dop[dop.klasa_id == k].zmiana)].drop_duplicates("zmiana")
        zaj_pac = wk.pacjent.value_counts()
        niep_ok = niep[niep.pacjent.map(zaj_pac).fillna(0) < LIMIT_NA_PACJENTA]
        # nowe obrazy w ISIC: liczba rekordów zapytania teraz vs zapis JSON z lab 1
        d3 = " OR ".join(f'diagnosis_3:"{d}"' for d in info["d3"])
        q = f'image_type:"dermoscopic" AND ({d3})'
        teraz = get_json(API + "search/", {"query": q, "limit": 1})["count"]
        stare = len(json.loads((SUROWE / "json" / f"k{k}_dermoscopic.json").read_text()))
        wiersze.append(dict(
            klasa_id=k, klasa=info["pl"],
            ramka_zmiany=ramka.zmiana.nunique(), ramka_zmiany_bez_przyciec=ramka[~ramka.zmiana.isin(juz_przyc)].zmiana.nunique(),
            artefakt_zmiany=art.zmiana.nunique(), artefakt_zmiany_bez_przyciec=art[~art.zmiana.isin(juz_przyc)].zmiana.nunique(),
            niepobrane_zmiany=len(niep), niepobrane_z_miejscem_u_pacjenta=len(niep_ok),
            isic_dermoskopia_lab1=stare, isic_dermoskopia_teraz=teraz, isic_roznica=teraz - stare))
    t = pd.DataFrame(wiersze)
    t.to_csv(QC / "r1_audyt_zrodla.csv", index=False)
    print(t.set_index("klasa").T.to_string())


if __name__ == "__main__":
    main()
