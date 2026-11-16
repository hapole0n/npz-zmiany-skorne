r"""07_wykresy.py – wykresy uczenia: skrypt prowadzącego wykresUczenia.py (6 metod) + rysunki i liczby do sprawozdania.

  python 07_wykresy.py [--tylko-prowadzacego | --tylko-wlasne]

a) wykresUczenia.py prowadzącego (plik bez zmian): dla każdej metody selekcji praca\wykres\ = kopia skryptu + 6 plików
   UCZENIE_<M>_<K>.csv tej metody (skrypt czyta je ze swojego katalogu – jak na zajęciach), odpowiedź menu
   z konfiguracja.json → rysunek zapisany przy plt.show() → wyniki\WYKRESY UCZENIA\WYKRES_<M>.png;
b) rysunki sprawozdania (styl lab 1–4: Times New Roman, paleta Paul Tol, 300 dpi, przecinek dziesiętny):
   schemat.png, krzywe_<M>.png (6), krzywe_przeglad.png, mapa_acc.png, mapa_k.png, czasy.png;
   sprawozdanie\dane.json – wszystkie liczby do sprawozdania i dokumentu wyników.
Wymaga: 06_najlepsze.py (qc\najlepsze.json).
"""
from __future__ import annotations

import argparse
import platform
import shutil
import sys
import warnings
from importlib import metadata

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

import wspolne as W  # noqa: E402

warnings.filterwarnings("ignore")
W.czcionka_matplotlib()
plt.rcParams.update({"font.size": 10, "axes.titleweight": "bold", "axes.titlesize": 11, "axes.edgecolor": "black",
                     "axes.linewidth": 0.6, "figure.facecolor": "white", "savefig.dpi": 300})
TOL = W.TOL


def zapisz(fig, nazwa: str) -> None:
    W.RYSUNKI.mkdir(parents=True, exist_ok=True)
    fig.savefig(W.RYSUNKI / nazwa, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def przecinki(ax, osie: str = "xy") -> None:
    f = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
    if "x" in osie:
        ax.xaxis.set_major_formatter(f)
    if "y" in osie:
        ax.yaxis.set_major_formatter(f)


def wersja(p: str) -> str | None:
    try:
        return metadata.version(p)
    except metadata.PackageNotFoundError:
        return None


# ----------------------------------------------------------------------------------------------- a) prowadzący
def wykresy_prowadzacego(konf: dict) -> dict:
    oryg = W.MATERIALY / konf["skrypt_wykresu"]
    if not oryg.exists():
        print(f"brak {W.wzgl(oryg)} – pomijam wykresy prowadzącego")
        return {}
    W.WYKRESY.mkdir(parents=True, exist_ok=True)
    wynik = {}
    for m in W.METODY:
        kat = W.PRACA_WYK
        if kat.exists():
            shutil.rmtree(kat)
        kat.mkdir(parents=True)
        shutil.copy2(oryg, kat / oryg.name)
        for kl in W.KLASYFIKATORY:
            src = W.folder_serii(konf, m, kl) / W.nazwa_uczenia(konf, m, kl)
            cel = kat / konf["pliki_wykresu"].format(M=W.kod_m(konf, m), K=W.kod_k(konf, kl))
            cel.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, cel)
        for p in W.WYKRESY_QC.glob(f"wykres_{m}_*.png"):
            p.unlink()
        r = W.uruchom_skrypt(kat / oryg.name, kat, f"wykres_{m}", odpowiedzi=konf["odpowiedzi_wykres"][m],
                             wykresy=True, limit_h=0.25, echo=False)
        rys = sorted(W.WYKRESY_QC.glob(f"wykres_{m}_*.png"))
        wlasne = [kat / n for n in r["nowe"] if n.lower().endswith((".png", ".jpg", ".jpeg", ".pdf", ".svg"))]
        pliki = []
        for i, p in enumerate(rys + wlasne):
            dst = W.WYKRESY / (f"WYKRES_{m}{p.suffix}" if i == 0 else f"WYKRES_{m}_{i + 1}{p.suffix}")
            shutil.copy2(p, dst)
            pliki.append(W.wzgl(dst))
        wynik[m] = dict(kod=r["kod"], pliki=pliki, dziennik=W.wzgl(r["log"]))
        print(f"wykres prowadzącego {m:7s}: kod {r['kod']}, {len(pliki)} rysunek(ki) → "
              f"{', '.join(pliki) or 'BRAK – patrz ' + W.wzgl(r['log'])}")
    shutil.rmtree(W.PRACA_WYK, ignore_errors=True)
    W.PRACA_WYK.mkdir(parents=True, exist_ok=True)
    return wynik


