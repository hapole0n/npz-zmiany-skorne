r"""04_ewaluacja.py – ewaluacja modeli wybranych walidacją na zbiorze testowym: skrypt prowadzącego „ewaluacja modeli”
(raport klasyfikacji + macierz pomyłek), kontrola niezależna (scikit-learn), agregacja i wybór modelu docelowego.

  python 04_ewaluacja.py [--bez-skryptu]

1. Modele do ewaluacji – qc\walidacja.json "do_ewaluacji" (03). Ewaluacja JEDEN raz, tylko te modele (zapis zajęć:
   „ewaluację robimy jednokrotnie na najlepszym modelu” – inne modele nie są oceniane na zbiorze testowym).
2. Katalog roboczy praca\ewaluacja\ (jak na zajęciach – wszystko obok skryptu): kopia skryptu z podstawionym słownikiem
   models (MODEL_NAME, COLUMN_RANGE, TEST_FILE) i skrótami klas (classes w confusionMatrix: N, SK, MM, SCC + BCC;
   diff → qc\kopia_skryptu_ewaluacji.md), modele (kopie bajt w bajt z modele\) i pliki DATA_<M>_TEST.csv.
3. Uruchomienie: czysty wydruk konsoli (bez kodów czyszczenia ekranu) + uwaga o agregacji (jak u prowadzącego) →
   wyniki\WYNIKI EWALUACJI\Evaluation_results.txt; macierz pomyłek każdego modelu → WYNIKI EWALUACJI\<MODEL>.png;
   użyte zbiory testowe → wyniki\ZBIORY TESTOWE\.
4. Kontrola niezależna: model.predict na pierwszych N kolumnach pliku testowego swojej metody → raport klasyfikacji,
   macierz pomyłek, swoistość klas, przedział ufności dokładności → porównanie z wydrukiem skryptu (te same miejsca
   po przecinku) → „ZGODNE”.
5. Zrównoważenie klas zbioru testowego → agregacja macro (różnica udziałów < 10 p.p.) albo ważona; tabela metryk
   (dokładność, precyzja, czułość, F1) i – przy kilku modelach – wybór: dokładność → czułość → F1.
6. Model docelowy → wyniki\model_docelowy.json (plik modelu w WYNIKI WALIDACJI, cechy, klasy, metryki, wersje – lab 7).
"""
from __future__ import annotations

import argparse
import math
import shutil
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, classification_report, cohen_kappa_score,
                             confusion_matrix)

import wspolne as W
import wypelnianie as P

warnings.filterwarnings("ignore")


def nazwa_modelu_w_skrypcie(konf: dict, model: str) -> str:
    r = W.rozbierz_model(model)
    return konf.get("format_nazwy_modelu", "MODEL_{N}_{M}_{K}").format(N=r["N"], M=r["M"], K=r["K"])


def plik_testowy_w_skrypcie(konf: dict, model: str) -> str:
    r = W.rozbierz_model(model)
    return konf.get("format_pliku_testowego", "DATA_{M}_TEST.csv").format(M=r["M"])


def wartosci_skryptu(konf: dict, modele: list[str]) -> dict:
    nazwy = []
    for m in modele:
        n = nazwa_modelu_w_skrypcie(konf, m)
        if konf.get("podkatalog_modeli_w_nazwie"):
            n = konf["podkatalog_modeli_w_nazwie"].rstrip("/\\") + "/" + n
        nazwy.append(n)
    pliki = []
    for m in modele:
        f = plik_testowy_w_skrypcie(konf, m)
        if konf.get("podkatalog_danych_w_nazwie"):
            f = konf["podkatalog_danych_w_nazwie"].rstrip("/\\") + "/" + f
        pliki.append(f)
    return dict(nazwy_modeli=nazwy, liczby_cech=[W.rozbierz_model(m)["N"] for m in modele], pliki_testowe=pliki,
                klasy=sorted(W.KLASY), symbole_klas=list(konf.get("symbole_klas") or W.SYMBOLE_KLAS))


