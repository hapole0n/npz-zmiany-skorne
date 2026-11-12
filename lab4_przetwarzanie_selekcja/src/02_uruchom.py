"""02_uruchom.py – uruchomienie skryptu prowadzącego w katalogu roboczym: dziennik, pomiar czasu, blokada uśpienia.

  python 02_uruchom.py SKRYPT.py --katalog KATALOG_ROBOCZY [--nazwa ETYKIETA] [--wykresy] [--limit-h 30]

• interpreter = ten sam Python z .venv; katalog roboczy = --katalog (jak w Spyderze: pliki obok skryptu);
  plik skryptu NIE jest zmieniany;
• zmienne: PYTHONIOENCODING=utf-8, PYTHONUNBUFFERED=1, MPLBACKEND=Agg (wykresy bez okien – skrypt nie zawiśnie
  na plt.show());
• --wykresy: skrypt wykonywany przez runpy (jak „Run file” w Spyderze), a po jego zakończeniu wszystkie otwarte
  rysunki matplotlib/seaborn zapisywane do qc/wykresy/<etykieta>_<n>.png (np. macierz korelacji rysowana przez
  przetwarzanieWstepne.py – w Spyderze widoczna w panelu Plots);
• stdout + stderr → qc/logi/<etykieta>.txt na bieżąco, każdy wiersz z czasem „[RRRR-MM-DD GG:MM:SS] ”
  (z tego liczy postęp 03_szacuj_czas.py --postep); na końcu wpis w qc/logi/czasy.csv
  (etykieta, skrypt, start, koniec, czas_s, kod_wyjscia, nowe_lub_zmienione_pliki);
• komputer i ekran nie zasną w trakcie (SetThreadExecutionState – tylko na czas działania procesu).
Przebiegi dłuższe niż ~30 min uruchamiaj w osobnym procesie przez Start-Process (ZADANIE_LAB4.md p. 7.4).
"""
from __future__ import annotations

import argparse
import csv
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import wspolne as W

URUCHOM_Z_WYKRESAMI = r"""
import os, runpy, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
skrypt, katalog, prefiks = sys.argv[1], sys.argv[2], sys.argv[3]
sys.argv = [skrypt]
try:
    runpy.run_path(skrypt, run_name="__main__")
finally:
    nr = plt.get_fignums()
    if nr:
        os.makedirs(katalog, exist_ok=True)
    for i, n in enumerate(nr, 1):
        f = plt.figure(n)
        sciezka = os.path.join(katalog, f"{prefiks}_{i}.png")
        f.savefig(sciezka, dpi=200, bbox_inches="tight")
        print(f"[02_uruchom] zapisano rysunek skryptu: {sciezka}", flush=True)
"""


def migawka(kat: Path) -> dict:
    return {str(p.relative_to(kat)): p.stat().st_mtime for p in kat.rglob("*") if p.is_file()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skrypt")
    ap.add_argument("--katalog", required=True)
    ap.add_argument("--nazwa", default=None)
    ap.add_argument("--wykresy", action="store_true", help="zapisz rysunki otwarte przez skrypt do qc/wykresy/")
    ap.add_argument("--limit-h", type=float, default=30.0, help="awaryjny limit czasu (godziny)")
    a = ap.parse_args()
    kat = Path(a.katalog).resolve()
    skrypt = Path(a.skrypt)
    skrypt = (skrypt if skrypt.is_absolute() else (kat / skrypt if (kat / skrypt).exists() else skrypt)).resolve()
    if not skrypt.exists():
        raise SystemExit(f"Brak skryptu {skrypt}")
    nazwa = a.nazwa or skrypt.stem
    W.LOGI.mkdir(parents=True, exist_ok=True)
    log = W.LOGI / f"{nazwa}.txt"
    przed = migawka(kat)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", MPLBACKEND="Agg")
    if a.wykresy:
        cmd = [sys.executable, "-u", "-c", URUCHOM_Z_WYKRESAMI, str(skrypt), str(W.QC / "wykresy"), nazwa]
    else:
        cmd = [sys.executable, "-u", str(skrypt)]
    start = datetime.now()
    print(f"[{start:%H:%M:%S}] start: {skrypt.name} (katalog {kat}) → dziennik {log}")
    W.nie_usypiaj(True)
    t0 = time.time()
    kod = None
    try:
        with open(log, "w", encoding="utf-8", newline="") as f:
            f.write(f"# {skrypt} | katalog {kat} | start {start:%Y-%m-%d %H:%M:%S}\n")
            f.flush()
            p = subprocess.Popen(cmd, cwd=str(kat), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", errors="replace", bufsize=1)

            def przepisuj():
                for wiersz in p.stdout:
                    f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {wiersz.rstrip(chr(10))}\n")
                    f.flush()

            watek = threading.Thread(target=przepisuj, daemon=True)
            watek.start()
            ostatni = time.time()
            while p.poll() is None:
                time.sleep(2)
                if time.time() - ostatni >= 600:
                    ostatni = time.time()
                    print(f"  … {(time.time() - t0) / 60:.0f} min, dziennik {log.stat().st_size} B")
                if time.time() - t0 > a.limit_h * 3600:
                    p.kill()
                    print("  PRZEKROCZONY LIMIT CZASU – proces przerwany")
                    break
            kod = p.wait()
            watek.join(timeout=30)
    finally:
        W.nie_usypiaj(False)
    czas = time.time() - t0
    po = migawka(kat)
    nowe = sorted(k for k, m in po.items() if k not in przed or przed[k] != m)
    nowy = not (W.LOGI / "czasy.csv").exists()
    with open(W.LOGI / "czasy.csv", "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if nowy:
            w.writerow(["etykieta", "skrypt", "start", "koniec", "czas_s", "kod_wyjscia", "nowe_lub_zmienione_pliki"])
        w.writerow([nazwa, skrypt.name, f"{start:%Y-%m-%d %H:%M:%S}", f"{datetime.now():%Y-%m-%d %H:%M:%S}",
                    round(czas, 1), kod, " | ".join(nowe)[:2000]])
    ogon = log.read_text(encoding="utf-8", errors="replace").splitlines()[-25:]
    print("\n".join("  | " + l for l in ogon))
    print(f"[{datetime.now():%H:%M:%S}] koniec: kod {kod}, {czas / 60:.1f} min; nowe/zmienione pliki: {len(nowe)}")
    for n in nowe[:30]:
        print("   ", n)
    if kod != 0:
        raise SystemExit(f"Skrypt zakończył się kodem {kod} – patrz {log}")


if __name__ == "__main__":
    main()
