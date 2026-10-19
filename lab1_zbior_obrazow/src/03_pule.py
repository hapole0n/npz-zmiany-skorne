"""Etap 3: pule kandydatów wg twardych filtrów metadanych (ZADANIE p. 6.1).

Wynik: dane_surowe/pula_A.csv, pula_B1.csv, pula_B2.csv (obrazy kandydujące)
       qc/lejek_metadane.csv (liczba zmian po kolejnych filtrach – do wykresu lejka).
"""
import numpy as np
import pandas as pd

from wspolne import (D3_DO_KLASY, KLASY, LIMIT_NA_PACJENTA, NEVUS_WYKLUCZONE_D4, POTWIERDZENIE_RANGA, QC,
                     SPECIAL_WYKLUCZONE, SUROWE)


def zmiany(df):
    return df["zmiana"].nunique()


def przygotuj(df):
    df = df.copy()
    df["klasa_id"] = df.diagnosis_3.map(D3_DO_KLASY).astype(int)
    # zmiana = lesion_id; obrazy bez lesion_id traktujemy jako osobne zmiany
    df["zmiana"] = df.lesion_id.fillna("brak_" + df.isic_id)
    df["pacjent"] = df.patient_id.fillna("brak_" + df.zmiana)
    df["potw_ranga"] = df.diagnosis_confirm_type.map(POTWIERDZENIE_RANGA)
    df["min_bok"] = df[["pixels_x", "pixels_y"]].min(axis=1)
    return df


def filtry(df, min_bok, tylko_histo_klasy, wiersze_lejka, wariant):
    """Stosuje kolejno filtry i zapisuje liczbę zmian po każdym z nich."""
    kroki = [
        ("image_manipulation ∉ {altered, synthetic}",
         lambda d: ~d.image_manipulation.isin(["altered", "synthetic"])),
        ("wykluczone podtypy (diagnosis_4)",
         lambda d: ~(d.diagnosis_4.fillna("").str.contains("Acral|Mucosal")
                     | ((d.klasa_id == 0) & d.diagnosis_4.isin(NEVUS_WYKLUCZONE_D4)))),
        ("potwierdzenie rozpoznania",
         lambda d: np.where(d.klasa_id.isin(tylko_histo_klasy),
                            d.diagnosis_confirm_type == "histopathology", d.potw_ranga.notna())),
        ("anatom_site_special (akralne, śluzówki, paznokcie)",
         lambda d: ~d.anatom_site_special.isin(SPECIAL_WYKLUCZONE)),
        (f"min(pixels_x, pixels_y) ≥ {min_bok}", lambda d: d.min_bok >= min_bok),
    ]
    for k in sorted(df.klasa_id.unique()):
        wiersze_lejka.append(dict(wariant=wariant, klasa_id=k, etap="wszystkie (ISIC)",
                                  obrazy=int((df.klasa_id == k).sum()), zmiany=zmiany(df[df.klasa_id == k])))
    for nazwa, f in kroki:
        df = df[np.asarray(f(df), dtype=bool)]
        for k in sorted(df.klasa_id.unique()):
            d = df[df.klasa_id == k]
            wiersze_lejka.append(dict(wariant=wariant, klasa_id=k, etap=nazwa, obrazy=len(d), zmiany=zmiany(d)))
    return df


def main():
    meta = pd.read_csv(SUROWE / "metadane_isic.csv", low_memory=False)
    meta = przygotuj(meta[meta.zapytanie.str.startswith("k")])
    derm = meta[meta.image_type == "dermoscopic"]
    klin = meta[meta.image_type == "clinical: close-up"]
    lejek = []

    # --- wariant A: dermoskopia; klasy 0,3,4,5 tylko histopatologia ---
    pula_a = filtry(derm, 450, [0, 3, 4, 5], lejek, "A")

    # --- wariant B: bez lentigo; klasy 0,3,4,5 tylko histopatologia (wystarcza dla nevus) ---
    b_derm = filtry(derm[derm.klasa_id != 2], 450, [0, 3, 4, 5], lejek, "B1")
    b_klin = filtry(klin[klin.klasa_id != 2], 400, [0, 3, 4, 5], lejek, "B2")
    # para = ta sama zmiana (lesion_id) w obu modalnościach i ta sama klasa
    para_klucz = lambda d: d.lesion_id.fillna("") + "|" + d.klasa_id.astype(str)
    wspolne = set(para_klucz(b_derm[b_derm.lesion_id.notna()])) & set(para_klucz(b_klin[b_klin.lesion_id.notna()]))
    klucz = lambda d: para_klucz(d).isin(wspolne)
    b_derm, b_klin = b_derm[klucz(b_derm)], b_klin[klucz(b_klin)]
    for k in sorted(b_derm.klasa_id.unique()):
        lejek.append(dict(wariant="B", klasa_id=k, etap="pary derm + klin (ten sam lesion_id)",
                          obrazy=int((b_derm.klasa_id == k).sum() + (b_klin.klasa_id == k).sum()),
                          zmiany=zmiany(b_derm[b_derm.klasa_id == k])))

    # informacyjnie: ile zmian zostałoby po limicie LIMIT_NA_PACJENTA (limit stosowany przy selekcji)
    for wariant, pula in [("A", pula_a), ("B", b_derm)]:
        for k, d in pula.groupby("klasa_id"):
            n = int(d.groupby("pacjent").zmiana.nunique().clip(upper=LIMIT_NA_PACJENTA).sum())
            lejek.append(dict(wariant=wariant, klasa_id=k, etap=f"≤ {LIMIT_NA_PACJENTA} zmiany na pacjenta",
                              obrazy=np.nan, zmiany=n))

    pula_a.to_csv(SUROWE / "pula_A.csv", index=False)
    b_derm.to_csv(SUROWE / "pula_B1.csv", index=False)
    b_klin.to_csv(SUROWE / "pula_B2.csv", index=False)
    lj = pd.DataFrame(lejek)
    lj.to_csv(QC / "lejek_metadane.csv", index=False)
    print(lj.pivot_table(index="etap", columns=["wariant", "klasa_id"], values="zmiany", sort=False).to_string())
    for nazwa, p in [("A", pula_a), ("B1", b_derm), ("B2", b_klin)]:
        print(nazwa, p.groupby("klasa_id").agg(obrazy=("isic_id", "size"), zmiany=("zmiana", "nunique"),
                                              pacjenci=("pacjent", "nunique")).to_dict("index"))
    print("B nevus wg potwierdzenia:", b_derm[b_derm.klasa_id == 0].groupby("diagnosis_confirm_type").zmiana.nunique().to_dict())


if __name__ == "__main__":
    main()
