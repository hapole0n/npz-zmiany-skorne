"""Etap 8: statystyki i rysunki do sprawozdania → sprawozdanie/rysunki/*.png, sprawozdanie/dane.json.

Wszystkie liczby w sprawozdaniu mają pochodzić z dane.json (albo bezpośrednio z legend/odrzuceń zbiorów).
Rysunki: schemat.png, kandydaci.png, tryby.png, konwersja.png, przyklady_klas.png, pary_B.png,
lejek.png, rozmiary.png (styl jak w lab 1: Times New Roman, paleta Paul Tol „bright”, 300 dpi).
"""
import json
import warnings

import cv2
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch
from PIL import Image

import segmentacja as S
import wspolne as W_
from wspolne import (DANE, KLASA, KODY, MASKI, QC, SEED, SPRAW, WARIANTY, ZBIORY, czytaj_csv, czytaj_decyzje,
                     zapisz_txt)

matplotlib.use("Agg")
warnings.filterwarnings("ignore", message="findfont")
import logging  # noqa: E402
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
plt.rcParams.update({
    "font.family": ["Times New Roman", "Liberation Serif", "DejaVu Serif"], "font.size": 10,
    "axes.titleweight": "bold", "axes.titlesize": 11, "axes.edgecolor": "black", "axes.linewidth": 0.6,
    "figure.facecolor": "white", "savefig.dpi": 300,
})
TOL = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"]
KOL_K = {"1": "#EE6677", "2": "#66CCEE", "3": "#CCBB44", "4": "#AA3377"}
RYS = SPRAW / "rysunki"
KROTKO = {0: "Znamię", 1: "Brodawka łoj.", 2: "Czerniak", 3: "SCC", 4: "BCC", 5: "Lentigo"}
rng = np.random.default_rng(SEED)


def zapisz(fig, nazwa):
    RYS.mkdir(parents=True, exist_ok=True)
    fig.savefig(RYS / nazwa, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def wczytaj():
    wej = czytaj_csv(DANE / "wejscie.csv")
    wej = wej[wej.istnieje == True]  # noqa: E712
    auto = czytaj_csv(QC / "kadry_auto.csv")
    auto["wybor"] = auto.wybor.apply(lambda v: "" if pd.isna(v) else str(int(float(v))))
    for c in ["box", "tryb", "powody", "kT_box", "kC_box"] + [f"k{n}_box" for n in "1234"] + [f"k{n}_tryb" for n in "1234"]:
        auto[c] = auto[c].fillna("").astype(str)
    wer = czytaj_decyzje(QC / "weryfikacja_kadrow.csv")
    leg = {}
    for kod in ["A", "L", "B1"]:
        p = ZBIORY / WARIANTY[kod]["wyj"] / "legenda.csv"
        if p.exists():
            leg[kod if kod != "B1" else "B"] = czytaj_csv(p, dtype={"kandydat": str, "wybor_auto": str})
    odrz = {}
    for kod in ["A", "L", "B1"]:
        p = ZBIORY / WARIANTY[kod]["wyj"] / "odrzucone.csv"
        if p.exists() and p.stat().st_size > 5:
            odrz[kod if kod != "B1" else "B"] = czytaj_csv(p, dtype={"kody": str})
    return wej, auto, wer, leg, odrz


def maski(id_obrazu):
    with np.load(MASKI / (id_obrazu.replace(":", "_") + ".npz")) as z:
        return {k[1:]: z[k] for k in z.files if k.startswith("m")}, z["pole"]


def rgb_male(sciezka, dl=512):
    return S.wczytaj_maly(sciezka, dl)


# ---------------------------------------------------------------- rysunki
def rys_schemat():
    kroki = [("Obraz z lab 1\n(RGB, JPEG)", TOL[6]), ("Obraz roboczy 512 px\nusunięcie włosów", TOL[4]),
             ("Segmentacja: 4 metody\nK1 K2 K3 K4", TOL[0]), ("Wybór maski\n+ ocena pewności", TOL[0]),
             ("Kadr kwadratowy\nZ: zmiana + 10%\nT: tekstura", TOL[2]),
             ("Weryfikacja wizualna\nkadrów niepewnych", TOL[3]),
             ("Wycięcie z oryginału\nskala szarości 8 bit", TOL[1]), ("PNG <k>_<NNNN>_crop\n+ legenda.csv", TOL[5])]
    fig, ax = plt.subplots(figsize=(7.2, 2.3))
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 2)
    ax.axis("off")
    for i, (t, c) in enumerate(kroki):
        x, y = (i % 4) + 0.06, 1.12 if i < 4 else 0.12
        if i >= 4:
            x = 3 - (i - 4) + 0.06
        ax.add_patch(FancyBboxPatch((x, y), 0.86, 0.72, boxstyle="round,pad=0.02,rounding_size=0.06",
                                    fc=c, ec="black", lw=0.6, alpha=0.85))
        ax.text(x + 0.43, y + 0.36, t, ha="center", va="center", fontsize=8.2)
    for i in range(3):
        ax.annotate("", (i + 1.06, 1.48), (i + 0.94, 1.48), arrowprops=dict(arrowstyle="->", lw=0.9))
        ax.annotate("", (2.94 - i, 0.48), (3.06 - i, 0.48), arrowprops=dict(arrowstyle="->", lw=0.9))
    ax.annotate("", (3.49, 0.86), (3.49, 1.10), arrowprops=dict(arrowstyle="->", lw=0.9))
    zapisz(fig, "schemat.png")


