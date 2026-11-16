"""02_uruchom.py – uruchomienie skryptu prowadzącego w katalogu roboczym: odpowiedzi menu, dziennik, czas, blokada uśpienia.

  python 02_uruchom.py SKRYPT.py --katalog KATALOG_ROBOCZY [--nazwa ETYKIETA] [--odpowiedzi "3|t"]
                       [--wykresy] [--limit-h 30] [--wycisz]

• plik skryptu NIE jest zmieniany; interpreter = ten sam Python z .venv; katalog roboczy = --katalog
  (jak w Spyderze: pliki obok skryptu); PYTHONIOENCODING=utf-8, PYTHONUNBUFFERED=1, MPLBACKEND=Agg;
• --odpowiedzi: kolejne odpowiedzi na pytania input() menu skryptu, rozdzielone „|” (np. "3|t" = pozycja 3 menu,
  potem potwierdzenie „t”). Każde pytanie i odpowiedź są w dzienniku. Gdy skrypt zapyta o kolejną odpowiedź,
  a lista się skończyła (np. menu wraca po zakończeniu uczenia) – proces kończy się z kodem 75 (to nie jest błąd,
  jeśli wyniki są kompletne – ocenia je 04_kolejka.py / 05_kontrola_uczenia.py);
• --wykresy: plt.show() i koniec skryptu zapisują otwarte rysunki do qc/wykresy/<etykieta>_<n>.png;
• --wycisz: PYTHONWARNINGS=ignore (także w procesach roboczych joblib przy n_jobs = −1; prowadzący: komunikaty
  o przekroczeniu liczby iteracji „zostawiamy”);
• stdout + stderr → qc/logi/<etykieta>.txt na bieżąco, każdy wiersz z czasem „[RRRR-MM-DD GG:MM:SS] ”;
  na końcu wpis w qc/logi/czasy.csv;
• komputer i ekran nie zasną w trakcie (SetThreadExecutionState – tylko na czas działania procesu).
Serie uczenia (godziny) uruchamia kolejka 04_kolejka.py --start (osobny proces w tle), nie ten skrypt.
"""
from __future__ import annotations

import argparse

import wspolne as W


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skrypt")
    ap.add_argument("--katalog", required=True)
    ap.add_argument("--nazwa", default=None)
    ap.add_argument("--odpowiedzi", default="", help='odpowiedzi menu rozdzielone „|”, np. "3|t"')
    ap.add_argument("--wykresy", action="store_true")
    ap.add_argument("--limit-h", type=float, default=30.0)
    ap.add_argument("--wycisz", action="store_true")
    a = ap.parse_args()
    odp = [x for x in a.odpowiedzi.split("|")] if a.odpowiedzi else []
    nazwa = a.nazwa or W.Path(a.skrypt).stem
    W.nie_usypiaj(True)
    try:
        r = W.uruchom_skrypt(W.Path(a.skrypt), W.Path(a.katalog), nazwa, odpowiedzi=odp, wykresy=a.wykresy,
                             limit_h=a.limit_h, wycisz_ostrzezenia=a.wycisz)
    finally:
        W.nie_usypiaj(False)
    print("\n".join("  | " + l for l in W.ogon_dziennika(r["log"], 25)))
    print(f"koniec: kod {r['kod']}, {r['czas_s'] / 60:.1f} min; nowe/zmienione pliki: {len(r['nowe'])}")
    for n in r["nowe"][:40]:
        print("   ", n)
    if r["kod"] == W.KOD_BRAK_ODPOWIEDZI:
        print(f"(kod {W.KOD_BRAK_ODPOWIEDZI}: skrypt zapytał o kolejną odpowiedź menu – lista się skończyła; "
              f"sprawdź, czy wyniki są kompletne)")
    elif r["kod"] != 0:
        raise SystemExit(f"Skrypt zakończył się kodem {r['kod']} – patrz {W.wzgl(r['log'])}")


if __name__ == "__main__":
    main()
