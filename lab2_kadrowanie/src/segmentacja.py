"""Segmentacja zmiany skórnej i wyznaczanie kwadratowego kadru (laboratorium 2) – biblioteka.

Parametry przekazywane z wspolne.py; tu tylko algorytmy (bez ścieżek).

Obraz roboczy: dłuższy bok DL = 512 px (maski i metryki), kadr wycinany z oryginału.
Kandydaci (maski):
  K1 – „ciemność”: Otsu na min(L*, B) (metoda z lab 1),
  K2 – „kolor”: ΔE (CIELAB) od wzorca skóry z pierścienia brzegowego, Otsu,
  K3 – GrabCut globalny inicjowany zgodą K1 i K2,
  K4 – „od środka”: wyrównanie oświetlenia, ΔE od mediany skóry, Otsu w oknie centralnym,
       komponenta najbliższa środka, GrabCut w oknie wokół niej (podstawowa dla zdjęć klinicznych).
Wybór automatyczny: kandydat o największym poparciu pozostałych (IoU), pewność wg zgodności,
kontrastu granicy i wielkości. Tryby kadru: Z – cała zmiana + margines; T – tekstura
(kwadrat wewnątrz zmiany, gdy zmiana dotyka krawędzi kadru lub nie mieści się w kwadracie).
"""
import cv2

cv2.setNumThreads(1)  # przetwarzanie równoległe procesami – bez nadsubskrypcji wątków
import numpy as np
from PIL import Image

DL = 512


# ------------------------------------------------------------------ wczytywanie
def wczytaj_maly(sciezka, dl=DL):
    """RGB zmniejszony do dl (dłuższy bok) + rozmiar oryginału (W, H)."""
    with Image.open(sciezka) as im:
        W, H = im.size
        im.draft("RGB", (dl * 2, dl * 2))
        im = im.convert("RGB")
        s = dl / max(im.size)
        if s < 1:
            im = im.resize((max(1, round(im.size[0] * s)), max(1, round(im.size[1] * s))), Image.LANCZOS)
        return np.ascontiguousarray(np.asarray(im)), (W, H)


# ------------------------------------------------------------------ przetwarzanie wstępne
def pole_widzenia(gray):
    """Wyklucza bardzo ciemne obszary połączone z brzegiem (czarna ramka, silna winieta)."""
    h, w = gray.shape
    ciemne = (cv2.GaussianBlur(gray, (0, 0), 3) < 28).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(ciemne, connectivity=8)
    pole = np.ones((h, w), bool)
    for i in range(1, n):
        x, y, ww, hh, a = st[i]
        if (x == 0 or y == 0 or x + ww >= w or y + hh >= h) and a > 0.003 * h * w:
            pole &= lab != i
    pole = cv2.morphologyEx(pole.astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)).astype(bool)
    if pole.mean() < 0.2:  # zabezpieczenie: bardzo ciemny obraz
        pole[:] = True
    return pole


def maska_wlosow(gray, pole):
    """Włosy (DullRazor-podobnie): black-hat + cienkie, wydłużone komponenty."""
    el = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
    bh = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, el)
    b = ((bh > 14) & pole).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    a = st[:, cv2.CC_STAT_AREA]
    dl = np.maximum(st[:, cv2.CC_STAT_WIDTH], st[:, cv2.CC_STAT_HEIGHT]).clip(1)
    dobre = (a >= 25) & (dl >= 22) & (a / dl <= 5.0)
    dobre[0] = False
    m = dobre[lab]
    return cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)


def usun_wlosy(rgb, wl):
    """Zastąpienie pikseli włosów interpolacją (inpainting) – tylko na potrzeby segmentacji."""
    if not wl.any():
        return rgb
    return cv2.inpaint(rgb, wl.astype(np.uint8), 5, cv2.INPAINT_TELEA)


# ------------------------------------------------------------------ narzędzia masek
def wypelnij(m):
    kont, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return cv2.drawContours(np.zeros(m.shape, np.uint8), kont, -1, 1, -1).astype(bool)


