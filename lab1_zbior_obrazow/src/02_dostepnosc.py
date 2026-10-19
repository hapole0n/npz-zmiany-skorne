"""Etap 2: tabela dostępności klas w archiwum ISIC (na podstawie pobranych metadanych)."""
import pandas as pd

from wspolne import KLASY, QC, SUROWE

NAZWY_X = {"dermatofibroma": "Dermatofibroma", "pbk": "Pigmented benign keratosis",
           "naczyniowe": "Zmiany naczyniowe"}


def zmiany(df):
    """Unikalne zmiany: unikalne lesion_id; obrazy bez lesion_id liczone osobno."""
    return df["lesion_id"].nunique() + df["lesion_id"].isna().sum()


def main():
    df = pd.read_csv(SUROWE / "metadane_isic.csv", low_memory=False)
    wiersze = []
    for k in KLASY:
        d = df[df.zapytanie == f"k{k['id']}_dermoscopic"]
        c = df[df.zapytanie == f"k{k['id']}_clinical_closeup"]
        histo = d[d.diagnosis_confirm_type == "histopathology"]
        pary = set(d.lesion_id.dropna()) & set(c.lesion_id.dropna())
        wiersze.append(dict(klasa=f"{k['id']} {k['pl']}", obrazy_derm=len(d), zmiany_derm=zmiany(d),
                            zmiany_histo=zmiany(histo), obrazy_klin=len(c), zmiany_klin=zmiany(c),
                            zmiany_pary=len(pary)))
    for x, nazwa in NAZWY_X.items():
        d = df[df.zapytanie == f"x_{x}_dermoscopic"]
        histo = d[d.diagnosis_confirm_type == "histopathology"]
        top = d.attribution.value_counts(normalize=True)
        wiersze.append(dict(klasa=f"(odrzucona) {nazwa}", obrazy_derm=len(d), zmiany_derm=zmiany(d),
                            zmiany_histo=zmiany(histo), uwagi=f"największe źródło: {top.index[0][:40]} {top.iloc[0]:.0%}"))
    tab = pd.DataFrame(wiersze)
    QC.mkdir(exist_ok=True)
    tab.to_csv(QC / "dostepnosc.csv", index=False)
    print(tab.to_markdown(index=False))


if __name__ == "__main__":
    main()