def kontury(ax, rgb, ms, wybor=None, box=None, skala=1.0, tryb="Z"):
    ax.imshow(rgb)
    for n, m in ms.items():
        if m is None or not m.any():
            continue
        k, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in k:
            c = c[:, 0, :]
            ax.plot(np.r_[c[:, 0], c[0, 0]], np.r_[c[:, 1], c[0, 1]], color=KOL_K[n],
                    lw=2.0 if n == wybor else 1.0)
    if box:
        x0, y0, x1, y1 = [v / skala for v in box]
        ax.add_patch(plt.Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, lw=1.6,
                                   ec="#228833" if tryb == "Z" else "#4477AA"))
    ax.set_xticks([])
    ax.set_yticks([])


def rys_kandydaci(wej, auto, leg):
    """3 przykłady: zgodne metody (A), niezgodne z wyborem innego kandydata lub niepewne (SCC/BCC), klinika (B2)."""
    A = leg.get("A")
    if A is None:
        return []
    ai = auto.set_index("id_obrazu")
    wybrane = []
    z = A[(A.pewny_auto == 1) & (A.klasa_id == 0) & (A.tryb_kadru == "Z")]
    if len(z):
        wybrane.append(z.sort_values("zgodnosc_metod", ascending=False).iloc[0].id_obrazu)
    n = A[(A.klasa_id.isin([3, 4])) & (A.pewny_auto == 0) & (A.tryb_kadru == "Z")]
    n = n[n.zmiana_kandydata == 1] if (n.zmiana_kandydata == 1).any() else n
    if len(n):
        wybrane.append(n.sample(1, random_state=SEED).iloc[0].id_obrazu)
    B = leg.get("B")
    if B is not None and len(B[B.wariant == "B2"]):
        wybrane.append(B[B.wariant == "B2"].sample(1, random_state=SEED).iloc[0].id_obrazu)
    wi = wej.set_index("id_obrazu")
    katalog = {"A": WARIANTY["A"]["wyj"], "L": WARIANTY["L"]["wyj"], "B": WARIANTY["B1"]["wyj"]}
    wsz = pd.concat([d.assign(zb=k) for k, d in leg.items()]).drop_duplicates("id_obrazu").set_index("id_obrazu")
    fig, axs = plt.subplots(len(wybrane), 3, figsize=(7.2, 2.25 * len(wybrane)),
                            gridspec_kw=dict(width_ratios=[1.35, 1.35, 1]))
    axs = np.atleast_2d(axs)
    for i, idb in enumerate(wybrane):
        rgb, (W, H) = rgb_male(wi.loc[idb].sciezka)
        ms, _ = maski(idb)
        a = ai.loc[idb]
        lg = wsz.loc[idb]
        box = (int(lg.x0), int(lg.y0), int(lg.x1), int(lg.y1))
        kontury(axs[i, 0], rgb, ms, a.wybor)
        axs[i, 0].set_title(f"{lg.isic_id} – maski K1–K4", fontsize=9)
        kand = lg.kandydat if lg.kandydat in ms else a.wybor
        kontury(axs[i, 1], rgb, {kand: ms[kand]} if kand in ms else {}, kand, box, W / rgb.shape[1], lg.tryb_kadru)
        axs[i, 1].set_title(f"kadr {lg.tryb_kadru} (kandydat {lg.kandydat})", fontsize=9)
        kad = Image.open(ZBIORY / katalog[lg.zb] / lg.plik)
        axs[i, 2].imshow(np.asarray(kad), cmap="gray", vmin=0, vmax=255)
        axs[i, 2].set_title(f"{lg.nazwa_pliku} ({kad.size[0]} px)", fontsize=9)
        axs[i, 2].set_xticks([])
        axs[i, 2].set_yticks([])
    from matplotlib.lines import Line2D
    fig.legend([Line2D([], [], color=KOL_K[k], lw=2) for k in "1234"],
               ["K1 ciemność (Otsu)", "K2 kolor (ΔE)", "K3 GrabCut", "K4 od środka"],
               loc="lower center", ncol=4, fontsize=8.5, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    zapisz(fig, "kandydaci.png")
    return wybrane


def rys_tryby(wej, leg):
    A = leg.get("A")
    if A is None:
        return
    wi = wej.set_index("id_obrazu")
    z = A[A.tryb_kadru == "Z"].sample(min(3, (A.tryb_kadru == "Z").sum()), random_state=SEED + 1)
    t = A[A.tryb_kadru == "T"].sample(min(3, (A.tryb_kadru == "T").sum()), random_state=SEED + 2)
    fig, axs = plt.subplots(2, 6, figsize=(7.2, 2.7))
    for row, dd in enumerate([z, t]):
        for j, r in enumerate(dd.itertuples()):
            rgb, (W, H) = rgb_male(wi.loc[r.id_obrazu].sciezka)
            s = W / rgb.shape[1]
            ax = axs[row, 2 * j]
            ax.imshow(rgb)
            ax.add_patch(plt.Rectangle((r.x0 / s, r.y0 / s), (r.x1 - r.x0) / s, (r.y1 - r.y0) / s, fill=False,
                                       lw=1.4, ec="#228833" if r.tryb_kadru == "Z" else "#4477AA"))
            ax.set_xticks([])
            ax.set_yticks([])
            kad = np.asarray(Image.open(ZBIORY / WARIANTY["A"]["wyj"] / r.plik))
            axs[row, 2 * j + 1].imshow(kad, cmap="gray", vmin=0, vmax=255)
            axs[row, 2 * j + 1].set_xticks([])
            axs[row, 2 * j + 1].set_yticks([])
            axs[row, 2 * j + 1].set_title(r.nazwa_pliku, fontsize=7.5)
        axs[row, 0].set_ylabel("tryb Z" if row == 0 else "tryb T", fontsize=9)
    fig.tight_layout()
    zapisz(fig, "tryby.png")


def rys_konwersja(wej, leg):
    A = leg.get("A")
    if A is None:
        return
    r = A[(A.klasa_id == 2) & (A.tryb_kadru == "Z")]
    r = (r if len(r) else A).sample(1, random_state=SEED + 3).iloc[0]
    sc = wej.set_index("id_obrazu").loc[r.id_obrazu].sciezka
    with Image.open(sc) as im:
        c = im.convert("RGB").crop((int(r.x0), int(r.y0), int(r.x1), int(r.y1)))
    c.thumbnail((400, 400))
    a = np.asarray(c).astype(float)
    L = np.asarray(c.convert("L"))
    fig = plt.figure(figsize=(7.2, 2.15))
    gs = fig.add_gridspec(1, 6, width_ratios=[1, 1, 1, 1, 1, 1.45])
    tyt = ["RGB", "R", "G", "B", "L = 0,299R + 0,587G + 0,114B"]
    obr = [a.astype(np.uint8), a[..., 0], a[..., 1], a[..., 2], L]
    for i in range(5):
        ax = fig.add_subplot(gs[0, i])
        ax.imshow(obr[i], cmap=None if i == 0 else "gray", vmin=0, vmax=255)
        ax.set_title(tyt[i], fontsize=7.5 if i == 4 else 9)
        ax.set_xticks([])
        ax.set_yticks([])
    ax = fig.add_subplot(gs[0, 5])
    ax.hist(L.ravel(), bins=256, range=(0, 256), color=TOL[0], lw=0)
    ax.set_xlim(0, 255)
    ax.set_title("histogram L (256 poziomów)", fontsize=8.5)
    ax.set_yticks([])
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    zapisz(fig, "konwersja.png")


def rys_przyklady(leg):
    """Układ jak na przykładzie prowadzącego: nazwa klasy (zielona – łagodna, czerwona – złośliwa),
    nazwa angielska kursywą, „Klasa N” na niebiesko; po prawej 5 kadrów w skali szarości."""
    wiersze = []
    for kod in ["A", "L"]:
        d = leg.get(kod)
        if d is None:
            continue
        for k in sorted(d.klasa_id.unique()):
            dk = d[d.klasa_id == k]
            wiersze.append((k, dk.sample(min(5, len(dk)), random_state=SEED + 100 + k), WARIANTY[kod]["wyj"]))
    fig, axs = plt.subplots(len(wiersze), 6, figsize=(7.2, 1.32 * len(wiersze)),
                            gridspec_kw=dict(width_ratios=[1.5, 1, 1, 1, 1, 1], wspace=0.04, hspace=0.06))
    for i, (k, dk, wyj) in enumerate(wiersze):
        ax = axs[i, 0]
        ax.axis("off")
        kol = "#228833" if KLASA[k]["binarna"] == 0 else "#CC3311"
        nazwa = KLASA[k]["pl"]
        if len(nazwa) > 18:
            nazwa = nazwa.replace(" ", "\n", 1)
        ax.text(0.5, 0.74, nazwa, ha="center", va="center", color=kol, fontsize=9.5, linespacing=1.0)
        ax.text(0.5, 0.45, f"({KLASA[k]['en']})", ha="center", va="center", color=kol, fontsize=8, style="italic")
        ax.text(0.5, 0.17, f"Klasa {k}", ha="center", va="center", color="#1F3FBF", fontsize=12)
        for j in range(5):
            a = axs[i, j + 1]
            a.set_xticks([])
            a.set_yticks([])
            if j < len(dk):
                im = np.asarray(Image.open(ZBIORY / wyj / dk.iloc[j].plik))
                a.imshow(im, cmap="gray", vmin=0, vmax=255)
    zapisz(fig, "przyklady_klas.png")


def rys_pary(leg):
    B = leg.get("B")
    if B is None or not len(B):
        return
    klasy = sorted(B.klasa_id.unique())
    fig, axs = plt.subplots(2, len(klasy), figsize=(7.2, 3.1))
    axs = np.atleast_2d(axs)
    for j, k in enumerate(klasy):
        b1 = B[(B.wariant == "B1") & (B.klasa_id == k)]
        r1 = b1.sample(1, random_state=SEED + 10 + k).iloc[0]
        r2 = B[(B.wariant == "B2") & (B.klasa_id == k) & (B.nr_w_klasie == r1.nr_w_klasie)].iloc[0]
        for i, r in enumerate([r1, r2]):
            im = np.asarray(Image.open(ZBIORY / WARIANTY["B1"]["wyj"] / r.plik))
            axs[i, j].imshow(im, cmap="gray", vmin=0, vmax=255)
            axs[i, j].set_xticks([])
            axs[i, j].set_yticks([])
        axs[0, j].set_title(KROTKO[k], fontsize=9)
    axs[0, 0].set_ylabel("B1 dermatoskop", fontsize=8.5)
    axs[1, 0].set_ylabel("B2 bez dermatoskopu", fontsize=8.5)
    fig.tight_layout()
    zapisz(fig, "pary_B.png")


def rys_lejek(tab):
    t = tab[tab.wariant.isin(["A", "L"])]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    y = np.arange(len(t))[::-1]
    l = np.zeros(len(t))
    for kol, nazwa, c in [("akc_auto", "przyjęte – kadr automatyczny", TOL[2]),
                          ("akc_zmiana", "przyjęte – inny kandydat", TOL[3]),
                          ("odrzucone", "odrzucone", TOL[1])]:
        ax.barh(y, t[kol], left=l, color=c, label=nazwa, height=0.62, ec="black", lw=0.3)
        l += t[kol].values
    for yy, (_, r) in zip(y, t.iterrows()):
        ax.text(r.wejscie + 4, yy, f"{r.przyjete}/{r.wejscie}", va="center", fontsize=8)
    ax.set_yticks(y)
    ax.set_yticklabels([KROTKO[k] for k in t.klasa_id], fontsize=9)
    ax.set_xlabel("liczba obrazów")
    ax.set_xlim(0, t.wejscie.max() * 1.15)
    ax.legend(fontsize=8, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False)
    zapisz(fig, "lejek.png")


def rys_rozmiary(leg):
    d = pd.concat([leg[k].assign(zb=k) for k in ["A", "L"] if k in leg])
    klasy = sorted(d.klasa_id.unique())
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.6), gridspec_kw=dict(width_ratios=[1.6, 1]))
    a1.boxplot([d[d.klasa_id == k].bok_zrodlowy_px for k in klasy], tick_labels=[KROTKO[k] for k in klasy],
               widths=0.55, medianprops=dict(color=TOL[1]), flierprops=dict(markersize=2))
    a1.set_yscale("log")
    a1.axhline(W_.MAKS_BOK, color=TOL[0], ls="--", lw=0.8)
    a1.text(0.6, W_.MAKS_BOK * 1.08, f"{W_.MAKS_BOK} px (bok po zmniejszeniu)", fontsize=7.5, color=TOL[0])
    a1.set_ylabel("bok kadru w oryginale [px]")
    a1.tick_params(axis="x", labelsize=8)
    t = [(d[d.klasa_id == k].tryb_kadru == "T").mean() * 100 for k in klasy]
    a2.bar(range(len(klasy)), [100 - v for v in t], color=TOL[2], label="Z", ec="black", lw=0.3)
    a2.bar(range(len(klasy)), t, bottom=[100 - v for v in t], color=TOL[0], label="T", ec="black", lw=0.3)
    a2.set_xticks(range(len(klasy)))
    a2.set_xticklabels([KROTKO[k] for k in klasy], fontsize=7.5, rotation=30)
    a2.set_ylabel("udział trybu [%]")
    a2.legend(fontsize=8, loc="lower right")
    fig.tight_layout()
    zapisz(fig, "rozmiary.png")


