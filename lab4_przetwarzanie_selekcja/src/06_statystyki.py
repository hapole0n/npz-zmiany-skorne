"""06_statystyki.py – liczby i rysunki do sprawozdania z lab 4 → sprawozdanie/dane.json, sprawozdanie/rysunki/*.png.

Wymaga: dane/ (01), wyników skryptów prowadzącego (wyniki/), kontroli 04 i 05 (qc/kontrola_przetwarzania.json,
qc/kontrola_selekcji.json, qc/rankingi.csv, qc/oceny_filtrow.csv, wyniki/legenda_train.csv).
Rysunki (styl lab 1–3: Times New Roman, paleta Paul Tol „bright”, 300 dpi):
  schemat.png            – przebieg prac lab 4;
  podzial.png            – liczności klas w zbiorach treningowym i testowym;
  standaryzacja.png      – skale cech przed standaryzacją; przykładowa cecha przed i po (train/test);
  usuwanie_cech.png      – grupy cech przed i po usuwaniu cech przez skrypt prowadzącego (stałe, duplikaty, |r| > 0,9);
  korelacje.png          – macierz korelacji cech wejściowych selekcji (jak macierzkorelacji() w skrypcie prowadzącego);
  oceny_filtrow.png      – oceny cech wg Fishera, ANOVA i ReliefF (przeliczone niezależnie, kolejność wg ocen);
  zgodnosc_rankingow.png – korelacja Spearmana rankingów i część wspólna najlepszych cech (6 metod + wariant poprawiony);
  grupy_top.png          – udział grup cech MaZda wśród najlepszych cech każdej metody;
  redundancja.png        – średnia |r| między k najlepszymi cechami;
  najlepsze_cechy.png    – rozkład najlepszej cechy każdej metody w klasach;
  krzywe_wrapper.png     – kryterium SFS/SBS (klasyfikator i cv ze skryptu) dla k najlepszych cech rankingu.
Użycie: python 06_statystyki.py
"""
from __future__ import annotations

import sys
import warnings
from importlib import metadata
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

import wspolne as W  # noqa: E402

warnings.filterwarnings("ignore")
W.czcionka_matplotlib()
plt.rcParams.update({"font.size": 10, "axes.titleweight": "bold", "axes.titlesize": 11, "axes.edgecolor": "black",
                     "axes.linewidth": 0.6, "figure.facecolor": "white", "savefig.dpi": 300})
TOL = W.TOL
PROG_ROZMIARU = 0.5          # |ρ Spearmana| cechy z bokiem kadru, od którego cecha uznana za „zależną od rozmiaru”


