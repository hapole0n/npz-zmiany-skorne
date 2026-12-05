# Klasyfikacja zmian skórnych na podstawie tekstury

Rozpoznajemy 5 typów zmian skórnych na obrazach dermoskopowych z archiwum ISIC. Obraz zamieniamy na cechy tekstury
(MaZda 4.6), wybieramy cechy sześcioma metodami selekcji i uczymy klasyfikatory w scikit-learn.

**Zespół:** Oleh Kropyva, Illia Lipsha
**Przedmiot:** Naukowy projekt zespołowy · prowadzący: dr hab. inż. Zbigniew Omiotek, prof. uczelni
**Uczelnia:** Politechnika Lubelska, Wydział Elektrotechniki i Informatyki · kierunek IZIwE, grupa IZIwE IP 2.3 · semestr zimowy 2026/2027

## Etapy

1. Akwizycja obrazów – lab 1, 19.10.2026 (`lab1_zbior_obrazow/`)
2. Przetwarzanie obrazów (kadrowanie) – lab 2, 26.10.2026 (`lab2_kadrowanie/`)
3. Ekstrakcja cech tekstury (MaZda) – lab 3, 08.11.2026 (`lab3_cechy_mazda/`)
4. Przygotowanie danych – lab 4, 12.11.2026 (`lab4_przetwarzanie_selekcja/`)
5. Selekcja cech – lab 4, 12.11.2026 (`lab4_przetwarzanie_selekcja/`)
6. Trenowanie i walidacja – lab 5, 18.11.2026 (`lab5_trenowanie/`)
7. Wybór modelu i ewaluacja – lab 6, 28.11.2026 (`lab6_walidacja_ewaluacja/`)

**Rozszerzenie (grudzień 2026).** Na lab 1 było po 450 obrazów na klasę – zabrakło dobrych obrazów SCC. W grudniu zbiór
rozszerzyliśmy tym samym doborem do 550 obrazów na klasę (SCC: 536, więcej dobrych obrazów nie było).
Nowe obrazy przeszły etapy 2–3, a etapy 4–7 policzyliśmy od nowa na całym zbiorze (`rozszerzenie/`).

## Wyniki końcowe (po rozszerzeniu)

- 2736 obrazów → 2417 kadrów → 22 cechy (z 271); podział: 1691 treningowych, 726 testowych.
- 36 serii (6 klasyfikatorów × 6 rankingów), 240 660 trenowań.
- Wybrany model: 17_SBS_MLP – sieć neuronowa MLP (10 neuronów), 17 cech z rankingu SBS; walidacja 0,45.
- Test (726 obrazów, użyty raz): dokładność 0,43 (95% przedział ufności: 39,6–46,7%);
  makro: precyzja 0,43, czułość 0,42, F1 0,42.
- Najczęstsze pomyłki: 51 ze 179 znamion → czerniak, 35 ze 156 czerniaków → znamię; najniższa czułość: BCC, 0,33.

**Lab 1–6 (450 obrazów na klasę):** 1999 kadrów; 22 cechy po przetwarzaniu; 36 serii; wybrany 12_SBS_RF; walidacja 0,45; test 0,41; makro P / R / F1 0,42 / 0,41 / 0,41.

## Struktura i odtworzenie

```
lab1_zbior_obrazow/ … lab6_walidacja_ewaluacja/   lab 1–6 (450 obrazów na klasę): kod src/, wyniki, sprawozdania
rozszerzenie/                                     to samo po rozszerzeniu zbioru (grudzień 2026)
prezentacja/                                      slajdy (Beamer, XeLaTeX) i PDF prezentacji
docs/przyklady/                                   po 5 przykładowych obrazów na klasę + ATRYBUCJE.md
```

- Python 3.13, zależności: `src/requirements.txt` w każdej lab; MaZda 4.6 (Windows).
- Skrypty prowadzącego nie są publikowane – wydawane są na zajęciach, nasz kod je uruchamia.
- Obrazów ISIC, kadrów i raportów MaZdy nie ma w repozytorium; listy obrazów: `lab1_zbior_obrazow/dane/lista_obrazow.csv`,
  `rozszerzenie/lab1_zbior_obrazow/A_rozszerzony.csv`.
- PDF sprawozdań lab 1 i lab 2 mają ponad 10 MB i nie ma ich w repozytorium; generator: `sprawozdanie/generuj_sprawozdanie.py`.

## Licencje

- Kod: MIT (`LICENSE`).
- Obrazy: ISIC Archive – każdy obraz ma własną licencję (`lista_obrazow.csv`, `A_rozszerzony.csv`, `docs/przyklady/ATRYBUCJE.md`).
- Czcionki w `prezentacja/fonts/`: SIL Open Font License (`OFL_*.txt`).

## Historia

Daty commitów odpowiadają rzeczywistym datom prac (na podstawie dat plików i sprawozdań).