def przygotuj_katalog(konf: dict, modele: list[str]) -> list[str]:
    stare = [p for p in W.PRACA_EW.iterdir()] if W.PRACA_EW.exists() else []
    W.archiwizuj(stare, "praca_ewaluacja")
    W.PRACA_EW.mkdir(parents=True, exist_ok=True)
    kat_m = W.PRACA_EW / (konf.get("podkatalog_modeli") or "")
    kat_d = W.PRACA_EW / (konf.get("podkatalog_danych") or "")
    kat_m.mkdir(parents=True, exist_ok=True)
    kat_d.mkdir(parents=True, exist_ok=True)
    pliki = []
    for m in modele:
        src = W.MODELE / f"{m}.sav"
        baza = nazwa_modelu_w_skrypcie(konf, m)
        roz = next((e for e in (".sav", ".pkl", ".joblib") if baza.lower().endswith(e)), "")
        rdzen = baza[: -len(roz)] if roz else baza
        nazwy = {f"{m}.sav"} | {rdzen + e for e in konf.get("rozszerzenia_modeli") or [".sav"]}
        if roz:
            nazwy.add(baza)
        for n in sorted(nazwy):
            shutil.copy2(src, kat_m / n)
            pliki.append(W.wzgl(kat_m / n))
        t = W.plik_test(W.rozbierz_model(m)["M"])
        d = kat_d / plik_testowy_w_skrypcie(konf, m)
        shutil.copy2(t, d)
        pliki.append(W.wzgl(d))
    return sorted(set(pliki))


