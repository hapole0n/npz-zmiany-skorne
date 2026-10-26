"""Analiza pojedynczego obrazu: maski kandydatów K1–K4, kadry, wybór automatyczny, pewność;
wycinanie kadru z oryginału i konwersja do skali szarości 8 bit."""
import cv2
import numpy as np
from PIL import Image

import segmentacja as S
import wspolne as W_

KOLEJNOSC = ["3", "4", "1", "2"]          # preferencja przy remisie wsparcia
MIN_POLE, MAX_POLE = 0.002, 0.92          # dopuszczalny udział maski w polu widzenia


def _box_str(b):
    return ",".join(str(int(v)) for v in b) if b else ""


def box_z_str(s):
    return tuple(int(v) for v in str(s).split(",")) if isinstance(s, str) and s.count(",") == 3 else None


def analizuj(sciezka, kliniczny=False):
    """Zwraca (rekord, maski) – maski na obrazie roboczym (dłuższy bok DL)."""
    rgb0, (W, H) = S.wczytaj_maly(sciezka, W_.DL)
    gray = cv2.cvtColor(rgb0, cv2.COLOR_RGB2GRAY)
    pole = S.pole_widzenia(gray)
    wl = S.maska_wlosow(gray, pole)
    rgb = S.usun_wlosy(rgb0, wl)
    m1 = S.seg_ciemnosc(rgb, pole)
    m2 = S.seg_kolor(rgb, pole, m1)
    m3 = S.seg_grabcut(rgb, pole, m1, m2)
    m4 = S.seg_od_srodka(rgb, pole)
    maski = {"1": m1, "2": m2, "3": m3, "4": m4}
    pp = max(1, int(np.count_nonzero(pole)))
    lab = S.lab_skorygowany(rgb) if kliniczny else S.lab_float(rgb)
    skala = W / rgb0.shape[1]

    info = {}
    for n, m in maski.items():
        a = np.count_nonzero(m) / pp
        if m.any():
            box, tryb, met = S.wyznacz_kadr(m, pole, W, H, W_.MARGINES, W_.MIN_BOK, W_.PROG_DOTYKU, W_.POKRYCIE_T)
        else:
            box, tryb, met = None, None, {}
        # maska mała i przyklejona do krawędzi kadru = zwykle odblask lampy dermatoskopu / róg winiety
        artefakt_brzegu = a < 0.02 and met.get("dotyk", 0) > W_.PROG_DOTYKU
        info[n] = dict(pole=a, box=box, tryb=tryb, met=met,
                       wazna=bool(MIN_POLE <= a <= MAX_POLE and box and not artefakt_brzegu))
    I = {}
    for a in maski:
        for b in maski:
            if a < b:
                I[a + b] = S.iou(maski[a], maski[b])

    def iou_(a, b):
        return 1.0 if a == b else I[min(a, b) + max(a, b)]

    wazne = [n for n in KOLEJNOSC if info[n]["wazna"]]
    if kliniczny and info["4"]["wazna"]:
        wyb = "4"
    elif wazne:
        wsp = {n: sum(iou_(n, j) for j in wazne if j != n) for n in wazne}
        wyb = max(wazne, key=lambda n: (round(wsp[n], 2), -KOLEJNOSC.index(n)))
    else:
        wyb = ""

    rec = dict(W=W, H=H, kliniczny=int(kliniczny), wlosy_obraz=round(float(wl.mean()), 4),
               pole_widzenia=round(pp / pole.size, 4))
    for n in maski:
        rec[f"k{n}_pole"] = round(info[n]["pole"], 4)
        rec[f"k{n}_box"] = _box_str(info[n]["box"])
        rec[f"k{n}_tryb"] = info[n]["tryb"] or ""
    for k, v in I.items():
        rec[f"iou_{k}"] = round(v, 3)
    # kandydaci dodatkowi: T (kwadrat tekstury w masce wybranej) i C (centralny)
    if wyb:
        k = S.kwadrat_w_masce(maski[wyb], W_.POKRYCIE_T)
        rec["kT_box"] = _box_str(tuple(int(round(v * skala)) for v in (k[0], k[1], k[0] + k[2], k[1] + k[2]))) if k else ""
    else:
        rec["kT_box"] = ""
    rec["kC_box"] = _box_str(S.kadr_centralny(W, H, W_.CENTRAL_FRAKCJA))

    powody = []
    if not wyb:
        rec.update(wybor="", box="", tryb="", zgodnosc=0.0, kontrast=0.0, zwartosc=0.0, dotyk=0.0,
                   bbox_w=0, bbox_h=0, margines_rzecz=0.0, kadr_ciemne=0.0, kadr_fiolet=0.0, kadr_wlosy=0.0,
                   pewny=0, powody="brak poprawnej maski")
        return rec, maski, pole
    m, inf = maski[wyb], info[wyb]
    zg = max([iou_(wyb, j) for j in maski if j != wyb and info[j]["wazna"]] or [0.0])
    kon = S.kontrast_granicy(lab, m, pole)
    zw = S.zwartosc(m)
    rec.update(wybor=wyb, box=_box_str(inf["box"]), tryb=inf["tryb"], zgodnosc=round(zg, 3),
               kontrast=round(kon, 2), zwartosc=round(zw, 3), dotyk=inf["met"].get("dotyk", 0.0),
               bbox_w=inf["met"].get("bbox_w", 0), bbox_h=inf["met"].get("bbox_h", 0),
               margines_rzecz=inf["met"].get("margines_rzecz", 0.0))
    if not kliniczny and zg < W_.PROG_ZGODNOSCI:
        powody.append("metody niezgodne")
    if kliniczny and inf["pole"] > 0.35:
        powody.append("maska zbyt duża (zdjęcie kliniczne)")
    if kon < W_.PROG_KONTRASTU:
        powody.append("granica o niskim kontraście")
    if zw < 0.15:
        powody.append("maska postrzępiona")
    if max(rec["bbox_w"], rec["bbox_h"]) < W_.MIN_ZMIANA_PX:
        powody.append("zmiana bardzo mała")
    x0, y0, x1, y1 = inf["box"]
    if inf["tryb"] == "T" and (x1 - x0) < max(W_.MIN_BOK, 0.25 * min(W, H)):
        powody.append("mały kwadrat tekstury")
    elif inf["tryb"] == "T" and (x1 - x0) < 0.35 * max(rec["bbox_w"], rec["bbox_h"], 1):
        powody.append("kwadrat tekstury mały względem zmiany")
    # metryki obszaru kadru (obraz roboczy); ciemne piksele liczone poza zmianą (winieta/ramka)
    a0, b0, a1, b1 = [int(round(v / skala)) for v in inf["box"]]
    g = gray[b0:b1, a0:a1]
    if g.size:
        poza = ~cv2.dilate(m.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)[b0:b1, a0:a1]
        hsv = cv2.cvtColor(rgb0[b0:b1, a0:a1], cv2.COLOR_RGB2HSV)
        fiolet = (hsv[..., 0] >= 110) & (hsv[..., 0] <= 165) & (hsv[..., 1] > 80) & (hsv[..., 2] > 50)
        rec["kadr_ciemne"] = round(float(((g < 25) & poza).mean()), 4)
        rec["kadr_fiolet"] = round(float(fiolet.mean()), 5)
        rec["kadr_wlosy"] = round(float(wl[b0:b1, a0:a1].mean()), 4)
    else:
        rec.update(kadr_ciemne=0.0, kadr_fiolet=0.0, kadr_wlosy=0.0)
    if rec["kadr_ciemne"] > 0.02:
        powody.append("ciemne piksele w kadrze (winieta/ramka)")
    # kadr_fiolet – tylko informacyjnie: fioletowo-różowe zabarwienie zdjęć dermoskopii spolaryzowanej (MILK)
    # dawało fałszywe „markery”; markery i znaczniki ocenia weryfikacja wizualna (kod M)
    rec["pewny"] = int(not powody)
    rec["powody"] = "; ".join(powody)
    return rec, maski, pole