def wybierz_komponente(m, pole, zamkniecie=15):
    """Komponenta o największym pokryciu centralnej elipsy (półosie 30% kadru); fallback – największa."""
    h, w = m.shape
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (zamkniecie, zamkniecie)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return np.zeros((h, w), bool)
    yy, xx = np.ogrid[:h, :w]
    srodek = ((xx - w / 2) / (0.3 * w)) ** 2 + ((yy - h / 2) / (0.3 * h)) ** 2 <= 1
    pokr = np.bincount(lab[srodek].ravel(), minlength=n)[1:].astype(float)
    pola = st[1:, cv2.CC_STAT_AREA].astype(float)
    i = int(np.argmax(pokr)) if pokr.max() > 0 else int(np.argmax(pola))
    return wypelnij(lab == i + 1) & pole


def otsu(kan, maska):
    v = kan[maska]
    if v.size < 10:
        return 128.0
    thr, _ = cv2.threshold(v.reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return float(thr)


def pierscien(pole, szer=0.10):
    h, w = pole.shape
    k = max(3, int(min(h, w) * szer))
    wn = cv2.erode(pole.astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8),
                   borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    return pole & ~wn


def iou(a, b):
    u = np.count_nonzero(a | b)
    return float(np.count_nonzero(a & b) / u) if u else 0.0


def brzeg_pola(pole, grub=3):
    k = 2 * grub + 1
    return pole & ~cv2.erode(pole.astype(np.uint8), np.ones((k, k), np.uint8),
                             borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)


def dotyk_brzegu(m, pole):
    """Udział obwodu maski leżący na brzegu pola widzenia (pas 3 px).
    ~0 – zmiana w całości w kadrze; kilka–kilkadziesiąt % – zmiana ucięta krawędzią kadru."""
    if not m.any():
        return 0.0
    obw = m & ~cv2.erode(m.astype(np.uint8), np.ones((3, 3), np.uint8),
                         borderType=cv2.BORDER_CONSTANT, borderValue=0).astype(bool)
    b = brzeg_pola(pole)
    return float(np.count_nonzero(obw & b) / max(1, np.count_nonzero(obw)))


def lab_float(rgb, blur=2.0):
    lab = cv2.cvtColor(cv2.GaussianBlur(rgb, (0, 0), blur), cv2.COLOR_RGB2LAB).astype(np.float32)
    lab[:, :, 0] *= 100 / 255.0
    lab[:, :, 1:] -= 128
    return lab


def lab_skorygowany(rgb):
    """CIELAB z wyrównaniem oświetlenia L* (dzielenie przez tło: mediana na obrazie 32 px + rozmycie)."""
    lab = lab_float(rgb, 1.5)
    L = lab[:, :, 0]
    h, w = L.shape
    k = 32 / max(h, w)
    Ls = cv2.resize(L, (max(4, int(w * k)), max(4, int(h * k))), interpolation=cv2.INTER_AREA)
    Ls = cv2.medianBlur(np.clip(Ls * 2.55, 0, 255).astype(np.uint8), 9).astype(np.float32) / 2.55
    tlo = cv2.resize(Ls, (w, h), interpolation=cv2.INTER_CUBIC)
    tlo = cv2.GaussianBlur(tlo, (0, 0), max(h, w) * 0.06)
    out = lab.copy()
    out[:, :, 0] = L / np.maximum(tlo, 5) * float(np.median(L))
    return out


# ------------------------------------------------------------------ metody segmentacji
def seg_ciemnosc(rgb, pole):
    """K1: Otsu na min(L*, B) – zmiana ciemniejsza od skóry (jak w lab 1)."""
    L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[:, :, 0]
    kan = cv2.GaussianBlur(np.minimum(L, rgb[:, :, 2]), (0, 0), 3)
    return wybierz_komponente((kan < otsu(kan, pole)) & pole, pole)


def seg_kolor(rgb, pole, pomoc=None):
    """K2: odległość barwna ΔE76 od mediany skóry w pierścieniu brzegowym (bez okolicy maski pomocniczej)."""
    lab = lab_float(rgb)
    ring = pierscien(pole)
    if pomoc is not None and pomoc.any():
        r2 = ring & ~cv2.dilate(pomoc.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
        if np.count_nonzero(r2) > 0.3 * np.count_nonzero(ring):
            ring = r2
    if not ring.any():
        ring = pole
    ref = np.median(lab[ring], axis=0)
    d = np.sqrt(((lab - ref) ** 2).sum(axis=2))
    d8 = cv2.GaussianBlur(np.clip(d * 4, 0, 255).astype(np.uint8), (0, 0), 2)
    thr = max(otsu(d8, pole), 24.0)  # ΔE ≥ 6
    return wybierz_komponente((d8 > thr) & pole, pole)


def seg_grabcut(rgb, pole, m1, m2, it=4, dl=256):
    """K3: GrabCut (modele GMM barwy + gładkość granicy) inicjowany zgodą K1 i K2, na obrazie 256 px."""
    h, w = pole.shape
    s = dl / max(h, w)
    sw, sh = max(8, int(round(w * s))), max(8, int(round(h * s)))
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA)

    def rs(m):
        return cv2.resize(m.astype(np.uint8), (sw, sh), interpolation=cv2.INTER_NEAREST).astype(bool)

    p, a, b = rs(pole), rs(m1), rs(m2)
    mask = np.full((sh, sw), cv2.GC_PR_BGD, np.uint8)
    if (a | b).any():
        mask[a | b] = cv2.GC_PR_FGD
        if np.count_nonzero(a & b) > 50:
            mask[cv2.erode((a & b).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)] = cv2.GC_FGD
    else:
        yy, xx = np.ogrid[:sh, :sw]
        mask[(((xx - sw / 2) / (0.2 * sw)) ** 2 + ((yy - sh / 2) / (0.2 * sh)) ** 2 <= 1)] = cv2.GC_PR_FGD
    mask[~p] = cv2.GC_BGD
    fg = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD))
    if fg.sum() < 20 or (~fg).sum() < 20:
        return m1 | m2
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(small, mask, None, bgd, fgd, it, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return m1 | m2
    m = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST).astype(bool)
    return wybierz_komponente(m & pole, pole)


