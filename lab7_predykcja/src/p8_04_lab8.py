"""p8_04_lab8.py – etap 8: lab 8 prowadzącego („Prognozowanie przynależności do klasy”) dla nowych obrazów.

Skrypty prowadzącego (predykcja/materialy/Lab08 …) – kopie w predykcja/praca/, zmienione WYŁĄCZNIE ustawienia
(różnice: qc/p8_lab8_*_diff.txt): skalowanie_cech.py bez zmian, cechy_istotne.py – plik rankingu,
prognozowanie.py – model i etykiety (obraz i CSV podaje kolejno ten skrypt).

  kontrola  – łańcuch prowadzącego na 1691 wierszach uczących lab 4 (podział jak w przetwarzanieWstepne.py:
              test_size = 0,3, random_state = 100): skalowanie_cech.py z naszymi MEANS/VARIANCES = DATA_TRAIN.csv lab 4,
              cechy_istotne.py z rankingiem 17 cech modelu = DATA_SBS_TRAIN.csv lab 4, prognozy modelu identyczne
              → qc/p8_kontrola_lancucha.json;
  dane      – DATA_FULL.csv nowych obserwacji: 271 cech w kolejności lab 4 (bez kolumny klasy), z ekstrakcji kontrolnej
              05_dane.py kontrolny (predykcja/NPZ_lab3/qc/data_full_kontrolny_P8.csv, po nazwach cech, zapis %g jak
              u prowadzącego) + etykiety.csv (wiersz → obraz, klasa prawdziwa);
  skaluj    – skalowanie_cech.py → DATA_SCAL.csv;
  wybierz   – cechy_istotne.py (RANKING_CECH_SBS.csv = 17 cech modelu) → DATA_SORT.csv;
  prognozuj – dla każdego obrazu CSV (nagłówek + 1 wiersz) + obraz + model → funkcje predict() i probabilityPlot()
              z prognozowanie.py; rysunki zapisywane dla pierwszego obrazu każdej klasy; kontrola: predict_proba
              całego DATA_SORT = wyniki pojedyncze → wyniki/predykcje.csv;
  ocen      – metryki jak w lab 6 (raport klasyfikacji, macierz pomyłek, przedział Wilsona) → wyniki/;
  zrodla    – udział źródła MILK study team w klasach: wiersze uczące lab 4 (podział jak w kontrola, bez zbioru testowego)
              i nowe obrazy, czułość na nowych obrazach wg źródła → wyniki/zrodla_obrazow.json.
Zbiór testowy lab 4 nie jest używany. Uruchomienie: venv kopii lab 6 (scikit-learn 1.9.1), cwd dowolny:
  ../rozszerzenie/NPZ_lab6/.venv/Scripts/python.exe src/p8_04_lab8.py <krok>
"""
from __future__ import annotations

import difflib
import importlib.util
import json
import math
import os
import pickle
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

P = Path(__file__).resolve().parent.parent            # predykcja
NPZ = P.parent
R = NPZ / "rozszerzenie"
L4P = R / "NPZ_lab4" / "praca" / "1_przetwarzanie"
L4W = R / "NPZ_lab4" / "wyniki" / "WYNIKI PRZETWARZANIA WSTĘPNEGO"
SBS_TRAIN = R / "NPZ_lab4" / "wyniki" / "WYNIKI SELEKCJI CECH" / "DATA_SBS_TRAIN.csv"
MODEL = R / "NPZ_lab6" / "wyniki" / "WYNIKI WALIDACJI" / "MODEL_17_SBS_MLP.sav"
MAT = next((P / "materialy").glob("Lab08*"))
SKR_SKAL = MAT / "02 PRZETWARZANIE DANYCH" / "02 Skalowanie cech" / "skalowanie_cech.py"
SKR_CECHY = MAT / "02 PRZETWARZANIE DANYCH" / "03 Wybór cech istotnych" / "cechy_istotne.py"
SKR_PROGN = MAT / "PROGRAMY" / "prognozowanie.py"
P8 = P / "NPZ_lab3" / "zbiory" / "P8_mazda"
KADRY = P / "NPZ_lab2" / "zbiory" / "P8_nowe_obrazy_crop"
LAB1 = R / "NPZ_lab1" / "NPZ_lab1"
PRACA, WYNIKI, QC = P / "praca", P / "wyniki", P / "qc"
ETYKIETY = ["N", "SK", "MM", "SCC", "BCC"]              # kolejność klas 0–4 (jak klasy modelu)


