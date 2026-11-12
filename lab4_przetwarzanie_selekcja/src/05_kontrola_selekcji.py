"""05_kontrola_selekcji.py – kontrola folderu „wyniki selekcji cech” i niezależne przeliczenie rankingów.

Sprawdza (wejście skryptów selekcji: pliki train/test z praca/2_selekcja/data/, a gdy ich brak – z wyników
przetwarzania wstępnego; wyniki: wyniki/wyniki_selekcji_cech/):
  1. komplet: dokładnie 15 plików – pary train/test dla Fisher, ANOVA, Relief, SFS, SBS, RFE + rankingi SFS, SBS, RFE
     (metoda i rola rozpoznawane z nazwy pliku);
  2. każda para: te same kolumny w train i test, cechy = permutacja cech wejściowych (bez braków i duplikatów),
     etykieta F na końcu, wartości i kolejność wierszy identyczne z plikami wejściowymi (zmienia się tylko
     kolejność kolumn);
  3. rankingi metod opakowujących: permutacja cech wejściowych; kolejność kolumn pary = ranking;
  4. filtry – niezależne przeliczenie ocen: ANOVA (sklearn f_classif), Fisher (wzór SSB/SSW i skfeature),
     ReliefF (skfeature, k z qc/parametry_skryptow.json); ranking prowadzącego zgodny = oceny nierosnące wzdłuż
     jego kolejności; przy niezgodności – rozpoznanie typowych pomyłek (tryb 'rank' skfeature-chappers itp.);
  5. --wrapper (opcjonalnie, kilka minut): RFE przeliczone w całości; SFS – 3 pierwsze kroki w przód; SBS – 3 ostatnie
     kroki wstecz (potwierdza kierunek rankingu: najważniejsza cecha pierwsza) – estymator, cv i scoring
     z qc/parametry_skryptow.json.
Wyjście: qc/kontrola_selekcji.json, qc/rankingi.csv (pozycja × metoda); na końcu „WSZYSTKO OK”.
Użycie: python 05_kontrola_selekcji.py [--wejscie-train P --wejscie-test P] [--wrapper]
"""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr

import wspolne as W

DRABINA = [0.0, 1e-12, 1e-9, 1e-6, 1e-4]


