r"""05_rysunki.py – rysunki sprawozdania i sprawozdanie\dane.json (wszystkie liczby do sprawozdania i dokumentu).

  python 05_rysunki.py

Styl jak w lab 1–5: Times New Roman, paleta Paul Tol, 300 dpi, przecinek dziesiętny, opisy po polsku.
  schemat.png            – miejsce lab 6 w procesie: walidacja (lab 5) → wybór → ewaluacja → model docelowy → lab 7
  walidacja_slupki.png   – najlepsze modele 6 metod selekcji: dokładność walidacji [%], liczba cech, wybrany model
  klasy_test.png         – liczności klas (zbiór treningowy i testowy) → decyzja macro/ważona
  macierz_pomylek.png    – macierz pomyłek modelu docelowego: liczności i odsetki w wierszach (czułość klas)
  metryki_klas.png       – precyzja, czułość, F1 i swoistość dla każdej klasy
  walidacja_vs_test.png  – dokładność walidacji (lab 5) a dokładność testowa (95% przedział ufności), poziomy odniesienia
Wymaga: 03_walidacja.py, 04_ewaluacja.py.
"""
from __future__ import annotations

import math
import platform
import sys
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

import wspolne as W  # noqa: E402

warnings.filterwarnings("ignore")
W.czcionka_matplotlib()
plt.rcParams.update({"font.size": 10, "axes.titleweight": "bold", "axes.titlesize": 11, "axes.edgecolor": "black",
                     "axes.linewidth": 0.6, "figure.facecolor": "white", "savefig.dpi": 300})
TOL = W.TOL
RYS = ["schemat.png", "walidacja_slupki.png", "klasy_test.png", "macierz_pomylek.png", "metryki_klas.png",
       "walidacja_vs_test.png"]


def zapisz(fig, nazwa: str) -> None:
    W.RYSUNKI.mkdir(parents=True, exist_ok=True)
    fig.savefig(W.RYSUNKI / nazwa, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def przecinki(ax, osie: str = "y") -> None:
    f = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))
    if "x" in osie:
        ax.xaxis.set_major_formatter(f)
    if "y" in osie:
        ax.yaxis.set_major_formatter(f)


def rys_schemat(wal: dict, ew: dict, n_tr: int, n_te: int) -> None:
    doc = ew["model_docelowy"]
    gora = [(f"lab 5: 36 serii\n(6 metod selekcji ×\n6 klasyfikatorów)\nwalidacja krzyżowa\n{n_tr} obrazów", TOL[6]),
            ("6 najlepszych modeli\nmetod selekcji\n(max ACC → mniej cech)", TOL[0]),
            ("wykres zbiorczy\nwalidacji\n(skrypt prowadzącego)", TOL[0]),
            (f"najlepszy model\nwg walidacji:\n{', '.join(W.symbol(m) for m in wal['do_ewaluacji'])}", TOL[4])]
    dol = [("lab 7: aplikacja\nkonsolowa – predykcja\nklasy nowych obrazów", TOL[1]),
           (f"model docelowy\n{', '.join(W.symbol(m) for m in doc)}\n(opis: dokładność, precyzja,\nczułość, F1, macierz pomyłek)",
            TOL[5]),
           ("raport klasyfikacji\n+ macierz pomyłek\n(skrypt prowadzącego)\nagregacja " + ew["agregacja"]["agregacja"],
            TOL[2]),
           (f"ewaluacja – jeden raz\nna zbiorze testowym\n({n_te} obrazów, dotąd\nnieużywany)", TOL[3])]
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    ax.set_xlim(0, 4)
    ax.set_ylim(-0.2, 2.12)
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
    ax.text(0.05, 1.97, "walidacja (zbiór treningowy)", fontsize=7, style="italic", va="bottom")
    ax.text(0.05, 0.05, "ewaluacja (zbiór testowy) i zastosowanie", fontsize=7, style="italic", va="top")
    zapisz(fig, "schemat.png")