def kopia_skryptu(zrodlo: Path, cel_dir: Path, zmiany: dict[str, str], nazwa_diff: str) -> Path:
    """Kopia skryptu prowadzącego; każda zmiana ustawienia musi wystąpić dokładnie raz; różnice → qc."""
    t = zrodlo.read_bytes().decode("utf-8")
    for stare, nowe in zmiany.items():
        assert t.count(stare) == 1, f"{zrodlo.name}: „{stare}” nie występuje dokładnie raz"
        t = t.replace(stare, nowe)
    cel_dir.mkdir(parents=True, exist_ok=True)
    cel = cel_dir / zrodlo.name
    cel.write_bytes(t.encode("utf-8"))
    diff = difflib.unified_diff(zrodlo.read_bytes().decode("utf-8").splitlines(), t.splitlines(),
                                f"prowadzący/{zrodlo.name}", f"praca/{cel_dir.name}/{zrodlo.name}", lineterm="")
    (QC / f"p8_lab8_{nazwa_diff}_diff.txt").write_text("\n".join(diff) + "\n", encoding="utf-8")
    return cel


def uruchom(skrypt: Path) -> None:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", MPLBACKEND="Agg")
    r = subprocess.run([sys.executable, skrypt.name], cwd=skrypt.parent, env=env, capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"{skrypt}: kod {r.returncode}\n{r.stderr[-2000:]}")


def czytaj(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, sep=";", decimal=".")


def model():
    with open(MODEL, "rb") as f:
        return pickle.load(f)


def cechy_modelu() -> list[str]:
    cechy = list(model().feature_names_in_)
    sbs = list(czytaj(SBS_TRAIN).columns[:-1])
    assert cechy == sbs[:len(cechy)], "cechy modelu ≠ początek rankingu SBS"
    return cechy


def ranking(cel_dir: Path) -> None:
    (cel_dir / "RANKING_CECH_SBS.csv").write_bytes((";".join(cechy_modelu()) + "\r\n").encode("utf-8"))


def kolumny_lab4() -> list[str]:
    k = list(pd.read_csv(L4P / "DATA_FULL.csv", sep=";", nrows=0).columns)
    assert k[-1] == "F" and len(k) == 272
    return k[:-1]


