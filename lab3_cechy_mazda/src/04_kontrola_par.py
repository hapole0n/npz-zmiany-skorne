"""04_kontrola_par.py – kontrola raportów MaZda (*.par) całego zbioru.

Sprawdza dla każdego obrazu z legendy:
  1. raport istnieje, nie jest pusty, ma dokładnie jedną kolumnę wartości (jeden ROI = cały obraz);
  2. lista cech (nazwy i kolejność) = lista wzorcowa z testu (mazda/cechy_wzorcowe.txt);
  3. wszystkie wartości są skończone (bez NaN/Inf);
  4. raport dotyczy właściwego obrazu: nazwa pliku w nagłówku („Image File”) = klasaK/N.bmp
     oraz średnia i wariancja jasności z raportu (cechy histogramu Mean, Variance) = wartości policzone z BMP
     (stałe przesunięcie średniej 0 lub 1 – MaZda numeruje poziomy jasności od 1 – jest dopuszczalne);
  5. brak plików .par spoza legendy.

Użycie: python 04_kontrola_par.py [--zbior A] [--przenies-zle]
Wyjście: qc/kontrola_par_<kod>.csv, qc/kontrola_par_<kod>.json; na końcu „WSZYSTKO OK” albo lista problemów.
"""
from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

import wspolne as W


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    ap.add_argument("--przenies-zle", action="store_true",
                    help="przenieś błędne raporty do qc/par_niepoprawne/ (03_mazda.py uruchom policzy je ponownie)")
    a = ap.parse_args()
    kod = a.zbior
    leg = W.czytaj_csv(W.plik_legendy(kod))
    baza = W.katalog_zbioru(kod)
    wz = W.cechy_wzorcowe()
    if wz is None:
        print("UWAGA: brak mazda/cechy_wzorcowe.txt – listą wzorcową będzie lista z pierwszego raportu.")

    wiersze = []
    for r in leg.itertuples():
        p = baza / r.plik_par
        w = dict(klasa=int(r.klasa), nr=int(r.nr), plik_par=r.plik_par, istnieje=p.exists(), cech=0,
                 kolumny_roi=0, lista_zgodna=False, nieskonczone="", duplikaty="", plik_obrazu="",
                 plik_obrazu_ok="brak", mean_par=np.nan, var_par=np.nan,
                 mean_bmp=float(r.jasnosc_srednia), var_bmp=float(r.jasnosc_wariancja),
                 skale_falkowe=0, pole_roi=np.nan, pole_obrazu=int(r.szer_px) * int(r.wys_px))
        if w["istnieje"] and p.stat().st_size > 0:
            rp = W.czytaj_par(p)
            c = rp["cechy"]
            if wz is None and c:
                wz = list(c)
            w.update(cech=len(c), kolumny_roi=rp["kolumny_roi"], lista_zgodna=W.lista_cech_zgodna(list(c), wz),
                     skale_falkowe=W.skale_falkowe(c), pole_roi=c.get("_Area", np.nan),
                     nieskonczone=";".join(n for n, v in c.items() if not np.isfinite(v))[:300],
                     duplikaty=";".join(rp["duplikaty"])[:300],
                     mean_par=c.get("Mean", np.nan), var_par=c.get("Variance", np.nan))
            plik_obr = rp["naglowek"].get("Image File") or next(
                (v for v in rp["naglowek"].values() if v.lower().endswith(".bmp")), "")
            if plik_obr:
                hp = plik_obr.replace("\\", "/").strip().lower()
                oczek = r.plik_bmp.replace("\\", "/").lower()
                ok = (hp == oczek or hp.endswith("/" + oczek)) if "/" in hp else hp == oczek.split("/")[-1]
                w["plik_obrazu"] = plik_obr
                w["plik_obrazu_ok"] = "tak" if ok else "nie"
        wiersze.append(w)
    df = pd.DataFrame(wiersze)

    # zgodność histogramu z obrazem: stałe przesunięcie średniej (0 lub 1)
    ma_hist = df["mean_par"].notna().any()
    przes = None
    if ma_hist:
        roz = (df["mean_par"] - df["mean_bmp"]).dropna()
        przes = float(np.round(np.median(roz), 3)) + 0.0 if len(roz) else None
        tol_m = 0.01
        df["mean_ok"] = (df["mean_par"] - df["mean_bmp"] - przes).abs() <= tol_m
        rel = (df["var_par"] / df["var_bmp"].replace(0, np.nan) - 1).abs()
        df["var_ok"] = (rel <= 2e-3) | ((df["var_par"] - df["var_bmp"]).abs() <= 0.01)
    else:
        df["mean_ok"] = True
        df["var_ok"] = True

    def status(x) -> str:
        if not x.istnieje:
            return "brak"
        if x.cech == 0:
            return "pusty/nieczytelny"
        if not x.lista_zgodna:
            return "lista cech niezgodna"
        if x.kolumny_roi != 1:
            return f"kolumn ROI: {x.kolumny_roi}"
        if x.pole_roi != x.pole_obrazu:
            return "ROI nie obejmuje całego kadru"
        if x.nieskonczone:
            return "wartości nieskończone"
        if x.duplikaty:
            return "zduplikowane nazwy cech"
        if x.plik_obrazu_ok == "nie":
            return "nagłówek wskazuje inny obraz"
        if not (x.mean_ok and x.var_ok):
            return "histogram niezgodny z obrazem"
        return "ok"

    df["status"] = [status(x) for x in df.itertuples()]
    W.zapisz_csv(df, W.QC / f"kontrola_par_{kod}.csv")

    # pliki .par spoza legendy
    oczekiwane = {str((baza / p).resolve()).lower() for p in leg["plik_par"]}
    obce = [str(p) for p in baza.glob(W.WZOR_KAT_PAR.format(k="*") + "/*.par")
            if str(p.resolve()).lower() not in oczekiwane]

    zle = df[df["status"] != "ok"]
    pods = dict(zbior=kod, raporty_oczekiwane=len(df), raporty_ok=int((df["status"] == "ok").sum()),
                problemy={k: int(v) for k, v in zle["status"].value_counts().items()},
                liczba_cech=len(wz) if wz else 0, przesuniecie_sredniej=przes,
                histogram_dostepny=bool(ma_hist),
                naglowek_z_nazwa_obrazu=int((df["plik_obrazu_ok"] != "brak").sum()),
                roi_caly_kadr=int((df["pole_roi"] == df["pole_obrazu"]).sum()),
                skale_falkowe={int(k): int(v) for k, v in df["skale_falkowe"].value_counts().sort_index().items()},
                obce_pliki_par=obce[:50], liczba_obcych=len(obce),
                wg_klas={int(k): int(v) for k, v in df[df["status"] == "ok"].groupby("klasa").size().items()},
                wszystko_ok=bool(len(zle) == 0 and not obce and (przes in (0.0, 1.0) if ma_hist else True)),
                czas=f"{datetime.now():%Y-%m-%d %H:%M:%S}")
    W.zapisz_json(W.QC / f"kontrola_par_{kod}.json", pods)

    print(f"Raporty poprawne: {pods['raporty_ok']}/{pods['raporty_oczekiwane']}; cech w raporcie: {pods['liczba_cech']}")
    print(f"Przesunięcie średniej (Mean z .par − średnia z BMP): {przes}  (oczekiwane 0 lub 1)")
    print(f"Raporty z nazwą obrazu w nagłówku: {pods['naglowek_z_nazwa_obrazu']}; ROI = cały kadr: {pods['roi_caly_kadr']}")
    print(f"Skale transformaty falkowej (liczba skal: raporty): {pods['skale_falkowe']}")
    if len(zle):
        print("PROBLEMY:", pods["problemy"])
        print(zle[["klasa", "nr", "status"]].head(20).to_string(index=False))
        if a.przenies_zle:
            cel = W.QC / "par_niepoprawne" / f"{datetime.now():%Y%m%d_%H%M%S}"
            cel.mkdir(parents=True, exist_ok=True)
            for x in zle.itertuples():
                p = baza / x.plik_par
                if p.exists():
                    shutil.move(str(p), str(cel / f"{Path(x.plik_par).parent.name}__{p.name}"))
            print(f"Przeniesiono błędne raporty do {cel}")
    if obce:
        print(f"PLIKI .par SPOZA LEGENDY ({len(obce)}):", obce[:5])
    if ma_hist and przes not in (0.0, 1.0):
        print("UWAGA: przesunięcie średniej nie wynosi 0 ani 1 – sprawdź konwersję BMP i opcje MaZda.")
    print("WSZYSTKO OK" if pods["wszystko_ok"] else "SĄ BŁĘDY – patrz qc/kontrola_par_*.csv")
    if not pods["wszystko_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