def zapisz(fig, nazwa: str) -> None:
    W.RYSUNKI.mkdir(parents=True, exist_ok=True)
    fig.savefig(W.RYSUNKI / nazwa, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def przecinki(ax, osie: str = "xy") -> None:
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
    if "x" in osie:
        ax.xaxis.set_major_formatter(f)
    if "y" in osie:
        ax.yaxis.set_major_formatter(f)


def pl(x, n=2) -> str:
    return f"{x:.{n}f}".replace(".", ",")


def wersja(pakiet: str) -> str | None:
    try:
        return metadata.version(pakiet)
    except metadata.PackageNotFoundError:
        return None


# ----------------------------------------------------------------------------------------------- rysunki
def rys_schemat(d_lab3: int, d: int, d_sel: int, n_tr: int, n_te: int, popr: bool) -> None:
    gora = [(f"data_full.csv (lab 3)\n{n_tr + n_te} obrazów\n{d_lab3} cech MaZda + F", TOL[6]),
            (f"Czyszczenie (01_dane.py)\n− pola pomocnicze _Area\n− kolumny z brakami\n→ {d} cech", TOL[4]),
            (f"przetwarzanieWstepne.py\npodział 70/30, rs = 100\nstandaryzacja (fit: train)\n"
             f"usuwanie |r| > 0,9 → {d_sel} cech", TOL[0]),
            (f"WYNIKI PRZETWARZANIA\nWSTĘPNEGO\nTRAIN {n_tr}, TEST {n_te}\nMEANS, VARIANCES", TOL[0])]
    dol = [("WYNIKI SELEKCJI CECH\n6 par train/test\n+ 3 rankingi → lab 5" + ("\n(+ wariant poprawiony)" if popr else ""),
            TOL[5]),
           ("sortowanie_Wrapper.py\nkolumny wg rankingów", TOL[2]),
           ("selekcja_Wrapper.py\nSFS, SBS (KNN), RFE\n→ RANKING_CECH_*", TOL[2]),
           ("selekcja_Filter.py\nFisher, ANOVA, ReliefF\n→ pary DATA_*", TOL[3])]
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    ax.set_xlim(0, 4)
    ax.set_ylim(-0.12, 2)
    ax.axis("off")
    for rzad, y0 in ((gora, 1.12), (dol, 0.10)):
        for i, (t, c) in enumerate(rzad):
            ax.add_patch(FancyBboxPatch((i + 0.05, y0), 0.88, 0.80, boxstyle="round,pad=0.02,rounding_size=0.06",
                                        fc=c, ec="black", lw=0.6, alpha=0.85))
            ax.text(i + 0.49, y0 + 0.40, t, ha="center", va="center", fontsize=6.5, linespacing=1.1)
    st = dict(arrowstyle="->", lw=0.9)
    for i in range(3):
        ax.annotate("", (i + 1.05, 1.52), (i + 0.95, 1.52), arrowprops=st)
    ax.annotate("", (3.49, 0.92), (3.49, 1.10), arrowprops=st)
    ax.annotate("", (2.60, 0.92), (3.20, 1.10), arrowprops=st)
    ax.annotate("", (1.95, 0.50), (2.05, 0.50), arrowprops=st)
    ax.annotate("", (0.95, 0.50), (1.05, 0.50), arrowprops=st)
    ax.plot([3.49, 3.49, 0.49], [0.08, -0.06, -0.06], color="black", lw=0.9)
    ax.annotate("", (0.49, 0.08), (0.49, -0.065), arrowprops=st)
    zapisz(fig, "schemat.png")


def rys_podzial(klasy: dict) -> None:
    k = sorted(int(x) for x in klasy)
    tr = [klasy[str(x)]["train"] if str(x) in klasy else klasy[x]["train"] for x in k]
    te = [klasy[str(x)]["test"] if str(x) in klasy else klasy[x]["test"] for x in k]
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    x = np.arange(len(k))
    b1 = ax.bar(x - 0.2, tr, 0.4, color=TOL[0], label="zbiór treningowy (70%)")
    b2 = ax.bar(x + 0.2, te, 0.4, color=TOL[1], label="zbiór testowy (30%)")
    for b, v in zip(list(b1) + list(b2), tr + te):
        ax.text(b.get_x() + b.get_width() / 2, v + 4, str(v), ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{i}: {W.KLASY[i]['skrot']}\n(test " + pl(100 * b / (a + b), 1) + "%)"
                        for i, a, b in zip(k, tr, te)], fontsize=8.2)
    ax.set_ylabel("liczba obrazów")
    ax.set_ylim(0, max(tr) * 1.12)
    ax.legend(fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    ax.spines[["top", "right"]].set_visible(False)
    zapisz(fig, "podzial.png")


def rys_standaryzacja(raw_all, raw_tr, raw_te, z_tr, z_te, cecha: str) -> dict:
    from matplotlib.ticker import MaxNLocator
    sd = raw_all.std(ddof=0)
    sd = sd[sd > 0]
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.5), gridspec_kw=dict(wspace=0.38))
    axs[0].hist(np.log10(sd.to_numpy()), bins=30, color=TOL[0], edgecolor="white", lw=0.4)
    axs[0].set_xlabel("log$_{10}$ σ cechy (przed standaryzacją)", fontsize=8.5)
    axs[0].set_ylabel("liczba cech", fontsize=8.5)
    axs[0].set_title(f"a) skale {len(sd)} cech", fontsize=9.5)
    axs[0].yaxis.set_major_locator(MaxNLocator(integer=True))
    for ax, (a, b), tyt, xl in ((axs[1], (raw_tr[cecha], raw_te[cecha]), "b) przed", "wartość cechy"),
                                (axs[2], (z_tr[cecha], z_te[cecha]), "c) po standaryzacji",
                                 "z = (x − μ$_{train}$)/σ$_{train}$")):
        zakres = (min(a.min(), b.min()), max(a.max(), b.max()))
        ax.hist(a, bins=30, range=zakres, color=TOL[0], alpha=0.75, density=True, label="train")
        ax.hist(b, bins=30, range=zakres, color=TOL[1], alpha=0.55, density=True, label="test")
        ax.set_title(f"{tyt}: {cecha}", fontsize=9)
        ax.set_xlabel(xl, fontsize=8.5)
        przecinki(ax)
    przecinki(axs[0])
    axs[1].legend(fontsize=7.5, frameon=False)
    for ax in axs:
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(labelsize=7.5)
    zapisz(fig, "standaryzacja.png")
    return dict(log10_sd_min=float(np.log10(sd.min())), log10_sd_max=float(np.log10(sd.max())),
                sd_min=float(sd.min()), sd_max=float(sd.max()), cecha_przyklad=cecha,
                przyklad_train_srednia=float(z_tr[cecha].mean()), przyklad_test_srednia=float(z_te[cecha].mean()),
                przyklad_test_sd=float(z_te[cecha].std(ddof=0)))