# ----------------------------------------------------------------------------------------------- b) rysunki
def rys_schemat(d: int, n_tr: int, n_te: int, liczba_najl: int, fits: int | None) -> None:
    gora = [(f"DATA_<M>_TRAIN.csv (lab 4)\n6 rankingów × {d} cech\n{n_tr} próbek, 5 klas", TOL[6]),
            ("uczenieModeli.py\n6 klasyfikatorów: LDA, SVM,\nRF, MLP, KNN, DT\n(po jednym, kolejno)", TOL[0]),
            (f"k = 2…{d} pierwszych cech\nGridSearchCV (siatka)\n10-krotna walidacja\nkrzyżowa", TOL[0]),
            ("36 serii: MODEL_k_M_K.sav\n+ UCZENIE_M_K.csv\n(N, ACC, hiperparametry)", TOL[4])]
    dol = [(f"lab 6: ewaluacja\nna zbiorze testowym\n({n_te} próbek, dotąd\nnieużywany)", TOL[1]),
           (f"NAJLEPSZE MODELE\n{liczba_najl} modeli\n(najlepszy w każdej serii;\nwyróżniony najlepszy metody)",
            TOL[5]),
           ("6 tabel × 6 wierszy\nnajlepszy model metody\n(wyróżniony)", TOL[2]),
           ("wybór w serii: max ACC,\nprzy remisie mniej cech\nwykresUczenia.py", TOL[3])]
    fig, ax = plt.subplots(figsize=(7.2, 2.95))
    ax.set_xlim(0, 4)
    ax.set_ylim(-0.05, 2.14)
    ax.axis("off")
    for rzad, y0 in ((gora, 1.12), (dol, 0.10)):
        for i, (t, c) in enumerate(rzad):
            ax.add_patch(FancyBboxPatch((i + 0.05, y0), 0.88, 0.80, boxstyle="round,pad=0.02,rounding_size=0.06",
                                        fc=c, ec="black", lw=0.6, alpha=0.85))
            ax.text(i + 0.49, y0 + 0.40, t, ha="center", va="center", fontsize=6.5, linespacing=1.1)
    st = dict(arrowstyle="->", lw=0.9)
    for i in range(3):
        ax.annotate("", (i + 1.05, 1.52), (i + 0.95, 1.52), arrowprops=st)
        ax.annotate("", (i + 0.95, 0.50), (i + 1.05, 0.50), arrowprops=st)
    ax.annotate("", (3.49, 0.92), (3.49, 1.10), arrowprops=st)
    if fits:
        ax.text(2.0, 1.97, f"łącznie ok. {fits:,} trenowań modeli (kombinacje hiperparametrów × 10 foldów × "
                f"liczba wartości k × 36 serii)".replace(",", " "), ha="center", va="bottom", fontsize=7,
                style="italic")
    zapisz(fig, "schemat.png")


def rys_krzywe(m: str, nj: dict, ax=None, maly: bool = False) -> None:
    wlasny = ax is None
    if wlasny:
        fig, ax = plt.subplots(figsize=(7.2, 3.5))
    serie = {w["klasyfikator"]: w for w in nj["serie"] if w["metoda_selekcji"] == m}
    for kl in W.KLASYFIKATORY:
        p = nj["przebiegi"][f"{m}_{kl}"]
        w = serie[kl]
        ax.plot(p["N"], p["ACC"], color=W.KOL_KLAS[kl], marker=W.ZNACZNIKI[kl], ms=2.6 if maly else 3.4,
                lw=0.9 if maly else 1.2, label=f"{kl}", zorder=2)
        ax.scatter([w["N"]], [w["ACC"]], s=60 if not maly else 30, facecolors="none", edgecolors=W.KOL_KLAS[kl],
                   linewidths=1.3, zorder=3)
    for w in serie.values():
        if w["najlepszy_dla_metody"]:
            ax.scatter([w["N"]], [w["ACC"]], s=170 if not maly else 80, marker="*", color="black", zorder=4)
            if not maly:
                ax.annotate(f"{w['model']}\nACC = {W.dz(w['ACC'])}, N = {w['N']}", (w["N"], w["ACC"]),
                            xytext=(0, 14), textcoords="offset points", ha="center", va="bottom", fontsize=7.5,
                            arrowprops=dict(arrowstyle="-", lw=0.5))
    wszystkie = [a for kl in W.KLASYFIKATORY for a in nj["przebiegi"][f"{m}_{kl}"]["ACC"]]
    ax.set_ylim(max(0.0, min(wszystkie) - 0.03), min(1.0, max(wszystkie) + (0.03 if maly else 0.09)))
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    przecinki(ax, "y")
    ax.grid(alpha=0.25, lw=0.5)
    ax.spines[["top", "right"]].set_visible(False)
    if maly:
        ax.set_title(W.NAZWY_METOD[m], fontsize=9)
        ax.tick_params(labelsize=7)
    else:
        ax.set_xlabel("liczba cech N (pierwsze N cech rankingu metody selekcji)")
        ax.set_ylabel("dokładność walidacji (ACC)")
        ax.legend(ncol=6, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    if wlasny:
        zapisz(fig, f"krzywe_{m}.png")


def rys_przeglad(nj: dict) -> None:
    fig, axs = plt.subplots(2, 3, figsize=(7.2, 4.6), sharex=True, gridspec_kw=dict(hspace=0.32, wspace=0.28))
    for ax, m in zip(axs.flat, W.METODY):
        rys_krzywe(m, nj, ax=ax, maly=True)
    for ax in axs[1]:
        ax.set_xlabel("liczba cech N", fontsize=8)
    for ax in axs[:, 0]:
        ax.set_ylabel("ACC", fontsize=8)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, ncol=6, fontsize=8, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 0.95))
    zapisz(fig, "krzywe_przeglad.png")


