"""R7 – dokładna 10-krotna walidacja krzyżowa (3 miejsca) najlepszego modelu każdej z 6 metod selekcji (ZADANIE p. 6.7).

Dla wiersza `najlepszy_dla_metody` z <lab5>/wyniki/najlepsze_modele.csv: .sav (cały Pipeline = gs.best_estimator_) → clone;
X = pierwsze N kolumn <lab5>/dane/DATA_<METODA>_TRAIN.csv (kolejność = ranking), y = F;
cross_val_score(klon, X, y, cv=10, scoring="accuracy") – te same foldy co GridSearchCV(cv=10) w skrypcie prowadzącego
(StratifiedKFold bez tasowania). Średnia zaokrąglona do 0,01 musi być równa ACC z pliku (modele deterministyczne, random_state 777).

  python cv_dokladnie.py <katalog lab 5> <plik wyjściowy .csv>
Uruchamiać interpreterem z tymi samymi wersjami co lab 5 (scikit-learn 1.9.1, pandas 2.3.3) – np. .venv kopii lab 6.
"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import cross_val_score


def main(lab5, wyj):
    lab5, wyj = Path(lab5), Path(wyj)
    naj = pd.read_csv(lab5 / "wyniki" / "najlepsze_modele.csv", sep=";")
    naj = naj[naj.najlepszy_dla_metody.astype(str) == "True"]
    # pełny remis w metodzie (ta sama ACC i N) – liczone wszystkie wyróżnione modele, jak w 06_najlepsze.py
    assert naj.metoda_selekcji.nunique() == 6 and len(naj) >= 6, naj[["metoda_selekcji", "model"]]
    wiersze = []
    for r in naj.itertuples():
        with open(lab5 / r.sciezka, "rb") as f:
            model = pickle.load(f)
        df = pd.read_csv(lab5 / "dane" / f"DATA_{r.metoda_selekcji}_TRAIN.csv", sep=";", decimal=".")
        X, y = df.iloc[:, 0:int(r.N)], df.iloc[:, -1]
        assert df.columns[-1] == "F"
        s = cross_val_score(clone(model), X, y, cv=10, scoring="accuracy")
        sr, sd = float(np.mean(s)), float(np.std(s, ddof=0))
        zgodne = round(sr, 2) == round(float(r.ACC), 2)
        wiersze.append(dict(model=r.model.removeprefix("MODEL_"), metoda=r.metoda_selekcji, N=int(r.N),
                            acc_skrypt_prowadzacego=f"{float(r.ACC):.2f}", acc_srednia=f"{sr:.3f}", acc_std=f"{sd:.3f}",
                            zgodne_z_ACC=zgodne))
        print(r.model, r.N, r.ACC, f"{sr:.4f} ± {sd:.4f}", "OK" if zgodne else "ROZBIEŻNOŚĆ", flush=True)
    out = pd.DataFrame(wiersze)
    wyj.parent.mkdir(parents=True, exist_ok=True)
    out.drop(columns="zgodne_z_ACC").to_csv(wyj, sep=";", index=False, encoding="utf-8")
    print(out.to_string(index=False))
    assert out.zgodne_z_ACC.all(), "średnia po zaokrągleniu różni się od ACC z pliku – sprawdzić cechy, kolejność, dane"


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
