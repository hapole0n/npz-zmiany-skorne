"""Etap 2: segmentacja zmian i kandydaci kadrów dla wszystkich obrazów z dane/wejscie.csv.

Wynik: qc/kadry_auto.csv (jeden wiersz na obraz: kandydaci K1–K4, T, C, wybór automatyczny, tryb Z/T,
metryki pewności, flaga `pewny` i `powody`) oraz maski dane/maski/<id>.npz (do arkuszy i rysunków).
Przetwarzanie równoległe, wznawialne (pomija obrazy już obecne w qc/kadry_auto.csv).

  python 02_segmentacja.py               # nowe obrazy
  python 02_segmentacja.py --wszystko    # od nowa (np. po zmianie parametrów w wspolne.py)
  python 02_segmentacja.py --test 40     # tylko 40 losowych obrazów (kontrola działania)
"""
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import kadrowanie as K
from wspolne import DANE, MASKI, QC, SEED, czytaj_csv, liczba_procesow, zapisz_csv

WYNIK = QC / "kadry_auto.csv"


def nazwa_maski(id_obrazu):
    return MASKI / (id_obrazu.replace(":", "_") + ".npz")


def praca(arg):
    id_obrazu, sciezka, kliniczny = arg
    try:
        rec, maski, pole = K.analizuj(sciezka, bool(kliniczny))
        np.savez_compressed(nazwa_maski(id_obrazu), pole=pole, **{f"m{k}": v for k, v in maski.items()})
        rec["blad"] = ""
    except Exception as e:  # obraz uszkodzony / nietypowy – zapisujemy błąd, nie przerywamy
        rec = dict(blad=f"{type(e).__name__}: {e}", pewny=0, powody="błąd przetwarzania")
    rec["id_obrazu"] = id_obrazu
    return rec


def main():
    MASKI.mkdir(parents=True, exist_ok=True)
    wej = czytaj_csv(DANE / "wejscie.csv")
    wej = wej[wej.istnieje == True]  # noqa: E712
    gotowe = czytaj_csv(WYNIK) if WYNIK.exists() and "--wszystko" not in sys.argv else pd.DataFrame(columns=["id_obrazu"])
    do = wej[~wej.id_obrazu.isin(gotowe.id_obrazu)]
    if "--test" in sys.argv:
        n = int(sys.argv[sys.argv.index("--test") + 1])
        do = do.sample(min(n, len(do)), random_state=SEED)
    print(f"do przetworzenia: {len(do)} (gotowe: {len(gotowe)})")
    zadania = list(zip(do.id_obrazu, do.sciezka, do.kliniczny))
    t0 = time.time()
    wyniki = []
    np_ = min(61, liczba_procesow())
    with ProcessPoolExecutor(np_) as ex:
        for i, rec in enumerate(ex.map(praca, zadania, chunksize=4), 1):
            wyniki.append(rec)
            if i % 200 == 0 or i == len(zadania):
                df = pd.concat([gotowe, pd.DataFrame(wyniki)], ignore_index=True)
                zapisz_csv(df, WYNIK)
                tp = (time.time() - t0) / i
                print(f"  {i}/{len(zadania)}  {tp:.2f} s/obraz  pozostało ~{(len(zadania) - i) * tp / 60:.1f} min",
                      flush=True)
    if not zadania:
        return
    df = czytaj_csv(WYNIK).merge(wej[["id_obrazu", "wariant", "klasa_id"]], on="id_obrazu", how="left")
    print("błędy:", int((df.blad.fillna("") != "").sum()))
    tab = df.groupby(["wariant", "klasa_id"]).agg(
        obrazy=("id_obrazu", "size"), pewne=("pewny", "mean"),
        tryb_T=("tryb", lambda s: (s == "T").mean()), zgodnosc=("zgodnosc", "median"),
        kontrast=("kontrast", "median"))
    print(tab.round(2).to_string())


if __name__ == "__main__":
    main()