def rys_mapy(nj: dict) -> None:
    acc = np.array([[next(w["ACC"] for w in nj["serie"] if w["metoda_selekcji"] == m and w["klasyfikator"] == k)
                     for k in W.KLASYFIKATORY] for m in W.METODY])
    nn = np.array([[next(w["N"] for w in nj["serie"] if w["metoda_selekcji"] == m and w["klasyfikator"] == k)
                    for k in W.KLASYFIKATORY] for m in W.METODY])
    najl = {(w["metoda_selekcji"], w["klasyfikator"]): w for w in nj["serie"] if w["najlepszy_dla_metody"]}
    for nazwa, mac, cmap, fmt, etyk in (("mapa_acc.png", acc, "Blues", lambda i, j: f"{W.dz(acc[i, j], 3)}\n"
                                         f"N = {nn[i, j]}", "najlepsza dokładność walidacji w serii (ACC)"),
                                        ("mapa_k.png", nn, "Oranges", lambda i, j: f"{nn[i, j]}",
                                         "optymalna liczba cech N")):
        fig, ax = plt.subplots(figsize=(6.4, 3.6))
        im = ax.imshow(mac, cmap=cmap, aspect="auto")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.ax.tick_params(labelsize=7.5)
        if mac.dtype.kind == "f":
            cb.ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}".replace(".", ",")))
        cb.set_label(etyk, fontsize=8)
        ax.set_xticks(range(6))
        ax.set_xticklabels(W.KLASYFIKATORY)
        ax.set_yticks(range(6))
        ax.set_yticklabels([W.NAZWY_METOD[m] for m in W.METODY])
        lo, hi = float(mac.min()), float(mac.max())
        for i, m in enumerate(W.METODY):
            for j, k in enumerate(W.KLASYFIKATORY):
                jasny = (mac[i, j] - lo) / (hi - lo + 1e-12) > 0.6
                w = najl.get((m, k))
                ax.text(j, i, fmt(i, j), ha="center", va="center", fontsize=7.2,
                        color="white" if jasny else "black", fontweight="bold" if w else "normal")
                if w:
                    ax.add_patch(Rectangle((j - 0.48, i - 0.48), 0.96, 0.96, fill=False, ec="black",
                                           lw=2.4 if w["najlepszy_ogolnie"] else 1.3))
        ax.set_xlabel("metoda klasyfikacji")
        ax.set_ylabel("metoda selekcji cech")
        zapisz(fig, nazwa)