def rys_walidacja(wal: dict, poziom_los: float, poziom_maj: float) -> None:
    w = wal["najlepsze_metod"]
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    x = np.arange(len(w))
    kol = [TOL[1] if r["najlepszy_ogolnie"] else TOL[0] for r in w]
    sl = ax.bar(x, [100 * r["ACC"] for r in w], color=kol, edgecolor="black", lw=0.6, width=0.62)
    for s, r in zip(sl, w):
        ax.text(s.get_x() + s.get_width() / 2, s.get_height() + 1.0, f"{100 * r['ACC']:.0f}%", ha="center",
                va="bottom", fontsize=9, fontweight="bold" if r["najlepszy_ogolnie"] else "normal")
        ax.text(s.get_x() + s.get_width() / 2, 2.0, f"N = {r['N']}", ha="center", va="bottom", fontsize=8,
                color="white" if r["najlepszy_ogolnie"] else "black")
    ax.axhline(100 * poziom_los, color="grey", ls=":", lw=0.9, label=f"klasyfikacja losowa (1/5 = {100 * poziom_los:.0f}%)")
    ax.axhline(100 * poziom_maj, color="grey", ls="--", lw=0.9,
               label=f"udział najliczniejszej klasy ({W.dz(100 * poziom_maj, 1)}%)")
    ax.bar([0], [0], color=TOL[1], edgecolor="black", lw=0.6, label="najlepszy model ogółem (reguła)")
    ax.legend(fontsize=7, loc="upper right", frameon=True, framealpha=0.95, ncol=1)
    ax.set_xticks(x, [f"{r['symbol']}\n({W.NAZWY_METOD[r['metoda_selekcji']]})" for r in w], fontsize=8)
    ax.set_ylabel("Dokładność walidacji [%]")
    ax.set_ylim(0, max(70, 100 * max(r["ACC"] for r in w) + 22))
    ax.set_title("Najlepsze modele metod selekcji – walidacja krzyżowa (lab 5)")
    ax.grid(axis="y", lw=0.3, alpha=0.6)
    ax.set_axisbelow(True)
    zapisz(fig, "walidacja_slupki.png")


def rys_klasy(l_tr: dict, l_te: dict, agr: dict) -> None:
    k = sorted(W.KLASY)
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    x = np.arange(len(k))
    n_tr, n_te = sum(l_tr.values()), sum(l_te.values())
    s1 = ax.bar(x - 0.2, [100 * l_tr[str(i)] / n_tr for i in k], 0.38, color=TOL[0], edgecolor="black", lw=0.5,
                label=f"zbiór treningowy (n = {n_tr})")
    s2 = ax.bar(x + 0.2, [100 * l_te[str(i)] / n_te for i in k], 0.38, color=TOL[2], edgecolor="black", lw=0.5,
                label=f"zbiór testowy (n = {n_te})")
    for s, li in ((s1, l_tr), (s2, l_te)):
        for b, i in zip(s, k):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.3, str(li[str(i)]), ha="center", va="bottom",
                    fontsize=7)
    ax.axhline(20, color="grey", ls=":", lw=0.9)
    ax.set_xticks(x, [f"{i}: {W.KLASY[i]['skrot']}" for i in k], fontsize=8)
    ax.set_ylabel("Udział klasy [%]")
    ax.set_ylim(0, 32)
    przecinki(ax)
    ax.legend(fontsize=7.5, loc="upper right", frameon=False)
    ax.set_title(f"Liczności klas – różnica udziałów w zbiorze testowym {W.dz(agr['roznica_pp'], 1)} p.p. "
                 f"→ średnia {'makro' if agr['agregacja'] == 'macro' else 'ważona'}", fontsize=10)
    zapisz(fig, "klasy_test.png")


def rys_macierz(e: dict) -> None:
    cm = np.array(e["macierz"])
    k = sorted(W.KLASY)
    etyk = [W.KLASY[i]["skrot"] for i in k]
    proc = 100 * cm / cm.sum(axis=1, keepdims=True)
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 3.5))
    for ax, dane, tytul, fmt in ((axs[0], cm, "liczba obrazów", "{:d}"), (axs[1], proc, "% wiersza (czułość na "
                                                                                       "przekątnej)", "{:.1f}")):
        ax.imshow(dane, cmap="Blues", vmin=0, vmax=dane.max())
        for i in range(len(k)):
            for j in range(len(k)):
                v = dane[i, j]
                t = fmt.format(int(v)) if fmt == "{:d}" else fmt.format(v).replace(".", ",")
                ax.text(j, i, t, ha="center", va="center", fontsize=7.5,
                        color="white" if v > 0.6 * dane.max() else "black",
                        fontweight="bold" if i == j else "normal")
        ax.set_xticks(range(len(k)), etyk, rotation=35, ha="right", fontsize=7.5)
        ax.set_yticks(range(len(k)), etyk, fontsize=7.5)
        ax.set_xlabel("klasa przewidywana", fontsize=8)
        ax.set_title(tytul, fontsize=9, fontweight="normal")
    axs[0].set_ylabel("klasa rzeczywista", fontsize=8)
    fig.suptitle(f"Macierz pomyłek – {e['symbol']} (zbiór testowy, n = {e['n']})", fontsize=10, fontweight="bold")
    fig.tight_layout()
    zapisz(fig, "macierz_pomylek.png")


