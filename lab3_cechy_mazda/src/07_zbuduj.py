"""07_zbuduj.py – kontrola końcowa i spakowanie zbioru lab 3 (README zbioru, podsumowanie, ZIP).

Kontrola (wszystko musi być spełnione):
  • klasaK/: liczba BMP = legenda, każdy BMP: 8 bit/piksel, bez kompresji, paleta szarości, SHA-256 = legenda;
  • klasaK-par/: qc/kontrola_par_<kod>.json → wszystko_ok;
  • data_full.csv istnieje, qc/porownanie_<kod>.json → zgodne; legenda_wierszy.csv: wszystkie wiersze dopasowane;
  • brak plików obcych w katalogach klas.
Wyjście: <zbiór>/README.md, qc/kontrola_koncowa_<kod>.json, zbiory/<zbiór>.zip (BMP, PAR, CSV, README).
Użycie: python 07_zbuduj.py [--zbior A] [--bez-zip]
"""
from __future__ import annotations

import argparse
import importlib.util
import zipfile
from datetime import datetime

import pandas as pd

import wspolne as W

_spec = importlib.util.spec_from_file_location("bmp01", W.SRC / "01_bmp.py")
_bmp01 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bmp01)


def readme(kod: str, leg: pd.DataFrame, lk: pd.DataFrame, kpar: dict, por: dict) -> str:
    baza = W.katalog_zbioru(kod)
    nagl = W.czytaj_par(baza / leg["plik_par"].iloc[0])["naglowek"]
    wiersze_klas = "\n".join(f"| {W.WZOR_KAT_BMP.format(k=r.klasa)} | {W.WZOR_KAT_PAR.format(k=r.klasa)} | "
                             f"{r.nazwa_pl} (*{r.nazwa_en}*) | {r.liczba} | {r.bok_min}–{r.bok_max} |"
                             for r in lk.itertuples())
    na_obraz = ("image file", "roi file", "image size", "lum", "file name", "dimensions")
    opcje = "\n".join(f"- {k}: {v}" for k, v in list(nagl.items())[:30]
                      if not any(s in k.lower() for s in na_obraz)) or "- (brak nagłówka w raporcie)"
    return f"""# {baza.name} – kadry zmian skórnych w formacie BMP i cechy tekstury z programu MaZda

Naukowy projekt zespołowy, laboratorium 3 – Politechnika Lubelska, IZIwE IP 2.3
(Oleh Kropyva, Illia Lipsha; prowadzący: dr hab. inż. Zbigniew Omiotek).
Źródło kadrów: zbiór `{W.ZBIORY_LAB2[kod]['wej']}` z laboratorium 2 ({W.ZBIORY_LAB2[kod]['opis']}).

## Zawartość
| Obrazy | Raporty MaZda | Klasa | Liczba | Bok [px] |
|---|---|---|---:|---:|
{wiersze_klas}

- `klasaK/N.bmp` – kadr kwadratowy, 8 bitów na piksel (BMP bez kompresji, paleta 256 odcieni szarości);
  N = 1…n – numer kadru w klasie (ten sam co `<k>_<NNNN>_crop.png` w lab 2).
- `klasaK-par/klasaK-N.par` – raport programu MaZda dla obrazu `klasaK/N.bmp` (ROI = cały kadr); {kpar.get('liczba_cech', '?')} wartości
  przy 6 skalach falkowych (23 pomocnicze `_Area…` + 283 cechy tekstury; kadry < 513 px mają 3–5 skal, czyli 4–12 cech mniej).
- `data_full.csv` – wynik skryptu prowadzącego `ekstrakcjaDanych`: cechy wszystkich kadrów
  ({por.get('wiersze_data_full', '?')} wierszy; układ: {por.get('uklad', '?')}; separator „{por.get('separator', '?')}”,
  znak dziesiętny „{por.get('dziesietny', '?')}”; kolejność wierszy: {por.get('kolejnosc_wierszy', '?')}).
- `legenda.csv` – obraz `klasaK/N.bmp` → raport, kadr PNG z lab 2, ISIC ID, pacjent, tryb kadru, rozmiar, SHA-256.
- `legenda_wierszy.csv` – wiersz `data_full.csv` → obraz (klasa, numer, ISIC ID); ustalone przez porównanie wartości
  cech z raportami .par (`src/05_dane.py porownaj`).
- `legenda_klas.csv` – klasy, katalogi, liczności.

## Opcje analizy MaZda (nagłówek raportu)
{opcje}

## Kontrola
- raporty poprawne: {kpar.get('raporty_ok', '?')}/{kpar.get('raporty_oczekiwane', '?')} (lista cech, wartości skończone,
  zgodność raportu z obrazem: nazwa pliku i średnia/wariancja jasności);
- data_full.csv zgodny z raportami: {'tak' if por.get('zgodne') else 'NIE'}
  (dopasowane wiersze {por.get('wiersze_dopasowane', '?')}/{por.get('obrazy_kontrolne', '?')}).

Data budowy: {datetime.now():%Y-%m-%d}.
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    ap.add_argument("--bez-zip", action="store_true")
    a = ap.parse_args()
    kod = a.zbior
    baza = W.katalog_zbioru(kod)
    leg = W.czytaj_csv(W.plik_legendy(kod))
    lk = W.czytaj_csv(baza / "legenda_klas.csv")
    kpar = W.czytaj_json(W.QC / f"kontrola_par_{kod}.json", {})
    por = W.czytaj_json(W.QC / f"porownanie_{kod}.json", {})
    wyniki, bledy = {}, []

    # BMP
    zle_bmp, zle_sha = [], []
    for r in leg.itertuples():
        p = baza / r.plik_bmp
        if not p.exists():
            zle_bmp.append(r.plik_bmp)
            continue
        if not _bmp01.naglowek_bmp(p)["ok"]:
            zle_bmp.append(r.plik_bmp)
        if W.sha256(p) != r.sha256_bmp:
            zle_sha.append(r.plik_bmp)
    wyniki["bmp_poprawne"] = len(leg) - len(zle_bmp)
    wyniki["bmp_sha256_zgodne"] = len(leg) - len(zle_sha)
    if zle_bmp or zle_sha:
        bledy.append(f"BMP: błędny format {len(zle_bmp)}, SHA niezgodne {len(zle_sha)}")

    # pliki obce
    obce = []
    for k in sorted(leg["klasa"].unique()):
        ok_bmp = set(leg.loc[leg["klasa"] == k, "plik_bmp"].map(lambda s: s.split("/")[-1].lower()))
        ok_par = set(leg.loc[leg["klasa"] == k, "plik_par"].map(lambda s: s.split("/")[-1].lower()))
        obce += [str(p) for p in W.kat_bmp(kod, k).iterdir() if p.name.lower() not in ok_bmp]
        if W.kat_par(kod, k).exists():
            obce += [str(p) for p in W.kat_par(kod, k).iterdir() if p.name.lower() not in ok_par]
    wyniki["pliki_obce"] = obce[:20]
    if obce:
        bledy.append(f"pliki obce w katalogach klas: {len(obce)}")

    # PAR, data_full, legenda wierszy
    wyniki["kontrola_par_ok"] = bool(kpar.get("wszystko_ok"))
    if not wyniki["kontrola_par_ok"]:
        bledy.append("kontrola .par nie przeszła (04_kontrola_par.py)")
    df_p = baza / W.NAZWA_DATA_FULL
    wyniki["data_full_istnieje"] = df_p.exists()
    wyniki["porownanie_zgodne"] = bool(por.get("zgodne"))
    if not (df_p.exists() and por.get("zgodne")):
        bledy.append("data_full.csv brak lub niezgodny z raportami (05_dane.py porownaj)")
    lw_p = baza / "legenda_wierszy.csv"
    if lw_p.exists():
        lw = W.czytaj_csv(lw_p)
        wyniki["legenda_wierszy"] = dict(wiersze=len(lw), dopasowane=int(lw["dopasowany"].sum())
                                         if "dopasowany" in lw else int(lw["klasa"].notna().sum()))
        if lw["klasa"].isna().any() or len(lw) != len(leg):
            bledy.append("legenda_wierszy.csv niepełna")
    else:
        bledy.append("brak legenda_wierszy.csv")

    W.zapisz_txt(baza / "README.md", readme(kod, leg, lk, kpar, por))

    if not a.bez_zip:
        zp = W.ZBIORY / f"{baza.name}.zip"
        pliki = sorted(p for p in baza.rglob("*") if p.is_file())
        with zipfile.ZipFile(zp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in pliki:
                z.write(p, f"{baza.name}/{p.relative_to(baza).as_posix()}")
        with zipfile.ZipFile(zp) as z:
            wyniki["zip_test_crc"] = z.testzip() is None
            wyniki["zip_pliki"] = len(z.namelist())
        wyniki["zip_MB"] = round(zp.stat().st_size / 2**20, 1)
        if not wyniki["zip_test_crc"] or wyniki["zip_pliki"] != len(pliki):
            bledy.append("ZIP niezgodny z katalogiem")

    wyniki.update(zbior=kod, obrazy=len(leg), bledy=bledy, wszystko_ok=not bledy,
                  czas=f"{datetime.now():%Y-%m-%d %H:%M:%S}")
    W.zapisz_json(W.QC / f"kontrola_koncowa_{kod}.json", wyniki)
    for k, v in wyniki.items():
        print(f"  {k}: {v}")
    print("WSZYSTKO OK" if not bledy else "BŁĘDY: " + "; ".join(bledy))
    if bledy:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
