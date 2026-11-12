"""04_kontrola_przetwarzania.py – niezależna kontrola wyników skryptu prowadzącego „przetwarzanie wstępne”.

Wejście skryptu prowadzącego: dane/data_full.csv; jego wyniki: wyniki/wyniki_przetwarzania_wstepnego/.
Sprawdza:
  1. pliki – treningowy, testowy i parametry standaryzacji (rozpoznanie po nazwach i zawartości, dowolny zapis CSV);
  2. podział – liczności (sklearn: n_test = ⌈0,3·N⌉), etykiety F, lista cech; odtworzenie
     train_test_split(test_size=0.3, random_state=100) (bez i ze stratyfikacją) → mapowanie wiersz → obraz;
     gdy odtworzenie się nie uda – dopasowanie wierszy po wartościach (odwrócenie standaryzacji parametrami z pliku);
  3. usuwanie cech przez skrypt prowadzącego (przetwarzanieWstepne.py: stałe, prawie stałe, zduplikowane,
     skorelowane |r| > 0,9) – niezależne odtworzenie tych kroków na zbiorze treningowym i porównanie list cech;
  4. standaryzacja – zbiór treningowy: średnie 0, odchylenia 1 (ddof = 0, jak StandardScaler); zbiór testowy =
     (x − μ_train)/σ_train (parametry tylko ze zbioru treningowego – brak przecieku danych); plik parametrów =
     μ i σ² (ew. σ) zbioru treningowego; wykrywa skaler dopasowany do całego zbioru lub do zbioru testowego;
  5. informacyjnie – pacjenci obecni w obu zbiorach (kilka zdjęć jednego pacjenta, ISIC).
Wyjście: qc/kontrola_przetwarzania.json, wyniki/legenda_train.csv, wyniki/legenda_test.csv; na końcu „WSZYSTKO OK”.
Użycie: python 04_kontrola_przetwarzania.py [--train PLIK] [--test PLIK] [--parametry PLIK [PLIK …]]
"""
from __future__ import annotations

import argparse
import csv
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

import wspolne as W

DRABINA = [1e-12, 1e-9, 1e-6, 1e-4, 1e-3]          # tolerancje (względne do 1 + |x|) – zapis liczb z różną precyzją