def rys_usuwanie(us: dict) -> None:
    przed, po = us.get("grupy_przed", {}), us.get("grupy_po", {})
    g = [x for x in W.GRUPY if przed.get(x)]
    fig, ax = plt.subplots(figsize=(7.2, 2.6))
    y = np.arange(len(g))[::-1]
    # słupki od lewej krawędzi osi (0,8) do wartości v: szerokość v − 0,8 (DECYZJE p. 28; wcześniej koniec w v + 0,8)
    L0 = 0.8
    forma = lambda k: "cechy" if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else "cech"   # noqa: E731
    ax.barh(y + 0.2, [max(przed.get(x, 0) - L0, 0) for x in g], 0.4, left=L0, color=TOL[6], edgecolor="black",
            lw=0.3, label=f"przed (po czyszczeniu): {us.get('cechy_przed')} {forma(int(us.get('cechy_przed', 0)))}")
    ax.barh(y - 0.2, [max(po.get(x, 0) - L0, 0) for x in g], 0.4, left=L0, color=[W.KOL_GRUPY[x] for x in g],
            edgecolor="black", lw=0.3,
            label=f"po skrypcie prowadzącego: {us.get('cechy_po')} {forma(int(us.get('cechy_po', 0)))}")
    for yy, x in zip(y, g):
        ax.text(max(przed.get(x, 0), L0) * 1.12, yy + 0.2, str(przed.get(x, 0)), va="center", fontsize=7.5)
        ax.text(max(po.get(x, 0), L0) * 1.12, yy - 0.2, str(po.get(x, 0)), va="center", fontsize=7.5,
                fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels([W.NAZWY_GRUP[x] for x in g], fontsize=8.5)
    ax.set_xscale("log")
    ax.set_xlim(0.8, max(przed.values()) * 2.2)
    ax.set_xticks([1, 2, 5, 10, 20, 50, 100, 200])
    ax.set_xticklabels(["1", "2", "5", "10", "20", "50", "100", "200"], fontsize=7.5)
    ax.set_xlabel("liczba cech (skala logarytmiczna)", fontsize=8.5)
    ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    zapisz(fig, "usuwanie_cech.png")


def rys_korelacje(X: pd.DataFrame) -> dict:
    R = X.corr(method="pearson")
    d = len(R)
    fig, ax = plt.subplots(figsize=(7.2, 6.4) if d <= 30 else (7.2, 7.2))
    im = ax.imshow(R.to_numpy(), cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(d))
    ax.set_yticks(range(d))
    fs = 6.5 if d <= 30 else 4.5
    ax.set_xticklabels(R.columns, rotation=90, fontsize=fs)
    ax.set_yticklabels(R.columns, fontsize=fs)
    if d <= 30:
        for i in range(d):
            for j in range(d):
                v = R.iloc[i, j]
                ax.text(j, i, pl(v, 1), ha="center", va="center", fontsize=4.8,
                        color="white" if abs(v) > 0.6 else "black")
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.ax.tick_params(labelsize=7)
    przecinki(cb.ax, "y")
    zapisz(fig, "korelacje.png")
    A = np.abs(R.to_numpy())[np.triu_indices(d, 1)]
    return dict(max_abs_r=float(A.max()), srednia_abs_r=float(A.mean()), pary_powyzej_0_7=int((A > 0.7).sum()))


def rys_oceny(oceny: pd.DataFrame, n: int) -> dict:
    # tytuły: oceny przeliczone niezależnie (nie kolejność plików skryptu prowadzącego) – DECYZJE p. 24
    kolumny = [("ocena_fisher", "Fisher (współczynnik)"), ("ocena_anova", "ANOVA (statystyka F)"),
               ("ocena_relief_skfeature", "ReliefF (skfeature, k = 5)") if "ocena_relief_skfeature" in oceny
               else ("ocena_relief", "ReliefF")]
    kolumny = [(k, t) for k, t in kolumny if k in oceny]
    fig, axs = plt.subplots(1, len(kolumny), figsize=(7.2, 3.9), gridspec_kw=dict(wspace=1.05))
    axs = np.atleast_1d(axs)
    wynik = {}
    for ax, (k, tyt) in zip(axs, kolumny):
        o = oceny.sort_values(k, ascending=False, kind="stable").head(n)
        ax.barh(np.arange(len(o))[::-1], o[k], color=[W.KOL_GRUPY[W.grupa_cechy(c)] for c in o["cecha"]],
                edgecolor="black", lw=0.3)
        ax.set_yticks(np.arange(len(o))[::-1])
        ax.set_yticklabels(o["cecha"], fontsize=6.4)
        ax.set_title(tyt, fontsize=9.5)
        ax.tick_params(axis="x", labelsize=7)
        ax.set_xlabel("ocena cechy", fontsize=8)
        przecinki(ax, "x")
        ax.spines[["top", "right"]].set_visible(False)
        wynik[tyt] = list(o["cecha"])
    grupy = [g for g in W.GRUPY if any(W.grupa_cechy(c) == g for v in wynik.values() for c in v)]
    fig.legend(handles=[Patch(fc=W.KOL_GRUPY[g], ec="black", lw=0.3, label=W.NAZWY_GRUP[g]) for g in grupy],
               fontsize=7.5, loc="lower center", ncol=len(grupy), frameon=False, bbox_to_anchor=(0.5, -0.06))
    zapisz(fig, "oceny_filtrow.png")
    return wynik


def macierze(rankingi: pd.DataFrame, metody: list[str], cechy: list[str], top: int):
    d = len(cechy)
    poz = {}
    for m in metody:
        p = np.full(d, np.nan)
        for i, c in enumerate(c for c in rankingi[m] if c):
            p[cechy.index(c)] = i + 1
        poz[m] = p
    rho = pd.DataFrame(index=metody, columns=metody, dtype=float)
    wsp = pd.DataFrame(index=metody, columns=metody, dtype=float)
    for a in metody:
        for b in metody:
            mask = np.isfinite(poz[a]) & np.isfinite(poz[b])
            rho.loc[a, b] = spearmanr(poz[a][mask], poz[b][mask])[0]
            wsp.loc[a, b] = len(set(rankingi[a][:top]) & set(rankingi[b][:top]))
    return rho, wsp


def rys_zgodnosc(rho: pd.DataFrame, wsp: pd.DataFrame, top: int) -> None:
    n = len(rho)
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.5 if n <= 6 else 3.9), gridspec_kw=dict(wspace=0.42))
    et = [W.NAZWY_METOD[m] for m in rho.index]
    for ax, M, tyt, fmt, cm, zakres in ((axs[0], rho, "a) korelacja Spearmana rankingów", 2, "RdBu_r", (-1, 1)),
                                         (axs[1], wsp, f"b) wspólne cechy w top-{top}", 0, "Blues", (0, top))):
        im = ax.imshow(M.to_numpy(float), cmap=cm, vmin=zakres[0], vmax=zakres[1])
        ax.set_xticks(range(n))
        ax.set_yticks(range(n))
        ax.set_xticklabels(et, fontsize=7.2, rotation=45, ha="right")
        ax.set_yticklabels(et, fontsize=7.2)
        for i in range(n):
            for j in range(n):
                v = float(M.iloc[i, j])
                jasne = (abs(v) > 0.6) if cm == "RdBu_r" else (v > 0.6 * top)
                ax.text(j, i, pl(v, fmt) if fmt else f"{v:.0f}", ha="center", va="center", fontsize=6.6,
                        color="white" if jasne else "black")
        ax.set_title(tyt, fontsize=9.2)
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        cb.ax.tick_params(labelsize=7)
        przecinki(cb.ax, "y")
    zapisz(fig, "zgodnosc_rankingow.png")