# ---------------------------------------------------------------- liczby
def tabela(wej, auto, wer, leg, odrz):
    ost = wer.drop_duplicates("id_obrazu", keep="last") if wer is not None else pd.DataFrame(columns=["id_obrazu"])
    a = auto.set_index("id_obrazu")
    w = []
    for (war, k), g in wej.groupby(["wariant", "klasa_id"]):
        o = ost[ost.id_obrazu.isin(g.id_obrazu)]
        akc = o[o.decyzja == "akceptuj"]
        aw = a.loc[a.index.intersection(g.id_obrazu)]
        zm = (akc.kandydat != akc.id_obrazu.map(a.wybor)).sum()
        w.append(dict(wariant=war, klasa_id=int(k), klasa=KLASA[int(k)]["pl"], wejscie=len(g),
                      pewne_auto=int(aw.pewny.sum()), niepewne_auto=int((aw.pewny != 1).sum()),
                      zgodnosc_med=round(float(aw.zgodnosc.median()), 3), kontrast_med=round(float(aw.kontrast.median()), 1),
                      przyjete=len(akc), akc_auto=int(len(akc) - zm), akc_zmiana=int(zm),
                      odrzucone=int((o.decyzja == "odrzuć").sum()),
                      tryb_Z=int((akc.tryb == "Z").sum()), tryb_T=int((akc.tryb == "T").sum())))
    return pd.DataFrame(w)


