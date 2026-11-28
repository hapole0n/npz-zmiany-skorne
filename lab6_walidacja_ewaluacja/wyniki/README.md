# Wyniki laboratorium 6 – podsumowanie walidacji i ewaluacja modelu

Naukowy projekt zespołowy, Politechnika Lubelska – Oleh Kropyva, Illia Lipsha (IZIwE IP 2.3); prowadzący: dr hab. inż. Zbigniew Omiotek. U prowadzącego: „Lab07 – Zmiany skórne – ewaluacja modeli”.

Układ folderów jak w materiałach prowadzącego.

## Zawartość

| Ścieżka | Co zawiera |
|---|---|
| `WYNIKI WALIDACJI/WYKRES_WALIDACJI.png` | wykres skryptu prowadzącego `wykresyWalidacji.py`: najlepsze modele 6 metod selekcji i ich dokładność walidacji [%] |
| `WYNIKI WALIDACJI/<MODEL>.sav` | najlepszy model wg walidacji (MODEL_12_SBS_RF) – kopia z lab 5 (bajt w bajt) |
| `WYNIKI WALIDACJI/Wyniki walidacji – Kropyva, Lipsha.docx` | dokument „Wyniki walidacji” (układ prowadzącego) |
| `WYNIKI WALIDACJI/najlepsze_modele_metod.csv` | najlepsze modele metod: ACC, liczba cech, hiperparametry |
| `WYNIKI EWALUACJI/Evaluation_results.txt` | wydruk skryptu prowadzącego `ewaluacjaModeli.py`: raport klasyfikacji na zbiorze testowym (+ uwaga o agregacji) |
| `WYNIKI EWALUACJI/<MODEL>.png` | macierz pomyłek (rysunek skryptu prowadzącego) |
| `WYNIKI EWALUACJI/Wyniki ewaluacji – Kropyva, Lipsha.docx` | dokument „Wyniki ewaluacji”: tabela metryk i macierz pomyłek |
| `WYNIKI EWALUACJI/metryki_ewaluacji.csv` | dokładność, precyzja, czułość, F1 |
| `ZBIORY TESTOWE/` | zbiory testowe użyte w ewaluacji (kopie z lab 5 = lab 4) |
| `model_docelowy.json` | model docelowy: plik, cechy (kolejność), klasy, metryki, wersje – do lab 7 |

## Walidacja (lab 5, walidacja krzyżowa na zbiorze treningowym)

| Metoda selekcji | Model | Klasyfikator | ACC | N |
|---|---|---|---|---|
| Fisher | MODEL_22_FISHER_SVM | SVM | 0,45 | 22 |
| ANOVA | MODEL_18_ANOVA_RF | RF | 0,45 | 18 |
| ReliefF | MODEL_13_RELIEF_RF | RF | 0,45 | 13 |
| SFS | MODEL_20_SFS_RF | RF | 0,45 | 20 |
| SBS | **MODEL_12_SBS_RF** | RF | 0,45 | 12 |
| RFE | MODEL_18_RFE_MLP | MLP | 0,45 | 18 |

Reguła: max ACC (wartość z pliku UCZENIE, 2 miejsca); remis → mniejsza liczba cech; remis ACC i N → wszystkie. Do ewaluacji: MODEL_12_SBS_RF.

## Ewaluacja (zbiór testowy – jeden raz)

| Model | Dokładność | Precyzja | Czułość | F1 |
|---|---|---|---|---|
| 12_SBS_RF | 0,41 | 0,42 | 0,41 | 0,41 |

Agregacja: macro (różnica udziałów 7,3 p.p. < 10 p.p.). Model docelowy: **MODEL_12_SBS_RF**.
Kontrola niezależna (przeliczenie scikit-learn = wydruk skryptu prowadzącego): ZGODNE.

## Wczytanie modelu docelowego

scikit-learn 1.9.1 (tą wersją zapisano modele w lab 5):

```python
import pickle, pandas as pd
model = pickle.load(open('WYNIKI WALIDACJI/MODEL_12_SBS_RF.sav', 'rb'))
X = pd.read_csv('ZBIORY TESTOWE/DATA_SBS_TEST.csv', sep=';').iloc[:, :12]   # pierwsze 12 cech rankingu SBS
klasy = model.predict(X)   # 0 znamię (N), 1 brodawka łojotokowa (SK), 2 czerniak (MM), 3 SCC, 4 BCC
```
