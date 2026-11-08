"""06_statystyki.py – liczby i rysunki do sprawozdania z lab 3 → sprawozdanie/dane.json, sprawozdanie/rysunki/*.png.

Wymaga: legendy (01), raportów .par i ich kontroli (03, 04), pliku kontrolnego i porównania z data_full.csv (05).
Analizy cech liczone są na pliku kontrolnym qc/data_full_kontrolny_<kod>.csv – po pozytywnym porównaniu
(05_dane.py porownaj) jego wartości są identyczne z data_full.csv skryptu prowadzącego.

Rysunki: schemat.png, przyklady_bmp.png, fisher.png, rozklady.png, korelacje.png, pca.png, rozmiar.png
(styl jak w lab 1 i 2: Times New Roman, paleta Paul Tol „bright”, 300 dpi).
Użycie: python 06_statystyki.py [--zbior A]
"""
from __future__ import annotations

import argparse
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402
from PIL import Image  # noqa: E402

import wspolne as W  # noqa: E402

warnings.filterwarnings("ignore", message="findfont")
W.czcionka_matplotlib()
plt.rcParams.update({"font.size": 10, "axes.titleweight": "bold", "axes.titlesize": 11, "axes.edgecolor": "black",
                     "axes.linewidth": 0.6, "figure.facecolor": "white", "savefig.dpi": 300})
TOL = W.TOL
KOL_GRUPY = {"histogram": TOL[0], "gradient": TOL[1], "RLM": TOL[2], "COM": TOL[3], "AR": TOL[4],
             "falkowe": TOL[5], "geometria": TOL[6], "pomocnicze": TOL[6], "inne": TOL[6]}
PROG_ROZMIARU = 0.7          # |ρ Spearmana| cechy z bokiem kadru, od którego cecha uznana za „zależną od rozmiaru”


KROTKO_GRUPY = {"histogram": "histogram", "gradient": "gradient", "RLM": "RLM", "COM": "COM", "AR": "AR",
                "falkowe": "falkowe (Haar)"}