def main():
    wej, auto, wer, leg, odrz = wczytaj()
    tab = tabela(wej, auto, wer, leg, odrz)
    rys_schemat()
    przyk = rys_kandydaci(wej, auto, leg)
    rys_tryby(wej, leg)
    rys_konwersja(wej, leg)
    rys_przyklady(leg)
    rys_pary(leg)
    if len(tab):
        rys_lejek(tab)
    rys_rozmiary(leg)
    ost = wer.drop_duplicates("id_obrazu", keep="last") if wer is not None else pd.DataFrame()
    kody = (ost[ost.decyzja == "odrzuć"].kody.str.split("").explode().replace("", pd.NA).dropna()
            .value_counts() if len(ost) else pd.Series(dtype=int))
    powody_auto = pd.Series([p for s in auto.powody.fillna("") for p in s.split("; ") if p]).value_counts()
    dane = dict(
        parametry=dict(DL=W_.DL, MARGINES=W_.MARGINES, MIN_BOK=W_.MIN_BOK, MAKS_BOK=W_.MAKS_BOK,
                       MIN_ZMIANA_PX=W_.MIN_ZMIANA_PX, PROG_DOTYKU=W_.PROG_DOTYKU, POKRYCIE_T=W_.POKRYCIE_T,
                       PROG_ZGODNOSCI=W_.PROG_ZGODNOSCI, PROG_KONTRASTU=W_.PROG_KONTRASTU,
                       CENTRAL_FRAKCJA=W_.CENTRAL_FRAKCJA, SEED=SEED),
        tabela_klas=tab.to_dict("records"),
        wejscie=int(len(wej)), pewne_auto=int(auto.pewny.sum()), niepewne_auto=int((auto.pewny != 1).sum()),
        powody_niepewnosci=powody_auto.to_dict(),
        wybor_auto_metoda=auto.wybor.value_counts().to_dict(),
        odrzucenia_kody={KODY.get(k, k): int(v) for k, v in kody.items()},
        arkusze=int(czytaj_csv(W_.ARKUSZE / "indeks.csv").arkusz.nunique()) if (W_.ARKUSZE / "indeks.csv").exists() else 0,
        przyklady_kandydaci=przyk,
    )
    for kod, d in leg.items():
        dane[f"zbior_{kod}"] = dict(
            pliki=int(len(d)), bok_px_min=int(d.bok_px.min()), bok_px_med=float(d.bok_px.median()),
            bok_px_max=int(d.bok_px.max()), bok_zrodlowy_med=float(d.bok_zrodlowy_px.median()),
            zmniejszone=int((d.bok_zrodlowy_px > (W_.MAKS_BOK or 10 ** 9)).sum()),
            tryb=d.tryb_kadru.value_counts().to_dict(), kandydat=d.kandydat.value_counts().to_dict(),
            zmiana_kandydata=int(d.zmiana_kandydata.sum()),
            wg_klas=d.groupby("klasa_id").size().to_dict())
    for p in ["budowa_podsumowanie.json", "kontrola_koncowa.json"]:
        if (QC / p).exists():
            dane[p.replace(".json", "")] = json.loads((QC / p).read_text(encoding="utf-8"))
    zapisz_txt(SPRAW / "dane.json", json.dumps(dane, ensure_ascii=False, indent=1, default=lambda o: o.item()
                                               if hasattr(o, "item") else str(o)))
    print(tab.to_string())
    print("rysunki:", sorted(p.name for p in RYS.glob("*.png")))


if __name__ == "__main__":
    main()