def porownaj(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    assert list(a.columns) == list(b.columns) and a.shape == b.shape
    x, y = a.to_numpy(float), b.to_numpy(float)
    return dict(ksztalt=list(a.shape), identyczne_wartosci=int((x == y).sum()), wszystkie=int(x.size),
                max_roznica=float(np.abs(x - y).max()), zgodne_rtol_1e_5=bool(np.allclose(x, y, rtol=1e-5, atol=1e-6)))


def kontrola() -> None:
    from sklearn.model_selection import train_test_split
    df = czytaj(L4P / "DATA_FULL.csv")
    X, Y = df.iloc[:, :-1], df.iloc[:, -1]
    X_tr, _, y_tr, _ = train_test_split(X, Y, test_size=0.3, random_state=100)
    d = PRACA / "kontrola"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    X_tr.to_csv(d / "DATA_FULL.csv", sep=";", index=None)
    for f in ("MEANS.csv", "VARIANCES.csv"):
        shutil.copy2(L4W / f, d / f)
    uruchom(kopia_skryptu(SKR_SKAL, d, {}, "skalowanie"))
    tr = czytaj(L4P / "DATA_TRAIN.csv")
    sc = czytaj(d / "DATA_SCAL.csv")
    k22 = list(tr.columns[:-1])
    w = dict(wiersze_uczace=len(X_tr), klasy_zgodne=bool((y_tr.to_numpy() == tr.F.to_numpy()).all()),
             skalowanie_vs_DATA_TRAIN=porownaj(sc[k22], tr[k22]))
    ranking(d)
    uruchom(kopia_skryptu(SKR_CECHY, d, {"FEATURE_RANKING_FILE = 'RANKING_CECH_RELIEF.csv'":
                                         "FEATURE_RANKING_FILE = 'RANKING_CECH_SBS.csv'"}, "cechy_istotne"))
    so = czytaj(d / "DATA_SORT.csv")
    sbs = czytaj(SBS_TRAIN)
    k17 = list(so.columns)
    w["wybor_cech_vs_DATA_SBS_TRAIN"] = porownaj(so, sbs[k17])
    m = model()
    p1, p2 = m.predict(so), m.predict(sbs[k17])
    w["prognozy_identyczne"] = f"{int((p1 == p2).sum())}/{len(p1)}"
    w["WSZYSTKO_OK"] = bool(w["klasy_zgodne"] and w["skalowanie_vs_DATA_TRAIN"]["zgodne_rtol_1e_5"]
                            and w["wybor_cech_vs_DATA_SBS_TRAIN"]["zgodne_rtol_1e_5"] and (p1 == p2).all())
    (QC / "p8_kontrola_lancucha.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(w, ensure_ascii=False, indent=1))


def dane() -> None:
    # Skrypt ekstrakcji prowadzącego bierze nagłówek z klasa0-1.par i łączy wiersze po pozycji, więc wymaga, by pierwszy raport
    # miał najwięcej cech. W P8 klasa0-1.par ma 4 skale falkowe, a część raportów 5–6 → błąd parsera (NPZ_lab3/qc/
    # ekstrakcja_P8_stdout.txt). Ta sama ekstrakcja kontrolna po nazwach cech w R3 = data_full.csv prowadzącego dla 2417 obrazów
    # (rozszerzenie/NPZ_lab3/qc/porownanie_A.json: zgodne). 271 kolumn lab 4 ma falki tylko skal 1–3 – są w każdym raporcie.
    df = pd.read_csv(P / "NPZ_lab3" / "qc" / "data_full_kontrolny_P8.csv").sort_values(["klasa", "nr"]).reset_index(drop=True)
    k271 = kolumny_lab4()
    brak = [c for c in k271 if c not in df.columns]
    assert not brak, f"brak kolumn lab 4 w pliku kontrolnym: {brak}"
    full = df[k271].map(lambda x: float(f"{x:g}") if pd.notna(x) else x)   # precyzja data_full.csv prowadzącego (float_format='%g')
    leg = pd.read_csv(KADRY / "legenda.csv").set_index(["klasa_id", "nr_w_klasie"])
    et = df[["klasa", "nr", "plik_bmp", "isic_id"]].copy()
    et.insert(0, "wiersz_data_full", np.arange(1, len(df) + 1))
    k = leg.loc[list(zip(et.klasa, et.nr))]
    assert (k.isic_id.to_numpy() == et.isic_id.to_numpy()).all()
    et["plik_kadru"] = k.plik.to_numpy()
    et["plik_jpg"] = [str((LAB1 / p).resolve()) for p in k.plik_lab1]
    et["zrodlo"] = k.zrodlo.to_numpy()
    et["etykieta"] = [ETYKIETY[int(c)] for c in et.klasa]
    d = PRACA / "1_pelne_dane"
    d.mkdir(parents=True, exist_ok=True)
    full.to_csv(d / "DATA_FULL.csv", sep=";", index=None)
    et.to_csv(PRACA / "etykiety.csv", index=False, encoding="utf-8")
    nan = full.isna().sum()
    w = dict(obserwacje=len(full), cechy=full.shape[1], na_klase=et.groupby("klasa").size().to_dict(),
             kolumny_z_brakami={c: int(v) for c, v in nan[nan > 0].items()},
             braki_w_cechach_modelu=int(full[cechy_modelu()].isna().sum().sum()))
    (QC / "p8_dane.json").write_text(json.dumps(w, ensure_ascii=False, indent=1, default=int), encoding="utf-8")
    print(json.dumps(w, ensure_ascii=False, indent=1, default=int))


def skaluj() -> None:
    d = PRACA / "2_skalowanie"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PRACA / "1_pelne_dane" / "DATA_FULL.csv", d / "DATA_FULL.csv")
    for f in ("MEANS.csv", "VARIANCES.csv"):
        shutil.copy2(L4W / f, d / f)
    assert len(pd.read_csv(d / "MEANS.csv", header=None)) == len(kolumny_lab4())
    uruchom(kopia_skryptu(SKR_SKAL, d, {}, "skalowanie"))
    print("DATA_SCAL.csv:", czytaj(d / "DATA_SCAL.csv").shape)


def wybierz() -> None:
    d = PRACA / "3_wybor_cech"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PRACA / "2_skalowanie" / "DATA_SCAL.csv", d / "DATA_SCAL.csv")
    ranking(d)
    uruchom(kopia_skryptu(SKR_CECHY, d, {"FEATURE_RANKING_FILE = 'RANKING_CECH_RELIEF.csv'":
                                         "FEATURE_RANKING_FILE = 'RANKING_CECH_SBS.csv'"}, "cechy_istotne"))
    so = czytaj(d / "DATA_SORT.csv")
    assert list(so.columns) == cechy_modelu()
    print("DATA_SORT.csv:", so.shape)


