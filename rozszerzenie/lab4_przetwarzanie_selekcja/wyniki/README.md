# Wyniki laboratorium 4 – przetwarzanie wstępne danych i selekcja cech

Naukowy projekt zespołowy (dr hab. inż. Zbigniew Omiotek), zespół: Oleh Kropyva, Illia Lipsha, IZIwE IP 2.3.
Wygenerowano: 2026-12-04 05:39 (`src/07_zbuduj.py`).

## Pochodzenie danych
- `data_full.csv` z laboratorium 3 (cechy tekstury MaZda; 2417 obrazów, 306 kolumn cech + etykieta `F`), po czyszczeniu strukturalnym (`../dane/data_full.csv`): usunięto 35 kolumn (pomocnicza MaZda: 23, braki wartości: 12), zostało **271 cech**.
- Przetwarzanie wstępne i selekcja – skrypty prowadzącego (oryginały w `../materialy/`), uruchomione **bez zmian** w kopiach roboczych `../praca/` (kopie identyczne z oryginałami – `../DECYZJE.md`).

## `WYNIKI PRZETWARZANIA WSTĘPNEGO/`
Podział `train_test_split(test_size=0.3, random_state=100)` (70/30), następnie standaryzacja `StandardScaler` dopasowana **tylko** do zbioru treningowego (test przekształcony parametrami treningowymi – bez przecieku danych).

| Plik | Wiersze | Kolumny | Rozmiar [kB] |
|---|---|---|---|
| `DATA_TEST.csv` | 726 | 23 | 148,5 |
| `DATA_TRAIN.csv` | 1691 | 23 | 345,7 |
| `MEANS.csv` | 271 | 1 | 5,2 |
| `VARIANCES.csv` | 271 | 1 | 5,5 |

Skrypt prowadzącego po standaryzacji usuwa cechy: stałe (0), prawie stałe (0), zduplikowane (0) i skorelowane |r| > 0,9 (249) – z 271 zostaje **22 cechy**: `Mean`, `Variance`, `Skewness`, `Kurtosis`, `Perc.01%`, `S(1,0)AngScMom`, `S(1,0)Contrast`, `S(1,0)Correlat`, `S(1,0)InvDfMom`, `S(1,0)SumEntrp`, `S(0,1)Contrast`, `S(0,1)Correlat`, `Horzl_RLNonUni`, `Horzl_GLevNonU`, `Horzl_LngREmph`, `GrSkewness`, `GrKurtosis`, `Teta1`, `Teta2`, `Teta3`, `Teta4`, `WavEnLH_s-2`.

Pliki średnich i wariancji (jedna kolumna, bez nagłówka; kolejność cech jak w `../dane/data_full.csv`, wszystkie cechy przed usuwaniem) służą do standaryzacji **nowych** obrazów przed predykcją: `z = (x − średnia) / √wariancja`, następnie wybór kolumn w kolejności z `DATA_TRAIN.csv`.

## `WYNIKI SELEKCJI CECH/` (15 plików)
Kolumny każdej pary train/test uporządkowane od najważniejszej cechy (wg danej metody) do najmniej ważnej; ostatnia kolumna `F` – etykieta klasy. Wartości i kolejność wierszy – jak w plikach wejściowych selekcji.

| Metoda | Rodzina | Train | Test | Ranking | 5 najważniejszych cech |
|---|---|---|---|---|---|
| Fisher | filtr | `DATA_FISHER_TRAIN.csv` | `DATA_FISHER_TEST.csv` | – | S(0,1)Contrast, Mean, Horzl_RLNonUni, S(1,0)InvDfMom, Skewness |
| ANOVA | filtr | `DATA_ANOVA_TRAIN.csv` | `DATA_ANOVA_TEST.csv` | – | Variance, S(1,0)SumEntrp, Perc.01%, S(1,0)Correlat, S(0,1)Correlat |
| ReliefF | filtr | `DATA_RELIEF_TRAIN.csv` | `DATA_RELIEF_TEST.csv` | – | S(1,0)AngScMom, Teta1, Kurtosis, Mean, GrKurtosis |
| SFS | opakowująca | `DATA_SFS_TRAIN.csv` | `DATA_SFS_TEST.csv` | `RANKING_CECH_SFS.csv` | Horzl_RLNonUni, S(0,1)Correlat, S(1,0)InvDfMom, GrSkewness, S(1,0)AngScMom |
| SBS | opakowująca | `DATA_SBS_TRAIN.csv` | `DATA_SBS_TEST.csv` | `RANKING_CECH_SBS.csv` | Variance, Horzl_GLevNonU, Teta1, Mean, Teta4 |
| RFE | opakowująca | `DATA_RFE_TRAIN.csv` | `DATA_RFE_TEST.csv` | `RANKING_CECH_RFE.csv` | S(1,0)Correlat, GrKurtosis, GrSkewness, Variance, Horzl_RLNonUni |

## `WYNIKI SELEKCJI CECH - POPRAWIONE FILTRY/` (wariant dodatkowy)
Kontrola `05` wykazała, że kolejność cech Fishera i ReliefF w plikach skryptu prowadzącego nie odpowiada ocenom tych metod (skfeature-chappers `fisher_score` w trybie domyślnym `mode='rank'` + `np.argsort`; pakiet `ReliefF` porównujący wartości cech równością + `np.argsort(top_features)`). Oficjalne pliki w `WYNIKI SELEKCJI CECH/` pozostały **bez zmian**; tu – te same pary po minimalnej poprawce (`../poprawki/selekcja_Filter_poprawiony.py`, opis w `../DECYZJE.md`):

| Metoda | Train | Test | 5 najważniejszych cech |
|---|---|---|---|
| Fisher (popr.) | `DATA_FISHER_TRAIN.csv` | `DATA_FISHER_TEST.csv` | Variance, S(1,0)SumEntrp, Perc.01%, S(1,0)Correlat, S(0,1)Correlat |
| ReliefF (popr.) | `DATA_RELIEF_TRAIN.csv` | `DATA_RELIEF_TEST.csv` | Mean, Skewness, Teta4, Teta3, Teta1 |

## Legendy wierszy
- `legenda_train.csv`, `legenda_test.csv` – wiersz pliku train/test → wiersz `data_full.csv` → obraz (`klasaK/N.bmp` z lab 3, ISIC ID, pacjent). Pliki wyników mają ten sam porządek wierszy.

## Użycie w lab 5 (k najlepszych cech)
```python
import pandas as pd
tr = pd.read_csv('WYNIKI SELEKCJI CECH/DATA_ANOVA_TRAIN.csv', sep=';')
te = pd.read_csv('WYNIKI SELEKCJI CECH/DATA_ANOVA_TEST.csv', sep=';')
k = 10                                   # 2, 3, 4, … – rosnąca liczba cech
X_tr, y_tr = tr.iloc[:, :k], tr['F']
X_te, y_te = te.iloc[:, :k], te['F']
```

## Kontrola
- przetwarzanie wstępne (`04`): OK – odtworzenie train_test_split(test_size=0.3, random_state=100, bez stratyfikacji)
- selekcja (`05`): OK – komplet plików, wartości bez zmian, rankingi zgodne z niezależnie policzonymi ocenami: ANOVA, Fisher (popr.), ReliefF (popr.); znana rozbieżność oficjalnych plików (opis wyżej, wariant poprawiony): Fisher (Spearman 0,247), ReliefF (Spearman -0,073); przeliczenie kontrolne SFS/SBS/RFE – zgodne
