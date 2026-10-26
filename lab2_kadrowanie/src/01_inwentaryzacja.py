"""Etap 1: inwentaryzacja obrazów wejściowych z lab 1 → dane/wejscie.csv.

Źródło: <lab1>/zbiory/{A_wariant_glowny, A_uzupelnienie_lentigo, B_dermatoskop_vs_klinika}/metadane.csv.
Dla każdego obrazu: klucz id_obrazu (wariant:nazwa_pliku), klasa (0–4; plama soczewicowata = 5),
ścieżka, metadane ISIC, proponowany podział z lab 1; kontrola istnienia pliku i zgodności SHA-256
z metadanymi lab 1 (pliki nie mogły się zmienić przy przenoszeniu projektu).

  python 01_inwentaryzacja.py            # pełna kontrola SHA-256
  python 01_inwentaryzacja.py --szybko   # bez SHA-256 (tylko istnienie plików)
"""
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from wspolne import DANE, QC, WARIANTY, czytaj_csv, liczba_procesow, zapisz_csv, znajdz_lab1

POLA = ["isic_id", "lesion_id", "patient_id", "age_approx", "sex", "anatom_site_1", "anatom_site_2",
        "image_type", "dermoscopic_type", "diagnosis_1", "diagnosis_2", "diagnosis_3", "diagnosis_4",
        "diagnosis_confirm_type", "attribution", "copyright_license", "podzial_proponowany", "sha256"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def main():
    lab1 = znajdz_lab1()
    zb = lab1 / "zbiory"
    print("projekt lab 1:", lab1)
    wiersze = []
    for kod in ["A", "L", "B1", "B2"]:
        w = WARIANTY[kod]
        meta = czytaj_csv(zb / w["wej"] / "metadane.csv")
        if kod in ("B1", "B2"):
            meta = meta[meta.wariant == kod]
        for r in meta.itertuples():
            plik_rel = f"{w['wej']}/{r.plik}"
            klasa = 5 if kod == "L" else int(r.klasa_id)
            d = dict(id_obrazu=f"{kod}:{Path(r.plik).stem}", wariant=kod, klasa_id=klasa,
                     plik_lab1=plik_rel, sciezka=str(zb / plik_rel),
                     kliniczny=int(kod == "B2"), przyciecie_lab1=int(getattr(r, "przyciecie", 0) or 0))
            for p in POLA:
                d[p] = getattr(r, p, None)
            wiersze.append(d)
    df = pd.DataFrame(wiersze)
    df["istnieje"] = [Path(p).exists() for p in df.sciezka]
    if "--szybko" not in sys.argv:
        ist = df[df.istnieje]
        with ProcessPoolExecutor(liczba_procesow()) as ex:
            h = list(ex.map(sha, ist.sciezka, chunksize=16))
        zg = pd.Series(pd.NA, index=df.index, dtype="boolean")
        zg.loc[ist.index] = [a == b for a, b in zip(h, ist.sha256)]
        df["sha256_zgodne"] = zg
    else:
        df["sha256_zgodne"] = pd.Series(pd.NA, index=df.index, dtype="boolean")
    zapisz_csv(df, DANE / "wejscie.csv")
    podsum = df.groupby(["wariant", "klasa_id"]).agg(obrazy=("id_obrazu", "size"), istnieje=("istnieje", "sum"))
    print(podsum.to_string())
    brak = df[~df.istnieje]
    if len(brak):
        zapisz_csv(brak, QC / "brakujace_pliki.csv")
        print(f"UWAGA: brak {len(brak)} plików – lista w qc/brakujace_pliki.csv")
    if "--szybko" not in sys.argv:
        zle = df[df.istnieje & df.sha256_zgodne.eq(False).fillna(False)]
        print("SHA-256 zgodne:", int(df.sha256_zgodne.eq(True).fillna(False).sum()), "/", int(df.istnieje.sum()))
        if len(zle):
            zapisz_csv(zle, QC / "sha256_niezgodne.csv")
            print(f"UWAGA: {len(zle)} plików ma inną sumę SHA-256 niż w lab 1 – qc/sha256_niezgodne.csv")
    assert df.id_obrazu.is_unique, "id_obrazu nie jest unikalne"
    print("razem:", len(df), "obrazów →", DANE / "wejscie.csv")


if __name__ == "__main__":
    main()
