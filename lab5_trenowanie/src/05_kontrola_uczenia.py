r"""05_kontrola_uczenia.py – kontrola wyników uczenia (36 serii) → qc\kontrola_uczenia.json, „WSZYSTKO OK”.

  python 05_kontrola_uczenia.py [--seria RELIEF LDA] [--szybko] [--pelna]

Dla każdej serii (wyniki\WYNIKI UCZENIA MODELI\<NN Metoda>\<K>\):
  • plik UCZENIE: N = 2…d bez luk i powtórzeń, ACC ∈ [0, 1], hiperparametry niepuste;
  • model .sav dla każdego N (nazwa wg wzorca z konfiguracji);
  • wczytanie modeli (najlepszego wg reguły prowadzącego i jednego losowego; --pelna – wszystkich):
    n_features_in_ = N z nazwy, feature_names_in_ = pierwsze N kolumn DATA_<M>_TRAIN.csv (ranking metody),
    hiperparametry modelu = zapisane w pliku UCZENIE, predict() na pierwszych N kolumnach zbioru TRENINGOWEGO
    zwraca etykiety klas 0–4;
  • przeliczenie kontrolne (klasyfikatory deterministyczne: LDA, KNN, SVM oraz modele z ustalonym random_state):
    cross_val_score(clone(model), X[:, :N], y, cv, scoring) = ACC z pliku UCZENIE (z dokładnością zapisu).
Zbiór testowy nie jest wczytywany.
"""
from __future__ import annotations

import argparse
import importlib
import random
import warnings

import numpy as np

import wspolne as W

Q = importlib.import_module("04_kolejka")
DETERMINISTYCZNE = {"LDA", "KNN", "SVM"}


def porownaj_parametry(model, params: dict) -> list[str]:
    roznice = []
    zrodlo = getattr(model, "best_params_", None)
    if W.parametry_bez_nazw(params):                       # plik bez nazw kolumn – porównanie samych wartości
        if zrodlo is None:
            return []
        wart = {str(v) for v in zrodlo.values()} | {repr(v) for v in zrodlo.values()}
        return [f"wartość {v!r} z pliku nie występuje w best_params_ modelu" for v in params.values()
                if str(v) not in wart and repr(v) not in wart]
    if zrodlo is None:
        try:
            zrodlo = model.get_params(deep=True)
        except Exception:
            return ["nie można odczytać parametrów modelu"]
    for k, v in params.items():
        if k not in zrodlo:
            krotki = [x for x in zrodlo if x.split("__")[-1] == str(k).split("__")[-1]]
            if len(krotki) != 1:
                roznice.append(f"brak parametru {k} w modelu")
                continue
            k2 = krotki[0]
        else:
            k2 = k
        w = zrodlo[k2]
        if not (w == v or (isinstance(w, tuple) and list(w) == v) or repr(w) == repr(v) or str(w) == str(v)):
            roznice.append(f"{k}: model {w!r} ≠ plik {v!r}")
    return roznice


def sprawdz_model(p, m: str, n: int, params: dict | None, X, y, klasy: set) -> dict:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = W.wczytaj_model(p)
        wynik = dict(plik=p.name, typ=type(model).__name__)
        problemy = []
        nf = getattr(model, "n_features_in_", None)
        if nf is not None and int(nf) != n:
            problemy.append(f"n_features_in_ = {nf} ≠ {n}")
        fn = getattr(model, "feature_names_in_", None)
        if fn is not None and list(fn) != list(X.columns[:n]):
            problemy.append("feature_names_in_ ≠ pierwsze N kolumn rankingu")
        wynik["nazwy_cech_zgodne"] = None if fn is None else list(fn) == list(X.columns[:n])
        if params:
            problemy += porownaj_parametry(model, params)
        try:
            pred = model.predict(X.iloc[:50, :n])
            if not set(np.unique(pred)) <= klasy:
                problemy.append(f"predict zwraca etykiety spoza klas: {sorted(set(np.unique(pred)) - klasy)}")
        except Exception as e:
            problemy.append(f"predict: {e!r}"[:200])
    wynik["problemy"] = problemy
    return wynik, model


def przelicz(model, kl: str, X, y, n: int, konf: dict, acc_plik: float, miejsca: int) -> dict | None:
    from sklearn.base import clone
    from sklearn.model_selection import cross_val_score
    est = W.estymator_koncowy(model)
    rs = [v for k, v in est.get_params(deep=True).items() if k.endswith("random_state")]
    if kl not in DETERMINISTYCZNE and not (rs and all(v is not None for v in rs)):
        return None
    cv = W.eval_cv(konf.get("cv", 10))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wyn = cross_val_score(clone(est), X.iloc[:, :n], y, cv=cv, scoring=konf.get("scoring", "accuracy"),
                              n_jobs=-1)
    acc = float(np.mean(wyn))
    tol = 0.5 * 10 ** (-miejsca) + 1e-9 if miejsca else 1e-9
    return dict(acc_przeliczona=round(acc, 6), acc_plik=acc_plik, zgodne=abs(acc - acc_plik) <= tol,
                tolerancja=tol, cv=str(cv))


