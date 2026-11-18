# Wyniki laboratorium 5 – trenowanie modeli klasyfikacyjnych (walidacja)

Naukowy projekt zespołowy, Politechnika Lubelska – Oleh Kropyva, Illia Lipsha (IZIwE IP 2.3); prowadzący: dr hab. inż. Zbigniew Omiotek.

## Zawartość

| Ścieżka | Co zawiera |
|---|---|
| `WYNIKI UCZENIA MODELI/<NN Metoda>/<Klasyfikator>/` | 36 serii (6 metod selekcji × 6 klasyfikatorów): modele `MODEL_<N>_<METODA>_<KLASYFIKATOR>.sav` dla N = 2…22 i plik `UCZENIE_<METODA>_<KLASYFIKATOR>.csv` (N – liczba cech, ACC – średnia dokładność walidacji krzyżowej, hiperparametry) – wynik skryptu prowadzącego `uczenieModeli.py` |
| `NAJLEPSZE MODELE/` | 36 modeli: najlepszy model każdej serii (metoda selekcji × klasyfikator) – wiersze tabel wyników – do ewaluacji na zbiorze testowym |
| `najlepsze_modele.csv` | najlepszy model każdej z 36 serii (separator `;`), kolumny `najlepszy_dla_metody`, `najlepszy_ogolnie` |
| `WYKRESY UCZENIA/WYKRES_<METODA>.png` | wykresy skryptu prowadzącego `wykresUczenia.py` |
| `Wyniki uczenia modeli – Kropyva, Lipsha.docx` | dokument wyników: 6 stron (wykres + tabela, najlepszy model wyróżniony) + zestawienie |

## Reguła wyboru

W serii: największa dokładność ACC (wartość z pliku UCZENIE); przy równej dokładności – mniejsza liczba cech. Dla metody selekcji: ta sama reguła wśród 6 najlepszych modeli serii; przy remisie ACC i liczby cech – wszystkie.

## Najlepsze modele metod selekcji

| Metoda selekcji | Model | Klasyfikator | ACC | N | Hiperparametry |
|---|---|---|---|---|---|
| Fisher | MODEL_22_FISHER_SVM | SVM | 0,4500 | 22 | C = 10.0; gamma = scale; kernel = rbf |
| ANOVA | MODEL_18_ANOVA_RF | RF | 0,4500 | 18 | max_depth = 10; n_estimators = 50 |
| ReliefF | MODEL_13_RELIEF_RF | RF | 0,4500 | 13 | max_depth = 8; n_estimators = 100 |
| SFS | MODEL_20_SFS_RF | RF | 0,4500 | 20 | max_depth = 8; n_estimators = 100 |
| SBS | **MODEL_12_SBS_RF** | RF | 0,4500 | 12 | max_depth = 7; n_estimators = 100 |
| RFE | MODEL_18_RFE_MLP | MLP | 0,4500 | 18 | activation = relu; alpha = 0.001; hidden_layer_sizes = (6,); max_iter = 1000; solver = lbfgs |

## Wczytanie modelu

Modele zapisano biblioteką scikit-learn 1.9.1 (Python 3.13.14); wczytywać tą samą wersją:

```python
import pickle, pandas as pd
model = pickle.load(open('NAJLEPSZE MODELE/MODEL_<N>_<METODA>_<KLASYFIKATOR>.sav', 'rb'))
X = pd.read_csv('DATA_<METODA>_TEST.csv', sep=';').iloc[:, :N]   # pierwsze N cech rankingu metody
pred = model.predict(X)
```

Zbiór testowy nie był używany w tym laboratorium (ewaluacja – następne zajęcia).
