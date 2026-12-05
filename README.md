<a id="readme-top"></a>

<div align="center">

[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-lightgrey?style=for-the-badge)](LICENSE)
![Politechnika Lubelska 2026](https://img.shields.io/badge/Politechnika_Lubelska-2026-1C2F7A?style=for-the-badge)
![Przedmiot: Naukowy projekt zespołowy](https://img.shields.io/badge/przedmiot-Naukowy_projekt_zespo%C5%82owy-2F6F6F?style=for-the-badge)
[![Dane: ISIC Archive](https://img.shields.io/badge/dane-ISIC_Archive-444444?style=for-the-badge)](https://www.isic-archive.com/)
[![Zespół: Kropyva · Lipsha](https://img.shields.io/badge/zesp%C3%B3%C5%82-Kropyva_%C2%B7_Lipsha-8A2B0E?style=for-the-badge)](#kontakt)

</div>

<br />
<div align="center">
  <img src="docs/readme/banner.png" alt="NPZ — Klasyfikacja zmian skórnych na podstawie tekstury" width="860">

  <h1 align="center">Klasyfikacja zmian skórnych na podstawie tekstury</h1>

  <p align="center">
    <strong>Rozpoznajemy 5 typów zmian skórnych na obrazach dermoskopowych z ISIC Archive: cechy tekstury liczy MaZda,
    klasyfikatory uczymy w scikit-learn. Od wyboru obrazów do oceny na zbiorze testowym — laboratorium po laboratorium.</strong>
    <br />
    <br />
    <a href="prezentacja/NPZ_IZIwE_IP_2.3_Kropyva_Lipsha_Poniedzialek_10.00.pdf"><strong>Zobacz prezentację (PDF, 14 slajdów) »</strong></a>
    <br />
    <br />
    <a href="#wyniki">Wyniki</a>
    &nbsp;|&nbsp;
    <a href="rozszerzenie/README.md">Rozszerzenie zbioru</a>
    &nbsp;|&nbsp;
    <a href="#dokumentacja">Sprawozdania</a>
    &nbsp;|&nbsp;
    <a href="docs/przyklady/ATRYBUCJE.md">Przykładowe obrazy</a>
  </p>
</div>

<details>
  <summary><strong>Spis treści</strong></summary>
  <ol>
    <li><a href="#szybki-start">Szybki start</a></li>
    <li>
      <a href="#opis-projektu">Opis projektu</a>
      <ul>
        <li><a href="#etapy">Etapy</a></li>
        <li><a href="#zbudowano-z">Zbudowano z</a></li>
      </ul>
    </li>
    <li><a href="#zalozenia-projektu">Założenia projektu</a></li>
    <li>
      <a href="#dane-i-metody">Dane i metody</a>
      <ul>
        <li><a href="#klasy">Klasy i liczba obrazów</a></li>
        <li><a href="#cechy">Cechy tekstury</a></li>
        <li><a href="#selekcja">Selekcja cech</a></li>
        <li><a href="#trenowanie">Trenowanie</a></li>
        <li><a href="#wybor-modelu">Wybór modelu</a></li>
      </ul>
    </li>
    <li>
      <a href="#wyniki">Wyniki</a>
      <ul>
        <li><a href="#wyniki-testu">Wynik na zbiorze testowym</a></li>
        <li><a href="#predykcja">Predykcja nowych obrazów</a></li>
        <li><a href="#porownanie">450 → 550 obrazów na klasę</a></li>
        <li><a href="#przyklady">Przykłady (rysunki i wydruk)</a></li>
      </ul>
    </li>
    <li><a href="#struktura">Przebieg danych i struktura repozytorium</a></li>
    <li><a href="#instalacja">Instalacja i odtworzenie</a></li>
    <li><a href="#rzetelnosc">Rzetelność wyników</a></li>
    <li><a href="#ograniczenia">Ograniczenia i znane braki</a></li>
    <li><a href="#mapa-drogowa">Mapa drogowa</a></li>
    <li><a href="#licencje">Licencje</a></li>
    <li><a href="#zasoby">Wykorzystane zasoby</a></li>
    <li><a href="#dokumentacja">Dokumentacja</a></li>
    <li><a href="#historia">Historia</a></li>
    <li><a href="#kontakt">Kontakt</a></li>
  </ol>
</details>

### Szybki start

```bash
git clone https://github.com/hapole0n/npz-zmiany-skorne.git
cd npz-zmiany-skorne/prezentacja
tectonic prezentacja.tex
```

Powstaje `prezentacja.pdf` — te same 14 slajdów co w gotowym [PDF](prezentacja/NPZ_IZIwE_IP_2.3_Kropyva_Lipsha_Poniedzialek_10.00.pdf); czcionki są w `prezentacja/fonts/`,
silnik: [Tectonic](https://tectonic-typesetting.github.io/) (XeTeX). Wyniki bez uruchamiania czegokolwiek:
[`Evaluation_results.txt`](rozszerzenie/lab6_walidacja_ewaluacja/wyniki/WYNIKI%20EWALUACJI/Evaluation_results.txt).
Odtworzenie laboratoriów: rozdział [Instalacja i odtworzenie](#instalacja).

<a id="opis-projektu"></a>

## Opis projektu — jaki problem rozwiązuje i w jaki sposób

![Plan projektu: 8 etapów, 7 laboratoriów (slajd 02 prezentacji)](docs/readme/slajd_02.png)

**Problem.** Pięć typów zmian skórnych — dwa łagodne i trzy złośliwe — na obrazach dermoskopowych wygląda podobnie.
Najważniejsze jest odróżnienie czerniaka od znamienia. Sprawdzamy, ile da się rozpoznać z samej tekstury obrazu.

**Rozwiązanie.** Obraz zamieniamy na cechy tekstury (MaZda 4.6), wybieramy cechy sześcioma metodami selekcji i uczymy
klasyfikatory w scikit-learn. Dane przechodzą 8 etapów w 7 laboratoriach; model wybiera reguła prowadzącego, zbiór testowy
oceniamy raz, a na końcu model rozpoznaje nowe obrazy skryptem prowadzącego.

### Etapy

| # | Etap | Lab | Data | Folder |
|---|---|---|---|---|
| 1 | Akwizycja obrazów: dobór z ISIC Archive, filtry jakości, kontrola wizualna | lab&nbsp;1 | 19.10.2026 | [`lab1_zbior_obrazow/`](lab1_zbior_obrazow) |
| 2 | Przetwarzanie obrazów: segmentacja, kwadratowy kadr, konwersja do 8 bitów | lab&nbsp;2 | 26.10.2026 | [`lab2_kadrowanie/`](lab2_kadrowanie) |
| 3 | Ekstrakcja cech tekstury (MaZda 4.6) | lab&nbsp;3 | 08.11.2026 | [`lab3_cechy_mazda/`](lab3_cechy_mazda) |
| 4 | Przygotowanie danych: podział 70/30, standaryzacja, usuwanie cech | lab&nbsp;4 | 12.11.2026 | [`lab4_przetwarzanie_selekcja/`](lab4_przetwarzanie_selekcja) |
| 5 | Selekcja cech: rankingi 6 metod | lab&nbsp;4 | 12.11.2026 | [`lab4_przetwarzanie_selekcja/`](lab4_przetwarzanie_selekcja) |
| 6 | Trenowanie i walidacja: 36 serii modeli, GridSearchCV | lab&nbsp;5 | 18.11.2026 | [`lab5_trenowanie/`](lab5_trenowanie) |
| 7 | Wybór modelu i ewaluacja na zbiorze testowym | lab&nbsp;6 | 28.11.2026 | [`lab6_walidacja_ewaluacja/`](lab6_walidacja_ewaluacja) |
| 8 | Predykcja nowych obrazów: skrypt prowadzącego `prognozowanie.py` (obraz + CSV cech + model) | lab&nbsp;7 | 05.12.2026 | [`lab7_predykcja/`](lab7_predykcja) |

**Rozszerzenie (grudzień 2026).** Na lab 1 było po 450 obrazów na klasę — po filtrach jakości zabrakło dobrych obrazów
SCC, a prowadzący prosił o 500–600. W grudniu zbiór rozszerzyliśmy tym samym doborem do 550 obrazów na klasę
(SCC: 536 — więcej dobrych obrazów nie było). Nowe obrazy przeszły etapy 2–3, a etapy 4–7 policzyliśmy od nowa na całym
zbiorze ([`rozszerzenie/`](rozszerzenie/README.md)).

- **Zespół:** Oleh Kropyva, Illia Lipsha
- **Przedmiot:** Naukowy projekt zespołowy · prowadzący: dr hab. inż. Zbigniew Omiotek, prof. uczelni
- **Uczelnia:** Politechnika Lubelska, Wydział Elektrotechniki i Informatyki · kierunek IZIwE, grupa IZIwE IP 2.3 · semestr zimowy 2026/2027

To projekt dydaktyczny: dokładność 0,43 to ponad dwa razy więcej niż losowo (0,20), ale za mało do zastosowań klinicznych.

### Zbudowano z

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white)](https://numpy.org/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?style=for-the-badge&logo=scipy&logoColor=white)](https://scipy.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)
[![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C?style=for-the-badge)](https://matplotlib.org/)
![MaZda 4.6](https://img.shields.io/badge/MaZda_4.6-6E6E6E?style=for-the-badge)
[![ReportLab](https://img.shields.io/badge/ReportLab-2A2A2A?style=for-the-badge)](https://www.reportlab.com/)
[![LaTeX Beamer](https://img.shields.io/badge/LaTeX_Beamer-008080?style=for-the-badge&logo=latex&logoColor=white)](https://ctan.org/pkg/beamer)
[![Tectonic](https://img.shields.io/badge/Tectonic-1C2F7A?style=for-the-badge)](https://tectonic-typesetting.github.io/)

Selekcja cech (lab 4): mlxtend, ReliefF, skfeature-chappers; sprawozdania: ReportLab i PyMuPDF. Dokładne wersje:
`src/requirements*.txt` w każdym laboratorium.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

<a id="zalozenia-projektu"></a>

## Założenia projektu

- **Tylko obrazy z ISIC Archive** na licencjach CC-0, CC-BY lub CC-BY-NC; licencja i atrybucja każdego obrazu są w listach obrazów.
- **Stare obrazy i kadry bez zmian.** Rozszerzenie dobiera nowe obrazy tymi samymi kryteriami; lab 4–6 liczymy od nowa na całym zbiorze,
  tymi samymi skryptami i wersjami bibliotek (scikit-learn 1.9.1).
- **Podział 70/30** (`random_state = 100`, bez stratyfikacji) i standaryzacja parametrami ze zbioru treningowego.
- **Model wybiera reguła prowadzącego:** najwyższa dokładność w 10-krotnej walidacji krzyżowej na zbiorze treningowym; przy remisie
  wygrywa model z mniejszą liczbą cech.
- **Zbiór testowy oceniamy raz** — tylko dla wybranego modelu.
- **Skrypty prowadzącego nie są publikowane** — wydawane są na zajęciach, nasz kod je uruchamia.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Dane i metody

<a id="klasy"></a>

### Klasy i liczba obrazów

<table>
  <tr>
    <td width="20%" valign="top" align="center"><img src="docs/przyklady/0_ISIC_0012058.jpg" alt="Znamię barwnikowe" width="140"><br /><sub><b>0</b> · Znamię</sub></td>
    <td width="20%" valign="top" align="center"><img src="docs/przyklady/1_ISIC_0012193.jpg" alt="Brodawka łojotokowa" width="140"><br /><sub><b>1</b> · Brodawka</sub></td>
    <td width="20%" valign="top" align="center"><img src="docs/przyklady/2_ISIC_0015116.jpg" alt="Czerniak złośliwy" width="140"><br /><sub><b>2</b> · Czerniak</sub></td>
    <td width="20%" valign="top" align="center"><img src="docs/przyklady/3_ISIC_2844135.jpg" alt="Rak kolczystokomórkowy (SCC)" width="140"><br /><sub><b>3</b> · SCC</sub></td>
    <td width="20%" valign="top" align="center"><img src="docs/przyklady/4_ISIC_0014670.jpg" alt="Rak podstawnokomórkowy (BCC)" width="140"><br /><sub><b>4</b> · BCC</sub></td>
  </tr>
</table>

| Kod | Klasa | Typ | Obrazy: lab 1 → grudzień | Kadry: lab 2 → grudzień | Zbiór testowy |
|---|---|---|---|---|---|
| 0 | Znamię barwnikowe | łagodna | 450 → 550 | 449 → 542 | 179 |
| 1 | Brodawka łojotokowa | łagodna | 450 → 550 | 414 → 498 | 150 |
| 2 | Czerniak złośliwy | złośliwa | 450 → 550 | 433 → 532 | 156 |
| 3 | Rak kolczystokomórkowy (SCC) | złośliwa | 450 → 536 | 341 → 415 | 111 |
| 4 | Rak podstawnokomórkowy (BCC) | złośliwa | 450 → 550 | 362 → 430 | 130 |
|  | **Razem** |  | 2250 → 2736 | 1999 → 2417 | 726 |

Kolumna „Kadry”: obrazy, z których w lab 2 powstał poprawny kadr. Czerniaki in situ: 30% czerniaków
(165 z 550). Obrazy w tabeli i licencje:
[`A_rozszerzony.csv`](rozszerzenie/lab1_zbior_obrazow/A_rozszerzony.csv); przykłady powyżej:
[`docs/przyklady/ATRYBUCJE.md`](docs/przyklady/ATRYBUCJE.md).

<a id="cechy"></a>

### Cechy tekstury

MaZda 4.6 liczy dla każdego kadru (BMP, 8 bitów) 283 cechy tekstury. Na wejściu lab 4 jest 271 cech:
macierze współwystąpień (COM) 220, długości serii (RLM) 20, falkowe 12, histogram 9, gradient 5, model autoregresyjny (AR) 5. Usuwanie cech krok po kroku:

| Krok | Cech |
|---|---|
| Kolumny cech w `data_full.csv` (lab 3) | 306 |
| − kolumny pomocnicze MaZdy | 23 |
| − cechy z brakami wartości | 12 |
| = wejście lab 4 | 271 |
| − stałe / prawie stałe / duplikaty | 0 / 0 / 0 |
| − silnie skorelowane (próg 0,9) | 249 |
| **= cechy końcowe** | **22** |

Źródło: `rozszerzenie/lab4_przetwarzanie_selekcja/sprawozdanie/dane.json`.

<a id="selekcja"></a>

### Selekcja cech

| Rodzaj | Metody | Czas selekcji |
|---|---|---|
| filtry | Fisher, ANOVA, ReliefF | 4 s |
| wrappery | SFS, SBS, RFE | 3,3 min |

Każda metoda układa 22 cechy w ranking; w lab 5 bierzemy N pierwszych. Pierwsze 10 cech różnych rankingów
pokrywa się w 4–7 cechach.

### Trenowanie

6 klasyfikatorów (LDA, SVM, KNN, DT, MLP, RF) × 6 rankingów = 36 serii. W każdej serii modele dla N = 2…22
pierwszych cech rankingu; hiperparametry dobiera GridSearchCV z 10-krotną walidacją krzyżową na zbiorze treningowym.
Razem 240 660 trenowań, 8,6 h.

<a id="wybor-modelu"></a>

### Wybór modelu

Najlepszy model każdej metody selekcji (walidacja na zbiorze treningowym, 1691 obrazów; w ReliefF dwa modele
mają tę samą dokładność i liczbę cech):

| Model | Metoda | Klasyfikator | N | Dokładność (skrypt prowadzącego) | Dokładnie: średnia ± odch. std |
|---|---|---|---|---|---|
| 8_FISHER_MLP | Fisher | MLP | 8 | 0,44 | 0,437 ± 0,026 |
| 14_ANOVA_SVM | ANOVA | SVM | 14 | 0,44 | 0,435 ± 0,028 |
| 12_RELIEF_SVM | ReliefF | SVM | 12 | 0,44 | 0,436 ± 0,036 |
| 12_RELIEF_RF | ReliefF | RF | 12 | 0,44 | 0,436 ± 0,018 |
| 8_SFS_MLP | SFS | MLP | 8 | 0,44 | 0,438 ± 0,042 |
| **17_SBS_MLP** | SBS | MLP | 17 | **0,45** | **0,445 ± 0,026** |
| 22_RFE_SVM | RFE | SVM | 22 | 0,44 | 0,437 ± 0,034 |

Wygrywa najwyższa dokładność: **17_SBS_MLP** — sieć neuronowa MLP, 17 cech z rankingu SBS;
hiperparametry (GridSearchCV): `activation = relu; alpha = 1.0; hidden_layer_sizes = (10,); max_iter = 1000; solver = lbfgs`. Dokładne przeliczenie (3 miejsca):
[`cv_dokladnie.csv`](rozszerzenie/lab6_walidacja_ewaluacja/wyniki/cv_dokladnie.csv).
W lab 1–6 (450 obrazów na klasę) najlepsze modele wszystkich metod miały w walidacji 0,45; przy remisie wygrał model
z mniejszą liczbą cech:
12_SBS_RF (las losowy).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Wyniki

<a id="wyniki-testu"></a>

### Wynik na zbiorze testowym

Model **17_SBS_MLP**, zbiór testowy 726 obrazów, użyty raz
([`Evaluation_results.txt`](rozszerzenie/lab6_walidacja_ewaluacja/wyniki/WYNIKI%20EWALUACJI/Evaluation_results.txt)):

| Miara | Wartość |
|---|---|
| Dokładność | **0,43** (43,1%) |
| 95% przedział ufności dokładności | 39,6–46,7% |
| Makro: precyzja / czułość / F1 | 0,43 / 0,42 / 0,42 |
| Poziom losowy (5 klas) | 0,20 |
| Najliczniejsza klasa w zbiorze testowym | 24,7% |

| Kod | Klasa | Precyzja | Czułość | F1 | Obrazów |
|---|---|---|---|---|---|
| 0 | Znamię barwnikowe | 0,53 | 0,51 | 0,52 | 179 |
| 1 | Brodawka łojotokowa | 0,41 | 0,41 | 0,41 | 150 |
| 2 | Czerniak złośliwy | 0,40 | 0,46 | 0,43 | 156 |
| 3 | Rak kolczystokomórkowy (SCC) | 0,40 | 0,42 | 0,41 | 111 |
| 4 | Rak podstawnokomórkowy (BCC) | 0,39 | 0,33 | 0,36 | 130 |

**Macierz pomyłek** (wiersz: klasa prawdziwa, kolumna: przewidziana):

|  | 0 | 1 | 2 | 3 | 4 |
|---|---|---|---|---|---|
| **0** znamię | **91** | 19 | 51 | 12 | 6 |
| **1** brodawka | 28 | **61** | 24 | 16 | 21 |
| **2** czerniak | 35 | 27 | **71** | 9 | 14 |
| **3** SCC | 8 | 21 | 9 | **47** | 26 |
| **4** BCC | 10 | 22 | 22 | 33 | **43** |

Najczęstsze pomyłki: 51 ze 179 znamion model uznał za czerniaka, 35 ze 156 czerniaków —
za znamię. Najniższa czułość: BCC, 0,33. Klasy w zbiorze testowym są zbliżone liczebnie (udziały
15,3–24,7%, różnica 9,4 p.p. < 10 p.p.), dlatego średnie są makro.

<a id="predykcja"></a>

### Predykcja nowych obrazów (lab 7)

Gotowy model **17_SBS_MLP** rozpoznaje **487 nowych obrazów**, których nie widział: wariant B1 z lab 1 (dermoskopia,
nigdy nieprzetwarzana w lab 3–6) i dobór tymi samymi kryteriami do 100 na klasę (SCC: 87 —
więcej dobrych obrazów nie było). Ze zbiorem uczącym nie mają wspólnych zmian ani pacjentów; najmniejsza odległość pHash od
obrazów uczących to 8 (próg 6). Każdy obraz przechodzi ten sam łańcuch: kadr (lab 2), MaZda (lab 3),
standaryzacja średnimi i wariancjami z lab 4, 17 cech modelu i skrypt prowadzącego `prognozowanie.py` (lab 8 prowadzącego)
([`Evaluation_new_images.txt`](lab7_predykcja/wyniki/Evaluation_new_images.txt),
[`predykcje.csv`](lab7_predykcja/wyniki/predykcje.csv)):

| Miara | Nowe obrazy | Zbiór testowy |
|---|---|---|
| Obrazy | 487 (100 / 100 / 100 / 87 / 100) | 726 |
| Dokładność | **0,40** (40,5%) | 0,43 (43,1%) |
| 95% przedział ufności dokładności | 36,2–44,9% | 39,6–46,7% |
| Makro: precyzja / czułość / F1 | 0,37 / 0,41 / 0,36 | 0,43 / 0,42 / 0,42 |
| Czułość: znamię | 0,34 | 0,51 |
| Czułość: brodawka | 0,02 | 0,41 |
| Czułość: czerniak | 0,63 | 0,46 |
| Czułość: SCC | 0,48 | 0,42 |
| Czułość: BCC | 0,56 | 0,33 |

Dokładność jest bliska wynikowi na zbiorze testowym, ale wyniki klas się różnią: brodawkę łojotokową model rozpoznał
2 razy na 100. 96 ze 100
nowych brodawek pochodzi od jednego zespołu ISIC (MILK study team), a w zbiorze uczącym takich brodawek było
47 z 348. To hipoteza przesunięcia domeny, nie dowód
([`zrodla_obrazow.json`](lab7_predykcja/wyniki/zrodla_obrazow.json)).

<a id="porownanie"></a>

### 450 → 550 obrazów na klasę

|  | Lab 1–6 (450 na klasę) | Grudzień (550 na klasę, SCC 536) |
|---|---|---|
| Obrazy | 2250 | 2736 |
| Kadry | 1999 | 2417 |
| Podział: trening / test | 1399 / 600 | 1691 / 726 |
| Cechy po przetwarzaniu | 22 | 22 |
| Serie modeli | 36 | 36 |
| Wybrany model | 12_SBS_RF | 17_SBS_MLP |
| Walidacja | 0,45 | 0,45 |
| Test: dokładność | 0,41 | 0,43 |
| Makro: P / R / F1 | 0,42 / 0,41 / 0,41 | 0,43 / 0,42 / 0,42 |

<a id="przyklady"></a>

### Przykłady (rysunki i wydruk)

<table>
  <tr>
    <td width="50%" valign="top"><img src="rozszerzenie/lab5_trenowanie/sprawozdanie/rysunki/krzywe_SBS.png" alt="Krzywe uczenia" width="400"><br /><sub><b>Krzywe uczenia:</b> dokładność walidacji a liczba cech N, ranking SBS</sub></td>
    <td width="50%" valign="top"><img src="rozszerzenie/lab6_walidacja_ewaluacja/sprawozdanie/rysunki/walidacja_vs_test.png" alt="Walidacja a test" width="400"><br /><sub><b>Walidacja a test:</b> dokładność z 95% przedziałem ufności</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="rozszerzenie/lab6_walidacja_ewaluacja/sprawozdanie/rysunki/macierz_pomylek.png" alt="Macierz pomyłek" width="400"><br /><sub><b>Macierz pomyłek:</b> liczby obrazów i % wiersza (czułość na przekątnej)</sub></td>
    <td width="50%" valign="top"><img src="rozszerzenie/lab6_walidacja_ewaluacja/sprawozdanie/rysunki/metryki_klas.png" alt="Miary klas" width="400"><br /><sub><b>Miary klas:</b> precyzja, czułość, F1 i swoistość</sub></td>
  </tr>
</table>

**Wydruk ewaluacji** (początek pliku `Evaluation_results.txt`, bez zmian):

```
Model file: MODEL_17_SBS_MLP.sav 
Number of features: 17 
Test file: DATA_SBS_TEST.csv

               precision    recall  f1-score   support

           0       0.53      0.51      0.52       179
           1       0.41      0.41      0.41       150
           2       0.40      0.46      0.43       156
           3       0.40      0.42      0.41       111
           4       0.39      0.33      0.36       130

    accuracy                           0.43       726
   macro avg       0.43      0.42      0.42       726
weighted avg       0.43      0.43      0.43       726
```

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

<a id="struktura"></a>

## Przebieg danych i struktura repozytorium

```
 ISIC Archive
      │  lab 1  dobór obrazów, filtry jakości, kontrola wizualna     → lista_obrazow.csv
      ▼
 obrazy dermoskopowe
      │  lab 2  segmentacja, kwadratowy kadr, 8 bitów                → legenda.csv
      ▼
 kadry
      │  lab 3  MaZda 4.6: cechy tekstury                            → data_full.csv
      ▼
 cechy
      │  lab 4  podział 70/30, standaryzacja, usuwanie cech,
      │         rankingi 6 metod selekcji                            → DATA_<METODA>_TRAIN/TEST.csv
      ▼
 rankingi cech
      │  lab 5  6 klasyfikatorów × 6 rankingów, GridSearchCV,
      │         10-krotna walidacja krzyżowa                         → najlepsze_modele.csv, krzywe
      ▼
 najlepsze modele
      │  lab 6  wybór modelu (walidacja) → ewaluacja raz             → Evaluation_results.txt
      ▼
 wybrany model i wynik na zbiorze testowym
      │  lab 7  nowe obrazy: kadr, MaZda, standaryzacja z lab 4,
      │         cechy modelu, prognozowanie.py prowadzącego          → predykcje.csv
      ▼
 klasa i pewność dla nowych obrazów
```

Każde laboratorium ma `src/` (nasz kod), wyniki i `sprawozdanie/` (generator PDF, rysunki, dane):

| Folder | Zawartość |
|---|---|
| `lab1_zbior_obrazow/` | dobór obrazów (`src/`), kontrole (`qc/`), lista 2250 obrazów z licencjami (`dane/lista_obrazow.csv`) |
| `lab2_kadrowanie/` | segmentacja i kadrowanie (`src/`), współrzędne kadrów (`legenda.csv`) |
| `lab3_cechy_mazda/` | konwersja do BMP i makra MaZdy (`src/`), cechy 1999 kadrów (`dane/data_full.csv`) |
| `lab4_przetwarzanie_selekcja/` | przetwarzanie wstępne i selekcja (`src/`), zbiory po selekcji i rankingi (`wyniki/`) |
| `lab5_trenowanie/` | kolejka 36 serii (`src/`, `konfiguracja.json`), najlepsze modele i krzywe (`wyniki/`) |
| `lab6_walidacja_ewaluacja/` | walidacja i ewaluacja (`src/`), wyniki i model `MODEL_12_SBS_RF.sav` (`wyniki/`) |
| `rozszerzenie/` | to samo po rozszerzeniu zbioru (grudzień): nowe i zmienione pliki, `cv_dokladnie.csv`, model `MODEL_17_SBS_MLP.sav` |
| `lab7_predykcja/` | predykcja nowych obrazów (etap 8): dobór i kontrole (`src/`, `qc/`), legenda kadrów, cechy, prognozy i miary (`wyniki/`) |
| `prezentacja/` | slajdy (Beamer, styl Win95: `prezentacja.tex`, `win95.sty`), czcionki, rysunki, gotowy PDF |
| `docs/` | `przyklady/` — po 5 obrazów na klasę z atrybucją; `readme/` — baner (`prezentacja/readme_banner.tex`) i slajd do tego README |

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

<a id="instalacja"></a>

## Instalacja i odtworzenie

### Wymagania

- Python 3.13; zależności laboratorium: `src/requirements.txt` (dokładne wersje: `src/requirements-lock.txt` w lab 2–6).
- MaZda 4.6 (Windows) — lab 3.
- Tectonic (XeTeX) — prezentacja, patrz [Szybki start](#szybki-start).
- Modele `.sav` to pickle scikit-learn 1.9.1 — wczytuj je tą samą wersją.

<a id="srodowisko"></a>

### Środowisko (przykład: lab 5)

```powershell
cd lab5_trenowanie
python -m venv .venv
.venv\Scripts\pip install -r src\requirements-lock.txt
```

<a id="czego-nie-ma"></a>

### Czego nie ma w repozytorium

- **Skrypty prowadzącego** nie są publikowane — wydawane są na zajęciach, nasz kod je uruchamia.
- **Obrazy ISIC, kadry i raporty MaZdy.** Listy obrazów z `isic_id`, licencją i atrybucją:
  [`lab1_zbior_obrazow/dane/lista_obrazow.csv`](lab1_zbior_obrazow/dane/lista_obrazow.csv),
  [`rozszerzenie/lab1_zbior_obrazow/A_rozszerzony.csv`](rozszerzenie/lab1_zbior_obrazow/A_rozszerzony.csv);
  obrazy pobiera się z ISIC Archive po `isic_id` (lab 1: `src/04_pobierz_obrazy.py`). Nowe obrazy etapu 8 (lab 7):
  [`lab7_predykcja/dane/legenda.csv`](lab7_predykcja/dane/legenda.csv).
- **PDF sprawozdań lab 1 i lab 2** — mają ponad 10 MB; generator: `sprawozdanie/generuj_sprawozdanie.py`.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

<a id="rzetelnosc"></a>

## Rzetelność wyników

- **Wybór bez zbioru testowego.** Model wybiera walidacja; zbiór testowy oceniamy raz, po wyborze, tylko dla wybranego modelu.
- **Kontrola rozszerzenia:** 1999 starych wierszy `data_full.csv` po rozszerzeniu jest identycznych; nowe obrazy przeszły etapy 2–3.
- **Predykcja na nowych obrazach:** obrazy spoza zbioru uczącego (inne zmiany i pacjenci, pHash); łańcuch prowadzącego
  sprawdzony na 1691 wierszach uczących — standaryzacja, wybór cech i prognozy identyczne z lab 4–6.
- **Dokładna walidacja:** skrypt prowadzącego podaje dokładność z 2 miejscami po przecinku; `cv_dokladnie.csv` — z 3 miejscami
  i odchyleniem standardowym dla wszystkich 7 najlepszych modeli metod.
- **Liczby z plików:** każda liczba w README i na slajdach pochodzi z plików wyników (źródła przy tabelach).
- **Daty commitów** odpowiadają rzeczywistym datom prac (rozdział [Historia](#historia)).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

<a id="ograniczenia"></a>

## Ograniczenia i znane braki

- **Model nie służy do diagnozy** — dokładność 0,43 wystarcza do porównania metod, nie do zastosowań klinicznych.
- **Najtrudniej:** czerniak–znamię i SCC–BCC; najniższą czułość ma BCC (0,33).
- **Tylko tekstura.** Nie ma cech koloru i kształtu — to nasza hipoteza, dlaczego wynik nie jest wyższy.
- **SCC: 536 zamiast 550** — więcej obrazów spełniających kryteria nie było.
- **Podział bez grupowania po pacjencie:** 40 pacjentów ma zdjęcia w obu zbiorach
  (45 zdjęć testowych); identyfikator pacjenta ma 783 z 2417 zdjęć.
- **Pełne odtworzenie** wymaga skryptów prowadzącego i pobrania obrazów z ISIC Archive; MaZda 4.6 działa w Windows.
- **Narzędzia rysunków prezentacji** (`prezentacja/narzedzia/`) zakładają układ folderów roboczych (`NPZ_labN`,
  `rozszerzenie/NPZ_labN`), inny niż w tym repozytorium.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Mapa drogowa

- [x] Zbiór 5 × 450 obrazów ISIC, kadry, cechy MaZdy (lab 1–3)
- [x] Selekcja cech, 36 serii modeli, wybór modelu i ewaluacja (lab 4–6)
- [x] Rozszerzenie zbioru do 550 obrazów na klasę i przeliczenie lab 4–6
- [x] Dokładna 10-krotna walidacja krzyżowa najlepszych modeli
- [x] Prezentacja (Beamer, styl Win95)
- [x] Predykcja nowych obrazów skryptem prowadzącego (lab 7)
- [ ] Cechy koloru obok tekstury
- [ ] Więcej obrazów trudnych klas
- [ ] Aplikacja: zdjęcie → klasa od razu

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Licencje

- **Kod:** MIT ([`LICENSE`](LICENSE)) — Copyright (c) 2026 Oleh Kropyva, Illia Lipsha.
- **Obrazy:** ISIC Archive — każdy obraz ma własną licencję (CC-0, CC-BY lub CC-BY-NC) i atrybucję:
  [`lista_obrazow.csv`](lab1_zbior_obrazow/dane/lista_obrazow.csv),
  [`A_rozszerzony.csv`](rozszerzenie/lab1_zbior_obrazow/A_rozszerzony.csv),
  [`docs/przyklady/ATRYBUCJE.md`](docs/przyklady/ATRYBUCJE.md),
  nowe obrazy etapu 8: [`lab7_predykcja/dane/legenda.csv`](lab7_predykcja/dane/legenda.csv). Obraz w
  `prezentacja/rysunki/predykcja_przyklad.png`: ISIC_0024702, MILK study team, CC-BY-NC.
- **Czcionki** w `prezentacja/fonts/` (IBM Plex Mono, VT323): SIL Open Font License
  ([`OFL_IBMPlexMono.txt`](prezentacja/fonts/OFL_IBMPlexMono.txt), [`OFL_VT323.txt`](prezentacja/fonts/OFL_VT323.txt)).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

<a id="zasoby"></a>

## Wykorzystane zasoby

- **Dane:** [ISIC Archive](https://www.isic-archive.com/) — obrazy dermoskopowe z metadanymi i licencjami.
- **Cechy tekstury:** MaZda 4.6.
- **Uczenie i selekcja cech:** scikit-learn, mlxtend, ReliefF, skfeature-chappers.
- **Prezentacja:** LaTeX Beamer i Tectonic; czcionki IBM Plex Mono i VT323.
- **Materiały i skrypty zajęć:** dr hab. inż. Zbigniew Omiotek, prof. uczelni (nie są publikowane).
- **Układ tego README:** [Best-README-Template](https://github.com/othneildrew/Best-README-Template).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Dokumentacja

- **Prezentacja:** [`prezentacja/NPZ_IZIwE_IP_2.3_Kropyva_Lipsha_Poniedzialek_10.00.pdf`](prezentacja/NPZ_IZIwE_IP_2.3_Kropyva_Lipsha_Poniedzialek_10.00.pdf) — 14 slajdów; źródło: `prezentacja/prezentacja.tex`.
- **Sprawozdania (PDF):** [lab 3](lab3_cechy_mazda/sprawozdanie/Sprawozdanie_lab3_Kropyva_Lipsha.pdf) · [lab 4](lab4_przetwarzanie_selekcja/sprawozdanie/Sprawozdanie_lab4_Kropyva_Lipsha.pdf) · [lab 5](lab5_trenowanie/sprawozdanie/Sprawozdanie_lab5_Kropyva_Lipsha.pdf) · [lab 6](lab6_walidacja_ewaluacja/sprawozdanie/Sprawozdanie_lab6_Kropyva_Lipsha.pdf); lab 1 i lab 2 — tylko generatory (PDF ponad 10 MB).
- **Rozszerzenie zbioru:** [`rozszerzenie/README.md`](rozszerzenie/README.md) — co, dlaczego, jak i wyniki.
- **Wyniki lab 6:** [`lab6_walidacja_ewaluacja/wyniki/README.md`](lab6_walidacja_ewaluacja/wyniki/README.md).
- **Przykładowe obrazy:** [`docs/przyklady/ATRYBUCJE.md`](docs/przyklady/ATRYBUCJE.md).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Historia

Daty commitów odpowiadają rzeczywistym datom prac (na podstawie dat plików i sprawozdań). Lista: [commity](https://github.com/hapole0n/npz-zmiany-skorne/commits/main).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Kontakt

- **Autorzy:** Oleh Kropyva ([LinkedIn](https://www.linkedin.com/in/oleh-kropyva)), Illia Lipsha ([LinkedIn](https://www.linkedin.com/in/illia-lipsha-983b17244))
- **Repozytorium:** [github.com/hapole0n/npz-zmiany-skorne](https://github.com/hapole0n/npz-zmiany-skorne)

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>