def zapisz(fig, nazwa: str) -> None:
    W.RYSUNKI.mkdir(parents=True, exist_ok=True)
    fig.savefig(W.RYSUNKI / nazwa, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def przecinki(ax, osie: str = "xy") -> None:
    """Przecinek dziesiętny w opisach osi (zapis polski)."""
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
    if "x" in osie:
        ax.xaxis.set_major_formatter(f)
    if "y" in osie:
        ax.yaxis.set_major_formatter(f)


def nieredundantne(tab: pd.DataFrame, X: pd.DataFrame, n: int = 4, prog: float = 0.8) -> list[str]:
    """Kolejne cechy z rankingu, każda słabo skorelowana (|ρ| < prog) z już wybranymi."""
    wybrane: list[str] = []
    for c in tab["cecha"]:
        if all(abs(spearman(X[c].to_numpy(), X[w].to_numpy())) < prog for w in wybrane):
            wybrane.append(c)
        if len(wybrane) == n:
            break
    return wybrane


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 3:
        return np.nan
    rx = pd.Series(x[m]).rank().to_numpy()
    ry = pd.Series(y[m]).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0:
        return np.nan
    return float(np.corrcoef(rx, ry)[0, 1])


def fisher(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Współczynnik Fishera dla wielu klas: Σ P_k (μ_k − μ)² / Σ P_k σ_k² (wariancja między- / wewnątrzklasowa)."""
    mu = np.nanmean(X, axis=0)
    licz = np.zeros(X.shape[1])
    mian = np.zeros(X.shape[1])
    for k in np.unique(y):
        Xk = X[y == k]
        p = len(Xk) / len(X)
        licz += p * (np.nanmean(Xk, axis=0) - mu) ** 2
        mian += p * np.nanvar(Xk, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(mian > 0, licz / mian, np.nan)


# ----------------------------------------------------------------------------------------------- rysunki
def rys_schemat() -> None:
    kroki = [("Kadry z lab 2\nPNG, 8 bit, kwadrat\n<k>_<NNNN>_crop.png", TOL[6]),
             ("Konwersja do BMP\n8 bit + paleta szarości\nkontrola piksel w piksel", TOL[4]),
             ("Numeracja 1…n w klasie\nklasaK/N.bmp\n+ legenda.csv", TOL[0]),
             ("MaZda: makro\nLoadImage → RunAnalysis\n→ SaveReport", TOL[2]),
             ("Raporty cech\nklasaK-par/klasaK-N.par\n(ROI = cały kadr)", TOL[2]),
             ("Kontrola .par\nkompletność, obraz↔raport", TOL[3]),
             ("Skrypt prowadzącego\nekstrakcjaDanych", TOL[1]),
             ("data_full.csv\n+ legenda wierszy", TOL[5])]
    fig, ax = plt.subplots(figsize=(7.2, 2.4))
    ax.set_xlim(0, 4)
    ax.set_ylim(0, 2)
    ax.axis("off")
    for i, (t, c) in enumerate(kroki):
        x, y = (i % 4) + 0.05, 1.12 if i < 4 else 0.10
        if i >= 4:
            x = 3 - (i - 4) + 0.05
        ax.add_patch(FancyBboxPatch((x, y), 0.88, 0.76, boxstyle="round,pad=0.02,rounding_size=0.06",
                                    fc=c, ec="black", lw=0.6, alpha=0.85))
        ax.text(x + 0.44, y + 0.38, t, ha="center", va="center", fontsize=7.8, linespacing=1.15)
    for i in range(3):
        ax.annotate("", (i + 1.05, 1.50), (i + 0.95, 1.50), arrowprops=dict(arrowstyle="->", lw=0.9))
        ax.annotate("", (2.95 - i, 0.48), (3.05 - i, 0.48), arrowprops=dict(arrowstyle="->", lw=0.9))
    ax.annotate("", (3.49, 0.88), (3.49, 1.10), arrowprops=dict(arrowstyle="->", lw=0.9))
    zapisz(fig, "schemat.png")


def rys_przyklady(leg: pd.DataFrame, baza) -> list:
    """Układ jak na przykładzie prowadzącego; obrazy BMP z numerem pliku pod spodem."""
    klasy = sorted(leg["klasa"].unique())
    fig, axs = plt.subplots(len(klasy), 6, figsize=(7.2, 1.42 * len(klasy)),
                            gridspec_kw=dict(width_ratios=[1.5, 1, 1, 1, 1, 1], wspace=0.04, hspace=0.22))
    axs = np.atleast_2d(axs)
    uzyte = []
    for i, k in enumerate(klasy):
        dk = leg[leg["klasa"] == k].sample(min(5, int((leg["klasa"] == k).sum())), random_state=W.SEED + int(k))
        dk = dk.sort_values("nr")
        ax = axs[i, 0]
        ax.axis("off")
        kol = "#228833" if W.KLASY[int(k)]["binarna"] == 0 else "#CC3311"
        nazwa = W.KLASY[int(k)]["pl"]
        if len(nazwa) > 18:
            nazwa = nazwa.replace(" ", "\n", 1)
        ax.text(0.5, 0.76, nazwa, ha="center", va="center", color=kol, fontsize=9.5, linespacing=1.0)
        ax.text(0.5, 0.46, f"({W.KLASY[int(k)]['en']})", ha="center", va="center", color=kol, fontsize=8,
                style="italic")
        ax.text(0.5, 0.15, W.WZOR_KAT_BMP.format(k=k), ha="center", va="center", color="#1F3FBF", fontsize=12)
        for j in range(5):
            a = axs[i, j + 1]
            a.set_xticks([])
            a.set_yticks([])
            if j < len(dk):
                r = dk.iloc[j]
                with Image.open(baza / r.plik_bmp) as im:
                    a.imshow(np.asarray(im.convert("L")), cmap="gray", vmin=0, vmax=255)
                a.set_xlabel(f"{r.plik_bmp.split('/')[-1]}  ({int(r.szer_px)} px)", fontsize=7, labelpad=1.5)
                uzyte.append(r.plik_bmp)
    zapisz(fig, "przyklady_bmp.png")
    return uzyte


def rys_fisher(tab: pd.DataFrame) -> None:
    t = tab.head(20).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    kol = [KOL_GRUPY.get(g, TOL[6]) for g in t["grupa"]]
    bary = ax.barh(range(len(t)), t["fisher"], color=kol, ec="black", lw=0.4)
    for b, zal in zip(bary, t["zalezna_od_rozmiaru"]):
        if zal:
            b.set_hatch("////")
    ax.set_yticks(range(len(t)))
    ax.set_yticklabels(t["cecha"], fontsize=8)
    ax.set_xlabel("współczynnik Fishera (wariancja międzyklasowa / wewnątrzklasowa)")
    grupy = [g for g in KOL_GRUPY if g in set(t["grupa"])]
    uchwyty = [Patch(fc=KOL_GRUPY[g], ec="black", lw=0.4, label=W.NAZWY_GRUP[g]) for g in grupy]
    uchwyty.append(Patch(fc="white", ec="black", hatch="////", lw=0.4,
                         label=f"zależna od boku kadru (|ρ| ≥ {str(PROG_ROZMIARU).replace('.', ',')})"))
    ax.legend(handles=uchwyty, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2,
              frameon=False)
    ax.grid(axis="x", lw=0.3, alpha=0.5)
    przecinki(ax, "x")
    zapisz(fig, "fisher.png")


def rys_rozklady(X: pd.DataFrame, y: np.ndarray, cechy4: list[str]) -> None:
    fig, axs = plt.subplots(2, 2, figsize=(7.2, 4.6))
    klasy = sorted(np.unique(y))
    for a, c in zip(axs.flat, cechy4):
        dane = [X.loc[y == k, c].dropna().to_numpy() for k in klasy]
        bp = a.boxplot(dane, patch_artist=True, widths=0.6, showfliers=False, medianprops=dict(color="black"))
        for p, k in zip(bp["boxes"], klasy):
            p.set_facecolor(TOL[int(k) % len(TOL)])
            p.set_alpha(0.85)
        a.set_xticks(range(1, len(klasy) + 1))
        a.set_xticklabels([W.SKROT[int(k)] for k in klasy], fontsize=8)
        a.set_title(c, fontsize=9.5)
        a.grid(axis="y", lw=0.3, alpha=0.5)
        przecinki(a, "y")
    fig.tight_layout()
    zapisz(fig, "rozklady.png")


def rys_korelacje(X: pd.DataFrame, cechy: list[str]) -> float:
    C = X[cechy].rank().corr().abs().to_numpy()
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    im = ax.imshow(C, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(len(cechy)))
    ax.set_yticks(range(len(cechy)))
    ax.set_xticklabels(cechy, rotation=90, fontsize=6.5)
    ax.set_yticklabels(cechy, fontsize=6.5)
    cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("|ρ Spearmana|")
    przecinki(cb.ax, "y")
    zapisz(fig, "korelacje.png")
    iu = np.triu_indices(len(cechy), 1)
    return float(np.mean(C[iu] >= 0.9))


def rys_pca(Z: np.ndarray, y: np.ndarray) -> list[float]:
    Zc = Z - Z.mean(axis=0)
    U, S, Vt = np.linalg.svd(Zc, full_matrices=False)
    war = (S ** 2) / np.sum(S ** 2)
    P = Zc @ Vt[:2].T
    fig, ax = plt.subplots(figsize=(6.4, 4.4))
    for k in sorted(np.unique(y)):
        m = y == k
        ax.scatter(P[m, 0], P[m, 1], s=6, alpha=0.55, color=TOL[int(k) % len(TOL)], label=W.SKROT[int(k)],
                   edgecolors="none")
    ax.set_xlabel(f"PC1 ({war[0] * 100:.1f}% wariancji)".replace(".", ","))
    ax.set_ylabel(f"PC2 ({war[1] * 100:.1f}% wariancji)".replace(".", ","))
    ax.legend(fontsize=8, markerscale=2.5, frameon=False)
    ax.grid(lw=0.3, alpha=0.5)
    przecinki(ax)
    zapisz(fig, "pca.png")
    return [float(w) for w in war[:10]]


def rys_rozmiar(rho: pd.DataFrame) -> None:
    grupy = [g for g in ["histogram", "gradient", "RLM", "COM", "AR", "falkowe"] if g in set(rho["grupa"])]
    fig, ax = plt.subplots(figsize=(7.2, 2.8))
    dane = [rho.loc[rho["grupa"] == g, "rho_abs"].dropna().to_numpy() for g in grupy]
    bp = ax.boxplot(dane, patch_artist=True, widths=0.55, medianprops=dict(color="black"), flierprops=dict(ms=2))
    for p, g in zip(bp["boxes"], grupy):
        p.set_facecolor(KOL_GRUPY[g])
        p.set_alpha(0.85)
    ax.axhline(PROG_ROZMIARU, ls="--", lw=0.8, color="black")
    ax.set_xticks(range(1, len(grupy) + 1))
    ax.set_xticklabels([f"{KROTKO_GRUPY[g]}\n(n = {len(d)})" for g, d in zip(grupy, dane)], fontsize=8.5)
    ax.set_ylabel("|ρ| cechy z bokiem kadru")
    ax.set_ylim(0, 1)
    ax.grid(axis="y", lw=0.3, alpha=0.5)
    przecinki(ax, "y")
    zapisz(fig, "rozmiar.png")


# ----------------------------------------------------------------------------------------------- główne
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    a = ap.parse_args()
    kod = a.zbior
    baza = W.katalog_zbioru(kod)
    leg = W.czytaj_csv(W.plik_legendy(kod))
    kp = W.QC / f"data_full_kontrolny_{kod}.csv"
    if not kp.exists():
        raise SystemExit("Brak pliku kontrolnego – uruchom `python 05_dane.py kontrolny`.")
    df = W.czytaj_csv(kp).merge(leg[["klasa", "nr", "szer_px"]], on=["klasa", "nr"], how="left")
    cechy_wsz = [c for c in df.columns if c not in ("klasa", "nr", "plik_bmp", "isic_id", "szer_px")]
    grupa = {c: W.grupa_cechy(c) for c in cechy_wsz}
    cechy = [c for c in cechy_wsz if grupa[c] not in ("pomocnicze", "geometria")]
    X = df[cechy].astype(float)
    sko = [c for c in cechy if np.isfinite(X[c]).all() and X[c].std() > 0]
    y = df["klasa"].to_numpy()
    bok = df["szer_px"].to_numpy(dtype=float)

    rho = pd.DataFrame(dict(cecha=sko, grupa=[grupa[c] for c in sko],
                            rho=[spearman(X[c].to_numpy(), bok) for c in sko]))
    rho["rho_abs"] = rho["rho"].abs()
    F = fisher(X[sko].to_numpy(), y)
    tab = pd.DataFrame(dict(cecha=sko, grupa=[grupa[c] for c in sko], fisher=F,
                            rho_bok=rho["rho"].to_numpy()))
    tab["zalezna_od_rozmiaru"] = tab["rho_bok"].abs() >= PROG_ROZMIARU
    tab = tab.sort_values("fisher", ascending=False).reset_index(drop=True)
    W.zapisz_csv(tab, W.QC / f"ranking_fishera_{kod}.csv")

    rys_schemat()
    przyklady = rys_przyklady(leg, baza)
    rys_fisher(tab)
    niezal = tab[~tab["zalezna_od_rozmiaru"]]
    cechy4 = nieredundantne(niezal if len(niezal) >= 4 else tab, X, 4)
    rys_rozklady(X, y, cechy4)
    top20 = tab["cecha"].head(20).tolist()
    frakcja_silnie_skorelowanych = rys_korelacje(X, top20)
    Z = ((X[sko] - X[sko].mean()) / X[sko].std()).to_numpy()
    war_pca = rys_pca(Z, y)
    rys_rozmiar(rho)

    # --- dane.json
    lk = W.czytaj_csv(baza / "legenda_klas.csv")
    kpar = W.czytaj_json(W.QC / f"kontrola_par_{kod}.json", {})
    por = W.czytaj_json(W.QC / f"porownanie_{kod}.json", {})
    test = W.czytaj_json(W.QC / "test_mazda.json", {})
    bmp = W.czytaj_json(W.QC / f"bmp_podsumowanie_{kod}.json", {})
    log = W.czytaj_csv(W.QC / "mazda_log.csv") if (W.QC / "mazda_log.csv").exists() else pd.DataFrame()
    log_z = log[log["zbior"] == kod] if len(log) else log
    przyk = baza / leg["plik_par"].iloc[0]
    nagl = W.czytaj_par(przyk)["naglowek"] if przyk.exists() else {}
    df_path = baza / W.NAZWA_DATA_FULL
    dane = dict(
        zbior=kod, katalog=str(baza.relative_to(W.ROOT)),
        klasy=lk.to_dict(orient="records"),
        obrazy=int(len(leg)), MB_bmp=bmp.get("MB_bmp"),
        bok=dict(min=int(leg["szer_px"].min()), mediana=float(leg["szer_px"].median()),
                 max=int(leg["szer_px"].max())),
        cechy=dict(wszystkie=len(cechy_wsz), tekstury=len(cechy), wg_grup=pd.Series(grupa).value_counts().to_dict(),
                   pomocnicze=[c for c in cechy_wsz if grupa[c] == "pomocnicze"],
                   niestale_skonczone=len(sko)),
        naglowek_par=nagl,
        mazda=dict(partie=int(len(log_z)), czas_s=float(log_z["czas_s"].sum()) if len(log_z) else None,
                   s_na_obraz=float(log_z["czas_s"].sum() / max(log_z["obrazy"].sum(), 1)) if len(log_z) else None,
                   test=test.get("czas_na_obraz_s"), opcje_z_pliku=W.PLIK_OPCJI.exists()),
        kontrola_par=kpar, porownanie=por,
        data_full=dict(istnieje=df_path.exists(),
                       MB=round(df_path.stat().st_size / 2**20, 2) if df_path.exists() else None),
        fisher_top=tab.head(20).to_dict(orient="records"),
        fisher_top_niezalezne=niezal.head(10).to_dict(orient="records"),
        rozmiar=dict(prog=PROG_ROZMIARU, zalezne=int(tab["zalezna_od_rozmiaru"].sum()),
                     zalezne_wg_grup=tab[tab["zalezna_od_rozmiaru"]]["grupa"].value_counts().to_dict(),
                     zalezne_w_top20=int(tab.head(20)["zalezna_od_rozmiaru"].sum()),
                     mediana_rho_wg_grup=rho.groupby("grupa")["rho_abs"].median().round(3).to_dict()),
        korelacje_top20_frakcja_par_rho_ge_0_9=frakcja_silnie_skorelowanych,
        pca_wariancja=war_pca, rozklady_cechy=cechy4, przyklady_bmp=przyklady,
    )
    W.zapisz_json(W.SPRAW / "dane.json", dane)
    print(f"Rysunki: {sorted(p.name for p in W.RYSUNKI.glob('*.png'))}")
    print(f"dane.json: {W.SPRAW / 'dane.json'}")
    print("Top-10 Fisher:", ", ".join(f"{r.cecha} ({r.fisher:.3f})" for r in tab.head(10).itertuples()))
    print(f"Cechy zależne od boku kadru (|ρ| ≥ {PROG_ROZMIARU}): {dane['rozmiar']['zalezne']} z {len(tab)}")


if __name__ == "__main__":
    main()