def rys_metryki(e: dict) -> None:
    k = sorted(W.KLASY)
    miary = [("precision", "precyzja", TOL[0]), ("recall", "czułość", TOL[1]), ("f1", "F1", TOL[2]),
             ("specificity", "swoistość", TOL[6])]
    fig, ax = plt.subplots(figsize=(7.0, 3.2))
    x = np.arange(len(k))
    for j, (klucz, nazwa, kol) in enumerate(miary):
        v = [e["klasy"][str(i)][klucz] for i in k]
        ax.bar(x + (j - 1.5) * 0.2, v, 0.19, color=kol, edgecolor="black", lw=0.4, label=nazwa)
    ax.axhline(e["accuracy"], color="black", ls="--", lw=0.9, label=f"dokładność ogólna {W.dz(e['accuracy'])}")
    ax.set_xticks(x, [f"{W.KLASY[i]['skrot']}\n(n = {e['klasy'][str(i)]['support']})" for i in k], fontsize=8)
    ax.set_ylim(0, 1.05)
    przecinki(ax)
    ax.set_ylabel("wartość miary")
    ax.legend(ncol=5, fontsize=7, loc="upper left", frameon=False)
    ax.set_ylim(0, 1.12)
    ax.set_title(f"Miary jakości dla klas – {e['symbol']} (zbiór testowy)")
    ax.grid(axis="y", lw=0.3, alpha=0.6)
    ax.set_axisbelow(True)
    zapisz(fig, "metryki_klas.png")


def rys_wal_test(wal: dict, ew: dict, poziom_los: float, poziom_maj: float, n_tr: int) -> None:
    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    n_mod = len(ew["ewaluacja"])
    pozycje, etyk = [], []
    for i, e in enumerate(ew["ewaluacja"]):
        acc_w = next(r["ACC"] for r in wal["najlepsze_metod"] if r["model"] == e["model"])
        bw = math.sqrt(acc_w * (1 - acc_w) / n_tr)
        lo, hi = e["accuracy_ci95"]
        x0 = 3 * i
        ax.bar(x0, 100 * acc_w, 0.7, color=TOL[0], edgecolor="black", lw=0.5,
               label="walidacja krzyżowa (lab 5, zbiór treningowy)" if i == 0 else None)
        ax.errorbar(x0, 100 * acc_w, yerr=196 * bw, color="black", capsize=4, lw=0.8)
        ax.bar(x0 + 1, 100 * e["accuracy"], 0.7, color=TOL[2], edgecolor="black", lw=0.5,
               label="ewaluacja (zbiór testowy)" if i == 0 else None)
        ax.errorbar(x0 + 1, 100 * e["accuracy"], yerr=[[100 * (e["accuracy"] - lo)], [100 * (hi - e["accuracy"])]],
                    color="black", capsize=4, lw=0.8)
        ax.text(x0, 100 * acc_w + 196 * bw + 1, f"{W.dz(100 * acc_w, 0)}%", ha="center", fontsize=8)
        ax.text(x0 + 1, 100 * hi + 1, f"{W.dz(100 * e['accuracy'], 1)}%", ha="center", fontsize=8)
        pozycje.append(x0 + 0.5)
        etyk.append(e["symbol"])
    ax.axhline(100 * poziom_los, color="grey", ls=":", lw=0.9, label=f"klasyfikacja losowa ({100 * poziom_los:.0f}%)")
    ax.axhline(100 * poziom_maj, color="grey", ls="--", lw=0.9,
               label=f"najliczniejsza klasa w zbiorze testowym ({W.dz(100 * poziom_maj, 1)}%)")
    ax.set_xlim(-1.0, 3 * (n_mod - 1) + 2.0)
    ax.set_xticks(pozycje, etyk)
    ax.set_ylabel("Dokładność [%]")
    ax.set_ylim(0, 75)
    ax.legend(fontsize=7, loc="upper right", frameon=False)
    ax.set_title("Dokładność walidacji a dokładność na zbiorze testowym (95% przedział ufności)", fontsize=10)
    zapisz(fig, "walidacja_vs_test.png")


