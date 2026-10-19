"""Etap 5: automatyczne metryki jakości (ZADANIE p. 6.2) dla wszystkich pobranych kandydatów.

Obliczenia na kopii zmniejszonej do 512 px (dłuższy bok). Wynik: qc/metryki_<wariant>.csv
(A, B1, B2) oraz wspólny cache qc/metryki_cache.csv (ponowne uruchomienie liczy tylko nowe pliki).
"""
from multiprocessing import Pool

import cv2
import imagehash
import numpy as np
import pandas as pd
from PIL import Image
from skimage.measure import label, regionprops
from skimage.morphology import skeletonize

from wspolne import CACHE, QC, SUROWE

DL = 512
PROG_BLACKHAT = 12


def rogi(gray):
    """Średnie jasności 4 narożnych kwadratów (8% boku)."""
    h, w = gray.shape
    k = max(4, int(min(h, w) * 0.08))
    return [gray[:k, :k].mean(), gray[:k, -k:].mean(), gray[-k:, :k].mean(), gray[-k:, -k:].mean()]


def ma_ramke(gray):
    h, w = gray.shape
    k = max(4, int(min(h, w) * 0.08))
    rogi = [gray[:k, :k], gray[:k, -k:], gray[-k:, :k], gray[-k:, -k:]]
    return sum(r.mean() < 35 for r in rogi) >= 3


def wczytaj(sciezka):
    """Zwraca obraz RGB zmniejszony do 512 px oraz pHash liczony na pełnym obrazie."""
    with Image.open(sciezka) as im:
        im.draft("RGB", (DL * 2, DL * 2))  # szybkie dekodowanie JPEG w zmniejszeniu
        im = im.convert("RGB")
        ph = str(imagehash.phash(im))
        s = DL / max(im.size)
        if s < 1:
            im = im.resize((round(im.size[0] * s), round(im.size[1] * s)), Image.LANCZOS)
        return np.asarray(im), ph


def pole_widzenia(gray, ramka):
    """Maska pola widzenia: przy ramce – jasny obszar wewnątrz czarnego koła."""
    if not ramka:
        return np.ones_like(gray, bool)
    m = (cv2.GaussianBlur(gray, (9, 9), 0) > 35).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    if n <= 1:
        return np.ones_like(gray, bool)
    return lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])


def wlosy(gray, pole):
    """Maska włosów: black-hat + tylko wydłużone komponenty (odróżnia włosy od siatki barwnikowej)."""
    el = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    bh = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, el)
    bin_ = (bh > PROG_BLACKHAT) & pole
    lab = label(bin_, connectivity=2)
    szkielet = np.bincount(lab[skeletonize(bin_)].ravel(), minlength=lab.max() + 1)
    dobre = np.zeros(lab.max() + 1, bool)
    for r in regionprops(lab):
        if r.area < 30:
            continue
        dl = r.axis_major_length
        kr = max(r.axis_minor_length, 1.0)
        sz = max(szkielet[r.label], 1)
        # włos: długi i wydłużony (stosunek osi ≥ 5) albo cienki i gładki (szkielet niewiele dłuższy
        # niż rozpiętość – łagodnie zakrzywiony włos); fragmenty siatki barwnikowej są kręte
        cienki = r.area / sz <= 5 and sz / dl <= 1.6
        if dl >= 40 and (dl / kr >= 5 or cienki):
            dobre[r.label] = True
    dobre[0] = False
    return dobre[lab]


