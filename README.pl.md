[English](README.md) | **Polski**

![Nazwa projektu, skanowana zmiana skórna i pięć słupków z odpowiedzią sieci](docs/assets/banner.webp)

[![CI](https://github.com/hapole0n/npz-zmiany-skorne/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/npz-zmiany-skorne/actions/workflows/ci.yml)
[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-000080)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-008080)](pyproject.toml)
[![Dane: ISIC Archive](https://img.shields.io/badge/dane-ISIC_Archive-808080)](https://www.isic-archive.com/)

# Rozpoznawanie zmian skórnych po teksturze

Na przedmiocie Naukowy projekt zespołowy na Politechnice Lubelskiej sprawdzaliśmy z Illią Lipshą, ile z rozpoznania da się
odczytać z samej tekstury obrazu dermoskopowego. Sieć neuronowa z 17 cechami tekstury i 235 wagami rozpoznaje poprawnie
**313 z 726 obrazów testowych, czyli 43,1%** (95% przedział ufności od 39,6 do 46,7%). Klas jest pięć, więc losowanie daje 20%,
a wskazywanie zawsze najliczniejszej klasy 24,7%. Klasyfikator, który nie widzi żadnego piksela i zna tylko źródło oraz rozmiary zdjęcia,
osiąga 34,6%. Na obrazach ze źródła (szpitala albo badania), którego nie było w uczeniu, dokładność spada do 33,1%.

**To projekt z zajęć, a nie wyrób medyczny.** Nie oceniaj nim znamion, od tego jest lekarz.

W repozytorium są prace z siedmiu laboratoriów i pakiet `skintex`, który powstał później. Pakiet liczy cechy tekstury bez
zamkniętego programu używanego na zajęciach i sprawdza opublikowany wynik według ostrzejszych zasad.

![Włosy, cztery maski, głosowanie, kwadratowy kadr, mapa tekstury i 17 cech dwóch zdjęć](docs/assets/segmentation.webp)

*Od zdjęcia do liczb: cztery maski głosują, gdzie jest zmiana, a z kwadratu wokół niej powstaje 17 cech.*

## Wyniki

![Dwadzieścia pięć przykładowych zdjęć skanowanych po kolei i odpowiedzi sieci, które ich nie widziały](docs/assets/examples.webp)

*25 zdjęć z tego repozytorium. Na każde odpowiada sieć, która nie widziała go w uczeniu: poprawnych jest 12 z 25. To tylko
ilustracja, pomiary są w tabeli. Obrysy liczy `skintex`, a odpowiedzi pochodzą z cech MaZdy dla opublikowanych kadrów. Licencja i źródło każdego zdjęcia są na pasku stanu.*

| Sprawdzian | Dokładność | 95% przedział albo zakres |
|---|---|---|
| **Opublikowany zbiór testowy, 726 obrazów** | **43,1%** | od 39,6 do 46,7% |
| 100 innych losowych podziałów, średnia | 41,4% | zakres od 36,5 do 45,0% |
| Wszystkie 2417 obrazów, znani pacjenci i zmiany tylko po jednej stronie, każdy krok wewnątrz foldu | 42,2% | od 41,2 do 43,2% |
| To samo, ale klasyfikator i liczba cech też wybierane wewnątrz | 42,7% | od 41,0 do 44,4% |
| 487 nowych obrazów, żadnego znanego wspólnego pacjenta ani zmiany | 40,5% | od 36,2 do 44,9% |
| Obrazy ze źródła, którego nie było w uczeniu | 33,1% | od 31,1 do 35,1% |
| Dla porównania: tylko źródło i rozmiary, bez pikseli, zbiór testowy | 34,6% | |
| To samo zgadywanie na 100 losowych podziałach, średnia | 37,7% | zakres od 33,6 do 40,9% |

Dwa wiersze to wyniki prac z zajęć (od października do 6 grudnia 2026): 43,1% na zbiorze testowym i 40,5% na nowych obrazach.
Z zajęć pochodzi też 36 serii i sama sieć, a obie liczby wylicza ponownie `skintex reproduce`. Pozostałe wiersze zmierzyłem
później, już pakietem, w ostatnich dniach grudnia 2026.

Przedziały w dwóch wierszach z foldami dotyczą średniej z foldów. Foldy mają wspólne obrazy uczące, więc rzeczywista niepewność
jest większa.

![Dokładność tego samego przepisu w ośmiu sprawdzianach, z poziomem losowym, najliczniejszą klasą i zgadywaniem bez pikseli](docs/assets/honest_tests.png)

Opublikowany wynik to górny koniec rozrzutu. Ta sama sieć uczona z 50 innymi ziarnami osiąga na tych samych obrazach testowych średnio 41,4%,
a co najmniej tak dobrych jest 4 z 50. Dodatkowe obrazy pomagałyby powoli: między 1015 a 1522 obrazami uczącymi wynik sieci rośnie
z 41,2% do 42,1%. Las losowy z 22 cechami kończy wyżej, na 45,2%. Głównym wynikiem pozostaje sieć, bo została wybrana
wyłącznie na obrazach uczących.

![Krzywe uczenia sieci i lasu oraz dokładność na losowych podziałach, z pikselami i bez nich](docs/assets/learning.png)

Po zsumowaniu klas do dwóch grup, złośliwe i łagodne, AUC na zbiorze testowym wynosi 0,72. Sieć znajduje 71% zmian
złośliwych i nie alarmuje przy 60% łagodnych. Najczęściej myli znamię z czerniakiem, 51 razy na 179.

![Macierze pomyłek dla zbioru testowego i nowych obrazów](docs/assets/confusion.png)

## Jak to działa

```mermaid
flowchart LR
    A[obraz dermoskopowy] --> B[cztery maski, jedna wygrywa]
    B --> C[kwadratowy kadr, 8 bitów szarości]
    C --> D[271 cech tekstury]
    D --> E[filtr korelacji: 22 cechy]
    E --> F[sześć rankingów]
    F --> G[36 serii klasyfikatorów]
    G --> H[sieć, 17 cech]
```

36 serii to sześć rankingów razy sześć klasyfikatorów, każda z 2 do 22 cechami i własnym przeszukiwaniem siatki parametrów.
Sieć wybrała walidacja krzyżowa na 1691 obrazach uczących. Na kolejnym rysunku widać, co zmieniają dodawane cechy. Tło to
odpowiedź dla typowego obrazu w danym miejscu, a każdy punkt to obraz testowy w kolorze swojej prawdziwej klasy.

![Granica decyzji sieci z 2 do 22 cechami, dokładność, macierz pomyłek i ranking](docs/assets/border.gif)

Selekcja zmniejszyła model, ale go nie poprawiła. W foldach według znanych pacjentów i zmian regresja logistyczna na wszystkich 271 cechach
osiąga 44,6%, czyli więcej niż przepis z 17 cechami (42,2%).

Sieć traci najwięcej, gdy pomieszam między obrazami korelację sąsiednich pikseli, lokalną jednorodność albo wariancję
jasności. Dalej są dwie cechy długości serii, które głównie mówią, jak duży jest kadr.

![Spadek dokładności po pomieszaniu każdej cechy i jej miejsce w sześciu rankingach](docs/assets/features.png)

## Źródło zdjęcia zamiast zmiany skórnej

W grudniu opublikowana sieć dostała 487 nowych obrazów. Znalazła 63 ze 100 czerniaków i **2 ze 100 brodawek łojotokowych**.
Napisaliśmy wtedy, że przyczyną może być inne źródło obrazów, ale tego nie sprawdziliśmy. Teraz to zmierzyłem.

Obrazy pochodzą z 13 źródeł. Jedno z nich, MILK study team, dało 929 z 2417 obrazów i jest rozłożone nierówno: pochodzi z niego
62% raków podstawnokomórkowych w zbiorze uczącym, ale tylko 14% brodawek. Wśród nowych obrazów to 99%.

1. Źródło da się odczytać z tekstury. Model liniowy odróżnia obrazy z tego źródła od pozostałych z AUC 0,95.
2. Sieć z tego korzysta. Na 259 obrazach testowych z tego źródła odpowiada „brodawka” jeden raz, chociaż brodawek jest tam 16.
   Na pozostałych 467 obrazach daje tę odpowiedź 149 razy.
3. Wagi, które uniezależniają klasę od źródła, trochę pomagają. Średnio dla 20 sieci czułość dla nowych brodawek rośnie z 4%
   do 15%, a dla raków podstawnokomórkowych spada z 52% do 37%, czyli część tego wyniku dawało źródło.
4. Bez danego źródła w uczeniu dokładność spada do 33,1%. Te same 2157 obrazów daje 43,1%, gdy inne obrazy
   z ich źródła są w zbiorze uczącym.

![Udział największego źródła w klasach, dokładność klasyfikatorów znających tylko źródło, czułość przed ważeniem i po nim](docs/assets/shortcut.png)

Tekstura mimo to coś wnosi, ale mniej, niż sugeruje opublikowany podział. Na zbiorze testowym sieć wygrywa ze zgadywaniem bez
pikseli o 8,5 punktu procentowego: 193 obrazy rozpoznaje tylko ona, 131 tylko zgadywanie (dokładny test McNemara, p = 0,0007).
Na 100 losowych podziałach sieć wygrywa 97 razy, średnio o 3,7 punktu.

## Moje cechy a MaZda

MaZda 4.6 to zamknięty program dla Windows, dlatego `skintex` liczy te same cechy w numpy. Odtwarzają wartości odniesienia fantomu IBSI,
zgadzają się ze scikit-image i spełniają tożsamości, które zachodzą we wszystkich 2417 wierszach tabeli z MaZdy. 25
przykładowych zdjęć jest mniejszych niż oryginały, które widziała MaZda. Na 13 zdjęciach, które straciły mniej niż 40% rozmiaru,
mediana korelacji rang dla 22 cech wynosi 0,97. Cechy jasności zgadzają się co do kilku procent. Kontrast zachowuje kolejność zdjęć
(0,93 i 0,97), ale ma tylko około 0,6 wartości z MaZdy, bo zmniejszone zdjęcie straciło najdrobniejsze szczegóły. Najsłabiej
zgadzają się cechy gradientu i modelu autoregresyjnego: od 0,65 do 0,85.

![Dwanaście cech policzonych przez skintex i przez MaZdę dla 25 zdjęć](docs/assets/mazda.png)

## Co poszło źle i co zmieniłem

| Co było źle | Po czym to widać | Co zrobiłem |
|---|---|---|
| Ranking cech powstawał na wszystkich obrazach uczących, a dopiero potem szła walidacja krzyżowa. | tak wychodzi 44,1%, a z każdym krokiem wewnątrz tych samych foldów 40,7% | wszystkie kroki są w jednym potoku |
| GrabCut startuje od liczb losowych, a nikt nie ustawił ziarna, więc kadr zależał od zdjęć przetworzonych wcześniej. | 12 z 25 kadrów zmienia się przy 8 ziarnach, najgorsze pokrycie to 0,87 | stałe ziarno |
| Moja listopadowa poprawka rankingu ReliefF też była błędna. Pakiet dzieli przez wagę klasy, a w artykule jest mnożenie. | korelacja rang między obiema kolejnościami: 0,49 | własny ReliefF |
| Filtr korelacji porównuje cechę także z cechami, które sam już odrzucił, więc wyrzuca za dużo. | na wszystkich obrazach zostawia 21 cech zamiast 27, a las osiąga 43,9% zamiast 44,6% | domyślnie działa tak jak w publikacji, drugi sposób jest opcją |
| SFS i SBS oceniały klasyfikator najbliższych sąsiadów na obrazach, których się nauczył. | 59,3% na własnych obrazach, 38,1% w walidacji krzyżowej | pomiar. Poprawna ocena nie pomogła: 39,9% wobec 41,6% |
| Uczenie sieci zatrzymuje się na limicie 1000 kroków, a ostrzeżenie było wyłączone. | nauczona od nowa ma 314 trafień zamiast 313, na świeżej instalacji 310, a po zmianie kolejności tych samych obrazów od 307 do 312. 50 ziaren daje średnio 41,4%, od 39,1 do 44,5 | podaję rozrzut. Przewaga wybranego modelu, 0,7 punktu, jest szumem |
| Co najmniej 40 pacjentów ma zdjęcia po obu stronach opublikowanego podziału. | ich 45 obrazów testowych: 55,6%, pozostałe 681: 42,3% | foldy według znanych pacjentów i zmian |
| Szpital w Barcelonie ma w ISIC dwie nazwy, a ja liczyłem go jako dwa źródła. | gdy był źródłem nieznanym, 57 jego obrazów zostawało w uczeniu: tak wychodziło 32,3%, a z jedną nazwą 33,1% | jedna nazwa dla niego i jedna dla uniwersytetu w Wiedniu |
| Moje pierwsze macierze współwystąpień miały zamienione przekątne, bo w MaZdzie oś y rośnie do góry. | różnica między przekątnymi korelowała na poziomie -0,98 zamiast 0,98 | poprawione, jest na to test |

## Uruchomienie

```bash
git clone https://github.com/hapole0n/npz-zmiany-skorne.git
cd npz-zmiany-skorne
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
skintex reproduce                                      # 313 z 726 i 197 z 487
skintex predict docs/przyklady/2_ISIC_1541665.jpg      # kadr i pięć prawdopodobieństw
python -m pytest
```

`skintex experiments` powtarza wszystkie pomiary i zapisuje [`results.json`](results.json). Na zajętym komputerze z dwoma rdzeniami trwało to
69 minut. `skintex experiments shortcut` uruchamia jedną część. Jedenaście z 14 części
uruchomiłem drugi raz. Zmieniły się tylko wartości zależne od źródła, bo między pomiarami połączyłem dwie nazwy jednego szpitala. `python tools/make_assets.py` rysuje obrazki (potrzebuje
`.[notebook]`). Wersje bibliotek, z których pochodzą liczby, są w [`requirements-lock.txt`](requirements-lock.txt), a przewodnik z wynikami
w [`notebooks/skintex_tour.ipynb`](notebooks/skintex_tour.ipynb) (po angielsku).

## Struktura

| Folder | Zawartość |
|---|---|
| `src/skintex/` | `features/`, `segment.py`, `preprocess.py`, `selection.py`, `models.py`, `validate.py`, `experiments.py`, wiersz poleceń |
| `tests/` | 81 testów: wartości odniesienia, opublikowane liczby, foldy, segmentacja |
| `lab1_...` do `lab7_...`, `rozszerzenie/` | prace z zajęć: skrypty, tabele, sprawozdania. Wersja grudniowa jest w `rozszerzenie/` |
| `prezentacja/` | slajdy projektu |
| `docs/` | [przebieg laboratoriów](docs/PRZEBIEG.md), [karta danych](docs/DATA_CARD.md) i [karta modelu](docs/MODEL_CARD.md) (po angielsku), [przykładowe zdjęcia i licencje](docs/przyklady/ATRYBUCJE.md) |

## Ograniczenia

- Tylko tekstura. Pomijam kolor i kształt, a lekarz korzysta z obu.
- Typ skóry jest znany dla 79 z 2417 obrazów i są to same typy od I do III. Na ciemniejszej skórze nic nie zostało sprawdzone.
- Pacjent jest znany dla 783 z 2417 obrazów. 1305 ma tylko numer zmiany, a 329 nie ma żadnego numeru. Wśród 487 nowych
  obrazów numer pacjenta ma jeden. Ta sama osoba może więc być po obu stronach, a wtedy te wyniki mogą być zawyżone.
- W grudniu podział został wylosowany od nowa. 596 z 726 obrazów testowych było już w wersji listopadowej, w tym 231 w jej zbiorze
  testowym, na którym sprawdzaliśmy pierwszy model.
- 661 obrazów ma jako źródło „Anonymous”. Może się za tym kryć dowolny szpital, także ten, który liczę jako nieznany.
- Obrazy były wybierane pod kątem jakości, a błędne kadry poprawiano albo odrzucano po kontroli wzrokowej. `skintex predict`
  nie ma takiego kroku. Jego kadry porównałem z opublikowanymi na 25 zdjęciach: 21 pokrywa się z nimi w co najmniej 0,9.
- Krok usuwania włosów znajduje pojedyncze włosy. Krzyżujące się zostają na zdjęciu.
- Od nowa nauczyłem 18 z 36 serii (LDA, najbliżsi sąsiedzi, drzewa) i 378 z 378 wartości zgadza się do dwóch miejsc po przecinku.
  Lasy, SVM i sieci zajęły w grudniu prawie całe 8,6 godziny i nie były powtarzane.
- Moje cechy porównałem z MaZdą na zmniejszonych zdjęciach, nie na oryginalnych kadrach.

## O projekcie

Naukowy projekt zespołowy, studia magisterskie, Politechnika Lubelska, jesień 2026. Prace z zajęć przygotowali Oleh Kropyva
i Illia Lipsha. Pakiet i nowe pomiary powstały później i odpowiadam za nie tylko ja. Kod ma [licencję MIT](LICENSE). Licencja
nie obejmuje obrazów, także tych w filmach i rysunkach z `docs/assets/`: należą do szpitali i badań wymienionych
w [spisie](docs/przyklady/ATRYBUCJE.md), a każdy ma własną licencję (CC-0, CC-BY albo CC-BY-NC).

Daty commitów z zajęć (od 19 października do 6 grudnia 2026) pochodzą z dat plików i sprawozdań, więc commit może mieć datę
wcześniejszą niż dzień, w którym trafił do gita. Wszystko, co dodałem 26 grudnia, ma datę dnia, w którym powstało.

Kontakt: mail@kropyva.com