def tolerancja(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape:
        return None
    r = np.abs(a - b) / (1.0 + np.abs(b))
    m = float(r.max()) if r.size else 0.0
    return next((t for t in DRABINA if m <= t), None)


def fisher_wzor(X, y):
    mu = X.mean(0)
    num, den = np.zeros(X.shape[1]), np.zeros(X.shape[1])
    for c in np.unique(y):
        Xc = X[y == c]
        num += len(Xc) * (Xc.mean(0) - mu) ** 2
        den += len(Xc) * Xc.var(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 0, num / den, 0.0)


def kolejnosc(oceny):
    return np.argsort(-np.asarray(oceny, float), kind="stable")


def porownaj(kol_prow: list[int], oceny, d: int, wzor=None) -> dict:
    """Ranking prowadzącego (indeksy kolumn wejścia) vs oceny policzone niezależnie.
    wzor – jawna kolejność wzorcowa (np. top_features pakietu ReliefF); domyślnie malejące oceny."""
    oceny = np.asarray(oceny, float)
    wzor = kolejnosc(oceny) if wzor is None else np.asarray(wzor)
    poz_p = np.empty(d)
    poz_p[np.asarray(kol_prow)] = np.arange(len(kol_prow))
    poz_w = np.empty(d)
    poz_w[wzor] = np.arange(d)
    o = oceny[np.asarray(kol_prow)]
    skala = np.maximum(np.abs(o[:-1]), np.abs(o[1:])) + 1e-300
    wzrosty = (o[1:] - o[:-1]) / skala > 1e-6                       # ocena rośnie wzdłuż rankingu = błąd kolejności
    #                                                                 (różnice < 1e-6 względnie = remisy numeryczne)
    roznica = next((i for i in range(min(len(kol_prow), d)) if kol_prow[i] != wzor[i]), None)
    w = dict(identyczny=bool(len(kol_prow) == d and np.array_equal(np.asarray(kol_prow), wzor)),
             zgodny_z_ocenami=bool(len(kol_prow) == d and not wzrosty.any()),
             naruszenia_kolejnosci=int(wzrosty.sum()), pierwsza_roznica=roznica,
             spearman=float(spearmanr(poz_p, poz_w)[0]), kendall=float(kendalltau(poz_p, poz_w)[0]),
             top5_wspolne=len(set(kol_prow[:5]) & set(wzor[:5])), top10_wspolne=len(set(kol_prow[:10]) & set(wzor[:10])),
             unikalne_oceny=int(len(np.unique(np.round(oceny, 12)))),
             top5_prowadzacy=[int(i) for i in kol_prow[:5]], top5_wzorcowy=[int(i) for i in wzor[:5]])
    if not w["zgodny_z_ocenami"] and len(kol_prow) == d:
        wzorce = [
            ("odwrócona kolejność (najmniej ważna pierwsza)", wzor[::-1]),
            ("wynik fisher_score/reliefF w trybie domyślnym mode='rank' (skfeature-chappers zwraca (d − 1) − indeks) "
             "użyty jako indeksy kolumn", (d - 1) - wzor),
            ("np.argsort(wyniku w trybie 'rank') – bez odwrócenia", np.argsort((d - 1) - wzor, kind="stable")),
            ("np.argsort(wyniku w trybie 'rank')[::-1] = odwrotna permutacja rankingu (pozycje cech użyte jako indeksy "
             "kolumn)", np.argsort(wzor, kind="stable")),
            ("np.argsort(indeksów najlepszych cech, np. top_features)[::-1] – sortowanie indeksów zamiast ocen",
             np.argsort(wzor, kind="stable")[::-1]),
            ("bez sortowania (kolejność wejściowa)", np.arange(d))]
        trafione = {}                                               # ta sama permutacja – jeden wpis
        for k, v in wzorce:
            if np.array_equal(np.asarray(kol_prow), v):
                trafione.setdefault(tuple(int(i) for i in v), []).append(k)
        w["rozpoznanie"] = [" = ".join(opisy) for opisy in trafione.values()]
    return w


# ----------------------------------------------------------------------------------------------- metody opakowujące
def deterministyczny(est, cv) -> bool:
    try:
        p = est.get_params(deep=True)
    except Exception:  # pragma: no cover
        return True
    stochastyczne = ("Forest", "Tree", "MLP", "SGD", "Bagging", "Boost", "Perceptron", "Extra")
    for k, v in p.items():
        if k.endswith("random_state") and v is None:
            nazwy = type(est).__name__ + " ".join(type(x).__name__ for x in p.values() if hasattr(x, "fit"))
            if any(s in nazwy for s in stochastyczne):
                return False
            if type(est).__name__ == "SVC" and p.get("probability"):
                return False
    if getattr(cv, "shuffle", False) and getattr(cv, "random_state", None) is None:
        return False
    return True


def wynik_cv(est, X, y, kol, cv, scoring):
    from sklearn.base import clone
    from sklearn.model_selection import cross_val_score
    if cv in (0, None):
        e = clone(est).fit(X[:, kol], y)
        return float(e.score(X[:, kol], y))
    return float(np.mean(cross_val_score(clone(est), X[:, list(kol)], y, cv=cv, scoring=scoring, n_jobs=1)))


def sprawdz_sfs(ranking_idx, X, y, cfg, ns, kroki=3):
    from joblib import Parallel, delayed
    est, cv = W.wyrazenie(cfg["estymator"], ns), W.wyrazenie(cfg.get("cv", 5), ns)
    sc = cfg.get("scoring", "accuracy")
    biez, wynik = [], []
    for s in range(kroki):
        kand = [j for j in range(X.shape[1]) if j not in biez]
        oc = Parallel(n_jobs=-1)(delayed(wynik_cv)(est, X, y, biez + [j], cv, sc) for j in kand)
        naj = int(np.argmax(oc))
        remis = sum(1 for v in oc if v == oc[naj]) > 1
        biez.append(kand[naj])
        wynik.append(dict(krok=s + 1, wybrana=int(kand[naj]), ranking=int(ranking_idx[s]), wynik_cv=oc[naj], remis=remis))
        if kand[naj] != ranking_idx[s]:
            break
    return dict(kroki=wynik, zgodne=all(w["wybrana"] == w["ranking"] for w in wynik) and len(wynik) == kroki,
                deterministyczny=deterministyczny(est, cv))


def sprawdz_sbs(ranking_idx, X, y, cfg, ns, kroki=3):
    est, cv = W.wyrazenie(cfg["estymator"], ns), W.wyrazenie(cfg.get("cv", 5), ns)
    sc = cfg.get("scoring", "accuracy")
    wynik = []
    for t in range(kroki + 1, 1, -1):                               # z t cech → t − 1 (ostatnie kroki SBS)
        S = sorted(int(i) for i in ranking_idx[:t])
        oc = [(wynik_cv(est, X, y, list(c), cv, sc), c) for c in itertools.combinations(S, t - 1)]
        naj = max(range(len(oc)), key=lambda i: (oc[i][0], -i))
        usunieta = int(set(S).difference(oc[naj][1]).pop())
        wynik.append(dict(z_cech=t, usunieta=usunieta, ranking=int(ranking_idx[t - 1]), wynik_cv=oc[naj][0],
                          remis=sum(1 for v, _ in oc if v == oc[naj][0]) > 1))
    return dict(kroki=wynik, zgodne=all(w["usunieta"] == w["ranking"] for w in wynik),
                deterministyczny=deterministyczny(est, cv))


def sprawdz_rfe(ranking_idx, X, y, cfg, ns):
    from sklearn.feature_selection import RFE
    est = W.wyrazenie(cfg["estymator"], ns)
    try:
        n_sel = int(float(cfg.get("n_features_to_select", 1)))
    except (TypeError, ValueError):
        n_sel = 1                                                   # „petla 1..d” – pełny ranking = n_sel 1
    r = RFE(est, n_features_to_select=n_sel, step=cfg.get("step", 1)).fit(X, y)
    rank = r.ranking_
    wzor = np.lexsort((np.arange(len(rank)), rank))
    d = X.shape[1]
    poz_p = np.empty(d)
    poz_p[np.asarray(ranking_idx)] = np.arange(d)
    zgodne = all(rank[ranking_idx[i]] <= rank[ranking_idx[i + 1]] for i in range(d - 1))
    return dict(zgodne=bool(zgodne), identyczne=bool(np.array_equal(np.asarray(ranking_idx), wzor)),
                spearman=float(spearmanr(poz_p, rank)[0]), deterministyczny=deterministyczny(est, None),
                top10_wspolne=len(set(ranking_idx[:10]) & set(wzor[:10])))


# ----------------------------------------------------------------------------------------------- główna
def sprawdz_pare(m, p_train, p_test, we_tr, we_te, etyk, poz, d, problemy):
    """Struktura pary train/test metody m względem plików wejściowych selekcji → (opis, lista cech)."""
    tr, f_tr = W.czytaj_tabele(p_train)
    te, _ = W.czytaj_tabele(p_test)
    o = dict(train=p_train.name, test=p_test.name, wiersze=[len(tr), len(te)], separator=f_tr["sep"],
             naglowek=f_tr["naglowek"])
    kol = list(tr.columns)
    if list(te.columns) != kol:
        problemy.append(f"{m}: różne kolumny w train i test")
    if kol[-1] != etyk:
        problemy.append(f"{m}: ostatnia kolumna {kol[-1]!r} ≠ {etyk!r}")
    k_c = [c for c in kol if c != etyk]
    if len(set(k_c)) != len(k_c):
        problemy.append(f"{m}: zduplikowane kolumny")
    obce = [c for c in k_c if c not in poz]
    if obce:
        problemy.append(f"{m}: cechy spoza wejścia: {obce[:5]}")
        return o, None
    if len(k_c) != d:
        problemy.append(f"{m}: {len(k_c)} z {d} cech – ranking niepełny")
    if len(tr) != len(we_tr) or len(te) != len(we_te):
        problemy.append(f"{m}: liczba wierszy {len(tr)}/{len(te)} ≠ wejście {len(we_tr)}/{len(we_te)}")
    else:
        t1 = tolerancja(tr[k_c].to_numpy(float), we_tr[k_c].to_numpy(float))
        t2 = tolerancja(te[[c for c in k_c if c in te.columns]].to_numpy(float), we_te[k_c].to_numpy(float))
        o["tolerancja_wartosci"] = [t1, t2]
        if t1 is None or t2 is None:
            problemy.append(f"{m}: wartości/kolejność wierszy różne od plików wejściowych")
        if not (np.array_equal(tr[etyk].to_numpy().astype(int), we_tr[etyk].to_numpy().astype(int)) and
                np.array_equal(te[etyk].to_numpy().astype(int), we_te[etyk].to_numpy().astype(int))):
            problemy.append(f"{m}: etykiety F różne od plików wejściowych")
    return o, k_c


def mapa_plikow(katalog: Path, problemy: list, oczek: list, liczba: int | None) -> dict:
    pliki = W.pliki_danych(katalog)
    wszystkie = sorted(p for p in katalog.glob("*") if p.is_file())
    mapa, nieznane = {}, []
    for p in wszystkie:
        m, r = W.metoda_z_nazwy(p.name), W.rola_z_nazwy(p.name)
        if p not in pliki or m is None or r is None:
            nieznane.append(p.name)
            continue
        if (m, r) in mapa:
            problemy.append(f"{katalog.name}: dwa pliki dla {m}/{r}: {mapa[(m, r)].name}, {p.name}")
        mapa[(m, r)] = p
    brak = [f"{m}/{r}" for m, r in oczek if (m, r) not in mapa]
    nadmiar = [f"{m}/{r}" for (m, r) in mapa if (m, r) not in oczek]
    if brak:
        problemy.append(f"{katalog.name}: brak plików: {brak}")
    if nadmiar:
        problemy.append(f"{katalog.name}: pliki spoza zestawu: {nadmiar}")
    if nieznane:
        problemy.append(f"{katalog.name}: pliki nierozpoznane (folder ma zawierać tylko pliki wynikowe): {nieznane}")
    if liczba is not None and len(wszystkie) != liczba:
        problemy.append(f"w {W.wzgl(katalog)} jest {len(wszystkie)} plików, oczekiwano {liczba}")
    return mapa


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wejscie-train")
    ap.add_argument("--wejscie-test")
    ap.add_argument("--wrapper", action="store_true", help="przelicz kontrolnie fragmenty SFS/SBS i całe RFE")
    a = ap.parse_args()
    problemy, uwagi = [], []

    if a.wejscie_train and a.wejscie_test:
        p_tr, p_te = Path(a.wejscie_train), Path(a.wejscie_test)
    else:
        p_tr = p_te = None
        for kat in (W.PRACA_SC / "data", W.PRACA_SC, W.WYNIKI_PW):
            trs, tes = W.znajdz_pare(kat) if kat.exists() else ([], [])
            if len(trs) == 1 and len(tes) == 1:
                p_tr, p_te = trs[0], tes[0]
                break
        if p_tr is None:
            raise SystemExit("Nie znaleziono plików wejściowych selekcji – podaj --wejscie-train/--wejscie-test.")
    we_tr, _ = W.czytaj_tabele(p_tr)
    we_te, _ = W.czytaj_tabele(p_te)
    etyk = we_tr.columns[-1]
    cechy = list(we_tr.columns[:-1])
    d = len(cechy)
    poz = {c: i for i, c in enumerate(cechy)}
    X, y = we_tr[cechy].to_numpy(float), we_tr[etyk].to_numpy().astype(int)
    print(f"Wejście selekcji: {W.wzgl(p_tr)}, {W.wzgl(p_te)} – {len(we_tr)}/{len(we_te)} wierszy × {d} cech")
    par = W.czytaj_json(W.PARAMETRY) or {}
    pf = par.get("filtry") or {}

    # ------------------------------------------------------------------ komplet plików i pary
    oczek = [(m, r) for m in W.METODY for r in ("train", "test")] + [(m, "ranking") for m in W.METODY_WRAPPER]
    mapa = mapa_plikow(W.WYNIKI_SC, problemy, oczek, W.LICZBA_PLIKOW_SC)
    liczba_plikow = len([p for p in W.WYNIKI_SC.glob("*") if p.is_file()]) if W.WYNIKI_SC.exists() else 0
    rankingi, opis = {}, {}
    for m in W.METODY:
        if (m, "train") not in mapa or (m, "test") not in mapa:
            opis[m] = {}
            continue
        o, k_c = sprawdz_pare(m, mapa[(m, "train")], mapa[(m, "test")], we_tr, we_te, etyk, poz, d, problemy)
        if k_c is None:
            opis[m] = o
            continue
        rankingi[m] = k_c
        if (m, "ranking") in mapa:
            r, zapis = W.czytaj_ranking(mapa[(m, "ranking")], cechy)
            o.update(ranking=mapa[(m, "ranking")].name, zapis_rankingu=zapis, dlugosc_rankingu=len(r))
            if len(set(r)) != len(r):
                problemy.append(f"{m}: duplikaty w pliku rankingu")
            if len(r) != d:
                problemy.append(f"{m}: ranking ma {len(r)} z {d} cech")
            if k_c[:len(r)] != r:
                problemy.append(f"{m}: kolejność kolumn pary ≠ kolejność w pliku rankingu")
        opis[m] = o

    # ------------------------------------------------------------------ wariant poprawiony filtrów (p. 7.5)
    dodatkowe = {}
    if W.WYNIKI_POPR.exists():
        oczek_p = [(m, r) for m in ("fisher", "relief") for r in ("train", "test")]
        mapa_p = mapa_plikow(W.WYNIKI_POPR, problemy, oczek_p, 4)
        for m in ("fisher", "relief"):
            if (m, "train") in mapa_p and (m, "test") in mapa_p:
                o, k_c = sprawdz_pare(f"{m}_popr", mapa_p[(m, "train")], mapa_p[(m, "test")], we_tr, we_te, etyk,
                                      poz, d, problemy)
                dodatkowe[f"{m}_popr"] = o
                if k_c is not None:
                    rankingi[f"{m}_popr"] = k_c

    # ------------------------------------------------------------------ filtry – niezależne oceny
    from sklearn.feature_selection import f_classif
    filtry = {}
    oceny = {"fisher": fisher_wzor(X, y), "anova": np.nan_to_num(f_classif(X, y)[0])}
    wzory = {}
    k_sk = int((pf.get("relief_popr") or {}).get("k", 5))
    try:
        from skfeature.function.similarity_based import fisher_score, reliefF
        oceny["relief_skfeature"] = reliefF.reliefF(X, y, mode="raw", k=k_sk)
        filtry["fisher_wzor_vs_skfeature_identyczne"] = bool(np.array_equal(
            kolejnosc(oceny["fisher"]), np.asarray(fisher_score.fisher_score(X, y, mode="index"))))
    except ImportError:
        uwagi.append("brak skfeature – ReliefF bez przeliczenia (pip install skfeature-chappers)")
    # ReliefF prowadzącego: implementacja wg qc/parametry_skryptow.json (pakiet ReliefF lub skfeature)
    cfg_rel = pf.get("relief") or {}
    impl_rel = str(cfg_rel.get("funkcja", "skfeature")).lower()
    rel_info = False
    if "skfeature" in impl_rel:
        if "relief_skfeature" in oceny:
            oceny["relief"] = reliefF.reliefF(X, y, mode="raw", k=int(cfg_rel.get("k", 5)))
    elif "relieff" in impl_rel:                                       # pakiet ReliefF (pip install ReliefF)
        try:
            from ReliefF import ReliefF as RF
            r = RF(n_neighbors=int(cfg_rel.get("k", 100)), n_features_to_keep=d)
            r.fit(X, y)
            oceny["relief"], wzory["relief"] = r.feature_scores, np.asarray(r.top_features)
        except ImportError:
            uwagi.append("brak pakietu ReliefF – ReliefF prowadzącego bez przeliczenia (pip install ReliefF)")
    else:
        rel_info = True
        oceny["relief"] = oceny.get("relief_skfeature")
    informacyjnie = {"relief": rel_info}
    for m in W.METODY_FILTR:
        if m not in rankingi or oceny.get(m) is None:
            continue
        w = porownaj([poz[c] for c in rankingi[m]], oceny[m], d, wzory.get(m))
        znana = (pf.get(m) or {}).get("znana_rozbieznosc")
        w.update(tylko_informacyjnie=bool(informacyjnie.get(m)), znana_rozbieznosc=znana)
        filtry[m] = w
        if not w["zgodny_z_ocenami"]:
            tekst = (f"{W.NAZWY_METOD[m]}: kolejność cech niezgodna z niezależnie policzonymi ocenami "
                     f"(Spearman {w['spearman']:.3f}, pierwsza różnica na pozycji {w['pierwsza_roznica']}); "
                     f"rozpoznanie: {w.get('rozpoznanie') or 'brak'}")
            if znana:
                uwagi.append(tekst + f" – ZNANA ROZBIEŻNOŚĆ (DECYZJE.md): {znana}")
            elif informacyjnie.get(m):
                uwagi.append(tekst + " – tylko informacyjnie (inna implementacja)")
            else:
                problemy.append(tekst + " – patrz ZADANIE_LAB4.md p. 8.3")
    # wariant poprawiony – musi być zgodny ściśle
    for m, ref in (("fisher_popr", oceny["fisher"]), ("relief_popr", oceny.get("relief_skfeature"))):
        if m in rankingi and ref is not None:
            w = porownaj([poz[c] for c in rankingi[m]], ref, d)
            filtry[m] = w
            if not w["zgodny_z_ocenami"]:
                problemy.append(f"{W.NAZWY_METOD[m]}: wariant poprawiony niezgodny z ocenami (Spearman {w['spearman']:.3f})")
    W.zapisz_csv(pd.DataFrame({"cecha": cechy, "grupa": [W.grupa_cechy(c) for c in cechy],
                               **{f"ocena_{k}": v for k, v in oceny.items() if v is not None}}),
                 W.QC / "oceny_filtrow.csv")

    # ------------------------------------------------------------------ metody opakowujące – przeliczenie kontrolne
    wrap = {}
    if a.wrapper:
        cfg = (par.get("wrapper") or {})
        ns = W.przestrzen_nazw()
        import warnings
        warnings.filterwarnings("ignore")
        for m, f in (("rfe", sprawdz_rfe), ("sfs", sprawdz_sfs), ("sbs", sprawdz_sbs)):
            if m not in rankingi or m not in cfg or len(rankingi[m]) != d:
                continue
            print(f"  przeliczenie kontrolne {m.upper()} …")
            idx = [poz[c] for c in rankingi[m]]
            wrap[m] = f(idx, X, y, cfg[m], ns)
            if not wrap[m]["zgodne"]:
                wsk = []
                if idx == list(range(d)):
                    wsk.append("ranking = kolejność kolumn wejścia (np. odczyt subsets_/k_feature_names_ "
                               "bez kolejności dodawania/usuwania)")
                elif m in ("sfs", "sbs") and f(idx[::-1], X, y, cfg[m], ns)["zgodne"]:
                    wsk.append("ranking odwrócony – najważniejsza cecha na końcu")
                wrap[m]["rozpoznanie"] = wsk
                (problemy if wrap[m]["deterministyczny"] else uwagi).append(
                    f"{m.upper()}: przeliczenie kontrolne niezgodne z rankingiem prowadzącego"
                    + (f" – {'; '.join(wsk)}" if wsk else "")
                    + ("" if wrap[m]["deterministyczny"] else " (estymator/cv losowe – tylko informacyjnie)")
                    + " – patrz ZADANIE_LAB4.md p. 8.2")

    # ------------------------------------------------------------------ zapis
    kolej = [m for m in W.METODY + W.METODY_POPR if m in rankingi]
    n = max((len(rankingi[m]) for m in kolej), default=0)
    tab = pd.DataFrame({"pozycja": np.arange(1, n + 1), **{m: rankingi[m] + [""] * (n - len(rankingi[m])) for m in kolej}})
    W.zapisz_csv(tab, W.QC / "rankingi.csv")
    wynik = dict(wejscie=[W.wzgl(p_tr), W.wzgl(p_te)], cechy=d, cechy_lista=cechy, wiersze=[len(we_tr), len(we_te)],
                 etykieta=etyk, pliki=liczba_plikow, metody=opis, wariant_poprawiony=dodatkowe, filtry=filtry,
                 wrapper=wrap, problemy=problemy, uwagi=uwagi, wszystko_ok=not problemy)
    W.zapisz_json(W.QC / "kontrola_selekcji.json", wynik)
    print(f"  plików: {liczba_plikow} (oczekiwano {W.LICZBA_PLIKOW_SC})"
          + (f"; wariant poprawiony: {sorted(dodatkowe)}" if dodatkowe else ""))
    for m in kolej:
        extra = ""
        if m in filtry:
            extra = (f" | zgodny z ocenami: {filtry[m]['zgodny_z_ocenami']}, identyczny: {filtry[m]['identyczny']}, "
                     f"Spearman {filtry[m]['spearman']:.4f}")
        if m in wrap:
            extra += f" | przeliczenie kontrolne: {'zgodne' if wrap[m]['zgodne'] else 'NIEZGODNE'}"
        print(f"  {W.NAZWY_METOD[m]:15s} top-3: {rankingi[m][:3]}{extra}")
    for u in uwagi:
        print("  UWAGA:", u)
    if problemy:
        raise SystemExit("PROBLEMY:\n  " + "\n  ".join(problemy))
    print("WSZYSTKO OK")


if __name__ == "__main__":
    main()
