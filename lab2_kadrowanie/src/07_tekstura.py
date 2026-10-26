"""Etap 7 (wariant dodatkowy): zbiór TEKSTUR – kwadrat w całości wewnątrz zmiany dla każdego przyjętego
obrazu wariantu A i uzupełnienia lentigo → zbiory/A_tekstura_crop/.

Nazwy plików są TAKIE SAME jak w A_wariant_glowny_crop / A_uzupelnienie_lentigo_crop (ten sam plik = ten sam
obraz ISIC), więc oba warianty można porównywać 1:1 (kształt + margines skóry vs. sama tekstura).
Kadr tekstury: dla kadrów T – ten sam kwadrat; dla kadrów Z – największy kwadrat wewnątrz maski przyjętego
kandydata (≥ 97% pikseli zmiany); bok < MIN_BOK → obraz pominięty.

  python 07_tekstura.py generuj                    # kadry tekstur + arkusze X_* (8×6) dla nowych kwadratów (Z→T)
  python 07_tekstura.py decyzja <arkusz> poz:KOD … # odrzucenia (domyślnie akceptacja); kody jak w 04
  python 07_tekstura.py zbuduj                     # legenda, odrzucone, README, ZIP (wymaga decyzji dla 100% arkuszy)
"""
import hashlib
import shutil
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

import kadrowanie as K
import segmentacja as S
from wspolne import (ARKUSZE, DANE, KLASA, KODY, MAKS_BOK, MASKI, MIN_BOK, POKRYCIE_T, QC, WARIANTY, ZBIORY,
                     czcionka, czytaj_csv, czytaj_decyzje, liczba_procesow, zapisz_csv, zapisz_txt)

WYJ = ZBIORY / "A_tekstura_crop"
ROB = DANE / "tekstura"                 # kadry robocze przed kontrolą
IDX = ARKUSZE / "indeks_tekstur.csv"
WER = QC / "weryfikacja_tekstur.csv"
KOL, WIER, BOK = 8, 6, 150


def legendy():
    out = []
    for kod in ["A", "L"]:
        p = ZBIORY / WARIANTY[kod]["wyj"] / "legenda.csv"
        if p.exists():
            out.append(czytaj_csv(p, dtype={"kandydat": str}).assign(zrodlo=kod))
    if not out:
        sys.exit("brak legend wariantów A/L – najpierw 05_zbuduj.py")
    return pd.concat(out, ignore_index=True)


def box_tekstury(r):
    if r.tryb_kadru == "T":
        return (int(r.x0), int(r.y0), int(r.x1), int(r.y1)), "jak w wariancie głównym (T)"
    p = MASKI / (r.id_obrazu.replace(":", "_") + ".npz")
    with np.load(p) as z:
        m = z[f"m{r.kandydat}"]
    k = S.kwadrat_w_masce(m, POKRYCIE_T)
    if not k:
        return None, "brak kwadratu w masce"
    s = float(r.szer_oryg) / m.shape[1]
    x, y, b = k
    x0, y0 = int(round(x * s)), int(round(y * s))
    bb = int(round(b * s))
    bb = min(bb, int(r.szer_oryg) - x0, int(r.wys_oryg) - y0)
    if bb < MIN_BOK:
        return None, f"kwadrat tekstury < {MIN_BOK} px"
    return (x0, y0, x0 + bb, y0 + bb), f"wnętrze maski kandydata {r.kandydat}"


def praca(arg):
    sciezka, box, cel = arg
    im = K.wytnij_szary(sciezka, box, MAKS_BOK)
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    im.save(cel, format="PNG", optimize=True)
    return im.size[0]


