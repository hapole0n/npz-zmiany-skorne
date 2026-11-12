"""03_szacuj_czas.py – czas metod opakowujących (SFS, SBS, RFE) przed długim przebiegiem + wariant awaryjny.

Tryby:
  python 03_szacuj_czas.py [--train PLIK]
      Pomiar na TYM komputerze: czas jednej oceny podzbioru cech (cross_val_score z estymatorem, cv i scoring
      ze skryptu prowadzącego – qc/parametry_skryptow.json) dla k = 1…d cech, czas jednego dopasowania (RFE);
      model kosztu:  SFS (w przód do k_max):  Σ_{s=1..k_max} (d − s + 1)·c(s)
                     SBS (wstecz do k_min):   c(d) + Σ_{s=d..k_min+1} s·c(s − 1)
                     RFE:                     Σ dopasowań f(k) dla k = d, d − step, …
      ÷ przyspieszenie z n_jobs (rdzenie logiczne / fizyczne), × "mnoznik_kosztu" z parametrów (domyślnie 1 – gdy
      skrypt robi więcej, np. powtarza SFS dla każdego k). Ten sam rachunek dla zbiorów po usunięciu cech
      nadmiarowych (|r| ≥ 0,99 / 0,98 / 0,95 na zbiorze treningowym). Zalecenie: pierwszy wariant, którego łączny
      czas ≤ LIMIT_WRAPPER_H (wspolne.py). Wynik: qc/szacunek_czasu.json.
  python 03_szacuj_czas.py --redukcja 0.99 --cel-train PLIK --cel-test PLIK [--zrodlo-train P --zrodlo-test P]
      Wariant awaryjny (tylko gdy zalecony): kopie plików train/test bez cech nadmiarowych, zapis identyczny
      z oryginałem (te same liczby, separator, kodowanie). Usuwanie bez etykiet, wg kolejności kolumn.
      Wynik: qc/redukcja.json, qc/redukcja_usuniete.csv.
  python 03_szacuj_czas.py --postep qc/logi/<etykieta>.txt --metoda sfs|sbs|rfe
      Postęp i przewidywany koniec trwającego przebiegu (z wierszy mlxtend verbose=2: „Features: k/…”,
      lub RFE verbose: „Fitting estimator with k features.”).
"""
from __future__ import annotations

import argparse
import os
import re
import statistics
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

import wspolne as W


# ----------------------------------------------------------------------------------------------- model kosztu
def interpolator(ks, ts):
    ks, ts = np.asarray(ks, float), np.asarray(ts, float)

    def c(k):
        if k <= ks[-1]:
            return float(np.interp(k, ks, ts))
        nach = (ts[-1] - ts[-2]) / (ks[-1] - ks[-2]) if len(ks) > 1 else ts[-1] / ks[-1]
        return float(ts[-1] + nach * (k - ks[-1]))
    return c


def czas_sfs(c, d, k_max, floating=False):
    return sum((d - s + 1) * c(s) for s in range(1, k_max + 1)) * (2.0 if floating else 1.0)


def czas_sbs(c, d, k_min=1, floating=False):
    return (c(d) + sum(s * c(s - 1) for s in range(d, k_min, -1))) * (2.0 if floating else 1.0)


def liczba_lub(v, domyslnie):
    """k_features / n_features_to_select z parametrów: liczba albo opis („all”, „petla …”) → int lub domyślnie."""
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return domyslnie


def koszt_metody(m, c, dd, d, cfg) -> float:
    """Czas jednego przebiegu metody (s, 1 rdzeń) dla dd cech; „petla_po_k” – skrypt powtarza selekcję dla
    k = 1…dd (jak selekcja_Wrapper.py prowadzącego: nowy SequentialFeatureSelector / RFE dla każdego k)."""
    petla = bool(cfg.get("petla_po_k"))
    fl = bool(cfg.get("floating"))
    if m == "sfs":
        if petla:
            return sum(czas_sfs(c, dd, k, fl) for k in range(1, dd + 1))
        kmax = liczba_lub(cfg.get("k_features"), dd)
        return czas_sfs(c, dd, dd if kmax >= d else min(kmax, dd), fl)
    if m == "sbs":
        if petla:
            return sum(czas_sbs(c, dd, k, fl) for k in range(1, dd + 1))
        return czas_sbs(c, dd, max(1, min(liczba_lub(cfg.get("k_features"), 1), dd)), fl)
    step = cfg.get("step", 1)
    if petla:
        return sum(sum(c(j) for j in kroki_rfe(dd, k, step)) for k in range(1, dd + 1))
    n_sel = cfg.get("n_features_to_select", 1)
    try:
        n_sel = float(n_sel)
        n_sel = max(1, min(int(n_sel), dd)) if n_sel >= 1 else max(1, int(n_sel * dd))
    except (TypeError, ValueError):
        n_sel = 1
    return sum(c(k) for k in kroki_rfe(dd, n_sel, step))