def kontrola_serii(konf: dict, m: str, kl: str, d: int, dane: dict, szybko: bool, pelna: bool) -> dict:
    kat = W.folder_serii(konf, m, kl)
    oc = Q.ocen_serie(konf, m, kl, kat, d)
    wynik = dict(folder=W.wzgl(kat), kompletna=oc["gotowa"], modeli=oc["modeli"], problemy=list(oc["problemy"]))
    if not oc["gotowa"]:
        return wynik
    modele, ucz = Q.pliki_serii(konf, m, kl, kat)
    df, opis = W.czytaj_uczenie(ucz, konf)
    wynik["format_uczenia"] = opis
    puste = df["PARAMS"].astype(str).str.strip().isin(["", "{}", "nan"]).sum()
    if puste:
        wynik["problemy"].append(f"{puste} wierszy bez hiperparametrów")
    niepars = [int(r.N) for r in df.itertuples() if W.parsuj_parametry(r.PARAMS) is None]
    if niepars:
        wynik["uwagi"] = [f"hiperparametry nieczytelne jako słownik dla N = {niepars[:5]} (porównanie pominięte)"]
    best = W.najlepszy_wiersz(df)
    wynik.update(najlepszy_N=int(best["N"]), najlepsza_ACC=float(best["ACC"]))
    if szybko:
        return wynik
    X, y = dane[m]
    klasy = set(np.unique(y))
    rng = random.Random(f"{m}_{kl}")
    do_spr = sorted(modele) if pelna else sorted({int(best["N"]), rng.choice(sorted(modele))})
    spr = []
    for n in do_spr:
        wiersz = df[df["N"] == n].iloc[0]
        r, model = sprawdz_model(modele[n], m, n, W.parsuj_parametry(wiersz["PARAMS"]), X, y, klasy)
        spr.append(dict(N=n, **r))
        wynik["problemy"] += [f"MODEL N={n}: {x}" for x in r["problemy"]]
        if n == int(best["N"]):
            p = przelicz(model, kl, X, y, n, konf, float(wiersz["ACC"]), opis["miejsca_po_przecinku"])
            if p is not None:
                wynik["przeliczenie"] = p
                if not p["zgodne"]:
                    wynik["problemy"].append(f"przeliczenie kontrolne N={n}: {p['acc_przeliczona']:.6f} ≠ plik "
                                             f"{p['acc_plik']}")
    wynik["sprawdzone_modele"] = spr
    return wynik


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seria", nargs=2, metavar=("METODA", "KLASYFIKATOR"))
    ap.add_argument("--szybko", action="store_true", help="bez wczytywania modeli i przeliczeń")
    ap.add_argument("--pelna", action="store_true", help="wczytaj wszystkie modele (wolne przy RF)")
    a = ap.parse_args()
    konf = W.wczytaj_konfiguracje()
    d = W.liczba_cech(W.METODY[0])
    serie = [(a.seria[0].upper(), a.seria[1].upper())] if a.seria else [(m, k) for m in W.METODY
                                                                          for k in W.KLASYFIKATORY]
    dane = {m: W.wczytaj_train(m)[:2] for m in {s[0] for s in serie}}
    wyniki, problemy = {}, []
    for m, kl in serie:
        r = kontrola_serii(konf, m, kl, d, dane, a.szybko, a.pelna)
        wyniki[f"{m}_{kl}"] = r
        problemy += [f"{m} × {kl}: {x}" for x in r["problemy"]]
        prz = r.get("przeliczenie")
        print(f"{m:7s} × {kl:4s} {'OK ' if not r['problemy'] else 'BŁĄD'} modeli {r['modeli']:2d}"
              + (f", najlepszy N = {r['najlepszy_N']}, ACC = {r['najlepsza_ACC']:.4f}" if "najlepszy_N" in r else "")
              + (f", przeliczenie {'zgodne' if prz['zgodne'] else 'NIEZGODNE'}" if prz else ""))
    ok = not problemy
    wynik = dict(czas=W.znacznik_czasu(), d=d, serii=len(serie), kompletnych=sum(v["kompletna"]
                                                                                for v in wyniki.values()),
                 przeliczen=sum(1 for v in wyniki.values() if v.get("przeliczenie")),
                 przeliczen_zgodnych=sum(1 for v in wyniki.values() if v.get("przeliczenie", {}).get("zgodne")),
                 zbior_testowy="nieużywany (nie kopiowany do katalogu roboczego)" if not konf.get("kopiuj_test")
                 else "plik TEST kopiowany obok skryptu (wymaga go skrypt); uczenie na TRAIN – patrz DECYZJE",
                 tryb="szybki" if a.szybko else "pełny" if a.pelna else "standardowy",
                 serie=wyniki, problemy=problemy, wszystko_ok=ok)
    if not a.seria:
        W.zapisz_json(W.QC / "kontrola_uczenia.json", wynik)
    else:
        W.zapisz_json(W.QC / f"kontrola_serii_{serie[0][0]}_{serie[0][1]}.json", wynik)
    print("\n".join(["", *[f"  - {p}" for p in problemy[:40]]]) if problemy else "")
    print("WSZYSTKO OK" if ok else f"PROBLEMY: {len(problemy)}")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
