"""Etap 3: arkusze do weryfikacji wizualnej kadrów (100% obrazów).

Typy arkuszy (qc/arkusze/, indeks: qc/arkusze/indeks.csv):
  P_<wariant>_<klasa>_NNN  – przegląd kadrów PEWNYCH (5×7): po lewej oryginał z kadrem
                             (zielony = tryb Z: cała zmiana + margines; niebieski = tryb T: tekstura)
                             i konturem maski (żółty), po prawej kadr w skali szarości, jaki trafi do zbioru;
  D_<wariant>_<klasa>_NNN  – decyzje dla kadrów NIEPEWNYCH (4×5): oryginał ze wszystkimi kandydatami
                             (1 czerwony, 2 turkusowy, 3 żółty, 4 fioletowy, T niebieski, C biały;
                             gwiazdka i gruba linia = wybór automatyczny), pod spodem powody niepewności;
  R_<wariant>_<klasa>_NNN  – jak D, dla obrazów odesłanych do ponownej oceny (decyzja „?”).

  python 03_arkusze.py                       # P i D dla obrazów bez arkusza
  python 03_arkusze.py ponownie              # R dla decyzji „?”
  python 03_arkusze.py powieksz <nazwa> <arkusz>:<poz> ...   # 2×2 po 600 px → qc/arkusze/powiekszenia/
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

import kadrowanie as K
from wspolne import (ARKUSZE, DANE, KLASA, MASKI, QC, WARIANTY, czcionka, czytaj_csv, czytaj_decyzje,
                     liczba_procesow, zapisz_csv)

IDX = ARKUSZE / "indeks.csv"
KOL_IDX = ["arkusz", "poz", "id_obrazu", "typ", "wariant", "klasa_id", "wybor_auto"]
KOLORY = {"1": (230, 30, 30), "2": (0, 200, 230), "3": (255, 215, 0), "4": (225, 0, 225),
          "T": (40, 110, 255), "C": (255, 255, 255)}
P_KOL, P_WIER, D_KOL, D_WIER = 5, 7, 4, 5


def miniatura(sciezka, bok):
    with Image.open(sciezka) as im:
        W, H = im.size
        im.draft("RGB", (bok * 2, bok * 2))
        im = im.convert("RGB")
        im.thumbnail((bok, bok), Image.LANCZOS)
    return im, W, H


def wczytaj_maske(id_obrazu, nazwa):
    p = MASKI / (id_obrazu.replace(":", "_") + ".npz")
    if not p.exists() or not nazwa:
        return None
    with np.load(p) as z:
        return z[f"m{nazwa}"] if f"m{nazwa}" in z else None


def box_iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u else 0.0


def kafel_P(r, bok=170, bok_k=100):
    """Przegląd: oryginał + kadr wybrany + kontur maski | kadr w skali szarości."""
    im, W, H = miniatura(r["sciezka"], bok)
    s = im.size[0] / W
    a = np.asarray(im).copy()
    m = wczytaj_maske(r["id_obrazu"], str(r["wybor"]))
    if m is not None:
        mm = cv2.resize(m.astype(np.uint8), im.size, interpolation=cv2.INTER_NEAREST)
        kont, _ = cv2.findContours(mm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(a, kont, -1, (255, 230, 0), 1)
    box = K.box_z_str(r["box"])
    if box:
        kol = (0, 210, 0) if r["tryb"] == "Z" else (40, 110, 255)
        cv2.rectangle(a, (int(box[0] * s), int(box[1] * s)), (int(box[2] * s) - 1, int(box[3] * s) - 1), kol, 2)
        kad = K.wytnij_szary(r["sciezka"], box, bok_k).convert("RGB")
        kad = kad.resize((bok_k, bok_k), Image.LANCZOS)
    else:
        kad = Image.new("RGB", (bok_k, bok_k), (128, 128, 128))
    out = Image.new("RGB", (bok + bok_k + 8, bok + 20), "white")
    out.paste(Image.fromarray(a), (0, (bok - im.size[1]) // 2))
    out.paste(kad, (bok + 6, 0))
    return out


def kafel_D(r, bok=300):
    """Decyzja: oryginał na tle 300×300 ze wszystkimi kandydatami (prawie identyczne scalone)."""
    im, W, H = miniatura(r["sciezka"], bok)
    s = im.size[0] / W
    a = Image.new("RGB", (bok, bok), (45, 45, 45))
    ox, oy = (bok - im.size[0]) // 2, (bok - im.size[1]) // 2
    a.paste(im, (ox, oy))
    d = ImageDraw.Draw(a)
    fb = czcionka(15, True)
    grupy = []
    for n, b in K.boxy_kandydatow(r).items():
        for g in grupy:
            if box_iou(g[1], b) > 0.85:
                g[0].append(n)
                break
        else:
            grupy.append([[n], b])
    wyb = str(r["wybor"]) if str(r["wybor"]) not in ("", "nan") else ""
    zajete = []
    for nazwy, b in sorted(grupy, key=lambda g: -(g[1][2] - g[1][0])):  # najpierw duże
        kol = KOLORY[nazwy[0]]
        x0, y0, x1, y1 = [v * s for v in b]
        d.rectangle((ox + x0, oy + y0, ox + x1 - 1, oy + y1 - 1), outline=kol, width=4 if wyb in nazwy else 2)
        lab = "/".join(nazwy) + ("*" if wyb in nazwy else "")
        tx, ty = ox + x0 + 3, oy + y0 + 2
        while any(abs(tx - zx) < 34 and abs(ty - zy) < 18 for zx, zy in zajete):
            ty += 18
        zajete.append((tx, ty))
        d.rectangle((tx - 2, ty - 1, tx + 10 * len(lab) + 2, ty + 17), fill=(0, 0, 0))
        d.text((tx, ty), lab, fill=kol, font=fb)
    out = Image.new("RGB", (bok, bok + 36), "white")
    out.paste(a, (0, 0))
    return out


def rysuj_arkusz(zad):
    nazwa, typ, wiersze, tytul = zad
    f, ft, fr = czcionka(13), czcionka(15, True), czcionka(12)
    if typ == "P":
        kafle = [kafel_P(r) for r in wiersze]
        kol, wier = P_KOL, P_WIER
    else:
        kafle = [kafel_D(r) for r in wiersze]
        kol, wier = D_KOL, D_WIER
    kw, kh = kafle[0].size
    odst = 8
    gora = 46
    wier = (len(kafle) + kol - 1) // kol
    ark = Image.new("RGB", (kol * kw + (kol - 1) * odst, gora + wier * (kh + odst)), "white")
    d = ImageDraw.Draw(ark)
    t1, _, t2 = tytul.partition("   [")
    d.text((4, 3), t1, fill="black", font=ft)
    d.text((4, 23), "[" + t2 if t2 else "", fill=(70, 70, 70), font=f)
    for i, (k, r) in enumerate(zip(kafle, wiersze)):
        x = (i % kol) * (kw + odst)
        y = gora + (i // kol) * (kh + odst)
        ark.paste(k, (x, y))
        dd = ImageDraw.Draw(ark)
        isic = str(r["id_obrazu"]).split(":")[1].replace("ISIC_", "")
        if typ == "P":
            dd.text((x + 2, y + kh - 19), f"{i + 1:>2}  {isic}  {r['tryb']}", fill="black", font=f)
        else:
            wyb = str(r["wybor"]) if str(r["wybor"]) not in ("", "nan") else "-"
            dd.text((x + 2, y + kh - 35), f"{i + 1:>2}  {isic}  auto={wyb}{r['tryb'] or ''}", fill="black", font=f)
            dd.text((x + 2, y + kh - 18), str(r["powody"])[:46], fill=(190, 0, 0), font=fr)
    p = ARKUSZE / f"{nazwa}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    ark.save(p, optimize=True)
    return nazwa


def dane():
    a = czytaj_csv(QC / "kadry_auto.csv")
    a["wybor"] = a.wybor.apply(lambda v: "" if pd.isna(v) else str(int(float(v))))
    for c in ["box", "tryb", "powody", "kT_box", "kC_box"] + [f"k{n}_box" for n in "1234"] + [f"k{n}_tryb" for n in "1234"]:
        a[c] = a[c].fillna("").astype(str)
    w = czytaj_csv(DANE / "wejscie.csv")[["id_obrazu", "sciezka", "wariant", "klasa_id"]]
    return a.merge(w, on="id_obrazu")


def generuj(d, typ_wymuszony=None):
    idx = czytaj_csv(IDX) if IDX.exists() else pd.DataFrame(columns=KOL_IDX)
    juz = set(idx.id_obrazu) if typ_wymuszony is None else set()
    d = d[~d.id_obrazu.isin(juz)].sort_values(["wariant", "klasa_id", "id_obrazu"])
    zadania, nowe = [], []
    for (war, kl), g in d.groupby(["wariant", "klasa_id"], sort=False):
        for typ, gg in ([(typ_wymuszony, g)] if typ_wymuszony else [("P", g[g.pewny == 1]), ("D", g[g.pewny != 1])]):
            na = P_KOL * P_WIER if typ == "P" else D_KOL * D_WIER
            pref = f"{typ}_{war}_{int(kl)}_"
            istn = idx.arkusz[idx.arkusz.str.startswith(pref)].nunique() if len(idx) else 0
            for j in range(0, len(gg), na):
                cz = gg.iloc[j:j + na]
                nazwa = f"{pref}{istn + j // na + 1:03d}"
                opis = ("PRZEGLĄD – kadry pewne" if typ == "P" else
                        "DECYZJE – kadry niepewne" if typ == "D" else "PONOWNA OCENA")
                tytul = (f"{nazwa}   {WARIANTY[war]['wyj']} / {KLASA[int(kl)]['pl']}   {opis}   ({len(cz)})"
                         + ("   [1 czerw. 2 turk. 3 żółty 4 fiolet T nieb. C biały, * = auto]" if typ != "P" else
                            "   [ziel. = Z (zmiana + margines), nieb. = T (tekstura)]"))
                zadania.append((nazwa, typ, cz.to_dict("records"), tytul))
                nowe += [dict(arkusz=nazwa, poz=i + 1, id_obrazu=r.id_obrazu, typ=typ, wariant=war,
                              klasa_id=int(kl), wybor_auto=r.wybor) for i, r in enumerate(cz.itertuples())]
    if not zadania:
        print("brak nowych obrazów do arkuszy")
        return
    with ProcessPoolExecutor(min(61, liczba_procesow())) as ex:
        for n in ex.map(rysuj_arkusz, zadania):
            print("arkusz", n, flush=True)
    zapisz_csv(pd.concat([idx, pd.DataFrame(nowe)], ignore_index=True), IDX)
    print(f"arkuszy: {len(zadania)}, obrazów: {len(nowe)} → {ARKUSZE}")


def ponownie():
    wer = czytaj_decyzje(QC / "weryfikacja_kadrow.csv")
    ost = wer.drop_duplicates("id_obrazu", keep="last")
    ids = set(ost[ost.decyzja == "?"].id_obrazu)
    if IDX.exists():  # pomiń obrazy czekające już na nierozstrzygniętym arkuszu R
        idx = czytaj_csv(IDX)
        r_bez = set(idx[(idx.typ == "R") & ~idx.arkusz.isin(set(wer.arkusz))].id_obrazu)
        ids -= r_bez
    d = dane()
    generuj(d[d.id_obrazu.isin(ids)], "R")


def powieksz(nazwa, pozycje):
    idx = czytaj_csv(IDX)
    d = dane().set_index("id_obrazu")
    kafle = []
    for p in pozycje:
        ark, poz = p.split(":")
        i = idx[(idx.arkusz == ark) & (idx.poz == int(poz))].id_obrazu.iloc[0]
        r = d.loc[i].to_dict()
        r["id_obrazu"] = i
        k = kafel_D(r, 600)
        ImageDraw.Draw(k).text((4, 604), f"{p}  {i}  auto={r['wybor']}{r['tryb']}  {r['powody']}"[:90],
                               fill="black", font=czcionka(14))
        kafle.append(k)
    ark = Image.new("RGB", (2 * 606, ((len(kafle) + 1) // 2) * 642), "white")
    for j, k in enumerate(kafle):
        ark.paste(k, ((j % 2) * 606, (j // 2) * 642))
    out = ARKUSZE / "powiekszenia" / f"{nazwa}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    ark.save(out)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "ponownie":
        ponownie()
    elif len(sys.argv) > 2 and sys.argv[1] == "powieksz":
        powieksz(sys.argv[2], sys.argv[3:])
    else:
        generuj(dane())