def kroki_rfe(d, n_sel, step):
    if isinstance(step, float) and 0 < step < 1:
        step = max(1, int(step * d))
    step = max(1, int(step))
    ks, n = [], d
    while n > n_sel:
        ks.append(n)
        n -= min(step, n - n_sel)
    ks.append(n_sel)                                     # dopasowanie końcowe
    return ks


def przyspieszenie(n_jobs, biblioteka="mlxtend", cv_n=5) -> float:
    logiczne = os.cpu_count() or 1
    fizyczne = max(1, logiczne // 2) if logiczne >= 4 else logiczne
    if n_jobs in (None, 0, 1):
        return 1.0
    w = logiczne + 1 + int(n_jobs) if int(n_jobs) < 0 else int(n_jobs)
    w = max(1, min(w, logiczne))
    s = (min(w, fizyczne) + 0.25 * max(0, w - fizyczne)) * 0.85
    if biblioteka == "sklearn":                          # sklearn SequentialFeatureSelector: równolegle tylko foldy CV
        s = min(s, cv_n)
    return max(1.0, s)


def liczba_foldow(cv) -> int:
    if isinstance(cv, int):
        return max(1, cv)
    return int(getattr(cv, "n_splits", 5))


# ----------------------------------------------------------------------------------------------- pomiar
def zmierz(est, cv, scoring, X, y, ks, rng, budzet_s=240, tylko_fit=False):
    from sklearn.base import clone
    from sklearn.model_selection import cross_val_score
    wyniki = []
    t_start = time.perf_counter()
    for k in ks:
        powt = 3 if k <= 20 else 2 if k <= 120 else 1
        czasy = []
        for _ in range(powt):
            kol = rng.choice(X.shape[1], size=k, replace=False)
            t0 = time.perf_counter()
            if tylko_fit or cv in (0, None):
                e = clone(est).fit(X[:, kol], y)
                if not tylko_fit:
                    e.score(X[:, kol], y)
            else:
                cross_val_score(clone(est), X[:, kol], y, cv=cv, scoring=scoring, n_jobs=1)
            czasy.append(time.perf_counter() - t0)
        wyniki.append((k, statistics.median(czasy)))
        print(f"    k = {k:4d}: {wyniki[-1][1] * 1000:9.1f} ms")
        if time.perf_counter() - t_start > budzet_s and k != ks[-1]:
            print("    (limit czasu pomiaru – dalsze k ekstrapolowane liniowo)")
            break
    return wyniki


def tryb_szacunek(a) -> None:
    import warnings
    warnings.filterwarnings("ignore")
    par = W.wczytaj_parametry()
    wr = par.get("wrapper", {})
    p_tr = Path(a.train) if a.train else None
    if p_tr is None:
        for kat in (W.PRACA_SC / "data", W.WYNIKI_PW):
            trs, _ = W.znajdz_pare(kat) if kat.exists() else ([], [])
            if len(trs) == 1:
                p_tr = trs[0]
                break
    if p_tr is None:
        raise SystemExit("Nie znaleziono pliku treningowego – podaj --train.")
    df, _ = W.czytaj_tabele(p_tr)
    cechy = list(df.columns[:-1])
    X = df[cechy].to_numpy(float)
    y = df[df.columns[-1]].to_numpy().astype(int)
    d = X.shape[1]
    ns = W.przestrzen_nazw()
    rng = np.random.default_rng(0)
    print(f"Dane: {W.wzgl(p_tr)} – {X.shape[0]} wierszy × {d} cech; rdzenie logiczne: {os.cpu_count()}")

    grid = sorted({k for k in (1, 2, 5, 10, 20, 40, 80, 120, 160, 200, 240, d) if 1 <= k <= d})
    warianty_d = [("pełny zbiór cech", None, d)]
    for prog in W.PROGI_REDUKCJI:
        zach, _ = W.redukcja_redundancji(X, cechy, prog)
        warianty_d.append((f"bez cech nadmiarowych |r| ≥ {prog}", prog, len(zach)))

    wynik = dict(plik=W.wzgl(p_tr), wiersze=int(X.shape[0]), cechy=d, rdzenie_logiczne=os.cpu_count(),
                 limit_h=W.LIMIT_WRAPPER_H, metody={}, warianty=[])
    koszty = {}
    for m in ("sfs", "sbs", "rfe"):
        cfg = wr.get(m)
        if not cfg:
            print(f"  {m.upper()}: brak opisu w {W.wzgl(W.PARAMETRY)} – pominięto")
            continue
        est = W.wyrazenie(cfg["estymator"], ns)
        if m == "rfe":
            print(f"  RFE – czas dopasowania estymatora {cfg['estymator']}:")
            pom = zmierz(est, None, None, X, y, grid, rng, tylko_fit=True)
            cv_n, biblioteka = 1, "sklearn-rfe"
        else:
            cv = W.wyrazenie(cfg.get("cv", 5), ns)
            scoring = cfg.get("scoring", "accuracy")
            print(f"  {m.upper()} – czas oceny podzbioru: {cfg['estymator']}, cv = {cfg.get('cv', 5)}, scoring = {scoring}:")
            pom = zmierz(est, cv, scoring, X, y, grid, rng)
            cv_n, biblioteka = liczba_foldow(cv), wr.get("biblioteka", "mlxtend")
        koszty[m] = dict(k=[k for k, _ in pom], s=[t for _, t in pom])
        s = przyspieszenie(cfg.get("n_jobs"), "sklearn" if biblioteka == "sklearn" else "mlxtend", cv_n) \
            if m != "rfe" else 1.0                       # RFE w sklearn liczy sekwencyjnie (n_jobs nie dotyczy)
        wynik["metody"][m] = dict(cfg, przyspieszenie=round(s, 2), pomiar_ms={int(k): round(t * 1000, 2) for k, t in pom})

    for nazwa, prog, dd in warianty_d:
        w = dict(wariant=nazwa, prog=prog, cechy=dd)
        razem = 0.0
        for m, kz in koszty.items():
            c = interpolator(kz["k"], kz["s"])
            cfg = wr[m]
            t1 = koszt_metody(m, c, dd, d, cfg)
            t1 *= float(cfg.get("mnoznik_kosztu", 1.0))     # gdy skrypt wykonuje jeszcze inną dodatkową pracę
            tp = t1 / wynik["metody"][m]["przyspieszenie"]
            w[f"{m}_h_1_rdzen"] = round(t1 / 3600, 2)
            w[f"{m}_h"] = round(tp / 3600, 2)
            razem += tp
        w["razem_h"] = round(razem / 3600, 2)
        wynik["warianty"].append(w)

    zal = next((w for w in wynik["warianty"] if w["razem_h"] <= W.LIMIT_WRAPPER_H), None)
    wynik["zalecenie"] = dict(wariant=zal["wariant"], prog=zal["prog"], cechy=zal["cechy"], razem_h=zal["razem_h"]) \
        if zal else dict(wariant=None, uwaga="żaden wariant nie mieści się w limicie – STOP, zapytaj użytkownika")
    W.zapisz_json(W.QC / "szacunek_czasu.json", wynik)
    print("\n  wariant                                cechy   SFS [h]   SBS [h]   RFE [h]   razem [h]")
    for w in wynik["warianty"]:
        print(f"  {w['wariant']:<38} {w['cechy']:5d} {w.get('sfs_h', 0):9.2f} {w.get('sbs_h', 0):9.2f} "
              f"{w.get('rfe_h', 0):9.2f} {w['razem_h']:11.2f}")
    print(f"  (przyspieszenie z n_jobs: " + ", ".join(f"{m.upper()} ×{v['przyspieszenie']}" for m, v in
                                                     wynik["metody"].items()) + f"; limit {W.LIMIT_WRAPPER_H} h)")
    if zal:
        print(f"ZALECENIE: {zal['wariant']} ({zal['cechy']} cech), przewidywany czas ≈ {zal['razem_h']} h")
    else:
        print("ZALECENIE: brak – żaden wariant nie mieści się w limicie (STOP, zapytaj użytkownika)")


# ----------------------------------------------------------------------------------------------- redukcja
def tryb_redukcja(a) -> None:
    if not (a.cel_train and a.cel_test):
        raise SystemExit("--redukcja wymaga --cel-train i --cel-test (pliki wejściowe skryptów selekcji).")
    if a.zrodlo_train and a.zrodlo_test:
        z_tr, z_te = Path(a.zrodlo_train), Path(a.zrodlo_test)
    else:
        trs, tes = W.znajdz_pare(W.WYNIKI_PW)
        if len(trs) != 1 or len(tes) != 1:
            raise SystemExit("Podaj --zrodlo-train i --zrodlo-test.")
        z_tr, z_te = trs[0], tes[0]
    df, _ = W.czytaj_tabele(z_tr)
    cechy, etyk = list(df.columns[:-1]), df.columns[-1]
    zach, usun = W.redukcja_redundancji(df[cechy].to_numpy(float), cechy, a.redukcja)
    for z, c in ((z_tr, Path(a.cel_train)), (z_te, Path(a.cel_test))):
        if c.resolve() == z.resolve():
            raise SystemExit("Cel = źródło – oryginały w wyniki_przetwarzania_wstepnego muszą zostać bez zmian.")
        n = W.przepisz_kolumny(z, c, zach + [etyk])
        print(f"  {W.wzgl(c)}: {n} wierszy × {len(zach)} cech + {etyk}")
    tab = pd.DataFrame(usun, columns=["cecha", "zachowana_cecha_podobna", "r"])
    tab["grupa"] = [W.grupa_cechy(c) for c in tab["cecha"]]
    W.zapisz_csv(tab, W.QC / "redukcja_usuniete.csv")
    W.zapisz_json(W.QC / "redukcja.json", dict(
        prog=a.redukcja, zrodlo=[W.wzgl(z_tr), W.wzgl(z_te)], cel=[W.wzgl(a.cel_train), W.wzgl(a.cel_test)],
        cechy_przed=len(cechy), cechy_po=len(zach), usuniete=len(usun),
        grupy_przed=pd.Series([W.grupa_cechy(c) for c in cechy]).value_counts().to_dict(),
        grupy_po=pd.Series([W.grupa_cechy(c) for c in zach]).value_counts().to_dict(), zachowane=zach,
        metoda="zachłannie wg kolejności kolumn; cecha usuwana, gdy |r| ≥ próg z którąkolwiek zachowaną "
               "(współczynnik Pearsona na zbiorze treningowym; bez etykiet klas)"))
    print(f"OK: redukcja |r| ≥ {a.redukcja}: {len(cechy)} → {len(zach)} cech (usunięto {len(usun)})")


# ----------------------------------------------------------------------------------------------- postęp
def tryb_postep(a) -> None:
    log = Path(a.postep)
    tekst = log.read_text(encoding="utf-8", errors="replace")
    sz = W.czytaj_json(W.QC / "szacunek_czasu.json") or {}
    m = a.metoda
    start = None
    mt = re.search(r"start (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", tekst)
    if mt:
        start = datetime.strptime(mt.group(1), "%Y-%m-%d %H:%M:%S")
    sekcje = re.split(r"\*\*\* METODA (\w+) \*\*\*", tekst)      # selekcja_Wrapper.py: „*** METODA SFS ***” …
    if len(sekcje) > 1:
        tekst = next((sekcje[i + 1] for i in range(1, len(sekcje), 2) if sekcje[i].lower() == m), "")
        t_sek = re.search(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\]", tekst)
        if t_sek:                                           # start sekcji metody = pierwszy wiersz po nagłówku
            start = datetime.strptime(t_sek.group(1), "%Y-%m-%d %H:%M:%S")
    petla = re.findall(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] .*?Liczba znalezionych cech: (\d+)/(\d+)", tekst)
    wiersze = re.findall(r"\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] Features: (\d+)/(\d+) -- score: ([-\d.eE]+)", tekst)
    rfe = re.findall(r"Fitting estimator with (\d+) features", tekst)
    d = int((sz.get("zalecenie") or {}).get("cechy") or sz.get("cechy") or 0)
    if m == "sfs" and wiersze:                           # „Features: k/K” – K = liczba cech (k_features = wszystkie)
        d = int(wiersze[-1][2])
    elif m == "sbs" and wiersze:                         # pierwszy krok wstecz: d − 1 cech
        d = max(int(w[1]) for w in wiersze) + 1
    if a.cechy:
        d = a.cechy
    kz = (sz.get("metody") or {}).get(m, {}).get("pomiar_ms")
    if not kz or not d:
        raise SystemExit("Brak qc/szacunek_czasu.json (najpierw tryb szacunku) albo liczby cech (--cechy).")
    c = interpolator([int(k) for k in kz], [v / 1000 for v in kz.values()])
    teraz = datetime.now()
    cfg = ((sz.get("metody") or {}).get(m) or {})
    if petla:                                               # pętla po k – postęp = suma kosztów zakończonych k
        k, dd = int(petla[-1][1]), int(petla[-1][2])
        t_ost = datetime.strptime(petla[-1][0], "%Y-%m-%d %H:%M:%S")
        jeden = dict(cfg, petla_po_k=False)
        if m == "sfs":
            koszty_k = [czas_sfs(c, dd, j) for j in range(1, dd + 1)]
        elif m == "sbs":
            koszty_k = [czas_sbs(c, dd, j) for j in range(1, dd + 1)]
        else:
            koszty_k = [sum(c(x) for x in kroki_rfe(dd, j, jeden.get("step", 1))) for j in range(1, dd + 1)]
        calosc, zrobione = sum(koszty_k), sum(koszty_k[:k])
        opis = f"k = {k}/{dd}"
    elif m in ("sfs", "sbs") and wiersze:
        ost = wiersze[-1]
        k = int(ost[1])
        t_ost = datetime.strptime(ost[0], "%Y-%m-%d %H:%M:%S")
        if m == "sfs":
            calosc, zrobione = czas_sfs(c, d, d), czas_sfs(c, d, k)
        else:
            calosc = czas_sbs(c, d, 1)
            zrobione = calosc - czas_sbs(c, k, 1) + c(k)
        opis = f"krok {len(wiersze)}: {k} cech, wynik CV {float(ost[3]):.4f}"
    elif m == "rfe" and rfe:
        k = int(rfe[-1])
        ks = kroki_rfe(d, 1, 1)
        calosc = sum(c(x) for x in ks)
        zrobione = sum(c(x) for x in ks if x > k)
        t_ost = teraz
        opis = f"dopasowanie z {k} cechami"
    else:
        print("Brak wierszy postępu w dzienniku (verbose wyłączone?) – tylko czas działania.")
        if start:
            print(f"  działa od {start:%H:%M} ({(teraz - start).total_seconds() / 3600:.2f} h)")
        return
    if start is None:
        raise SystemExit("Brak czasu startu w dzienniku.")
    f = max(1e-6, min(1.0, zrobione / calosc))
    uplyw = (t_ost - start).total_seconds()
    zostalo = uplyw / f - uplyw
    print(f"{m.upper()}: {opis}; wykonano ≈ {f * 100:.1f}% pracy; upłynęło {uplyw / 3600:.2f} h; "
          f"pozostało ≈ {zostalo / 3600:.2f} h (koniec ≈ {t_ost + timedelta(seconds=zostalo):%d.%m %H:%M})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train")
    ap.add_argument("--redukcja", type=float)
    ap.add_argument("--zrodlo-train")
    ap.add_argument("--zrodlo-test")
    ap.add_argument("--cel-train")
    ap.add_argument("--cel-test")
    ap.add_argument("--postep")
    ap.add_argument("--metoda", choices=["sfs", "sbs", "rfe"])
    ap.add_argument("--cechy", type=int, help="liczba cech danych wejściowych (tryb --postep)")
    a = ap.parse_args()
    if a.redukcja:
        tryb_redukcja(a)
    elif a.postep:
        if not a.metoda:
            raise SystemExit("--postep wymaga --metoda")
        tryb_postep(a)
    else:
        tryb_szacunek(a)


if __name__ == "__main__":
    main()