def seg_od_srodka(rgb, pole, okno=0.62):
    """K4: ΔE od mediany skóry po wyrównaniu oświetlenia, Otsu w oknie centralnym (62% boków),
    komponenta najbliższa środka kadru, GrabCut w oknie ~2,2× wokół niej."""
    h, w = pole.shape
    lab = lab_skorygowany(rgb)
    ref = np.median(lab[pole], axis=0)
    d = np.sqrt(((lab - ref) ** 2).sum(axis=2))
    d8 = cv2.GaussianBlur(np.clip(d * 6, 0, 255).astype(np.uint8), (0, 0), 1.5)
    y0, y1 = int(h * (1 - okno) / 2), int(h * (1 + okno) / 2)
    x0, x1 = int(w * (1 - okno) / 2), int(w * (1 + okno) / 2)
    win = np.zeros_like(pole)
    win[y0:y1, x0:x1] = True
    thr = max(otsu(d8, win & pole), 30.0)  # ΔE ≥ 5
    m = ((d8 > thr) & pole).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
    n, labm, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return np.zeros_like(pole)
    yy, xx = np.mgrid[:h, :w]
    odl = np.hypot(xx - w / 2, yy - h / 2)
    best, bd = None, 1e9
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 30:
            continue
        dmin = float(odl[labm == i].min())
        if dmin < bd:
            bd, best = dmin, i
    if best is None or bd > 0.25 * min(h, w):
        return np.zeros_like(pole)
    seed = labm == best
    ys, xs = np.nonzero(seed)
    bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
    sx, sy = (bx1 - bx0 + 1) * 0.6 + 8, (by1 - by0 + 1) * 0.6 + 8
    X0, X1 = int(max(0, bx0 - sx)), int(min(w, bx1 + sx + 1))
    Y0, Y1 = int(max(0, by0 - sy)), int(min(h, by1 + sy + 1))
    # GrabCut tylko w oknie (+ pas 6 px tła pewnego); duże okna zmniejszane do 256 px
    P = 6
    WX0, WX1, WY0, WY1 = max(0, X0 - P), min(w, X1 + P), max(0, Y0 - P), min(h, Y1 + P)
    sub = np.ascontiguousarray(rgb[WY0:WY1, WX0:WX1])
    gm = np.full(sub.shape[:2], cv2.GC_BGD, np.uint8)
    gm[Y0 - WY0:Y1 - WY0, X0 - WX0:X1 - WX0] = cv2.GC_PR_BGD
    sd = seed[WY0:WY1, WX0:WX1]
    gm[sd] = cv2.GC_PR_FGD
    gm[cv2.erode(sd.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)] = cv2.GC_FGD
    gm[~pole[WY0:WY1, WX0:WX1]] = cv2.GC_BGD
    sh, sw = gm.shape
    k = min(1.0, 256 / max(sh, sw))
    if k < 1:
        sub = cv2.resize(sub, (max(8, int(sw * k)), max(8, int(sh * k))), interpolation=cv2.INTER_AREA)
        gm = cv2.resize(gm, (sub.shape[1], sub.shape[0]), interpolation=cv2.INTER_NEAREST)
    if (gm == cv2.GC_PR_BGD).sum() < 20 or not np.isin(gm, (cv2.GC_FGD, cv2.GC_PR_FGD)).any():
        return wypelnij(seed)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(sub, gm, None, bgd, fgd, 4, cv2.GC_INIT_WITH_MASK)
        mw = np.isin(gm, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
        if k < 1:
            mw = cv2.resize(mw, (sw, sh), interpolation=cv2.INTER_NEAREST)
        mm = np.zeros((h, w), np.uint8)
        mm[WY0:WY1, WX0:WX1] = mw
    except cv2.error:
        mm = seed.astype(np.uint8)
    mm = cv2.morphologyEx(mm, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n2, l2, _, _ = cv2.connectedComponentsWithStats(mm, connectivity=8)
    if n2 <= 1:
        return wypelnij(seed)
    pk = np.bincount(l2[seed].ravel(), minlength=n2)[1:]
    return wypelnij(l2 == 1 + int(np.argmax(pk))) & pole


# ------------------------------------------------------------------ metryki maski
def kontrast_granicy(lab, m, pole):
    """ΔE76 między średnim kolorem pasa wewnątrz i pasa na zewnątrz granicy maski
    (szerokość pasa ~6% wymiaru zmiany, min. 3 px). Mała wartość = granica rozmyta/niepewna."""
    if m.sum() < 30:
        return 0.0
    ys, xs = np.nonzero(m)
    r = int(max(3, 0.06 * max(xs.max() - xs.min(), ys.max() - ys.min())))
    k = np.ones((2 * r + 1, 2 * r + 1), np.uint8)
    wew = m & ~cv2.erode(m.astype(np.uint8), k).astype(bool)
    zew = cv2.dilate(m.astype(np.uint8), k).astype(bool) & ~m & pole
    if wew.sum() < 10 or zew.sum() < 10:
        return 0.0
    return float(np.sqrt(((lab[wew].mean(axis=0) - lab[zew].mean(axis=0)) ** 2).sum()))


def zwartosc(m):
    """Zwartość 4πA/P² (1 = koło); bardzo mała wartość = maska postrzępiona (wyciek)."""
    kont, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not kont:
        return 0.0
    c = max(kont, key=cv2.contourArea)
    P = cv2.arcLength(c, True)
    return float(4 * np.pi * cv2.contourArea(c) / P ** 2) if P > 0 else 0.0


# ------------------------------------------------------------------ kadr
def kwadrat_w_masce(m, min_pokrycie=0.97):
    """Największy osiowy kwadrat o pokryciu maską ≥ min_pokrycie (obraz całkowy + szukanie binarne).
    Spośród równych wybiera położenie najbliższe środka masy maski. Zwraca (x, y, bok) lub None."""
    h, w = m.shape
    if not m.any():
        return None
    ii = cv2.integral(m.astype(np.uint8)).astype(np.int64)
    my, mx = np.nonzero(m)
    cy, cx = my.mean(), mx.mean()
    best, lo, hi = None, 4, min(h, w)
    while lo <= hi:
        s = (lo + hi) // 2
        S = ii[s:, s:] - ii[:-s, s:] - ii[s:, :-s] + ii[:-s, :-s]
        ok = S >= min_pokrycie * s * s
        if ok.any():
            ys, xs = np.nonzero(ok)
            k = int(np.argmin((ys + s / 2 - cy) ** 2 + (xs + s / 2 - cx) ** 2))
            best = (int(xs[k]), int(ys[k]), s)
            lo = s + 1
        else:
            hi = s - 1
    return best


def wyznacz_kadr(m, pole, W, H, margines=0.10, min_bok=64, prog_dotyku=0.04, pokrycie_t=0.97):
    """Kwadratowy kadr w pikselach oryginału: (x0, y0, x1, y1), tryb 'Z' lub 'T', słownik metryk.
    Z: cała zmiana + margines (bok = dłuższy bok bbox × (1 + 2·margines), min. min_bok),
       przesunięty tak, by mieścił się w obrazie; gdy nie mieści się – największy możliwy kwadrat
       zawierający bbox (zmniejszony margines).
    T: zmiana dotyka krawędzi pola widzenia albo jest większa niż krótszy bok obrazu –
       największy kwadrat wewnątrz maski (pokrycie ≥ 97%)."""
    h, w = m.shape
    s = W / w
    if not m.any():
        return None, None, {}
    ys, xs = np.nonzero(m)
    bx0, bx1 = xs.min() * s, (xs.max() + 1) * s
    by0, by1 = ys.min() * s, (ys.max() + 1) * s
    bw, bh = bx1 - bx0, by1 - by0
    dot = dotyk_brzegu(m, pole)
    met = dict(bbox_w=round(bw), bbox_h=round(bh), dotyk=round(dot, 4))
    if dot <= prog_dotyku and max(bw, bh) <= min(W, H):
        bok = max(max(bw, bh) * (1 + 2 * margines), min_bok)
        bok = min(bok, min(W, H))
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        x0 = int(round(np.clip(cx - bok / 2, 0, W - bok)))
        y0 = int(round(np.clip(cy - bok / 2, 0, H - bok)))
        b = int(round(bok))
        b = min(b, W - x0, H - y0)
        met["margines_rzecz"] = round((b - max(bw, bh)) / 2 / max(bw, bh), 3)
        return (x0, y0, x0 + b, y0 + b), "Z", met
    k = kwadrat_w_masce(m, pokrycie_t)
    if k is None:
        return None, None, met
    x, y, b = k
    x0, y0 = int(round(x * s)), int(round(y * s))
    bb = int(round(b * s))
    bb = min(bb, W - x0, H - y0)
    met["margines_rzecz"] = 0.0
    return (x0, y0, x0 + bb, y0 + bb), "T", met


def kadr_centralny(W, H, frakcja=0.6):
    """Kandydat awaryjny C: kwadrat w środku obrazu (bok = 60% krótszego boku) – tylko do ręcznego wyboru
    przy rozległej zmianie wypełniającej kadr, gdy maski zawiodły."""
    b = int(min(W, H) * frakcja)
    x0, y0 = (W - b) // 2, (H - b) // 2
    return (x0, y0, x0 + b, y0 + b)
