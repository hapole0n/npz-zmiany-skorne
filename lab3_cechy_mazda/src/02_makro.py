"""02_makro.py – generowanie makr MaZda (do podglądu lub uruchomienia ręcznego: File → Run macro…).

  python 02_makro.py --test [--zbior A]         → mazda/makra/test.txt: obraz medianowy z każdej klasy + najmniejszy
                                                   i największy → qc/test_par/klasaK-par/klasaK-N.par (+ kopie BMP)
  python 02_makro.py [--zbior A] [--partia 250]  → mazda/makra/<kod>_partia_NNN.txt dla BRAKUJĄCYCH .par
                                                   + mazda/makra/<kod>_plan.csv
  python 02_makro.py --jedno [--zbior A]         → jedno makro dla wszystkich brakujących (uruchomienie ręczne)

Automatyczne uruchamianie partii (z kontrolą postępu) robi 03_mazda.py – ten skrypt jest pomocniczy.
"""
from __future__ import annotations

import argparse

import pandas as pd

import makra as M
import wspolne as W


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    ap.add_argument("--partia", type=int, default=W.PARTIA)
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--jedno", action="store_true")
    ap.add_argument("--bez-opcji", action="store_true", help="bez LoadOptions (bieżące opcje MaZda)")
    a = ap.parse_args()
    opcje = None if a.bez_opcji else M.opcje_do_makra()
    W.MAKRA.mkdir(parents=True, exist_ok=True)

    if a.test:
        zad = M.przygotuj_test(a.zbior)    # czyści qc/test_par (MaZda ostrzega przed nadpisaniem plików)
        p = M.zapisz_makro(W.MAKRA / "test.txt", M.tresc_makra(zad, opcje, opis=f"TEST – {len(zad)} obrazów"))
        print(f"Makro testowe: {p}")
        for z in zad:
            print(f"  {z['bmp'].relative_to(W.ROOT)} ({z['bok']} px) → {z['par'].relative_to(W.ROOT)}")
        print("Opcje:", opcje if opcje else "bieżące opcje programu (brak mazda/opcje_lab3.ini)")
        return

    brak, niepop = M.brakujace(a.zbior)
    for p, powod in niepop.items():
        print(f"  niepoprawny .par ({powod}): {p} – usuń go przed uruchomieniem makra (MaZda ostrzega o nadpisaniu)")
    if not brak:
        print("Wszystkie raporty .par są gotowe – brak makr do wygenerowania.")
        return
    for stary in W.MAKRA.glob(f"{a.zbior}_partia_*.txt"):
        stary.unlink()
    rozmiar = len(brak) if a.jedno else a.partia
    plan = []
    for i in range(0, len(brak), rozmiar):
        part = brak[i:i + rozmiar]
        nr = i // rozmiar + 1
        p = M.zapisz_makro(W.MAKRA / f"{a.zbior}_partia_{nr:03d}.txt",
                           M.tresc_makra(part, opcje, opis=f"zbiór {a.zbior}, partia {nr}, {len(part)} obrazów"))
        plan += [dict(partia=nr, makro=p.name, klasa=z["klasa"], nr=z["nr"]) for z in part]
    pd.DataFrame(plan).to_csv(W.MAKRA / f"{a.zbior}_plan.csv", index=False, encoding="utf-8")
    print(f"{len(brak)} brakujących raportów → {plan[-1]['partia']} makr w {W.MAKRA} "
          f"(opcje: {opcje.name if opcje else 'bieżące'})")


if __name__ == "__main__":
    main()
