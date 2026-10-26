"""Etap 6: kontrola końcowa zbiorów kadrów → qc/kontrola_koncowa.json (wszystkie testy muszą dać OK).

Sprawdza: każdy PNG otwiera się, tryb „L”, nagłówek PNG = 8 bitów / skala szarości (IHDR: bit depth 8,
color type 0), kadr kwadratowy, MIN_BOK ≤ bok ≤ MAKS_BOK, zgodność legendy z plikami (liczba, nazwy, SHA-256),
unikalność isic_id w wariancie, brak duplikatów treści, kompletność par B, rozliczenie 100% obrazów wejściowych
(przyjęty albo w odrzucone.csv), zgodność ZIP z katalogiem.
"""
import hashlib
import json
import struct
import sys
import zipfile

import pandas as pd
from PIL import Image

from wspolne import DANE, MAKS_BOK, MIN_BOK, QC, WARIANTY, ZBIORY, czytaj_csv, zapisz_txt


def ihdr(p):
    with open(p, "rb") as f:
        b = f.read(33)
    assert b[:8] == b"\x89PNG\r\n\x1a\n", "to nie jest PNG"
    w, h, bit, typ = struct.unpack(">IIBB", b[16:26])
    return w, h, bit, typ


def main():
    wynik, ok_all = {}, True
    wej = czytaj_csv(DANE / "wejscie.csv")
    wej = wej[wej.istnieje == True]  # noqa: E712
    for kod, warianty in [("A", ["A"]), ("L", ["L"]), ("B", ["B1", "B2"])]:
        kat = ZBIORY / WARIANTY[warianty[0]]["wyj"]
        if not kat.exists():
            continue
        leg = czytaj_csv(kat / "legenda.csv")
        odrz = czytaj_csv(kat / "odrzucone.csv") if (kat / "odrzucone.csv").stat().st_size > 2 else pd.DataFrame()
        pliki = sorted(p for p in kat.rglob("*.png"))
        bledy = []
        boki = []
        for p in pliki:
            w, h, bit, typ = ihdr(p)
            with Image.open(p) as im:
                im.load()
                tryb = im.mode
            if not (bit == 8 and typ == 0 and tryb == "L"):
                bledy.append(f"{p.name}: bit={bit} typ={typ} tryb={tryb}")
            if w != h:
                bledy.append(f"{p.name}: nie kwadrat {w}×{h}")
            if not (MIN_BOK <= w <= (MAKS_BOK or 10 ** 9)):
                bledy.append(f"{p.name}: bok {w} poza zakresem")
            boki.append(w)
        rel = {str(p.relative_to(kat)).replace("\\", "/") for p in pliki}
        leg_rel = set(leg.plik)
        sha_ok = all(hashlib.sha256((kat / r.plik).read_bytes()).hexdigest() == r.sha256_png
                     for r in leg.itertuples())
        wejw = wej[wej.wariant.isin(warianty)]
        rozliczone = set(leg.id_obrazu) | (set(odrz.id_obrazu) if len(odrz) else set())
        nierozl = sorted(set(wejw.id_obrazu) - rozliczone)
        dup_isic = (leg.groupby("wariant").isic_id.apply(lambda s: s.duplicated().sum()).sum() if kod == "B"
                    else int(leg.isic_id.duplicated().sum()))
        dup_tresc = int(leg.sha256_png.duplicated().sum())
        testy = dict(
            pliki_png=len(pliki), wpisy_legendy=len(leg),
            legenda_rowna_plikom=rel == leg_rel,
            png_8bit_skala_szarosci_kwadrat=not bledy,
            sha256_zgodne=sha_ok,
            isic_unikalne=int(dup_isic) == 0,
            brak_duplikatow_tresci=dup_tresc == 0,
            wszystkie_wejscia_rozliczone=not nierozl,
            bok_min=min(boki) if boki else None, bok_max=max(boki) if boki else None,
        )
        if kod == "B":
            pary = czytaj_csv(kat / "pary.csv")
            b1 = set(leg[leg.wariant == "B1"].plik.str.split("/", n=1).str[1])
            b2 = set(leg[leg.wariant == "B2"].plik.str.split("/", n=1).str[1])
            testy["pary_kompletne"] = b1 == b2 == set(pary.plik)
        z = kat.with_suffix(".zip")
        if z.exists():
            with zipfile.ZipFile(z) as zf:
                testy["zip_test_crc"] = zf.testzip() is None
                testy["zip_zgodny_z_katalogiem"] = {n.split("/", 1)[1] for n in zf.namelist() if n.endswith(".png")} == rel
        else:
            testy["zip_test_crc"] = False
        if bledy:
            testy["bledy_przyklady"] = bledy[:10]
        if nierozl:
            testy["nierozliczone_przyklady"] = nierozl[:10]
        wynik[kat.name] = testy
        ok_kat = all(v for k, v in testy.items() if isinstance(v, bool))
        ok_all &= ok_kat
        print(f"{kat.name}: {'OK' if ok_kat else 'BŁĄD'}  {json.dumps(testy, ensure_ascii=False)[:400]}")
    wynik["wszystko_ok"] = bool(ok_all)
    zapisz_txt(QC / "kontrola_koncowa.json", json.dumps(wynik, ensure_ascii=False, indent=1))
    print("WSZYSTKO OK" if ok_all else "SĄ BŁĘDY – qc/kontrola_koncowa.json")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