def zgodnosc(a, b) -> float | None:
    """Najmniejsza tolerancja z DRABINA, przy której wszystkie elementy a i b są równe (None – niezgodne)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        return None
    r = np.abs(a - b) / (1.0 + np.abs(b))
    m = float(np.nanmax(r)) if r.size else 0.0
    if np.isnan(a).any() or np.isnan(b).any():
        return None
    for t in DRABINA:
        if m <= t:
            return t
    return None


def wektory_parametrow(p: Path, d: int, cechy: list[str]) -> list[dict]:
    """Wektory długości d z pliku parametrów (wiersze lub kolumny) z etykietą (nagłówek / 1. pole / nazwa pliku)."""
    wynik = []
    if p.suffix.lower() in (".pkl", ".joblib", ".pickle"):
        try:
            import joblib
            o = joblib.load(p)
            for atr, typ in (("mean_", "mean"), ("var_", "var"), ("scale_", "std")):
                if hasattr(o, atr) and getattr(o, atr) is not None and len(getattr(o, atr)) == d:
                    wynik.append(dict(plik=p.name, etykieta=atr, wektor=np.asarray(getattr(o, atr), float), typ_nazwa=typ))
        except Exception as e:  # pragma: no cover
            wynik.append(dict(plik=p.name, blad=str(e)))
        return wynik
    if p.suffix.lower() == ".npy":
        a = np.load(p, allow_pickle=False)
        if a.ndim == 1 and len(a) == d:
            wynik.append(dict(plik=p.name, etykieta=p.stem, wektor=a.astype(float)))
        elif a.ndim == 2:
            for i in range(a.shape[0] if a.shape[1] == d else 0):
                wynik.append(dict(plik=p.name, etykieta=f"{p.stem}[{i}]", wektor=a[i].astype(float)))
            for j in range(a.shape[1] if a.shape[0] == d else 0):
                wynik.append(dict(plik=p.name, etykieta=f"{p.stem}[:, {j}]", wektor=a[:, j].astype(float)))
        return wynik
    f = W.wykryj_format(p)
    tekst = p.read_bytes().decode(f["kodowanie"])
    wiersze = [w for w in csv.reader(tekst.splitlines(), delimiter=f["sep"] if f["sep"] != " " else " ",
                                     skipinitialspace=f["sep"] == " ") if w]

    def liczba(s):
        s = s.strip().replace(",", ".") if f["decimal"] == "," else s.strip()
        try:
            return float(s)
        except ValueError:
            return None

    M = [[liczba(x) for x in w] for w in wiersze]
    # wiersze z ≥ d liczbami
    for i, w in enumerate(M):
        liczby = [x for x in w if x is not None]
        if len(liczby) >= d:
            nazwa = next((x.strip() for x, v in zip(wiersze[i], w) if v is None and x.strip()), p.stem)
            if len(liczby) > d and liczby[0] == int(liczby[0]) and len(liczby) == d + 1:
                liczby = liczby[1:]                       # numer wiersza
            wynik.append(dict(plik=p.name, etykieta=nazwa, wektor=np.asarray(liczby[:d], float)))
    # kolumny z d liczbami (pierwszy wiersz = nagłówek, gdy ma puste/nieliczbowe pole albo wierszy jest d + 1)
    szer = max(len(w) for w in M) if M else 0
    nagl = wiersze[0] if wiersze else []
    start = 1 if wiersze and (any(liczba(x) is None for x in wiersze[0]) or len(wiersze) == d + 1) else 0
    for j in range(szer):
        liczby = [w[j] for w in M[start:] if j < len(w) and w[j] is not None]
        if len(liczby) != d:
            continue
        nazwa = nagl[j].strip() if start and j < len(nagl) and liczba(nagl[j]) is None and nagl[j].strip() else p.stem
        wynik.append(dict(plik=p.name, etykieta=nazwa, wektor=np.asarray(liczby, float)))
    return wynik


def typ_z_etykiety(e: str) -> str | None:
    e = e.lower()
    for typ, wz in (("var", r"var|warian"), ("std", r"std|scale|odchyl|sigma"), ("mean", r"mean|średn|sredn|avg|mu"),
                    ("min", r"\bmin"), ("max", r"\bmax")):
        if re.search(wz, e):
            return typ
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train")
    ap.add_argument("--test")
    ap.add_argument("--parametry", nargs="*")
    a = ap.parse_args()
    problemy, uwagi = [], []

    full, f_full = W.czytaj_tabele(W.DANE / "data_full.csv")
    cechy = list(full.columns[:-1])
    etyk = full.columns[-1]
    X = full[cechy].to_numpy(float)
    y = full[etyk].to_numpy()
    N, d = X.shape

    if a.train and a.test:
        p_tr, p_te = Path(a.train), Path(a.test)
    else:
        trs, tes = W.znajdz_pare(W.WYNIKI_PW)
        if len(trs) != 1 or len(tes) != 1:
            raise SystemExit(f"Nie rozpoznano jednoznacznie pliku train/test w {W.wzgl(W.WYNIKI_PW)} "
                             f"(train: {[p.name for p in trs]}, test: {[p.name for p in tes]}) – podaj --train/--test.")
        p_tr, p_te = trs[0], tes[0]
    if a.parametry is not None and len(a.parametry):
        p_par = [Path(x) for x in a.parametry]
    else:
        p_par = [p for p in sorted(W.WYNIKI_PW.glob("*")) if p.is_file() and p not in (p_tr, p_te)
                 and p.suffix.lower() in (".csv", ".txt", ".tsv", ".dat", ".pkl", ".joblib", ".pickle", ".npy")]
    print(f"train: {W.wzgl(p_tr)} | test: {W.wzgl(p_te)} | parametry: {[p.name for p in p_par]}")

    tr, f_tr = W.czytaj_tabele(p_tr)
    te, f_te = W.czytaj_tabele(p_te)
    for df, f, nazwa in ((tr, f_tr, "train"), (te, f_te, "test")):
        if not f["naglowek"]:
            if df.shape[1] == d + 1:
                df.columns = cechy + [etyk]
                uwagi.append(f"{nazwa}: brak nagłówka – kolumny przyjęto w kolejności data_full.csv")
            else:
                problemy.append(f"{nazwa}: brak nagłówka i {df.shape[1]} kolumn (oczekiwano {d + 1})")
    if problemy:
        raise SystemExit("\n".join(problemy))
    etyk_tr = tr.columns[-1]
    if etyk_tr != W.ETYKIETA:
        uwagi.append(f"kolumna etykiety w pliku treningowym: {etyk_tr!r} (w data_full.csv: {etyk!r})")
    if list(tr.columns) != list(te.columns):
        problemy.append(f"różne kolumny w pliku treningowym ({tr.shape[1]}) i testowym ({te.shape[1]}) – np. błąd "
                        f"usuwania duplikatów tylko ze zbioru treningowego (removingDuplicateFeatures)")
    cechy_tr = list(tr.columns[:-1])
    obce = [c for c in cechy_tr if c not in cechy]
    if obce or len(set(cechy_tr)) != len(cechy_tr):
        problemy.append(f"cechy spoza data_full.csv lub zdublowane: {obce[:5]}")
        raise SystemExit("\n".join(problemy))
    kol_idx = [cechy.index(c) for c in cechy_tr]            # skrypt prowadzącego może usuwać cechy (podzbiór)
    if kol_idx != sorted(kol_idx):
        uwagi.append("kolejność cech inna niż w data_full.csv (porównanie po nazwach)")
    usuniete_skrypt = [c for c in cechy if c not in cechy_tr]
    Ztr = tr[cechy_tr].to_numpy(float)
    Zte = te[[c for c in cechy_tr if c in te.columns]].to_numpy(float) if set(cechy_tr) <= set(te.columns) else None
    if Zte is None:
        raise SystemExit("\n".join(problemy + ["w pliku testowym brakuje cech z pliku treningowego"]))
    ytr = pd.to_numeric(tr[etyk_tr], errors="coerce").to_numpy()
    yte = pd.to_numeric(te[etyk_tr], errors="coerce").to_numpy()
    if np.isnan(ytr).any() or np.isnan(yte).any() or not np.all(ytr == np.round(ytr)) or not np.all(yte == np.round(yte)):
        problemy.append("etykiety F nie są liczbami całkowitymi")
    ytr, yte = ytr.astype(int), yte.astype(int)
    if not (np.isfinite(Ztr).all() and np.isfinite(Zte).all()):
        problemy.append("braki / wartości nieskończone w plikach train/test")

    n_te_ocz = math.ceil(W.TEST_SIZE * N)
    licz = dict(N=N, train=len(tr), test=len(te), train_oczekiwane=N - n_te_ocz, test_oczekiwane=n_te_ocz,
                udzial_test=round(len(te) / N, 4))
    if len(tr) + len(te) != N:
        problemy.append(f"train + test = {len(tr) + len(te)} ≠ N = {N}")
    if (len(tr), len(te)) != (N - n_te_ocz, n_te_ocz):
        problemy.append(f"liczności {len(tr)}/{len(te)} ≠ oczekiwane {N - n_te_ocz}/{n_te_ocz} (test_size = 0,3)")
    klasy = sorted(set(y.astype(int)))
    tab_klas = {int(k): dict(wszystkie=int((y == k).sum()), train=int((ytr == k).sum()), test=int((yte == k).sum()))
                for k in klasy}
    for k, v in tab_klas.items():
        if v["train"] + v["test"] != v["wszystkie"]:
            problemy.append(f"klasa {k}: train + test ≠ liczność w data_full.csv")

    # ------------------------------------------------------------------ odtworzenie podziału
    idx = np.arange(N)
    mapowanie = None
    for opis, strat in (("bez stratyfikacji", None), ("stratify = y", y)):
        i_tr, i_te = train_test_split(idx, test_size=W.TEST_SIZE, random_state=W.RANDOM_STATE, stratify=strat)
        if len(i_tr) != len(tr) or not np.array_equal(y[i_tr].astype(int), ytr) or \
                not np.array_equal(y[i_te].astype(int), yte):
            continue
        sc = StandardScaler().fit(X[i_tr])
        t1 = zgodnosc(Ztr, sc.transform(X[i_tr])[:, kol_idx])
        t2 = zgodnosc(Zte, sc.transform(X[i_te])[:, kol_idx])
        if t1 is not None and t2 is not None:
            mapowanie = dict(sposob=f"odtworzenie train_test_split(test_size=0.3, random_state=100, {opis})",
                             stratyfikacja=strat is not None, i_tr=i_tr, i_te=i_te)
            break

    # ------------------------------------------------------------------ parametry standaryzacji z pliku
    wektory = []
    for p in p_par:
        try:
            wektory += wektory_parametrow(p, d, cechy)
            if len(kol_idx) != d:                                # parametry zapisane tylko dla cech pozostawionych
                wektory += wektory_parametrow(p, len(kol_idx), cechy_tr)
        except Exception as e:
            uwagi.append(f"{p.name}: nie odczytano ({e})")

    if mapowanie is None:
        # dopasowanie po wartościach: x = z·σ + μ (μ, σ z pliku parametrów), najbliższy wiersz data_full.csv
        from sklearn.neighbors import NearestNeighbors
        mu_full, var_full = X.mean(0), X.var(0)
        mu = next((w["wektor"] for w in wektory if typ_z_etykiety(w.get("etykieta", "")) == "mean"), None)
        var = next((w["wektor"] for w in wektory if typ_z_etykiety(w.get("etykieta", "")) == "var"), None)
        sd = next((w["wektor"] for w in wektory if typ_z_etykiety(w.get("etykieta", "")) == "std"), None)
        if mu is None or (var is None and sd is None):          # rozpoznanie po wartościach (≈ statystyki całości)
            for w in wektory:
                v = w["wektor"]
                if mu is None and np.median(np.abs(v - mu_full) / (np.abs(mu_full) + 1e-12)) < 0.1:
                    mu = v
                elif var is None and np.median(np.abs(v - var_full) / (var_full + 1e-12)) < 0.3:
                    var = v
        if mu is not None and (var is not None or sd is not None):
            s = np.sqrt(var) if var is not None else sd
            s = np.where(s == 0, 1.0, s)[kol_idx]
            mu_k = mu[kol_idx]
            skala = X[:, kol_idx].std(0)
            skala[skala == 0] = 1.0
            nn = NearestNeighbors(n_neighbors=1).fit(X[:, kol_idx] / skala)
            dist_tr, j_tr = nn.kneighbors((Ztr * s + mu_k) / skala)
            dist_te, j_te = nn.kneighbors((Zte * s + mu_k) / skala)
            i_tr, i_te = j_tr[:, 0], j_te[:, 0]
            ok = (len(set(i_tr) | set(i_te)) == N and np.array_equal(y[i_tr].astype(int), ytr)
                  and np.array_equal(y[i_te].astype(int), yte) and max(dist_tr.max(), dist_te.max()) < 1e-3)
            if ok:
                mapowanie = dict(sposob="dopasowanie wierszy po wartościach (x = z·σ + μ z pliku parametrów)",
                                 stratyfikacja=None, i_tr=i_tr, i_te=i_te)
                uwagi.append("podziału nie odtworzono train_test_split(…, random_state=100) – sprawdź parametry "
                             "w skrypcie prowadzącego (qc/analiza_skryptow.md)")
    if mapowanie is None:
        problemy.append("nie udało się powiązać wierszy train/test z wierszami data_full.csv (ani odtworzeniem "
                        "podziału, ani po wartościach)")
        wynik = dict(pliki=dict(train=W.wzgl(p_tr), test=W.wzgl(p_te)), licznosci=licz, problemy=problemy,
                     uwagi=uwagi, wszystko_ok=False)
        W.zapisz_json(W.QC / "kontrola_przetwarzania.json", wynik)
        raise SystemExit("PROBLEMY:\n  " + "\n  ".join(problemy))

    i_tr, i_te = np.asarray(mapowanie["i_tr"]), np.asarray(mapowanie["i_te"])
    if len(set(i_tr) & set(i_te)):
        problemy.append("ten sam wiersz data_full.csv w train i w test")

    # ------------------------------------------------------------------ standaryzacja i przeciek
    sc = StandardScaler().fit(X[i_tr])
    Z_pelne = sc.transform(X[i_tr])
    t_tr = zgodnosc(Ztr, Z_pelne[:, kol_idx])
    t_te = zgodnosc(Zte, sc.transform(X[i_te])[:, kol_idx])
    alt_full = StandardScaler().fit(X)
    alt_te = StandardScaler().fit(X[i_te])
    przeciek = dict(
        train_zgodny_ze_skalerem_train=t_tr, test_zgodny_ze_skalerem_train=t_te,
        train_zgodny_ze_skalerem_calosci=zgodnosc(Ztr, alt_full.transform(X[i_tr])[:, kol_idx]),
        test_zgodny_ze_skalerem_calosci=zgodnosc(Zte, alt_full.transform(X[i_te])[:, kol_idx]),
        test_zgodny_ze_skalerem_test=zgodnosc(Zte, alt_te.transform(X[i_te])[:, kol_idx]))

    # ------------------------------------------------------------------ usuwanie cech – odtworzenie kroków skryptu
    # przetwarzanieWstepne.py: VarianceThreshold(0) → VarianceThreshold(0,01) → duplikaty (kolumny identyczne) →
    # korelacja Pearsona: kolumna i usuwana, gdy |r(i, j)| > 0,9 dla dowolnej wcześniejszej j (także usuniętej)
    dfz = pd.DataFrame(Z_pelne, columns=cechy)
    war = dfz.var(ddof=0)
    stale = [c for c in cechy if war[c] <= 0]
    reszta = [c for c in cechy if c not in stale]
    prawie = [c for c in reszta if war[c] <= 0.01]
    reszta = [c for c in reszta if c not in prawie]
    dup_maska = dfz[reszta].T.duplicated(keep="first")
    duplikaty = [c for c, b in zip(reszta, dup_maska) if b]
    reszta = [c for c in reszta if c not in duplikaty]
    R = dfz[reszta].corr(method="pearson").to_numpy()
    skorelowane = [reszta[i] for i in range(len(reszta)) if any(abs(R[i, j]) > 0.9 for j in range(i))]
    zostaja_odtw = [c for c in reszta if c not in skorelowane]
    usuwanie = dict(cechy_przed=d, cechy_po=len(cechy_tr), usuniete=len(usuniete_skrypt),
                    stale=stale, prawie_stale=prawie, duplikaty=duplikaty, skorelowane_liczba=len(skorelowane),
                    prog_korelacji=0.9, odtworzone_identycznie=zostaja_odtw == cechy_tr, pozostale=cechy_tr,
                    grupy_przed=pd.Series([W.grupa_cechy(c) for c in cechy]).value_counts().to_dict(),
                    grupy_po=pd.Series([W.grupa_cechy(c) for c in cechy_tr]).value_counts().to_dict())
    if usuniete_skrypt and zostaja_odtw != cechy_tr:
        uwagi.append(f"usuwanie cech: odtworzenie kroków skryptu daje {len(zostaja_odtw)} cech, skrypt – {len(cechy_tr)} "
                     f"(różnica: {sorted(set(zostaja_odtw) ^ set(cechy_tr))[:6]}) – sprawdź parametry w analizie skryptu")
    if duplikaty:
        uwagi.append(f"cechy zduplikowane w zbiorze treningowym: {duplikaty} – skrypt usuwa je tylko z train")
    if t_tr is None:
        problemy.append("zbiór treningowy ≠ standaryzacja parametrami zbioru treningowego")
    if t_te is None:
        problemy.append("zbiór testowy ≠ (x − μ_train)/σ_train – możliwy przeciek danych")
    if przeciek["test_zgodny_ze_skalerem_test"] is not None and t_te is None:
        problemy.append("PRZECIEK: zbiór testowy standaryzowany własnymi parametrami (fit na test)")
    if przeciek["train_zgodny_ze_skalerem_calosci"] is not None and t_tr is None:
        problemy.append("PRZECIEK: skaler dopasowany do całego zbioru przed podziałem")
    stat = dict(
        train_max_abs_srednia=float(np.abs(Ztr.mean(0)).max()), train_max_abs_odch_minus_1=float(np.abs(Ztr.std(0) - 1).max()),
        test_srednie_min=float(Zte.mean(0).min()), test_srednie_max=float(Zte.mean(0).max()),
        test_odch_min=float(Zte.std(0).min()), test_odch_max=float(Zte.std(0).max()),
        train_min=float(Ztr.min()), train_max=float(Ztr.max()), test_min=float(Zte.min()), test_max=float(Zte.max()))
    if stat["train_max_abs_srednia"] > 1e-6 or stat["train_max_abs_odch_minus_1"] > 1e-4:
        problemy.append("zbiór treningowy nie ma średnich 0 i odchyleń 1")

    # ------------------------------------------------------------------ plik parametrów
    wzorce = dict(mean=sc.mean_, var=sc.var_, std=sc.scale_, min=X[i_tr].min(0), max=X[i_tr].max(0),
                  mean_po=sc.mean_[kol_idx], var_po=sc.var_[kol_idx], std_po=sc.scale_[kol_idx])
    opis_par = []
    for w in wektory:
        if "wektor" not in w:
            continue
        trafienia = {k: zgodnosc(w["wektor"], v) for k, v in wzorce.items()}
        trafione = [k for k, t in trafienia.items() if t is not None]
        opis_par.append(dict(plik=w["plik"], etykieta=w["etykieta"], typ_wg_nazwy=typ_z_etykiety(w["etykieta"]),
                             zgodny_z=trafione, tolerancja={k: trafienia[k] for k in trafione}))
    typy = {t.replace("_po", "") for o in opis_par for t in o["zgodny_z"]}
    if not p_par:
        problemy.append("brak pliku z parametrami standaryzacji (średnie, wariancje) – potrzebny do predykcji nowych obrazów")
    elif "mean" not in typy or not ({"var", "std"} & typy):
        problemy.append(f"plik parametrów: nie znaleziono średnich i wariancji/odchyleń zbioru treningowego "
                        f"(rozpoznane: {sorted(typy) or 'brak'})")
    for o in opis_par:
        if o["typ_wg_nazwy"] in ("mean", "var", "std") and o["typ_wg_nazwy"] not in o["zgodny_z"]:
            uwagi.append(f"{o['plik']} / {o['etykieta']!r}: nazwa sugeruje {o['typ_wg_nazwy']}, a wartości to "
                         f"{o['zgodny_z'] or 'nic ze znanych'}")

    # ------------------------------------------------------------------ legenda wierszy, pacjenci
    lw = pd.read_csv(W.DANE / "legenda_wierszy.csv", encoding="utf-8", dtype=str, keep_default_na=False)
    pacjenci = {}
    if len(lw) == N:
        kol = [c for c in ["wiersz_data_full", "klasa", "nr", "plik_bmp", "isic_id", "patient_id", "lesion_id", "szer_px",
                           "image_type"] if c in lw.columns]
        for nazwa, ii in (("train", i_tr), ("test", i_te)):
            l = lw.iloc[ii][kol].reset_index(drop=True)
            l.insert(0, "wiersz", np.arange(1, len(ii) + 1))
            W.zapisz_csv(l, W.WYNIKI / f"legenda_{nazwa}.csv")
        if "patient_id" in lw.columns:
            pid = lw["patient_id"].to_numpy()
            pac_tr = {p for p in pid[i_tr] if p}
            pac_te = {p for p in pid[i_te] if p}
            wsp = pac_tr & pac_te
            pacjenci = dict(zdjecia_z_id_pacjenta=int(sum(1 for p in pid if p)), pacjenci_train=len(pac_tr),
                            pacjenci_test=len(pac_te), pacjenci_wspolni=len(wsp),
                            zdjecia_test_pacjenta_z_train=int(sum(1 for p in pid[i_te] if p in wsp)),
                            zdjecia_train_pacjenta_z_test=int(sum(1 for p in pid[i_tr] if p in wsp)))
    else:
        uwagi.append("dane/legenda_wierszy.csv nie odpowiada data_full.csv – legend train/test nie utworzono")

    wynik = dict(
        pliki=dict(train=W.wzgl(p_tr), test=W.wzgl(p_te), parametry=[W.wzgl(p) for p in p_par],
                   format_train={k: v for k, v in f_tr.items()}, format_test={k: v for k, v in f_te.items()},
                   format_data_full={k: v for k, v in f_full.items()}),
        cechy=d, etykieta=etyk_tr, licznosci=licz, klasy=tab_klas, mapowanie=mapowanie["sposob"],
        stratyfikacja=mapowanie["stratyfikacja"], random_state=W.RANDOM_STATE, test_size=W.TEST_SIZE,
        tolerancja_zapisu=dict(train=t_tr, test=t_te), przeciek=przeciek, statystyki=stat, parametry=opis_par,
        usuwanie_cech=usuwanie,
        pacjenci=pacjenci, problemy=problemy, uwagi=uwagi, wszystko_ok=not problemy)
    W.zapisz_json(W.QC / "kontrola_przetwarzania.json", wynik)

    print(f"  N = {N}, cech = {d}; train {len(tr)} / test {len(te)} (oczekiwane {N - n_te_ocz}/{n_te_ocz})")
    print(f"  cechy w plikach: {len(cechy_tr)} (usunięte przez skrypt: {len(usuniete_skrypt)}; stałe {len(stale)}, "
          f"prawie stałe {len(prawie)}, duplikaty {len(duplikaty)}, skorelowane |r| > 0,9: {len(skorelowane)}; "
          f"odtworzenie identyczne: {zostaja_odtw == cechy_tr})")
    print(f"  klasy (train/test): " + ", ".join(f"{k}: {v['train']}/{v['test']}" for k, v in tab_klas.items()))
    print(f"  mapowanie: {mapowanie['sposob']}")
    print(f"  standaryzacja: train max|średnia| = {stat['train_max_abs_srednia']:.2e}, "
          f"max|σ − 1| = {stat['train_max_abs_odch_minus_1']:.2e}; tolerancja zapisu train {t_tr}, test {t_te}")
    print(f"  plik parametrów: " + "; ".join(f"{o['plik']}[{o['etykieta']}] = {o['zgodny_z']}" for o in opis_par))
    if pacjenci:
        print(f"  pacjenci wspólni train/test: {pacjenci['pacjenci_wspolni']} "
              f"({pacjenci['zdjecia_test_pacjenta_z_train']} zdjęć testowych) – informacyjnie")
    for u in uwagi:
        print("  UWAGA:", u)
    if problemy:
        raise SystemExit("PROBLEMY:\n  " + "\n  ".join(problemy))
    print("WSZYSTKO OK")


if __name__ == "__main__":
    main()