def prognozuj() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = PRACA / "4_prognozowanie"
    (d / "obserwacje").mkdir(parents=True, exist_ok=True)
    shutil.copy2(MODEL, d / MODEL.name)
    et = pd.read_csv(PRACA / "etykiety.csv")
    so = czytaj(PRACA / "3_wybor_cech" / "DATA_SORT.csv")
    assert len(so) == len(et)
    pierwszy = et.groupby("klasa").nr.transform("min") == et.nr
    demo = et[pierwszy].iloc[0]
    skr = kopia_skryptu(SKR_PROGN, d, {
        "imageFile = 'N.jpg'": f"imageFile = 'obserwacje/{demo.klasa}_{demo.nr:04d}.jpg'",
        "featureFile = 'N.csv'": f"featureFile = 'obserwacje/{demo.klasa}_{demo.nr:04d}.csv'",
        "modelName = '21_RELIEF_RF.sav'": f"modelName = '{MODEL.name}'",
        "labels = ['N', 'SK', 'MM', 'SCC']": f"labels = {ETYKIETY!r}"}, "prognozowanie")
    spec = importlib.util.spec_from_file_location("prognozowanie", skr)
    mod = importlib.util.module_from_spec(spec)
    cwd = os.getcwd()
    os.chdir(d)
    try:
        spec.loader.exec_module(mod)
        rys = WYNIKI / "prognozy"
        rys.mkdir(parents=True, exist_ok=True)
        wiersze = []
        for i, r in et.iterrows():
            ident = f"{r.klasa}_{r.nr:04d}"
            csv = Path("obserwacje") / f"{ident}.csv"
            so.iloc[[i]].to_csv(csv, sep=";", index=None, float_format="%g")
            obraz = r.plik_jpg
            if pierwszy[i]:
                obraz = str(Path("obserwacje") / f"{ident}.jpg")
                shutil.copy2(r.plik_jpg, obraz)
            mod.imageFile, mod.featureFile, mod.colorPalette = obraz, str(csv), []
            prob = mod.predict()
            mod.probabilityPlot(prob)
            if pierwszy[i]:
                f_obraz, f_pewn = [plt.figure(n) for n in plt.get_fignums()]
                f_obraz.savefig(rys / f"{ident}_diagnoza.png", dpi=150, bbox_inches="tight")
                f_pewn.savefig(rys / f"{ident}_pewnosc.png", dpi=150, bbox_inches="tight")
            plt.close("all")
            wiersze.append(dict(wiersz=r.wiersz_data_full, id=ident, klasa=int(r.klasa), etykieta=r.etykieta,
                                prognoza=ETYKIETY[int(np.argmax(prob))], prognoza_id=int(np.argmax(prob)),
                                **{f"p_{e}": float(p) for e, p in zip(ETYKIETY, prob)},
                                isic_id=r.isic_id, zrodlo=r.zrodlo, plik_kadru=r.plik_kadru))
    finally:
        os.chdir(cwd)
    pr = pd.DataFrame(wiersze)
    pb = model().predict_proba(so)
    roznica = float(np.abs(pb - pr[[f"p_{e}" for e in ETYKIETY]].to_numpy()).max())
    assert roznica < 1e-6, f"predict_proba całości ≠ wyniki pojedyncze (max różnica {roznica})"
    WYNIKI.mkdir(parents=True, exist_ok=True)
    pr.to_csv(WYNIKI / "predykcje.csv", index=False, encoding="utf-8")
    print(f"prognozy: {len(pr)}; zgodność z predict_proba całego DATA_SORT: max różnica {roznica:.2e}; "
          f"rysunki: {int(pierwszy.sum())} obrazów → {WYNIKI / 'prognozy'}")


