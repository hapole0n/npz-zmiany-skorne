"""02_uruchom.py – ręczne uruchomienie skryptu prowadzącego (kopii roboczej) w katalogu roboczym: odpowiedzi menu,
dziennik z czasem, zapis rysunków przy plt.show(), czysty wydruk konsoli do pliku.

  python 02_uruchom.py SKRYPT.py --katalog KATALOG_ROBOCZY [--nazwa ETYKIETA] [--odpowiedzi "1|t"]
                       [--wykresy] [--surowy PLIK.txt] [--limit-h 2] [--wycisz]

• plik skryptu NIE jest zmieniany; interpreter = ten sam Python z .venv; katalog roboczy = --katalog
  (jak w Spyderze: pliki obok skryptu); PYTHONIOENCODING=utf-8, MPLBACKEND=Agg (żadne okno się nie otwiera);
• --odpowiedzi: odpowiedzi na kolejne input() rozdzielone „|”; gdy lista się skończy – koniec z kodem 75;
• --wykresy: plt.show() zapisuje otwarte rysunki do qc/wykresy/<etykieta>_<n>.png (dpi 200);
• --surowy: czysty wydruk konsoli (bez czasów) – np. raport klasyfikacji do pliku tekstowego;
• stdout + stderr → qc/logi/<etykieta>.txt (każdy wiersz z czasem), wpis w qc/logi/czasy.csv.
Zwykle NIE jest potrzebny: 03_walidacja.py i 04_ewaluacja.py same tworzą kopie i je uruchamiają.
"""
from __future__ import annotations

import argparse

import wspolne as W


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skrypt")
    ap.add_argument("--katalog", required=True)
    ap.add_argument("--nazwa", default=None)
    ap.add_argument("--odpowiedzi", default="", help='odpowiedzi menu rozdzielone „|”, np. "1|t"')
    ap.add_argument("--wykresy", action="store_true")
    ap.add_argument("--surowy", default=None)
    ap.add_argument("--limit-h", type=float, default=2.0)
    ap.add_argument("--wycisz", action="store_true")
    a = ap.parse_args()
    odp = a.odpowiedzi.split("|") if a.odpowiedzi else []
    nazwa = a.nazwa or W.Path(a.skrypt).stem
    W.nie_usypiaj(True)
    try:
        r = W.uruchom_skrypt(W.Path(a.skrypt), W.Path(a.katalog), nazwa, odpowiedzi=odp, wykresy=a.wykresy,
                             limit_h=a.limit_h, wycisz_ostrzezenia=a.wycisz,
                             surowy=W.Path(a.surowy) if a.surowy else None)
    finally:
        W.nie_usypiaj(False)
    print("\n".join("  | " + linia for linia in W.ogon_dziennika(r["log"], 30)))
    print(f"koniec: kod {r['kod']}, {r['czas_s']:.1f} s; rysunki: {[W.wzgl(p) for p in r['rysunki']]}; "
          f"nowe/zmienione pliki: {r['nowe'][:20]}")
    if r["kod"] == W.KOD_BRAK_ODPOWIEDZI:
        print(f"(kod {W.KOD_BRAK_ODPOWIEDZI}: skrypt zapytał o kolejną odpowiedź menu – lista się skończyła)")
    elif r["kod"] != 0:
        raise SystemExit(f"Skrypt zakończył się kodem {r['kod']} – patrz {W.wzgl(r['log'])}")


if __name__ == "__main__":
    main()