def generuj():
    leg = legendy()
    wej = czytaj_csv(DANE / "wejscie.csv").set_index("id_obrazu")
    if ROB.exists():
        shutil.rmtree(ROB)
    zad, wiersze = [], []
    for r in leg.itertuples():
        box, opis = box_tekstury(r)
        rel = f"{KLASA[int(r.klasa_id)]['folder']}/{r.nazwa_pliku}"
        w = dict(plik=rel, nazwa_pliku=r.nazwa_pliku, klasa_id=int(r.klasa_id), isic_id=r.isic_id,
                 id_obrazu=r.id_obrazu, zrodlo=WARIANTY[r.zrodlo]["wyj"], plik_wariant_glowny=r.plik,
                 tryb_wariant_glowny=r.tryb_kadru, sposob=opis, podzial_proponowany=r.podzial_proponowany,
                 attribution=r.attribution, copyright_license=r.copyright_license)
        if box:
            w.update(x0=box[0], y0=box[1], x1=box[2], y1=box[3], bok_zrodlowy_px=box[2] - box[0])
            zad.append((wej.loc[r.id_obrazu].sciezka, box, str(ROB / rel)))
        wiersze.append(w)
    with ProcessPoolExecutor(min(61, liczba_procesow())) as ex:
        boki = list(ex.map(praca, zad, chunksize=8))
    d = pd.DataFrame(wiersze)
    d["bok_px"] = None
    d.loc[d.x0.notna(), "bok_px"] = boki
    zapisz_csv(d, DANE / "tekstura_kandydaci.csv")
    # arkusze kontrolne
    idx = []
    f, ft = czcionka(12), czcionka(15, True)
    ok = d[d.x0.notna()].sort_values(["klasa_id", "nazwa_pliku"])
    # kontrola wizualna tylko dla kwadratów nowych (Z→T); kadry T są identyczne z już zweryfikowanymi
    for k, g in ok[ok.tryb_wariant_glowny == "Z"].groupby("klasa_id"):
        na = KOL * WIER
        for j in range(0, len(g), na):
            cz = g.iloc[j:j + na]
            nazwa = f"X_{k}_{j // na + 1:03d}"
            wier = (len(cz) + KOL - 1) // KOL
            ark = Image.new("RGB", (KOL * (BOK + 6), 26 + wier * (BOK + 22)), "white")
            dr = ImageDraw.Draw(ark)
            dr.text((4, 4), f"{nazwa}   A_tekstura_crop / {KLASA[k]['pl']}   ({len(cz)})   "
                            f"[kwadraty wewnątrz maski dla kadrów Z wariantu głównego]", fill="black", font=ft)
            for i, r in enumerate(cz.itertuples()):
                im = Image.open(ROB / r.plik).convert("RGB").resize((BOK, BOK), Image.LANCZOS)
                x, y = (i % KOL) * (BOK + 6), 26 + (i // KOL) * (BOK + 22)
                ark.paste(im, (x, y))
                dr.text((x + 2, y + BOK + 3), f"{i + 1:>2}  {r.nazwa_pliku[:6]}", fill="black", font=f)
                idx.append(dict(arkusz=nazwa, poz=i + 1, plik=r.plik, id_obrazu=r.id_obrazu, klasa_id=k))
            p = ARKUSZE / f"{nazwa}.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            ark.save(p, optimize=True)
            print("arkusz", nazwa, flush=True)
    zapisz_csv(pd.DataFrame(idx), IDX)
    print(f"kadry tekstur: {len(ok)} z {len(d)} (pominięte: {len(d) - len(ok)})")


def decyzja(nazwa, polecenia, nadpisz=False):
    idx = czytaj_csv(IDX)
    ark = idx[idx.arkusz == nazwa]
    if ark.empty:
        sys.exit(f"brak arkusza {nazwa}")
    wer = czytaj_decyzje(WER)
    wer = wer if wer is not None else pd.DataFrame(columns=["arkusz", "poz", "plik", "id_obrazu", "decyzja", "kody",
                                                            "powod", "czas"])
    if not nadpisz and nazwa in set(wer.arkusz):
        sys.exit(f"{nazwa}: decyzje już zapisane (--nadpisz)")
    odrz = {}
    for p in polecenia:
        poz, kody = p.split(":")
        zle = [c for c in kody.upper() if c not in KODY]
        if zle or int(poz) not in set(ark.poz):
            sys.exit(f"błędne polecenie {p}")
        odrz[int(poz)] = kody.upper()
    t = datetime.now().isoformat(timespec="seconds")
    nowe = [dict(arkusz=nazwa, poz=r.poz, plik=r.plik, id_obrazu=r.id_obrazu,
                 decyzja="odrzuć" if r.poz in odrz else "akceptuj", kody=odrz.get(r.poz, ""),
                 powod="; ".join(KODY[c] for c in odrz.get(r.poz, "")), czas=t) for r in ark.itertuples()]
    zapisz_csv(pd.concat([wer, pd.DataFrame(nowe)], ignore_index=True), WER)
    print(f"{nazwa}: {len(nowe)} decyzji, odrzucone {len(odrz)}")


def zbuduj():
    d = czytaj_csv(DANE / "tekstura_kandydaci.csv")
    idx = czytaj_csv(IDX)
    wer = czytaj_decyzje(WER)
    brak = sorted(set(idx.arkusz) - (set(wer.arkusz) if wer is not None else set()))
    if brak:
        sys.exit(f"brak decyzji dla arkuszy: {brak[:10]}")
    ost = (wer.drop_duplicates("plik", keep="last").set_index("plik") if wer is not None
           else pd.DataFrame(columns=["decyzja", "powod"]))
    if WYJ.exists():
        shutil.rmtree(WYJ)
    z = WYJ.with_suffix(".zip")
    if z.exists():
        z.unlink()
    przyj, odrz = [], []
    for r in d.to_dict("records"):
        if pd.isna(r.get("x0")):
            odrz.append(dict(r, etap="automatycznie", powod=r["sposob"]))
        elif r["plik"] in ost.index and ost.loc[r["plik"], "decyzja"] == "odrzuć":
            odrz.append(dict(r, etap="weryfikacja wizualna", powod=ost.loc[r["plik"], "powod"]))
        else:
            cel = WYJ / r["plik"]
            cel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROB / r["plik"], cel)
            r["sha256_png"] = hashlib.sha256(cel.read_bytes()).hexdigest()
            przyj.append(r)
    L = pd.DataFrame(przyj).sort_values(["klasa_id", "nazwa_pliku"])
    L.insert(0, "indeks", range(1, len(L) + 1))
    zapisz_csv(L.drop(columns=["sposob"]).assign(sposob=L.sposob.values), WYJ / "legenda.csv")
    zapisz_csv(pd.DataFrame(odrz), WYJ / "odrzucone.csv")
    zapisz_csv(L[["plik", "isic_id", "attribution", "copyright_license"]], WYJ / "atrybucje_licencje.csv")
    tab = "\n".join(f"| {k} | `{KLASA[k]['folder']}` | {KLASA[k]['pl']} | {KLASA[k]['typ']} | {(L.klasa_id == k).sum()} |"
                    for k in sorted(L.klasa_id.unique()))
    zapisz_txt(WYJ / "README.md", f"""# A_tekstura_crop – kadry tekstury zmian (skala szarości, 8 bit)

Wariant dodatkowy laboratorium 2: dla każdego przyjętego obrazu wariantu A i uzupełnienia lentigo – kwadrat
leżący w całości wewnątrz zmiany (≥ {int(POKRYCIE_T * 100)}% pikseli maski zmiany), bez marginesu skóry. Plik o tej samej nazwie
w `A_wariant_glowny_crop/` lub `A_uzupelnienie_lentigo_crop/` pochodzi z tego samego obrazu ISIC – warianty
można porównywać 1:1 (kształt zmiany + otaczająca skóra vs. sama tekstura). PNG, tryb „L”, 8 bitów na piksel.

| ID | Katalog | Klasa | Typ | Kadry |
|---|---|---|---|---:|
{tab}

Łącznie: {len(L)}; pominięte lub odrzucone: {len(odrz)} (`odrzucone.csv`; najczęściej kwadrat tekstury < {MIN_BOK} px
przy małej zmianie). Kolumny `legenda.csv`: plik, klasa, isic_id, plik w wariancie głównym, tryb w wariancie głównym,
sposób wyznaczenia kwadratu, kadr w pikselach oryginału (x0, y0, x1, y1), bok przed/po skalowaniu, SHA-256.
Odtworzenie: `python 07_tekstura.py generuj` → kontrola arkuszy X_* → `python 07_tekstura.py zbuduj`.
""")
    with zipfile.ZipFile(z, "w") as zf:
        for p in sorted(WYJ.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(WYJ.parent),
                         compress_type=zipfile.ZIP_STORED if p.suffix == ".png" else zipfile.ZIP_DEFLATED)
    print(f"A_tekstura_crop: {len(L)} kadrów, odrzucone/pominięte {len(odrz)}, ZIP {z.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "generuj":
        generuj()
    elif len(sys.argv) >= 3 and sys.argv[1] == "decyzja":
        decyzja(sys.argv[2], [a for a in sys.argv[3:] if a != "--nadpisz"], "--nadpisz" in sys.argv)
    elif len(sys.argv) >= 2 and sys.argv[1] == "zbuduj":
        zbuduj()
    else:
        print(__doc__)