def wilson(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    m = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return m - h, m + h


def ocen() -> None:
    from sklearn.metrics import (accuracy_score, balanced_accuracy_score, classification_report, cohen_kappa_score,
                                 confusion_matrix, precision_recall_fscore_support)
    pr = pd.read_csv(WYNIKI / "predykcje.csv")
    y, yp = pr.klasa.to_numpy(), pr.prognoza_id.to_numpy()
    et = list(range(5))
    acc = float(accuracy_score(y, yp))
    lo, hi = wilson(acc, len(y))
    p, r, f, s = precision_recall_fscore_support(y, yp, labels=et, zero_division=0)
    cm = confusion_matrix(y, yp, labels=et)
    mp, mr, mf, _ = precision_recall_fscore_support(y, yp, labels=et, average="macro", zero_division=0)
    w = dict(model=MODEL.name, liczba_cech=len(cechy_modelu()), obserwacje=len(y), accuracy=acc, accuracy_ci95=[lo, hi],
             macro_precision=float(mp), macro_recall=float(mr), macro_f1=float(mf),
             balanced_accuracy=float(balanced_accuracy_score(y, yp)), kappa=float(cohen_kappa_score(y, yp)),
             klasy={ETYKIETY[k]: dict(n=int(s[k]), precision=float(p[k]), recall=float(r[k]), f1=float(f[k]),
                                      prognoz=int((yp == k).sum())) for k in et},
             macierz_pomylek=cm.tolist(), etykiety=ETYKIETY)
    (WYNIKI / "metryki_nowe_obrazy.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    txt = (f"Model file: {MODEL.name} \nNumber of features: {w['liczba_cech']} \n"
           f"Data: nowe obrazy (etap 8), {len(y)} obserwacji\n\n"
           + classification_report(y, yp, labels=et, zero_division=0)
           + f"\nConfusion matrix (wiersze = klasa prawdziwa, kolumny = prognoza; {', '.join(ETYKIETY)}):\n"
           + "\n".join("  " + " ".join(f"{v:4d}" for v in row) for row in cm)
           + f"\n\nAccuracy: {acc:.4f} (95% CI Wilsona: {lo:.4f}–{hi:.4f})\n")
    (WYNIKI / "Evaluation_new_images.txt").write_text(txt, encoding="utf-8")
    print(txt)


def zrodla() -> None:
    from sklearn.model_selection import train_test_split
    milk = "MILK study team"
    df = czytaj(L4P / "DATA_FULL.csv")
    X_tr, _, _, _ = train_test_split(df.iloc[:, :-1], df.iloc[:, -1], test_size=0.3, random_state=100)
    lw = pd.read_csv(R / "NPZ_lab3" / "zbiory" / "A_mazda" / "legenda_wierszy.csv").sort_values("wiersz_data_full")
    lw = lw.reset_index(drop=True)
    assert len(lw) == len(df) and (lw.klasa.to_numpy() == df.iloc[:, -1].to_numpy()).all()
    la = pd.read_csv(LAB1 / "A_rozszerzony.csv", sep=None, engine="python").set_index("isic_id").atrybucja  # 2736 obrazów A
    tr = lw.loc[X_tr.index]                                   # wiersze uczące (indeks = pozycja w DATA_FULL)
    tr = tr.assign(milk=tr.isic_id.map(la).eq(milk))
    assert tr.isic_id.map(la).notna().all()
    pr = pd.read_csv(WYNIKI / "predykcje.csv")
    leg = pd.read_csv(KADRY / "legenda.csv").drop_duplicates("isic_id").set_index("isic_id").attribution
    pr = pr.assign(milk=pr.isic_id.map(leg).eq(milk), trafione=pr.klasa == pr.prognoza_id)
    w = {"uczenie": {}, "nowe": {}}
    for k in range(5):
        u, n = tr[tr.klasa == k], pr[pr.klasa == k]
        w["uczenie"][ETYKIETY[k]] = dict(n=len(u), milk=int(u.milk.sum()), udzial_milk=round(float(u.milk.mean()), 4))
        w["nowe"][ETYKIETY[k]] = dict(n=len(n), milk=int(n.milk.sum()), udzial_milk=round(float(n.milk.mean()), 4),
                                      czulosc_milk=round(float(n[n.milk].trafione.mean()), 4) if n.milk.any() else None,
                                      czulosc_inne=round(float(n[~n.milk].trafione.mean()), 4) if (~n.milk).any() else None,
                                      inne=int((~n.milk).sum()))
    w["uczenie_razem"] = dict(n=len(tr), milk=int(tr.milk.sum()))
    (WYNIKI / "zrodla_obrazow.json").write_text(json.dumps(w, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(w, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    QC.mkdir(parents=True, exist_ok=True)
    {"kontrola": kontrola, "dane": dane, "skaluj": skaluj, "wybierz": wybierz, "prognozuj": prognozuj,
     "ocen": ocen, "zrodla": zrodla}[sys.argv[1]]()