def main() -> None:
    konf = W.wczytaj_konfiguracje()
    wal = W.czytaj_json(W.QC / "walidacja.json")
    ew = W.czytaj_json(W.QC / "ewaluacja.json")
    if not wal or not ew:
        raise SystemExit("Brak qc/walidacja.json lub qc/ewaluacja.json – najpierw 03 i 04.")
    _, y_tr, _ = W.wczytaj_zbior(W.plik_train("SBS"))
    _, y_te, cechy = W.wczytaj_zbior(W.plik_test("SBS"))
    l_tr = {str(k): int((y_tr == k).sum()) for k in sorted(W.KLASY)}
    l_te = {str(k): int((y_te == k).sum()) for k in sorted(W.KLASY)}
    n_tr, n_te = len(y_tr), len(y_te)
    poziom_los = 1 / len(W.KLASY)
    poziom_maj = max(l_te.values()) / n_te
    poziom_maj_tr = max(l_tr.values()) / n_tr
    docelowy = ew["model_docelowy"][0]
    e_doc = next(e for e in ew["ewaluacja"] if e["model"] == docelowy)
    rys_schemat(wal, ew, n_tr, n_te)
    rys_walidacja(wal, poziom_los, poziom_maj_tr)
    rys_klasy(l_tr, l_te, ew["agregacja"])
    rys_macierz(e_doc)
    rys_metryki(e_doc)
    rys_wal_test(wal, ew, poziom_los, poziom_maj, n_tr)
    acc_w = next(r["ACC"] for r in wal["najlepsze_metod"] if r["model"] == docelowy)
    kk = sorted(W.KLASY)
    cm = np.array(e_doc["macierz"])
    najw_pomylki = sorted(((int(cm[i, j]), i, j) for i in kk for j in kk if i != j), reverse=True)[:5]
    l5 = W.czytaj_json(W.DANE / "dane_sprawozdania_lab5.json", {}) or {}
    prz = W.czytaj_json(W.QC / "przygotowanie.json", {}) or {}
    dane = dict(
        meta=dict(przedmiot="Naukowy projekt zespołowy", lab=6, u_prowadzacego="Lab07",
                  tytul="Podsumowanie walidacji i ewaluacja najlepszego modelu klasyfikacyjnego"),
        wersje=dict(python=sys.version.split()[0], platforma=platform.platform(),
                    scikit_learn=W.wersja_pakietu("scikit-learn"), pandas=W.wersja_pakietu("pandas"),
                    numpy=W.wersja_pakietu("numpy"), matplotlib=W.wersja_pakietu("matplotlib"),
                    lab5=prz.get("wersje", {}).get("lab5")),
        konfiguracja=dict(skrypt_walidacji=konf.get("skrypt_walidacji"), skrypt_ewaluacji=konf.get("skrypt_ewaluacji"),
                          symbole_klas=konf.get("symbole_klas"),
                          regula_walidacji=konf.get("regula_walidacji"), agregacja=konf.get("agregacja"),
                          prog_nierownowagi_pp=konf.get("prog_nierownowagi_pp")),
        klasy={str(k): v for k, v in W.KLASY.items()},
        zbiory=dict(n_train=n_tr, n_test=n_te, licznosci_train=l_tr, licznosci_test=l_te,
                    udzialy_test={k: v / n_te for k, v in l_te.items()},
                    udzialy_train={k: v / n_tr for k, v in l_tr.items()}, liczba_cech=len(cechy),
                    poziom_losowy=poziom_los, poziom_najliczniejszej_test=poziom_maj,
                    poziom_najliczniejszej_train=poziom_maj_tr),
        walidacja=dict(regula=wal["regula"], opis_reguly=wal["opis_reguly"], najlepsze_metod=wal["najlepsze_metod"],
                       max_acc=wal["max_acc"], remis_acc=wal["remis_acc"], do_ewaluacji=wal["do_ewaluacji"],
                       zgodne_z_lab5=wal["zgodne_z_lab5"], wartosci_skryptu=wal["wartosci_skryptu"],
                       blad_std_walidacji=math.sqrt(acc_w * (1 - acc_w) / n_tr),
                       skrypt=wal.get("skrypt", {}).get("stan")),
        ewaluacja=dict(modele=ew["modele"], agregacja=ew["agregacja"], tabela=ew["tabela"],
                       model_docelowy=ew["model_docelowy"], kontrola=ew.get("kontrola"),
                       wyniki=ew["ewaluacja"], licznosci_test=ew["licznosci_test"],
                       roznica_walidacja_test=acc_w - e_doc["accuracy"],
                       najwieksze_pomylki=[dict(liczba=n, rzeczywista=i, przewidywana=j) for n, i, j in najw_pomylki],
                       wydruk=ew.get("skrypt", {}).get("wydruk"), rysunki_skryptu=ew.get("skrypt", {}).get("rysunki")),
        model_docelowy=W.czytaj_json(W.MODEL_DOCELOWY),
        lab5=dict(serii=36, trenowan=l5.get("trenowan_lacznie"), czas_kolejki_h=l5.get("czas_lacznie_h"),
                  k_min=l5.get("k_min"), k_max=l5.get("k_max"), cv=l5.get("cv"),
                  wersja_sklearn_prowadzacego=l5.get("wersja_sklearn_prowadzacego")),
        rysunki=RYS,
    )
    W.zapisz_json(W.SPRAW / "dane.json", dane)
    print(f"rysunki → {W.wzgl(W.RYSUNKI)}/: {', '.join(RYS)}")
    print(f"dane → {W.wzgl(W.SPRAW / 'dane.json')}")


if __name__ == "__main__":
    main()