def rys_czasy(kc: pd.DataFrame) -> dict:
    if kc.empty:
        return {}
    ost = kc[kc["status"] == "OK"].drop_duplicates(["metoda", "klasyfikator"], keep="last")
    fig, ax = plt.subplots(figsize=(7.2, 3.0))
    x = np.arange(6)
    szer = 0.13
    godziny = ost["minuty"].max() > 120
    for i, m in enumerate(W.METODY):
        v = [float(ost[(ost.metoda == m) & (ost.klasyfikator == k)]["minuty"].sum()) / (60 if godziny else 1)
             for k in W.KLASYFIKATORY]
        ax.bar(x + (i - 2.5) * szer, v, szer, color=TOL[i], label=W.NAZWY_METOD[m])
    ax.set_xticks(x)
    ax.set_xticklabels(W.KLASYFIKATORY)
    ax.set_ylabel("czas serii (h)" if godziny else "czas serii (min)")
    if ost["minuty"].max() / max(ost["minuty"].min(), 1e-3) > 50:
        ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
    ax.grid(axis="y", alpha=0.25, lw=0.5)
    ax.legend(ncol=6, fontsize=7.5, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.spines[["top", "right"]].set_visible(False)
    zapisz(fig, "czasy.png")
    return {f"{r.metoda}_{r.klasyfikator}": float(r.minuty) for r in ost.itertuples()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--tylko-prowadzacego", action="store_true")
    g.add_argument("--tylko-wlasne", action="store_true")
    a = ap.parse_args()
    konf = W.wczytaj_konfiguracje()
    dane = W.czytaj_json(W.SPRAW / "dane.json", {}) or {}
    if not a.tylko_wlasne:
        dane["wykresy_prowadzacego"] = wykresy_prowadzacego(konf)
        if a.tylko_prowadzacego:
            W.zapisz_json(W.SPRAW / "dane.json", dane)
            return
    nj = W.czytaj_json(W.QC / "najlepsze.json")
    if not nj:
        raise SystemExit("Brak qc/najlepsze.json – najpierw 06_najlepsze.py")
    X, y, cechy = W.wczytaj_train("ANOVA")
    d = len(cechy)
    with open(W.DANE / "DATA_ANOVA_TEST.csv", encoding="utf-8-sig") as f:   # tylko liczba wierszy (bez danych)
        n_te = sum(1 for l in f if l.strip()) - 1
    info = (W.czytaj_json(W.QC / "analiza_automatyczna.json") or {}).get("klasyfikatory", {})
    nk = len(W.zakres_k(konf, d))
    cv = W.eval_cv(konf["cv"])
    cv = cv if isinstance(cv, int) else getattr(cv, "n_splits", 10)
    siatki = {}
    for kl, f in konf["funkcje"].items():
        g0 = info.get(kl, {})
        siatki[kl] = dict(funkcja=f, siatka=g0.get("siatka"), kombinacje=g0.get("kombinacje"), cv=g0.get("cv"),
                          scoring=g0.get("scoring"), n_jobs=g0.get("n_jobs"), konstruktor=g0.get("konstruktor"),
                          trenowan_na_serie=(g0.get("kombinacje") or 0) * cv * nk or None)
    fits = 6 * sum(v["trenowan_na_serie"] or 0 for v in siatki.values()) or None
    rys_schemat(d, len(X), n_te, len(nj["najlepsze_modele_folder"]), fits)
    for m in W.METODY:
        rys_krzywe(m, nj)
    rys_przeglad(nj)
    rys_mapy(nj)
    kc = pd.read_csv(W.KOLEJKA_CSV) if W.KOLEJKA_CSV.exists() else pd.DataFrame()
    czasy = rys_czasy(kc)
    ku = W.czytaj_json(W.QC / "kontrola_uczenia.json") or {}
    sz = W.czytaj_json(W.QC / "szacunek_czasu.json") or {}
    pk = W.czytaj_json(W.QC / "przygotowanie.json") or {}
    dane.update(
        czas=W.znacznik_czasu(), d=d, n_train=len(X), n_test=n_te, klasy_train={int(k): int(v) for k, v in
                                                                              y.value_counts().sort_index().items()},
        rankingi={m: W.wczytaj_train(m)[2] for m in W.METODY}, k_min=nk and W.zakres_k(konf, d)[0],
        k_max=W.zakres_k(konf, d)[-1], liczba_k=nk, cv=konf["cv"], scoring=konf["scoring"], siatki=siatki,
        trenowan_lacznie=fits, odpowiedzi_menu=konf["odpowiedzi_uczenie"], funkcje=konf["funkcje"],
        serie=nj["serie"], najlepsze_metod=nj["najlepsze_metod"], najlepsze_ogolnie=nj["najlepsze_ogolnie"],
        najlepsze_modele_folder=nj["najlepsze_modele_folder"], czasy_serii_min=czasy,
        czas_lacznie_h=round(sum(czasy.values()) / 60, 2) if czasy else None,
        prognoza_h=sz.get("lacznie_h"), kontrola=dict(wszystko_ok=ku.get("wszystko_ok"),
                                                      przeliczen=ku.get("przeliczen"),
                                                      przeliczen_zgodnych=ku.get("przeliczen_zgodnych")),
        wersje=dict(python=platform.python_version(), scikit_learn=wersja("scikit-learn"), numpy=wersja("numpy"),
                    pandas=wersja("pandas"), joblib=wersja("joblib"), matplotlib=wersja("matplotlib")),
        system=f"{platform.system()} {platform.release()}", procesor=platform.processor(),
        wersja_sklearn_prowadzacego=(pk.get("przyklady_prowadzacego") or {}).get("wersja_sklearn_prowadzacego"),
        rysunki=sorted(p.name for p in W.RYSUNKI.glob("*.png")))
    W.zapisz_json(W.SPRAW / "dane.json", dane)
    print(f"rysunki: {', '.join(dane['rysunki'])} → {W.wzgl(W.RYSUNKI)}; liczby → sprawozdanie/dane.json")


if __name__ == "__main__":
    main()