def uruchom_prowadzacego(konf: dict, modele: list[str]) -> dict:
    org = W.sciezka_skryptu(konf, "ewaluacji")
    if org is None or not org.exists():
        raise SystemExit("Brak skryptu „ewaluacja modeli” (konfiguracja.json: skrypt_ewaluacji) – faza 0 albo "
                         "--bez-skryptu.")
    if konf.get("sha256_skryptu_ewaluacji") and W.sha256(org) != konf["sha256_skryptu_ewaluacji"]:
        raise SystemExit(f"STOP: oryginał {W.wzgl(org)} zmienił się od analizy (sha256) – 01 --nadpisz-konfiguracje")
    pliki = przygotuj_katalog(konf, modele)
    cel = W.PRACA_EW / org.name
    wart = wartosci_skryptu(konf, modele)
    if konf.get("kopia_reczna_ewaluacji"):
        shutil.copy2(W.ROOT / konf["kopia_reczna_ewaluacji"], cel)
        t1, _, _ = P.czytaj_zrodlo(org)
        t2, _, _ = P.czytaj_zrodlo(cel)
        k = dict(oryginal=W.wzgl(org), kopia=W.wzgl(cel), zmiany=[], struktura_zgodna=None,
                 uwagi=[f"kopia ręczna: {konf['kopia_reczna_ewaluacji']}"], diff=P.diff(t1, t2, org.name),
                 sha256_oryginalu=W.sha256(org), sha256_kopii=W.sha256(cel))
    else:
        podst = konf.get("podstawienia_ewaluacja") or {}
        if not podst:
            raise SystemExit("konfiguracja.json: puste podstawienia_ewaluacja – uzupełnij (faza 1)")
        k = P.utworz_kopie(org, cel, podst, konf.get("klucze_slownika_modeli") or {}, wart,
                           konf.get("ksztalt_wartosci", "lista"))
    W.ZBIORY_TESTOWE.mkdir(parents=True, exist_ok=True)
    for m in modele:
        t = W.plik_test(W.rozbierz_model(m)["M"])
        shutil.copy2(t, W.ZBIORY_TESTOWE / t.name)
    md = ["# Kopia robocza skryptu „ewaluacja modeli”", "",
          f"Oryginał: `{k['oryginal']}` (sha256 `{k['sha256_oryginalu']}`); kopia: `{k['kopia']}`.", "",
          "Podstawione wyłącznie wartości przypisań (reszta pliku bajt w bajt):", ""]
    md += [f"- w. {z['wiersz']}: {z['opis']} = `{z['nowy']}`" for z in k["zmiany"]] or ["- (kopia ręczna)"]
    md += ["", "Katalog roboczy (kopie bajt w bajt): " + ", ".join(f"`{p}`" for p in pliki), "",
           f"Kontrola struktury (AST oryginału = AST kopii po zamaskowaniu podstawień): "
           f"{'ZGODNA' if k['struktura_zgodna'] else ('—' if k['struktura_zgodna'] is None else 'NIEZGODNA')}", "",
           "Uwagi: " + ("; ".join(k["uwagi"]) if k["uwagi"] else "brak"), "", "```diff", k["diff"].rstrip(), "```", ""]
    (W.QC / "kopia_skryptu_ewaluacji.md").write_text("\n".join(md), encoding="utf-8")
    if k["struktura_zgodna"] is False:
        raise SystemExit("STOP: kopia skryptu ewaluacji różni się od oryginału nie tylko danymi – "
                         "qc/kopia_skryptu_ewaluacji.md")
    nazwa_wyd = konf.get("nazwa_wydruku_ewaluacji") or "Evaluation_results.txt"
    for stary in list(W.WYNIKI_EW.glob("MODEL_*.png")) + list(W.WYNIKI_EW.glob("RYSUNEK_EWALUACJI_*")) + \
            list(W.WYNIKI_EW.glob(nazwa_wyd)):
        W.archiwizuj([stary], "wyniki_ewaluacji")
    W.WYNIKI_EW.mkdir(parents=True, exist_ok=True)
    wydruk = W.WYNIKI_EW / nazwa_wyd
    r = W.uruchom_skrypt(cel, W.PRACA_EW, "ewaluacja", odpowiedzi=konf.get("odpowiedzi_ewaluacja") or [],
                         wykresy=True, wycisz_ostrzezenia=bool(konf.get("wycisz_ostrzezenia", True)), surowy=wydruk,
                         dpi=int(konf.get("rysunki_dpi", 144)), rozmiar=konf.get("rysunki_rozmiar"))
    if wydruk.exists():                                        # bez pustych wierszy po czyszczeniu ekranu na początku
        wydruk.write_text(wydruk.read_text(encoding="utf-8").lstrip("\n").rstrip() + "\n", encoding="utf-8")
    rys = []
    if len(r["rysunki"]) == len(modele):
        for p, m in zip(r["rysunki"], modele):
            d = W.WYNIKI_EW / f"{m}.png"                      # jak u prowadzącego: MODEL_23_ANOVA_RF.png
            shutil.copy2(p, d)
            rys.append(W.wzgl(d))
    else:
        for i, p in enumerate(r["rysunki"], 1):
            d = W.WYNIKI_EW / f"RYSUNEK_EWALUACJI_{i}.png"
            shutil.copy2(p, d)
            rys.append(W.wzgl(d))
    for n in r["nowe"]:
        if n.lower().endswith((".png", ".jpg", ".jpeg", ".pdf", ".svg", ".txt", ".csv")) and "DATA_" not in n:
            d = W.WYNIKI_EW / f"RYSUNEK_EWALUACJI_skrypt_{W.Path(n).name}"
            shutil.copy2(W.PRACA_EW / n, d)
            rys.append(W.wzgl(d))
    tekst = wydruk.read_text(encoding="utf-8", errors="replace") if wydruk.exists() else ""
    stan = "OK" if r["kod"] in (0, W.KOD_BRAK_ODPOWIEDZI) and tekst.strip() else "BŁĄD"
    if "Traceback" in tekst:
        stan = "BŁĄD"
    return dict(kopia={x: v for x, v in k.items() if x != "diff"}, wartosci=wart, kod=r["kod"],
                czas_s=round(r["czas_s"], 1), dziennik=W.wzgl(r["log"]), wydruk=W.wzgl(wydruk), rysunki=rys,
                liczba_rysunkow=len(r["rysunki"]), stan=stan, ogon=W.ogon_dziennika(r["log"], 25), tekst=tekst)


