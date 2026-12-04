# Klasyfikacja zmian skórnych na podstawie tekstury

Rozpoznajemy 5 typów zmian skórnych na obrazach dermoskopowych z archiwum ISIC. Obraz zamieniamy na cechy tekstury
(MaZda 4.6), wybieramy cechy sześcioma metodami selekcji i uczymy klasyfikatory w scikit-learn.

**Zespół:** Oleh Kropyva, Illia Lipsha
**Przedmiot:** Naukowy projekt zespołowy · prowadzący: dr hab. inż. Zbigniew Omiotek, prof. uczelni
**Uczelnia:** Politechnika Lubelska, Wydział Elektrotechniki i Informatyki · kierunek IZIwE, grupa IZIwE IP 2.3 · semestr zimowy 2026/2027

## Lab 1 – zbiór obrazów (19.10.2026)
5 klas: znamię barwnikowe, brodawka łojotokowa, czerniak, rak kolczystokomórkowy (SCC), rak podstawnokomórkowy (BCC) –
po 450 obrazów. Obrazy z ISIC Archive przeszły filtry jakości i kontrolę wizualną (odrzucone m.in. czarne ramki, włosy,
markery, linijki). Folder: `lab1_zbior_obrazow/`.

## Lab 2 – kadrowanie (26.10.2026)
Segmentacja czterema klasycznymi metodami, kwadratowy kadr (tryb Z: zmiana z marginesem, tryb T: kwadrat we wnętrzu
zmiany), konwersja do 8 bitów. Wynik: 1999 kadrów, współrzędne w `lab2_kadrowanie/legenda.csv`.

## Lab 3 – cechy tekstury (08.11.2026)
Kadry w BMP; MaZda 4.6 liczy 283 cechy tekstury na obraz (histogram, gradient, macierze współwystąpień, długości serii,
falki). Raporty połączone w `lab3_cechy_mazda/dane/data_full.csv` (1999 wierszy).

## Lab 4 – przygotowanie danych i selekcja cech (12.11.2026)
Podział 70/30 (random_state = 100): 1399 obrazów treningowych, 600 testowych; standaryzacja parametrami z treningu.
Po usunięciu cech stałych, prawie stałych, duplikatów i skorelowanych: 271 → 22 cechy. Rankingi 6 metod selekcji:
Fisher, ANOVA, ReliefF (filtry), SFS, SBS, RFE (wrappery).

## Lab 5 – trenowanie (18.11.2026)
6 klasyfikatorów (LDA, SVM, KNN, DT, MLP, RF) × 6 rankingów = 36 serii. W każdej serii N = 2…22 pierwszych cech rankingu,
GridSearchCV z 10-krotną walidacją krzyżową – razem 240 660 trenowań. Najlepsze modele i krzywe: `lab5_trenowanie/wyniki/`.

## Lab 6 – walidacja i ewaluacja (28.11.2026)
Najlepsze modele wszystkich metod selekcji miały w walidacji 0,45; przy remisie wygrywa model z mniejszą liczbą cech:
12_SBS_RF (las losowy, 12 cech). Ewaluacja raz, na zbiorze testowym (600 obrazów): dokładność
0,41; średnie makro: precyzja 0,42, czułość 0,41, F1 0,41.

## Rozszerzenie zbioru (grudzień 2026)
Na lab 1 mieliśmy po 450 obrazów na klasę – po filtrach jakości zabrakło dobrych obrazów SCC. Prowadzący prosił o 500–600,
więc w grudniu dobraliśmy obrazy według tych samych kryteriów: 550 na klasę, w SCC 536. Nowe obrazy
przechodzą etapy 2–3, a etapy 4–7 liczymy od nowa na całym zbiorze. Szczegóły: `rozszerzenie/README.md`.