def rys_grupy(rankingi: pd.DataFrame, metody: list[str], cechy: list[str], top: int) -> dict:
    wiersze = {f"wszystkie {len(cechy)} cechy": [W.grupa_cechy(c) for c in cechy]}   # DECYZJE p. 24
    for m in metody:
        wiersze[f"{W.NAZWY_METOD[m]} (top-{top})"] = [W.grupa_cechy(c) for c in rankingi[m][:top]]
    fig, ax = plt.subplots(figsize=(7.2, 0.42 * len(wiersze) + 0.9))
    et = list(wiersze)[::-1]
    lewo = np.zeros(len(et))
    licz = {}
    for g in W.GRUPY:
        v = np.array([100 * wiersze[e].count(g) / len(wiersze[e]) for e in et])
        licz[g] = {e: wiersze[e].count(g) for e in et}
        if v.sum() == 0:
            continue
        ax.barh(et, v, left=lewo, color=W.KOL_GRUPY[g], edgecolor="black", lw=0.3, label=W.NAZWY_GRUP[g])
        for i, (l, w) in enumerate(zip(lewo, v)):
            if w >= 7:
                ax.text(l + w / 2, i, f"{w:.0f}", ha="center", va="center", fontsize=7)
        lewo += v
    ax.set_xlim(0, 100)
    ax.set_xlabel("udział grupy [%]", fontsize=8.5)
    ax.tick_params(labelsize=8)
    ax.legend(fontsize=7.5, ncol=6, frameon=False, loc="upper center", bbox_to_anchor=(0.45, -0.2))
    ax.spines[["top", "right"]].set_visible(False)
    zapisz(fig, "grupy_top.png")
    return {e: {g: licz[g][e] for g in W.GRUPY if licz[g][e]} for e in wiersze}


