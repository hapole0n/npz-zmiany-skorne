"""01_bmp.py – konwersja kadrów PNG (lab 2) do BMP 8 bit i numeracja 1..n w klasach + legenda.

Wejście : <lab2>/zbiory/<zbiór>_crop/<k>_<klasa>/<k>_<NNNN>_crop.png + legenda.csv (lab 2)
Wyjście : zbiory/<zbiór lab 3>/klasaK/N.bmp, puste klasaK-par/, legenda.csv, legenda_klas.csv,
          qc/bmp_podsumowanie_<kod>.json
Numer N = numer kadru w klasie z lab 2 (kolumna nr_w_klasie: 1, 2, …, n_k) – ta sama kolejność co w lab 2.
Każdy BMP jest sprawdzany: odczyt zwrotny piksel w piksel = PNG, nagłówek 8 bit/piksel, bez kompresji,
paleta 256 odcieni szarości.

Użycie: python 01_bmp.py [--zbior A|L]
"""
from __future__ import annotations

import argparse
import struct
import time
from pathlib import Path

import numpy as np
from PIL import Image

import wspolne as W


def naglowek_bmp(p: Path) -> dict:
    """Pola BITMAPFILEHEADER + BITMAPINFOHEADER oraz kontrola palety szarości."""
    b = Path(p).read_bytes()
    if b[:2] != b"BM":
        return dict(ok=False, powod="brak sygnatury BM")
    bf_size, bf_off = struct.unpack_from("<I", b, 2)[0], struct.unpack_from("<I", b, 10)[0]
    bi_size, szer, wys, plany, bity, kompr, _, _, _, uzyte, _ = struct.unpack_from("<IiiHHIIiiII", b, 14)
    n_pal = uzyte or (1 << bity if bity <= 8 else 0)
    pal = b[14 + bi_size: 14 + bi_size + 4 * n_pal]
    szara = n_pal == 256 and all(pal[4 * i] == pal[4 * i + 1] == pal[4 * i + 2] == i for i in range(256))
    wiersz = ((szer * bity + 31) // 32) * 4
    ok = (bity == 8 and kompr == 0 and plany == 1 and szara and bf_size == len(b)
          and bf_off + wiersz * abs(wys) == len(b))
    return dict(ok=ok, bity=bity, kompresja=kompr, szer=szer, wys=wys, paleta_szara=szara, rozmiar=len(b),
                offset=bf_off, naglowek_info=bi_size, dolem_do_gory=wys > 0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    a = ap.parse_args()
    kod = a.zbior
    lab2 = W.znajdz_lab2()
    wej = lab2 / "zbiory" / W.ZBIORY_LAB2[kod]["wej"]
    leg2 = W.czytaj_csv(wej / "legenda.csv")
    wyj = W.katalog_zbioru(kod)
    wyj.mkdir(parents=True, exist_ok=True)
    print(f"Lab 2: {wej}  ({len(leg2)} kadrów)  →  {wyj}")

    leg2 = leg2.sort_values(["klasa_id", "nr_w_klasie"]).reset_index(drop=True)
    # rozszerzenie (kopia): lab 2 daje tylko NOWE kadry, numerowane dalej od ostatniego numeru starej legendy lab 3
    stara = W.czytaj_csv(W.ROOT / "stare" / "legenda_lab3.csv")
    ost = stara.astype({"klasa": int, "nr": int}).groupby("klasa")["nr"].max().to_dict()
    for k, g in leg2.groupby("klasa_id"):
        nr = g["nr_w_klasie"].astype(int).tolist()
        start = ost.get(int(k), 0) + 1
        if nr != list(range(start, start + len(g))):
            raise SystemExit(f"Klasa {k}: numery nowych kadrów z lab 2 nie są kolejne od {start} – sprawdź legendę lab 2.")

    t0 = time.time()
    wiersze, bledy = [], []
    for i, r in leg2.iterrows():
        k, n = int(r["klasa_id"]), int(r["nr_w_klasie"])
        png = wej / str(r["plik"])
        if not png.exists():
            bledy.append(f"brak pliku {png}")
            continue
        sha_lab2 = r.get("sha256_png")
        if isinstance(sha_lab2, str) and len(sha_lab2) == 64 and W.sha256(png) != sha_lab2:
            bledy.append(f"SHA-256 niezgodne z legendą lab 2: {png.name}")
            continue
        with Image.open(png) as im:
            im.load()
            if im.mode != "L" or im.width != im.height:
                bledy.append(f"{png.name}: tryb {im.mode}, {im.size} (oczekiwano L, kwadrat)")
                continue
            arr = np.asarray(im)
            kb = W.kat_bmp(kod, k)
            kb.mkdir(parents=True, exist_ok=True)
            W.kat_par(kod, k).mkdir(parents=True, exist_ok=True)
            bmp = kb / W.WZOR_BMP.format(n=n)
            im.save(bmp, format="BMP")
        with Image.open(bmp) as im2:
            zwrot = np.asarray(im2.convert("L")) if im2.mode == "P" else np.asarray(im2)
        hb = naglowek_bmp(bmp)
        if not np.array_equal(zwrot, arr):
            bledy.append(f"{bmp}: odczyt zwrotny różni się od PNG")
        if not hb["ok"]:
            bledy.append(f"{bmp}: nagłówek BMP niezgodny z oczekiwanym ({hb})")
        a64 = arr.astype(np.float64)
        wiersze.append(dict(
            klasa=k, nr=n,
            plik_bmp=f"{W.WZOR_KAT_BMP.format(k=k)}/{W.WZOR_BMP.format(n=n)}",
            plik_par=f"{W.WZOR_KAT_PAR.format(k=k)}/{W.WZOR_PAR.format(k=k, n=n)}",
            klasa_pl=r.get("klasa_pl", W.KLASY[k]["pl"]), klasa_en=r.get("klasa_en", W.KLASY[k]["en"]),
            typ=r.get("typ", W.KLASY[k]["typ"]), etykieta_binarna=r.get("etykieta_binarna", W.KLASY[k]["binarna"]),
            szer_px=int(arr.shape[1]), wys_px=int(arr.shape[0]), rozmiar_bmp_B=hb["rozmiar"],
            sha256_bmp=W.sha256(bmp),
            jasnosc_srednia=round(float(a64.mean()), 6), jasnosc_wariancja=round(float(a64.var()), 6),
            jasnosc_min=int(arr.min()), jasnosc_max=int(arr.max()), jasnosc_mediana=float(np.median(a64)),
            plik_png_lab2=f"{W.ZBIORY_LAB2[kod]['wej']}/{r['plik']}", indeks_lab2=r.get("indeks", ""),
            sha256_png_lab2=r.get("sha256_png", ""), isic_id=r.get("isic_id", ""),
            lesion_id=r.get("lesion_id", ""), patient_id=r.get("patient_id", ""),
            tryb_kadru=r.get("tryb_kadru", ""), bok_zrodlowy_px=r.get("bok_zrodlowy_px", ""),
            image_type=r.get("image_type", ""), podzial_proponowany=r.get("podzial_proponowany", ""),
        ))
        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{len(leg2)}  ({time.time() - t0:.0f} s)")

    import pandas as pd
    leg = pd.DataFrame(wiersze)
    W.zapisz_csv(leg, W.plik_legendy(kod))
    klasy = (leg.groupby("klasa").agg(liczba=("nr", "size"), bok_min=("szer_px", "min"),
                                       bok_mediana=("szer_px", "median"), bok_max=("szer_px", "max"),
                                       MB_bmp=("rozmiar_bmp_B", lambda s: round(s.sum() / 2**20, 1)))
             .reset_index())
    klasy.insert(1, "katalog_bmp", [W.WZOR_KAT_BMP.format(k=k) for k in klasy["klasa"]])
    klasy.insert(2, "katalog_par", [W.WZOR_KAT_PAR.format(k=k) for k in klasy["klasa"]])
    klasy.insert(3, "nazwa_pl", [W.KLASY[int(k)]["pl"] for k in klasy["klasa"]])
    klasy.insert(4, "nazwa_en", [W.KLASY[int(k)]["en"] for k in klasy["klasa"]])
    W.zapisz_csv(klasy, W.katalog_zbioru(kod) / "legenda_klas.csv")

    # pliki BMP spoza legendy (np. pozostałości po wcześniejszym przebiegu)
    zbedne = []
    for k in sorted(leg["klasa"].unique()):
        oczek = set(leg.loc[leg["klasa"] == k, "plik_bmp"].map(lambda s: s.split("/")[-1]))
        zbedne += [str(p) for p in W.kat_bmp(kod, k).glob("*.bmp") if p.name not in oczek]
    if zbedne:
        bledy.append(f"pliki BMP spoza legendy ({len(zbedne)}), np. {zbedne[:3]}")

    pods = dict(zbior=kod, wejscie_lab2=str(wej), obrazy=len(leg), bledy=bledy,
                wg_klas={int(k): int(v) for k, v in leg.groupby("klasa").size().items()},
                MB_bmp=round(leg["rozmiar_bmp_B"].sum() / 2**20, 1), czas_s=round(time.time() - t0, 1))
    W.zapisz_json(W.QC / f"bmp_podsumowanie_{kod}.json", pods)
    print(klasy.to_string(index=False))
    if bledy:
        print("BŁĘDY:\n  " + "\n  ".join(bledy[:30]))
        raise SystemExit(1)
    print(f"OK: {len(leg)} plików BMP (8 bit, paleta szarości, zgodne piksel w piksel z PNG), "
          f"{pods['MB_bmp']} MB, {pods['czas_s']} s")


if __name__ == "__main__":
    main()
