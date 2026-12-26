# Lab 7: predykcja nowych obrazów (etap 8)

Lab 8 prowadzącego „Prognozowanie przynależności do klasy”. Wybrany model `MODEL_17_SBS_MLP.sav` (lab 6) rozpoznaje obrazy,
których nie widział. Skrypt prowadzącego `prognozowanie.py` dostaje obraz, plik CSV z cechami i model, a zwraca diagnozę
i pewność dla każdej klasy.

## Nowe obrazy

- **Źródło:** wariant B1 z lab 1 (obrazy z par: dermoskopia i zdjęcie kliniczne; nie przechodził lab 3-6) i dobór z ISIC Archive
  tymi samymi kryteriami co w lab 1, do 100 obrazów na klasę. Ranking i stan każdego kandydata: `qc/p8_dobor_kandydaci.csv`.
- **Bez przecieku:** żadnej znanej wspólnej zmiany ani pacjenta ze zbiorem A (uczącym i testowym); najmniejsza odległość pHash
  od obrazów zbioru A: `qc/p8_phash_487.json` (próg 6).
- **Weryfikacja wzrokowa:** kadry doboru według rubryki lab 2 (arkusze, `qc/weryfikacja_kadrow.csv`), kandydaci rezerwowi
  także według rubryki lab 1 (`qc/p8_weryfikacja_lab1.csv`); surowe oceny czterech oceniających: `qc/p8_weryfikacja_oceniajacy_*.txt`.
- **Liczność:** `qc/p8_kadry.json`: 100 obrazów w każdej klasie, w SCC tyle, ile było (więcej obrazów spełniających kryteria
  nie było). Licencje i atrybucje obrazów: `dane/legenda.csv` (kolumny `copyright_license`, `attribution`).

## Łańcuch

Kadr (kopia lab 2) → BMP i MaZda (kopia lab 3; opcje jak w zbiorze A: `qc/p8_mazda_test_opcje.txt`) → 271 cech lab 4 →
standaryzacja średnimi i wariancjami z lab 4 (`skalowanie_cech.py`) → 17 cech modelu (`cechy_istotne.py`) → `prognozowanie.py`.
Łańcuch sprawdzony na wierszach uczących lab 4: wynik równy `DATA_TRAIN.csv` i `DATA_SBS_TRAIN.csv`, prognozy identyczne
(`qc/p8_kontrola_lancucha.json`). Zbiór testowy lab 4 nie był tu używany.

**Odstępstwo: ekstrakcja cech.** Skrypt ekstrakcji prowadzącego bierze nagłówek z pierwszego raportu MaZdy i łączy wiersze
po pozycji. Tu pierwszy raport ma mniej skal falkowych niż część pozostałych (liczba skal zależy od wielkości kadru), więc skrypt
kończy się błędem parsera. Cechy pochodzą z ekstrakcji kontrolnej po nazwach cech (`05_dane.py kontrolny` z lab 3), która dla
zbioru rozszerzonego dała to samo co skrypt prowadzącego
([`porownanie_A.json`](../rozszerzenie/lab3_cechy_mazda/qc/porownanie_A.json)); wartości zapisane z precyzją `%g` jak u prowadzącego.
Cechy modelu nie korzystają z dodatkowych skal falkowych.

## Pliki

| Folder | Zawartość |
|---|---|
| `src/` | `p8_00_zrodla.py` (porównanie źródeł), `p8_01_dobor.py` (baza B1 i dobór), `p8_02_kadry.py` (wejście dla kopii lab 2, zbiór kadrów), `p8_04_lab8.py` (łańcuch lab 8 prowadzącego, miary, źródła); `zmiany_w_kopiach/`: zmiany w modułach kopii lab 2 i lab 3 (zbiór P8) |
| `qc/` | kontrole i decyzje: dobór, kadry, weryfikacja wzrokowa, opcje MaZdy, raporty `.par`, łańcuch, pHash |
| `dane/` | `legenda.csv` (kadr → obraz ISIC, źródło, licencja), `data_full_kontrolny_P8.csv` (cechy MaZdy) |
| `wyniki/` | `predykcje.csv` (klasa, prognoza, pewności), `metryki_nowe_obrazy.json`, `Evaluation_new_images.txt`, `zrodla_obrazow.json` |

Nie ma tu skryptów ani materiałów prowadzącego, obrazów, kadrów, plików BMP ani raportów `.par`.

## Wyniki

Raport: [`wyniki/Evaluation_new_images.txt`](wyniki/Evaluation_new_images.txt). Porównanie ze zbiorem testowym: [`docs/PRZEBIEG.md`](../docs/PRZEBIEG.md),
sekcja „Predykcja nowych obrazów (lab 7)”.