# ----------------------------------------------------------------------------------------------- kontrola niezależna
def wilson(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    m = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return m - h, m + h


def ewaluuj(model: str) -> dict:
    r = W.rozbierz_model(model)
    mdl = W.wczytaj_model(W.MODELE / f"{model}.sav")
    X, y, cechy = W.wczytaj_zbior(W.plik_test(r["M"]), r["N"])
    fn = getattr(mdl, "feature_names_in_", None)
    cechy_zgodne = fn is None or list(fn) == list(X.columns)
    n_in = getattr(mdl, "n_features_in_", None)
    y_pred = mdl.predict(X)
    etyk = sorted(W.KLASY)
    cr = classification_report(y, y_pred, labels=etyk, output_dict=True, zero_division=0)
    cm = confusion_matrix(y, y_pred, labels=etyk)
    acc = float(accuracy_score(y, y_pred))
    n = len(y)
    spec = {}
    for i, k in enumerate(etyk):
        tp = cm[i, i]
        fp = cm[:, i].sum() - tp
        fn_ = cm[i, :].sum() - tp
        tn = cm.sum() - tp - fp - fn_
        spec[k] = float(tn / (tn + fp)) if tn + fp else None
    lo, hi = wilson(acc, n)
    return dict(model=model, symbol=W.symbol(model), metoda=r["M"], klasyfikator=r["K"], N=r["N"],
                plik_testowy=W.wzgl(W.plik_test(r["M"])), cechy=list(X.columns), cechy_zgodne_z_modelem=cechy_zgodne,
                n_features_in=n_in, n=n, accuracy=acc, accuracy_ci95=[lo, hi], blad_std=math.sqrt(acc * (1 - acc) / n),
                balanced_accuracy=float(balanced_accuracy_score(y, y_pred)),
                kappa=float(cohen_kappa_score(y, y_pred)),
                macro={k2: float(v) for k2, v in cr["macro avg"].items()},
                weighted={k2: float(v) for k2, v in cr["weighted avg"].items()},
                klasy={str(k): dict(precision=float(cr[str(k)]["precision"]), recall=float(cr[str(k)]["recall"]),
                                    f1=float(cr[str(k)]["f1-score"]), support=int(cr[str(k)]["support"]),
                                    specificity=spec[k]) for k in etyk},
                macierz=cm.tolist(), y_true_licznosci={str(k): int((y == k).sum()) for k in etyk},
                y_pred_licznosci={str(k): int((y_pred == k).sum()) for k in etyk},
                raport_2=classification_report(y, y_pred, labels=etyk, zero_division=0),
                raport_4=classification_report(y, y_pred, labels=etyk, digits=4, zero_division=0),
                y_true=[int(v) for v in y], y_pred=[int(v) for v in y_pred])


def porownaj(nasz: dict, rap: dict | None, macierz_skryptu) -> dict:
    if rap is None:
        return dict(stan="BRAK RAPORTU W WYDRUKU", roznice=["nie znaleziono raportu klasyfikacji w wydruku"])
    d = rap.get("miejsca") or 2
    roznice = []

    def por(nazwa, a, b):
        fa = f"{a:.{d}f}"
        fb = f"{b:.{d}f}"
        if fa != fb:
            roznice.append(f"{nazwa}: skrypt {fb}, przeliczenie {fa}")

    if rap.get("accuracy") is not None:
        por("accuracy", nasz["accuracy"], rap["accuracy"])
    for agr in ("macro", "weighted"):
        if rap.get(agr):
            por(f"{agr} precision", nasz[agr]["precision"], rap[agr]["precision"])
            por(f"{agr} recall", nasz[agr]["recall"], rap[agr]["recall"])
            por(f"{agr} f1", nasz[agr]["f1-score"], rap[agr]["f1"])
    etyk_s = list(rap["klasy"].keys())
    if len(etyk_s) == len(W.KLASY):                           # wiersze klas w kolejności 0…4 (etykiety albo nazwy)
        for i, e in enumerate(etyk_s):
            k = str(sorted(W.KLASY)[i])
            if e.strip().isdigit() and e.strip() != k:
                roznice.append(f"kolejność klas w raporcie: {etyk_s}")
                break
            for m1, m2 in (("precision", "precision"), ("recall", "recall"), ("f1", "f1")):
                por(f"klasa {e} {m1}", nasz["klasy"][k][m2], rap["klasy"][e][m1])
            if rap["klasy"][e]["support"] != nasz["klasy"][k]["support"]:
                roznice.append(f"klasa {e} support: skrypt {rap['klasy'][e]['support']}, "
                               f"przeliczenie {nasz['klasy'][k]['support']}")
    mac = None
    if macierz_skryptu is not None:
        mac = macierz_skryptu == nasz["macierz"]
        if not mac:
            roznice.append("macierz pomyłek z wydruku ≠ przeliczenie")
    return dict(stan="ZGODNE" if not roznice else "NIEZGODNE", miejsca=d, roznice=roznice, macierz_zgodna=mac,
                porownano=["accuracy", "macro avg", "weighted avg", f"{len(rap['klasy'])} wierszy klas"]
                + (["macierz pomyłek"] if mac is not None else []))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-skryptu", action="store_true")
    a = ap.parse_args()
    konf = W.wczytaj_konfiguracje()
    wal = W.czytaj_json(W.QC / "walidacja.json")
    if not wal:
        raise SystemExit("Brak qc/walidacja.json – najpierw 03_walidacja.py")
    modele = list(wal["do_ewaluacji"])
    wynik = dict(czas=W.znacznik_czasu(), modele=modele, regula_walidacji=wal["regula"])
    if not a.bez_skryptu:
        s = uruchom_prowadzacego(konf, modele)
        wynik["skrypt"] = {k: v for k, v in s.items() if k != "tekst"}
        if s["stan"] != "OK":
            W.zapisz_json(W.QC / "ewaluacja.json", wynik)
            print("\n".join("  | " + x for x in s["ogon"]))
            raise SystemExit("BŁĄD uruchomienia skryptu ewaluacji – dziennik: " + s["dziennik"])
        raporty = W.parsuj_raporty(s["tekst"])
        macierze = W.parsuj_macierze(s["tekst"], len(W.KLASY))
    else:
        raporty, macierze = [], []
    nasze = [ewaluuj(m) for m in modele]
    for i, e in enumerate(nasze):
        (W.QC / f"ewaluacja_niezalezna_{e['symbol']}.txt").write_text(
            f"Kontrola niezależna (scikit-learn) – {e['model']}, {e['N']} cech, {e['plik_testowy']}\n\n"
            + e["raport_4"] + "\nMacierz pomyłek (wiersze – klasa rzeczywista 0…4, kolumny – przewidywana):\n"
            + "\n".join(" ".join(f"{v:4d}" for v in w) for w in e["macierz"]) + "\n", encoding="utf-8")
        if not a.bez_skryptu:
            rap = raporty[i] if len(raporty) == len(nasze) else None
            mac = macierze[i] if len(macierze) == len(nasze) else None
            e["porownanie"] = porownaj(e, rap, mac)
            if len(raporty) != len(nasze):
                e["porownanie"]["roznice"].append(f"w wydruku {len(raporty)} raportów, modeli {len(nasze)}")
                e["porownanie"]["stan"] = "NIEZGODNE"
    # zrównoważenie klas zbioru testowego → agregacja
    y0 = nasze[0]["y_true_licznosci"]
    for e in nasze[1:]:
        if e["y_true_licznosci"] != y0:
            print(f"UWAGA: inne liczności klas w zbiorze testowym {e['plik_testowy']}")
    n = sum(y0.values())
    udzialy = {k: v / n for k, v in y0.items()}
    agr = W.decyzja_agregacji(udzialy, float(konf.get("prog_nierownowagi_pp", 10.0)), konf.get("agregacja", "auto"))
    klucz = "macro" if agr["agregacja"] == "macro" else "weighted"
    tabela = [dict(model=e["model"], symbol=e["symbol"], dokladnosc=e["accuracy"], precyzja=e[klucz]["precision"],
                   czulosc=e[klucz]["recall"], f1=e[klucz]["f1-score"], agregacja=agr["agregacja"]) for e in nasze]
    tabela = W.ranking_ewaluacji(tabela)
    docelowe = [w["model"] for w in tabela if w["miejsce"] == 1]
    wynik.update(ewaluacja=[{k: v for k, v in e.items() if k not in ("y_true", "y_pred")} for e in nasze],
                 licznosci_test=y0, udzialy_test=udzialy, agregacja=agr, tabela=tabela, model_docelowy=docelowe,
                 kryteria_wyboru=["dokładność", "czułość", "F1"], miejsca_porownania=2)
    if not a.bez_skryptu:
        wynik["kontrola"] = "ZGODNE" if all(e["porownanie"]["stan"] == "ZGODNE" for e in nasze) else "NIEZGODNE"
    W.WYNIKI_EW.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([dict(Model=w["symbol"], Dokladnosc=round(w["dokladnosc"], 4), Precyzja=round(w["precyzja"], 4),
                       Czulosc=round(w["czulosc"], 4), F1=round(w["f1"], 4), Agregacja=w["agregacja"],
                       Miejsce=w["miejsce"]) for w in tabela]).to_csv(
        W.WYNIKI_EW / "metryki_ewaluacji.csv", sep=";", index=False, encoding="utf-8")
    # uwaga o agregacji na końcu wydruku – jak w Evaluation_results.txt prowadzącego
    wyd = W.ROOT / wynik["skrypt"]["wydruk"] if wynik.get("skrypt") else None
    if wyd is not None and wyd.exists():
        uwaga = (f"UWAGA: Klasy w zbiorze testowym są zbliżone liczebnie (udziały od {W.dz(agr['udzial_min_proc'], 1)}% "
                 f"do {W.dz(agr['udzial_max_proc'], 1)}%, różnica {W.dz(agr['roznica_pp'], 1)} p.p. < "
                 f"{agr['prog_pp']:g} p.p.) – stosujemy agregację makro (każda klasa ma taki sam udział w wyniku)."
                 if agr["agregacja"] == "macro" else
                 f"UWAGA: Nierównowaga klas w zbiorze testowym jest istotna (udziały od {W.dz(agr['udzial_min_proc'], 1)}% "
                 f"do {W.dz(agr['udzial_max_proc'], 1)}%, różnica {W.dz(agr['roznica_pp'], 1)} p.p. ≥ "
                 f"{agr['prog_pp']:g} p.p.) – stosujemy agregację ważoną (udział klasy proporcjonalny do liczności).")
        t = wyd.read_text(encoding="utf-8").rstrip()
        if "UWAGA:" not in t:
            wyd.write_text(t + "\n\n" + uwaga + "\n", encoding="utf-8")
        wynik["uwaga_w_wydruku"] = uwaga
    # model docelowy – opis dla lab 7 (plik modelu: WYNIKI WALIDACJI, jak u prowadzącego)
    opisy = []
    for m in docelowe:
        e = next(x for x in nasze if x["model"] == m)
        wiersz = next(w for w in wal["najlepsze_metod"] if w["model"] == m)
        opisy.append(dict(model=m, plik=f"wyniki/WYNIKI WALIDACJI/{m}.sav", sha256=W.sha256(W.MODELE / f"{m}.sav"),
                          symbol=e["symbol"], metoda_selekcji=e["metoda"], klasyfikator=e["klasyfikator"],
                          liczba_cech=e["N"], cechy=e["cechy"], hiperparametry=wiersz["hiperparametry_czytelnie"],
                          klasy={str(k): v["pl"] for k, v in W.KLASY.items()},
                          symbole_klas=list(konf.get("symbole_klas") or W.SYMBOLE_KLAS),
                          dokladnosc_walidacji=wiersz["ACC"], dokladnosc_testowa=e["accuracy"],
                          metryki_testowe={klucz: e[klucz], "accuracy": e["accuracy"], "agregacja": agr["agregacja"]},
                          wersje=dict(python=__import__("sys").version.split()[0],
                                      scikit_learn=W.wersja_pakietu("scikit-learn"), pandas=W.wersja_pakietu("pandas"),
                                      numpy=W.wersja_pakietu("numpy")),
                          uzycie=f"model = pickle.load(open(plik, 'rb')); X = {e['N']} kolumn z listy „cechy” (ta "
                                 f"kolejność; dane przetworzone jak w lab 4); model.predict(X) → klasa 0…4"))
    W.zapisz_json(W.MODEL_DOCELOWY, opisy if len(opisy) > 1 else opisy[0])
    W.zapisz_json(W.QC / "ewaluacja.json", wynik)
    # podsumowanie
    print(f"EWALUACJA – zbiór testowy ({n} obrazów); modele: {modele}")
    print(f"klasy (test): {y0} → udziały {', '.join(f'{100 * v:.1f}%' for v in udzialy.values())}; "
          f"agregacja: {agr['agregacja']} ({agr['powod']})")
    print(f"  {'model':14s} {'dokładność':>10s} {'precyzja':>9s} {'czułość':>8s} {'F1':>6s}  miejsce")
    for w in tabela:
        print(f"  {w['symbol']:14s} {w['dokladnosc']:10.2f} {w['precyzja']:9.2f} {w['czulosc']:8.2f} {w['f1']:6.2f}  "
              f"{w['miejsce']}")
    for e in nasze:
        print(f"  {e['symbol']}: accuracy {e['accuracy']:.4f} (95% CI {e['accuracy_ci95'][0]:.3f}–"
              f"{e['accuracy_ci95'][1]:.3f}); macro P/R/F1 {e['macro']['precision']:.4f}/{e['macro']['recall']:.4f}/"
              f"{e['macro']['f1-score']:.4f}; weighted {e['weighted']['precision']:.4f}/{e['weighted']['recall']:.4f}/"
              f"{e['weighted']['f1-score']:.4f}; cechy zgodne z modelem: {e['cechy_zgodne_z_modelem']}")
        if "porownanie" in e:
            print(f"    kontrola niezależna: {e['porownanie']['stan']}" +
                  (f" – {e['porownanie']['roznice']}" if e["porownanie"]["roznice"] else
                   f" ({', '.join(e['porownanie']['porownano'])})"))
    print(f"model docelowy: {docelowe} (plik: wyniki/WYNIKI WALIDACJI/; opis → {W.wzgl(W.MODEL_DOCELOWY)})")
    if not a.bez_skryptu:
        print(f"wydruk skryptu prowadzącego → {wynik['skrypt']['wydruk']}; rysunki: {wynik['skrypt']['rysunki']}")
        print("KONTROLA:", wynik["kontrola"])
        if wynik["kontrola"] != "ZGODNE":
            raise SystemExit("NIEZGODNE – wydruk skryptu prowadzącego ≠ przeliczenie: sprawdź wypełnienie słownika "
                             "(model ↔ liczba cech ↔ plik testowy) i kolejność klas (qc/kopia_skryptu_ewaluacji.md)")


if __name__ == "__main__":
    main()