def segmentuj(rgb, pole, plaskie_pole=False):
    """Otsu na rozmytym kanale niebieskim / L*, morfologia, komponenta najbliższa środka.

    plaskie_pole=True: przed progowaniem kanał dzielony przez silnie rozmyte tło (korekcja winiety),
    co ogranicza „wyciekanie” maski w ciemne narożniki."""
    lab_ = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    kan = np.minimum(lab_[:, :, 0], rgb[:, :, 2])
    kan = cv2.GaussianBlur(kan, (0, 0), 5)
    if plaskie_pole:
        tlo = cv2.GaussianBlur(kan.astype(np.float32), (0, 0), max(kan.shape) / 4)
        kan = np.clip(kan / np.maximum(tlo, 1) * 128, 0, 255).astype(np.uint8)
    wart = kan[pole]
    thr, _ = cv2.threshold(wart.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = ((kan < thr) & pole).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, labm, st, cen = cv2.connectedComponentsWithStats(m)
    h, w = m.shape
    if n <= 1:
        return np.zeros_like(m, bool), 0.0
    pola = st[1:, cv2.CC_STAT_AREA].astype(float)
    # komponenta o największym pokryciu centralnej elipsy (półosie 30% wymiarów kadru);
    # centroid nie wystarcza – pierścień winiety ma środek w środku kadru
    yy, xx = np.ogrid[:h, :w]
    srodek = ((xx - w / 2) / (0.3 * w)) ** 2 + ((yy - h / 2) / (0.3 * h)) ** 2 <= 1
    pokrycie = np.bincount(labm[srodek].ravel(), minlength=n)[1:].astype(float)
    if pokrycie.max() > 0:
        i = int(np.argmax(pokrycie))
    else:
        i = int(np.argmax(pola))
    maska = labm == i + 1
    # wypełnienie dziur
    kont, _ = cv2.findContours(maska.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    maska = cv2.drawContours(np.zeros_like(m), kont, -1, 1, -1).astype(bool) & pole
    # kontrast zmiana–tło (do oznaczania niepewnej segmentacji)
    tlo = pole & ~maska
    kontrast = float(kan[tlo].mean() - kan[maska].mean()) if tlo.any() and maska.any() else 0.0
    return maska, kontrast


def ksztalt(maska, pole, ramka):
    """Przesunięcie środka maski (norm. do przekątnej) i udział brzegu kadru/pola widzenia pokryty maską."""
    h, w = maska.shape
    if not maska.any():
        return 1.0, 0.0
    ys, xs = np.nonzero(maska)
    przes = float(np.hypot(xs.mean() - w / 2, ys.mean() - h / 2) / np.hypot(w, h))
    brzeg = np.zeros_like(pole)
    brzeg[:3, :] = brzeg[-3:, :] = brzeg[:, :3] = brzeg[:, -3:] = True
    if ramka:
        brzeg |= pole & ~cv2.erode(pole.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
    return przes, float((maska & brzeg).sum() / max(1, brzeg.sum()))


def metryki(isic_id, sciezka=None):
    try:
        rgb, ph = wczytaj(sciezka or CACHE / f"{isic_id}.jpg")
    except Exception as e:
        return dict(isic_id=isic_id, blad=str(e))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    ramka = bool(ma_ramke(gray))
    pole = pole_widzenia(gray, ramka)
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[:, :, 0][pole]
    ostrosc = float(cv2.Laplacian(gray, cv2.CV_64F)[pole].var())

    wl = wlosy(gray, pole)
    maska, kontrast = segmentuj(rgb, pole)
    otoczenie = cv2.dilate(maska.astype(np.uint8), np.ones((31, 31), np.uint8)).astype(bool) & pole

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    fiolet = (H >= 110) & (H <= 165) & (S > 80) & (V > 50) & pole
    naklejka = (((H >= 35) & (H <= 85) & (S > 100) & (V > 100))
                | ((H >= 20) & (H < 35) & (S > 150) & (V > 150))) & pole

    pp = pole.sum()
    pm = maska.sum()
    maska_ff, kontrast_ff = segmentuj(rgb, pole, plaskie_pole=True)
    przes_ff, brzeg_ff = ksztalt(maska_ff, pole, ramka)
    if pm:
        ys, xs = np.nonzero(maska)
        cx, cy = xs.mean(), ys.mean()
        przes = float(np.hypot(cx - w / 2, cy - h / 2) / np.hypot(w, h))
        # dotykanie krawędzi kadru lub brzegu pola widzenia
        brzeg = np.zeros_like(pole)
        brzeg[:3, :] = brzeg[-3:, :] = brzeg[:, :3] = brzeg[:, -3:] = True
        if ramka:
            brzeg |= pole & ~cv2.erode(pole.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        dot = float((maska & brzeg).sum() / max(1, brzeg.sum()))
        dotyka = bool((maska & brzeg).sum() > 5)
    else:
        przes, dot, dotyka = 1.0, 0.0, True
    return dict(
        isic_id=isic_id, phash=ph, szer_512=w, wys_512=h,
        ostrosc=round(ostrosc, 2),
        jasnosc_L=round(float(L.mean()), 2),
        przeswietlenie=round(float((L >= 250).mean()), 4),
        niedoswietlenie=round(float((L <= 10).mean()), 4),
        ramka=int(ramka), rogi_min=round(float(np.sort(rogi(gray))[1]), 1), pole_widzenia=round(float(pp / (h * w)), 4),
        wlosy_kadr=round(float(wl.sum() / pp), 4),
        wlosy_zmiana=round(float((wl & otoczenie).sum() / max(1, otoczenie.sum())), 4),
        znaczniki_fiolet=round(float(fiolet.sum() / pp), 5),
        znaczniki_naklejka=round(float(naklejka.sum() / pp), 5),
        wielkosc=round(float(pm / pp), 4), przesuniecie=round(przes, 4),
        dotyka_krawedzi=int(dotyka), udzial_brzegu=round(dot, 4),
        kontrast_seg=round(kontrast, 2),
        wielkosc_ff=round(float(maska_ff.sum() / pp), 4), przesuniecie_ff=round(przes_ff, 4),
        udzial_brzegu_ff=round(brzeg_ff, 4), kontrast_seg_ff=round(kontrast_ff, 2),
    )


def main():
    lista = pd.read_csv(SUROWE / "do_pobrania.csv", low_memory=False)
    pobrane = pd.read_csv(SUROWE / "pobrane.csv")
    ok = set(pobrane[pobrane.ok].isic_id)
    plik_cache = QC / "metryki_cache.csv"
    cache = pd.read_csv(plik_cache) if plik_cache.exists() else pd.DataFrame(columns=["isic_id"])
    if "udzial_brzegu_ff" not in cache.columns:  # nowa wersja metryk → przeliczenie całości
        cache = pd.DataFrame(columns=["isic_id"])
    nowe = sorted(ok - set(cache.isic_id))
    print("do obliczenia:", len(nowe))
    if nowe:
        with Pool(8) as p:
            wyn = p.map(metryki, nowe, chunksize=32)
        cache = pd.concat([cache, pd.DataFrame(wyn)], ignore_index=True)
        cache.to_csv(plik_cache, index=False)
    sha = pobrane[["isic_id", "sha256"]]
    for wariant, d in lista.groupby("wariant_pobrania"):
        d = d.drop_duplicates("isic_id").merge(cache, on="isic_id").merge(sha, on="isic_id")
        d.to_csv(QC / f"metryki_{wariant}.csv", index=False)
        print(wariant, len(d))


if __name__ == "__main__":
    main()