def boxy_kandydatow(rec):
    """Słownik kandydat → (x0, y0, x1, y1) w px oryginału (tylko istniejące)."""
    out = {}
    for n in W_.KANDYDACI:
        b = box_z_str(rec.get(f"k{n}_box", ""))
        if b and b[2] > b[0] and b[3] > b[1]:
            out[n] = b
    return out


def tryb_kandydata(rec, n):
    if n in ("T", "C"):
        return n
    return rec.get(f"k{n}_tryb", "") or ""


def wytnij_szary(sciezka, box, maks_bok=W_.MAKS_BOK):
    """Kadr (x0, y0, x1, y1) z oryginału → obraz PIL w trybie „L” (8 bit, ITU-R BT.601:
    L = 0,299 R + 0,587 G + 0,114 B); kadr o boku > maks_bok zmniejszany do maks_bok (LANCZOS).
    Dla dużych JPEG dekodowanie w zmniejszeniu DCT (draft) – bok po dekodowaniu nadal ≥ maks_bok."""
    x0, y0, x1, y1 = box
    bok = x1 - x0
    with Image.open(sciezka) as im:
        W, H = im.size
        if maks_bok and bok > 2 * maks_bok:
            r = maks_bok / bok
            im.draft("RGB", (int(W * r) + 1, int(H * r) + 1))
        sx, sy = im.size[0] / W, im.size[1] / H
        im = im.convert("RGB")
        c = im.crop((int(round(x0 * sx)), int(round(y0 * sy)), int(round(x1 * sx)), int(round(y1 * sy))))
    c = c.convert("L")
    if c.size[0] != c.size[1]:  # zabezpieczenie przed różnicą zaokrągleń
        b = min(c.size)
        c = c.crop((0, 0, b, b))
    if maks_bok and c.size[0] > maks_bok:
        c = c.resize((maks_bok, maks_bok), Image.LANCZOS)
    return c