def srednia_abs_r(X: pd.DataFrame, cechy: list[str]) -> float:
    if len(cechy) < 2:
        return float("nan")
    R = np.abs(np.corrcoef(X[cechy].to_numpy(float), rowvar=False))
    return float(R[np.triu_indices(len(cechy), 1)].mean())


def rys_redundancja(rankingi: pd.DataFrame, metody: list[str], X: pd.DataFrame, top: int) -> dict:
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    wynik = {}
    ks = np.arange(2, min(40, len(X.columns)) + 1)
    narysowane = {}
    for m in metody:
        r = [c for c in rankingi[m] if c]
        wynik[m] = dict(top5=srednia_abs_r(X, r[:5]), top10=srednia_abs_r(X, r[:10]), topN=srednia_abs_r(X, r[:top]))
        klucz = tuple(r[:ks[-1]])
        if klucz in narysowane:                          # identyczny ranking (np. Fisher popr. i ANOVA) – jedna linia
            narysowane[klucz][0].set_label(narysowane[klucz][0].get_label() + " = " + W.NAZWY_METOD[m])
            continue
        v = [srednia_abs_r(X, r[:k]) for k in ks]
        narysowane[klucz] = ax.plot(ks, v, color=W.KOL_METODY[m], lw=1.4,
                                    ls="--" if m in W.METODY_WRAPPER else ":" if m in W.METODY_POPR else "-",
                                    label=W.NAZWY_METOD[m])
    from matplotlib.ticker import MaxNLocator
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel("liczba najlepszych cech k", fontsize=8.5)
    ax.set_ylabel("średnia |r| między cechami", fontsize=8.5)
    ax.set_ylim(0, 1)
    ax.legend(fontsize=7, ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    przecinki(ax, "y")
    ax.grid(alpha=0.3, lw=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    zapisz(fig, "redundancja.png")
    return wynik


def rys_najlepsze(rankingi: pd.DataFrame, metody: list[str], X: pd.DataFrame, y: np.ndarray) -> dict:
    n = len(metody)
    kol = 4 if n > 6 else 3
    wiersze = int(np.ceil(n / kol))
    fig, axs = plt.subplots(wiersze, kol, figsize=(7.2, 2.25 * wiersze), gridspec_kw=dict(hspace=0.62, wspace=0.32))
    klasy = sorted(np.unique(y))
    wynik = {}
    for ax, m in zip(axs.ravel(), metody):
        c = rankingi[m][0]
        dane = [X[c].to_numpy(float)[y == k] for k in klasy]
        bp = ax.boxplot(dane, widths=0.6, patch_artist=True, showfliers=False, medianprops=dict(color="black", lw=0.8))
        for p, k in zip(bp["boxes"], klasy):
            p.set_facecolor(TOL[int(k) % len(TOL)])
            p.set_alpha(0.8)
            p.set_linewidth(0.5)
        ax.set_xticks(range(1, len(klasy) + 1))
        ax.set_xticklabels([W.KLASY[int(k)]["skrot"] for k in klasy], fontsize=5.8, rotation=35, ha="right",
                           rotation_mode="anchor")
        ax.set_title(f"{W.NAZWY_METOD[m]}:\n{c}", fontsize=7.6)
        ax.tick_params(axis="y", labelsize=6.5)
        przecinki(ax, "y")
        ax.spines[["top", "right"]].set_visible(False)
        wynik[m] = c
    for ax in axs.ravel()[n:]:
        ax.axis("off")
    fig.text(0.04, 0.5, "wartość standaryzowana (zbiór treningowy)", rotation=90, va="center", fontsize=8.5)
    zapisz(fig, "najlepsze_cechy.png")
    return wynik


def rys_krzywe(rankingi: pd.DataFrame, X: pd.DataFrame, y: np.ndarray) -> dict:
    """Kryterium metod SFS/SBS (klasyfikator, cv i scoring ze skryptu) dla k = 1…d najlepszych cech rankingu.
    Podzbiory SFS i SBS są zagnieżdżone, więc top-k rankingu = podzbiór wybrany przez metodę dla k cech."""
    par = (W.czytaj_json(W.PARAMETRY) or {}).get("wrapper") or {}
    metody = [m for m in ("sfs", "sbs") if m in rankingi and m in par]
    if not metody:
        return {}
    from sklearn.base import clone
    from sklearn.model_selection import cross_val_score
    ns = W.przestrzen_nazw()
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    opis = {}
    for m in metody:
        cfg = par[m]
        est, cv = W.wyrazenie(cfg["estymator"], ns), W.wyrazenie(cfg.get("cv", 5), ns)
        sc = cfg.get("scoring", "accuracy")
        r = [c for c in rankingi[m] if c]
        wyn = []
        for k in range(1, len(r) + 1):
            Xk = X[r[:k]].to_numpy(float)
            if cv in (0, None):
                wyn.append(float(clone(est).fit(Xk, y).score(Xk, y)))
            else:
                wyn.append(float(np.mean(cross_val_score(clone(est), Xk, y, cv=cv, scoring=sc))))
        k = np.arange(1, len(r) + 1)
        s = np.array(wyn)
        i = int(np.argmax(s))
        ax.plot(k, s, color=W.KOL_METODY[m], lw=1.3, marker="o", ms=2.5,
                label=f"{W.NAZWY_METOD[m]} ({'w przód' if m == 'sfs' else 'wstecz'}) – max {pl(s[i], 3)} przy k = {k[i]}")
        ax.plot(k[i], s[i], marker="o", ms=7, mfc="none", mec=W.KOL_METODY[m], mew=1.4)
        opis[m] = dict(k_max=int(k[i]), wynik_max=float(s[i]), wynik_k1=float(s[0]), wynik_wszystkie=float(s[-1]),
                       wyniki=[round(v, 4) for v in wyn], cv=cfg.get("cv"), estymator=cfg["estymator"])
    cv0 = all(par[m].get("cv") in (0, None, "0") for m in metody)
    from matplotlib.ticker import MaxNLocator
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xlabel("liczba najlepszych cech rankingu k", fontsize=8.5)
    ax.set_ylabel("dokładność na zbiorze treningowym\n(kryterium, cv = 0)" if cv0 else "dokładność (walidacja krzyżowa)",
                  fontsize=8.2)
    ax.legend(fontsize=7.5, frameon=False, loc="lower right")
    przecinki(ax, "y")
    ax.grid(alpha=0.3, lw=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    zapisz(fig, "krzywe_wrapper.png")
    return opis


# ----------------------------------------------------------------------------------------------- główna
def main() -> None:
    kp = W.czytaj_json(W.QC / "kontrola_przetwarzania.json")
    ks = W.czytaj_json(W.QC / "kontrola_selekcji.json")
    if not kp or not ks:
        raise SystemExit("Najpierw 04_kontrola_przetwarzania.py i 05_kontrola_selekcji.py.")
    czysz = W.czytaj_json(W.QC / "czyszczenie.json") or {}
    red = W.czytaj_json(W.QC / "redukcja.json")
    sz = W.czytaj_json(W.QC / "szacunek_czasu.json")
    rankingi = pd.read_csv(W.QC / "rankingi.csv", dtype=str, keep_default_na=False)
    oceny = pd.read_csv(W.QC / "oceny_filtrow.csv")

    full, _ = W.czytaj_tabele(W.DANE / "data_full.csv")
    cechy_full = list(full.columns[:-1])
    z_tr, _ = W.czytaj_tabele(W.ROOT / kp["pliki"]["train"])
    z_te, _ = W.czytaj_tabele(W.ROOT / kp["pliki"]["test"])
    s_tr, _ = W.czytaj_tabele(W.ROOT / ks["wejscie"][0])          # wejście selekcji
    etyk = s_tr.columns[-1]
    cechy = list(s_tr.columns[:-1])
    d = len(cechy)
    y = s_tr[etyk].to_numpy().astype(int)
    leg_tr = pd.read_csv(W.WYNIKI / "legenda_train.csv")
    leg_te = pd.read_csv(W.WYNIKI / "legenda_test.csv")
    raw_tr = full.iloc[leg_tr["wiersz_data_full"].to_numpy() - 1][cechy_full].reset_index(drop=True)
    raw_te = full.iloc[leg_te["wiersz_data_full"].to_numpy() - 1][cechy_full].reset_index(drop=True)
    TOP = 10 if d <= 40 else 20
    KONS = 5 if d <= 40 else 10

    metody = [m for m in W.METODY + W.METODY_POPR if m in rankingi]
    oficjalne = [m for m in W.METODY if m in rankingi]
    print("Rysunki …")
    rys_schemat(int(czysz.get("cechy_lab3", len(cechy_full))), len(cechy_full), d, len(z_tr), len(z_te),
                any(m in rankingi for m in W.METODY_POPR))
    rys_podzial(kp["klasy"])
    przyklad = rankingi["anova"][0] if "anova" in rankingi else cechy[0]
    kol_z = [c for c in z_tr.columns[:-1]]
    st = rys_standaryzacja(raw_tr[cechy_full], raw_tr[kol_z], raw_te[kol_z], z_tr[kol_z], z_te[kol_z], przyklad)
    us = kp.get("usuwanie_cech") or {}
    if us:
        rys_usuwanie(us)
    kor = rys_korelacje(s_tr[cechy])
    top_oceny = rys_oceny(oceny, min(15, d))
    rho, wsp = macierze(rankingi, metody, cechy, TOP)
    rys_zgodnosc(rho, wsp, TOP)
    grupy = rys_grupy(rankingi, metody, cechy, TOP)
    redund = rys_redundancja(rankingi, metody, s_tr[cechy], TOP)
    najl = rys_najlepsze(rankingi, metody, s_tr[cechy], y)
    krzywe = rys_krzywe(rankingi, s_tr[cechy], y)

    rozm = {}
    if "szer_px" in leg_tr:
        bok = leg_tr["szer_px"].to_numpy(float)
        rho_b = {c: float(spearmanr(raw_tr[c].to_numpy(float), bok)[0]) for c in cechy}
        zal = {c for c, v in rho_b.items() if abs(v) >= PROG_ROZMIARU}
        rozm = dict(prog=PROG_ROZMIARU, cechy_zalezne=len(zal), wszystkie=d, zalezne=sorted(zal),
                    top=TOP, w_top={m: sum(c in zal for c in rankingi[m][:TOP]) for m in metody},
                    najsilniejsze=sorted(((c, round(v, 3)) for c, v in rho_b.items()), key=lambda t: -abs(t[1]))[:10])

    licz = {}
    for m in oficjalne:
        for c in rankingi[m][:KONS]:
            licz.setdefault(c, []).append(W.NAZWY_METOD[m])
    konsensus = sorted(((c, len(v), v) for c, v in licz.items() if len(v) >= 3), key=lambda t: (-t[1], t[0]))

    def pliki(kat):
        wyn = []
        for p in sorted(Path(kat).glob("*")) if Path(kat).exists() else []:
            if p.is_file():
                try:
                    df, f = W.czytaj_tabele(p)
                    w, k = df.shape
                except Exception:
                    w = k = None
                    f = {}
                wyn.append(dict(plik=p.name, metoda=W.metoda_z_nazwy(p.name), rola=W.rola_z_nazwy(p.name),
                                wiersze=w, kolumny=k, kB=round(p.stat().st_size / 1024, 1), separator=f.get("sep")))
        return wyn

    czasy = []
    if (W.LOGI / "czasy.csv").exists():
        c = pd.read_csv(W.LOGI / "czasy.csv").drop_duplicates("etykieta", keep="last")
        czasy = [dict(etykieta=r.etykieta, skrypt=r.skrypt, start=r.start, czas_s=float(r.czas_s),
                      czas_min=round(float(r.czas_s) / 60, 2), kod=int(r.kod_wyjscia)) for r in c.itertuples()]

    D = dict(
        dane=dict(N=len(full), cechy_lab3=czysz.get("cechy_lab3"), cechy=len(cechy_full), grupy=czysz.get("grupy"),
                  usuniete=czysz.get("usuniete"), usuniete_wg_powodu=czysz.get("usuniete_wg_powodu"),
                  klasy=czysz.get("klasy")),
        podzial=dict(licznosci=kp["licznosci"], klasy=kp["klasy"], stratyfikacja=kp["stratyfikacja"],
                     mapowanie=kp["mapowanie"], pacjenci=kp.get("pacjenci"), statystyki=kp["statystyki"],
                     parametry=kp["parametry"], tolerancja=kp["tolerancja_zapisu"], przeciek=kp["przeciek"]),
        usuwanie_cech=us, standaryzacja=st, korelacje_wejscia_selekcji=kor,
        pliki_przetwarzania=pliki(W.WYNIKI_PW), pliki_selekcji=pliki(W.WYNIKI_SC), pliki_poprawione=pliki(W.WYNIKI_POPR),
        redukcja={k: v for k, v in red.items() if k != "zachowane"} if red else None,
        szacunek=dict(warianty=sz["warianty"], zalecenie=sz["zalecenie"], rdzenie=sz["rdzenie_logiczne"],
                      metody={m: {k: v for k, v in c.items() if k != "pomiar_ms"} for m, c in sz["metody"].items()})
        if sz else None,
        czasy=czasy,
        selekcja=dict(cechy=d, cechy_lista=cechy, metody=metody, top=TOP, konsensus_k=KONS,
                      top10={m: rankingi[m][:10].tolist() for m in metody},
                      spearman={a: {b: round(float(rho.loc[a, b]), 4) for b in metody} for a in metody},
                      wspolne_top={a: {b: int(wsp.loc[a, b]) for b in metody} for a in metody},
                      grupy_top=grupy, redundancja=redund, najlepsza_cecha=najl, rozmiar=rozm,
                      konsensus=konsensus, krzywe=krzywe, oceny_top=top_oceny,
                      ranking_pelny={m: [c for c in rankingi[m] if c] for m in metody}),
        kontrole=dict(przetwarzanie=kp["wszystko_ok"], selekcja=ks["wszystko_ok"], pliki_selekcji=ks["pliki"],
                      filtry=ks.get("filtry", {}), wrapper=ks.get("wrapper", {}), uwagi=ks.get("uwagi", []),
                      wariant_poprawiony=ks.get("wariant_poprawiony", {})),
        parametry_skryptow=W.czytaj_json(W.PARAMETRY),
        srodowisko=dict(python=sys.version.split()[0], **{p: wersja(p) for p in (
            "numpy", "pandas", "scikit-learn", "scipy", "skfeature-chappers", "ReliefF", "mlxtend", "seaborn",
            "matplotlib", "reportlab")}))
    W.zapisz_json(W.SPRAW / "dane.json", D)
    print(f"  rysunki: {sorted(p.name for p in W.RYSUNKI.glob('*.png'))}")
    print(f"  cechy wejścia selekcji: {d}; top = {TOP}; konsensus (top-{KONS}, ≥ 3 metody): {[c for c, _, _ in konsensus]}")
    print("  top-3: " + "; ".join(f"{W.NAZWY_METOD[m]}: {', '.join(rankingi[m][:3])}" for m in metody))
    if rozm:
        print(f"  cechy zależne od rozmiaru (|ρ| ≥ {PROG_ROZMIARU}): {rozm['cechy_zalezne']}/{d}; w top-{TOP}: {rozm['w_top']}")
    if krzywe:
        print("  kryterium SFS/SBS: " + "; ".join(f"{m}: max {v['wynik_max']:.3f} przy k = {v['k_max']}"
                                                  for m, v in krzywe.items()))
    print("OK: sprawozdanie/dane.json")


if __name__ == "__main__":
    main()
