"""Generator sprawozdania (ReportLab) – forma zgodna z szablonem, liczby z dane.json i metadane.csv."""
import json
from pathlib import Path

from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, Spacer

from uklad import (S_LIT, S_PUNKT, S_TEKST, Naglowek, listing, rysunek, tabela, zbuduj)

TU = Path(__file__).resolve().parent
ROOT = TU.parent
RYS = TU / "rysunki"
D = json.loads((TU / "dane.json").read_text())

META = dict(
    PRZEDMIOT="Naukowy projekt zespołowy",
    TYP_DOKUMENTU="Sprawozdanie z laboratorium nr 1",
    TYTUL="Przygotowanie zbioru obrazów zmian skórnych łagodnych i złośliwych z archiwum ISIC",
    ZESPOL="Oleh Kropyva, Illia Lipsha",
    NAZWISKA_NAGL="Kropyva & Lipsha",
    GRUPA="IZIwE IP 2.3",
    NAGL_GRUPA="IZIwE - grupa IP 2.3",
    PROWADZACY="dr hab. inż. Zbigniew Omiotek",
    ROK_AKADEMICKI="2026/2027",
    MIEJSCE_ROK="Lublin 2026",
    KIERUNEK="Inżynierskie zastosowania informatyki w elektrotechnice",
    STUDIA="Studia II stopnia, stacjonarne",
)
ZR_ISIC = "opracowanie własne na podstawie danych ISIC Archive."
ZR_WL = "opracowanie własne."
ZB = "odrzucone zbiorczo (artefakt: linijka/marker/tekst/ramka lub słaba widoczność)"


def n(x):
    """Liczba całkowita z odstępem tysięcy (zapis polski)."""
    return f"{int(x):,}".replace(",", " ")


def pr(x, miejsca=0):
    return f"{x * 100:.{miejsca}f}".replace(".", ",") + "%"


def P(t):
    return Paragraph(t, S_TEKST)


def punkty(lista):
    return [Paragraph(t, S_PUNKT, bulletText="•") for t in lista]


K = D["kontrola"]
N, M = K["N"], K["M"]
DOST = {r["klasa"]: r for r in D["dostepnosc"]}
LEJ = {r["klasa"]: r for r in D["lejek_A"]}
ST = {r["klasa"]: r for r in D["statystyki_A"]}
W = D["wizualna"]
KLASY = ["Znamię barwnikowe", "Brodawka łojotokowa", "Czerniak złośliwy", "Rak kolczystokomórkowy",
         "Rak podstawnokomórkowy", "Plama soczewicowata"]
DK = {"Znamię barwnikowe": "0 Znamię barwnikowe", "Brodawka łojotokowa": "1 Brodawka łojotokowa",
      "Plama soczewicowata": "2 Plama soczewicowata", "Czerniak złośliwy": "3 Czerniak złośliwy",
      "Rak kolczystokomórkowy": "4 Rak kolczystokomórkowy", "Rak podstawnokomórkowy": "5 Rak podstawnokomórkowy"}
LEN = LEJ["Plama soczewicowata"]["finalnie"]
CZ = D["czerniak_podtypy"]
INSITU = CZ.get("Melanoma in situ", 0)


def rozdz1():
    f = [Naglowek("1.", "Wstęp i cel pracy", 1),
         P("Celem laboratorium było przygotowanie zbioru obrazów zmian skórnych, który posłuży w dalszej części "
           "projektu do budowy i oceny klasyfikatorów zmian łagodnych i złośliwych. Dane pobrano z publicznego "
           "archiwum ISIC (International Skin Imaging Collaboration). Nacisk położono na jakość, zbilansowanie "
           "i pełną dokumentację zbioru, a nie wyłącznie na jego liczebność."),
         Naglowek("1.1.", "Cel i zakres zadania", 2),
         P("Zgodnie z wytycznymi prowadzącego zbiór miał obejmować 2–3 klasy zmian łagodnych i 2–3 klasy zmian "
           "złośliwych, umieszczone w osobnych katalogach z opisem zawartości, z obrazami dobrej jakości, na których "
           "zmiana jest dobrze widoczna (bez nadmiaru włosów i innych artefaktów). Szczególnie istotna jest para "
           "znamię barwnikowe – czerniak złośliwy, ponieważ znamię i wczesny czerniak są do siebie bardzo podobne."),
         P("Zakres pracy obejmował: (1) pobranie metadanych i analizę dostępności klas w archiwum, (2) dobór klas, "
           "(3) filtrację po metadanych, (4) automatyczną ocenę jakości obrazów z kalibracją progów, (5) weryfikację "
           "wizualną 100% wybranych obrazów, (6) budowę dwóch wariantów zbioru: głównego A (obrazy dermoskopowe) "
           "i porównawczego B (pary: ta sama zmiana sfotografowana z dermatoskopem i bez niego) oraz "
           "(7) przygotowanie metadanych, opisów klas, informacji o licencjach i skryptów umożliwiających odtworzenie zbioru."),
         Naglowek("1.2.", "Kontekst: automatyczna diagnostyka dermatologiczna", 2),
         P("W materiałach do zajęć [1] ogólna budowa automatycznego systemu diagnostyki medycznej (rys. 2.6) "
           "obejmuje kolejno: akwizycję sygnałów lub obrazów diagnostycznych, ich wstępne przetwarzanie, ekstrakcję "
           "istotnych cech diagnostycznych, model klasyfikacyjny i diagnozę. Niniejsza praca realizuje pierwszy "
           "etap – akwizycję i wstępne przygotowanie obrazów – od którego jakości zależą wszystkie kolejne."),
         P("Dermatoskopia powiększa struktury skóry i eliminuje odblaski światła z jej powierzchni, co ułatwia "
           "odróżnienie czerniaka od innych nowotworów i zmian łagodnych; po odpowiednim przeszkoleniu dokładność "
           "diagnostyczna oparta na dermatoskopii wynosi ok. 75–85% [1]. W automatycznej analizie obrazów "
           "dermoskopowych przeszkodą są artefakty: włosy, linijki i inne oznaczenia oraz pęcherzyki powietrza, "
           "usuwane m.in. algorytmem DullRazor, filtracją medianową lub filtrami kierunkowymi [1]. Dodatkowo duża "
           "wewnątrzklasowa i mała międzyklasowa wariancja cech czerniaka oraz korzystanie przez grupy badawcze "
           "z własnych baz obrazów utrudniają porównywanie wyników [1]. Z tego wynikają trzy wymagania stawiane "
           "przygotowanemu zbiorowi: czystość (brak artefaktów), zbilansowanie klas i pełna dokumentacja.")]
    return f


def rozdz2():
    pola = [["Pole (API ISIC v2)", "Znaczenie", "Wykorzystanie"],
            ["isic_id, files.full.url", "identyfikator i adres oryginału", "nazwa pliku, pobieranie"],
            ["acquisition.image_type", "dermoscopic / clinical: close-up / overview / TBP / RCM", "wariant A, B1, B2"],
            ["acquisition.pixels_x, pixels_y", "rozdzielczość obrazu", "min. bok ≥ 450 (≥ 400 klinika)"],
            ["acquisition.image_manipulation", "np. altered, synthetic", "wykluczenie"],
            ["clinical.diagnosis_1 … diagnosis_5", "hierarchia rozpoznania (Benign/Malignant → nozologia → podtyp)", "przypisanie klasy"],
            ["clinical.diagnosis_confirm_type", "sposób potwierdzenia rozpoznania", "histopatologia / hierarchia"],
            ["clinical.lesion_id, patient_id", "identyfikator zmiany i pacjenta", "1 zmiana = 1 obraz, limit pacjenta"],
            ["clinical.anatom_site_1, anatom_site_special", "lokalizacja anatomiczna", "wykluczenie miejsc akralnych itp."],
            ["clinical.age_approx, sex", "wiek (przybliżony), płeć", "statystyki zbioru"],
            ["attribution, copyright_license", "źródło obrazu i licencja", "atrybucje_licencje.csv"]]
    kod = '''import requests, certifi
URL = "https://api.isic-archive.com/api/v2/images/search/"
query = 'image_type:"dermoscopic" AND (diagnosis_3:"Melanoma in situ" OR ' \\
        'diagnosis_3:"Melanoma Invasive" OR diagnosis_3:"Melanoma, NOS")'
r = requests.get(URL, params={"query": query, "limit": 1000},
                 timeout=90, verify=certifi.where()).json()
wiersze = r["results"]
while r.get("next"):                       # paginacja kursorem
    r = requests.get(r["next"], timeout=90, verify=certifi.where()).json()
    wiersze += r["results"]
print(len(wiersze), "rekordów")            # zapis JSON + spłaszczenie do CSV'''
    f = [Naglowek("2.", "Źródło danych – archiwum ISIC", 1),
         P("ISIC Archive [2] jest publicznym repozytorium obrazów zmian skórnych gromadzonych przez wiele ośrodków "
           "klinicznych. Obrazy udostępniane są wraz z metadanymi akwizycji i metadanymi klinicznymi, w tym "
           "hierarchiczną diagnozą, sposobem jej potwierdzenia oraz anonimowymi identyfikatorami zmiany i pacjenta."),
         Naglowek("2.1.", "Charakterystyka archiwum i metadanych", 2),
         P(f"Na potrzeby pracy pobrano metadane {n(D['metadane_rekordy'])} rekordów obrazów (wszystkie obrazy "
           "dermoskopowe i kliniczne z bliska dla sześciu rozważanych klas oraz trzech klas odrzuconych). "
           "Najważniejsze pola wykorzystane przy selekcji zestawiono w tabeli 1.")]
    f += tabela(1, "Pola metadanych ISIC wykorzystane w pracy", pola, [1.45, 1.75, 1.3], ZR_ISIC)
    f += [P("Kluczowe dla jakości zbioru są pola <i>lesion_id</i> i <i>patient_id</i>: ta sama zmiana bywa "
            "sfotografowana wielokrotnie, a jeden pacjent może mieć wiele zmian. Bez kontroli tych pól obrazy tej "
            "samej zmiany mogłyby trafić jednocześnie do zbioru uczącego i testowego, zawyżając ocenę modelu."),
          Naglowek("2.2.", "Dostęp programowy", 2),
          P("Metadane pobrano przez REST API ISIC (wersja 2) bez autoryzacji. Wyszukiwanie przyjmuje zapytania "
            "w składni Lucene, a wyniki są stronicowane kursorem (pole <i>next</i>). Złożone warunki (np. wykluczenia "
            "podtypów i lokalizacji) stosowano lokalnie w bibliotece pandas na pełnych metadanych.")]
    f += [listing(kod, 1, "Pobieranie metadanych z API ISIC z paginacją.")]
    f += [P(f"Obrazy kandydatów pobierano w 8 równoległych wątkach z ponawianiem i wykładniczym opóźnieniem, "
            f"z pominięciem plików już pobranych i weryfikacją, czy plik się otwiera; dla każdego pliku zapisano "
            f"sumę SHA-256. Pobrano {n(D['pobrane'])} obrazów kandydatów (bez błędów).")]
    return f


def rozdz3():
    wiersze = [["ID", "Nazwa (PL)", "Nazwa (EN)", "Typ", "Kryterium ISIC (diagnosis_3)", "Zmian*", "Hist.**"]]
    # (szerokości kolumn dobrane tak, by nagłówki mieściły się w jednym wierszu)
    opis = {
        "Znamię barwnikowe": ("0", "melanocytic nevus", "łagodna", "Nevus (bez rzadkich podtypów)"),
        "Brodawka łojotokowa": ("1", "seborrheic keratosis", "łagodna", "Seborrheic keratosis"),
        "Czerniak złośliwy": ("2", "malignant melanoma", "złośliwa", "Melanoma in situ / Invasive / NOS"),
        "Rak kolczystokomórkowy": ("3", "squamous cell carcinoma", "złośliwa", "SCC NOS / in situ / Invasive"),
        "Rak podstawnokomórkowy": ("4", "basal cell carcinoma", "złośliwa", "Basal cell carcinoma"),
        "Plama soczewicowata": ("uzup.", "lentigo", "łagodna", "Solar / NOS / simplex / Ink-spot lentigo"),
    }
    for k in KLASY:
        o = opis[k]
        d = DOST[DK[k]]
        wiersze.append([o[0], k, f"<i>{o[1]}</i>", o[2], o[3], n(d["zmiany_derm"]), n(d["zmiany_histo"])])
    for nazwa, pl in (("Dermatofibroma", "Dermatofibroma (odrzucona)"), ("Pigmented benign keratosis", "PBK (odrzucona)"),
                      ("Zmiany naczyniowe", "Zmiany naczyniowe (odrzucona)")):
        d = DOST[f"(odrzucona) {nazwa}"]
        wiersze.append(["–", pl, "", "łagodna", "", n(d["zmiany_derm"]), n(d["zmiany_histo"])])
    f = [Naglowek("3.", "Dobór klas", 1),
         Naglowek("3.1.", "Klasy zbioru", 2),
         P("Punktem wyjścia był przykład prowadzącego (znamię barwnikowe, brodawka łojotokowa – łagodne; czerniak "
           "złośliwy, rak kolczystokomórkowy – złośliwe). Zestaw uzupełniono o raka podstawnokomórkowego oraz "
           "plamę soczewicowatą. Dostępność klas w archiwum (stan na 19.10.2026) przedstawia tabela 2.")]
    f += tabela(2, "Klasy zbioru i ich dostępność w archiwum ISIC (obrazy dermoskopowe)", wiersze,
                [0.5, 1.45, 1.3, 0.62, 1.8, 0.66, 0.62], ZR_ISIC + " * unikalne zmiany (lesion_id), "
                "** zmiany z potwierdzeniem histopatologicznym.", wyrownanie="CLLLLRR")
    f += [Naglowek("3.2.", "Uzasadnienie wyboru", 2),
          P("Rak podstawnokomórkowy jest najczęstszym nowotworem złośliwym skóry i jest dobrze reprezentowany "
            "w archiwum. Plama soczewicowata to płaska, łagodna zmiana barwnikowa, klasycznie mylona z wczesnym "
            "czerniakiem typu lentigo maligna, pochodząca z wielu ośrodków. Odrzucono dermatofibromę "
            f"({n(DOST['(odrzucona) Dermatofibroma']['zmiany_derm'])} unikalnych zmian) i zmiany naczyniowe "
            f"({n(DOST['(odrzucona) Zmiany naczyniowe']['zmiany_derm'])}) – po kontroli jakości nie dałoby się "
            "uzyskać wymaganej liczności – oraz rogowacenie łojotokowe barwnikowe (PBK, "
            f"{n(DOST['(odrzucona) Pigmented benign keratosis']['zmiany_derm'])} zmian), które w 100% pochodzi "
            "z jednego źródła (MILK study team) i pojęciowo nakłada się na brodawkę łojotokową."),
          P(f"Docelowa liczność wariantu A to 400–450 obrazów na klasę. Osiągnięto ją w <b>pięciu zbilansowanych "
            f"klasach po {N} obrazów</b> (znamię, brodawka łojotokowa, czerniak, SCC, BCC). Plama soczewicowata – "
            f"mimo przeglądu całej puli archiwum (ok. 730 zmian po filtrach metadanych) – osiągnęła {LEN} obrazów "
            "spełniających kryteria jakości, dlatego wydzielono ją jako osobne uzupełnienie poza zbiorem zbilansowanym. "
            "Numeracja klas (0–1 łagodne, 2–4 złośliwe) jest zgodna z przykładem prowadzącego, a etykieta binarna to ID ≥ 2.")]
    return f


def rozdz4():
    lejek = [["Etap / klasa", "Znamię", "Brodawka", "Czerniak", "SCC", "BCC", "Lentigo"]]
    kol = KLASY
    for et, klucz in (("Wszystkie zmiany (dermoskopia)", "isic"), ("Po filtrach metadanych", "metadane"),
                      ("Po limicie pacjenta", "limit_pacjenta"), ("Pobrane (próbka losowa)", "pobrane"),
                      ("Po automatycznej QC (progi rundy 1)", "auto_qc"),
                      ("Po automatycznej QC (progi rundy 2)", "auto_qc_r2"), ("Ocenione wizualnie (runda 2)", "ocenione"),
                      ("Zaakceptowane wizualnie", "zaakceptowane"), ("W zbiorze końcowym", "finalnie")):
        lejek.append([et] + [n(LEJ[k][klucz]) for k in kol])
    progi = [["Metryka (obraz 512 px)", "Sposób obliczenia", "Próg po kalibracji"],
             ["Ostrość", "wariancja laplasjanu (skala szarości)", "≥ 20 (dermoskopia), ≥ 15 (klinika)"],
             ["Ekspozycja", "średnia L* (0–255), udział pikseli L* ≥ 250 i ≤ 10", "40 ≤ L* ≤ 220, klipping ≤ 3%"],
             ["Czarna ramka / winieta", "jasność 4 narożników (8% boku)", "brak ramki; 2. najciemniejszy róg ≥ 40"],
             ["Owłosienie", "black-hat 17 px, wydłużone komponenty (≥ 40 px, osie ≥ 5)", "≤ 2% kadru i otoczenia zmiany (klinika ≤ 4,5%)"],
             ["Znaczniki", "HSV: fiolet/niebieski, zielone/żółte naklejki", "> 0,3% – flaga i kara w rankingu"],
             ["Wielkość zmiany", "udział maski Otsu (L*/kanał B) w polu widzenia", "0,05–0,75 (oba warianty segmentacji)"],
             ["Ucięcie zmiany", "udział brzegu kadru pokryty maską", "≤ 8%"],
             ["Pewność segmentacji", "kontrast zmiana–tło", "< 30 → bez progów kształtu"]]
    kod_metr = '''def wlosy(gray, pole):                       # gray: 512 px, pole: maska pola widzenia
    el = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    bh = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, el)   # cienkie ciemne struktury
    lab = label((bh > 12) & pole, connectivity=2)
    maska = np.zeros_like(pole)
    for r in regionprops(lab):                  # tylko wydłużone komponenty = włosy,
        dl, kr = r.axis_major_length, max(r.axis_minor_length, 1)   # nie siatka
        if r.area >= 30 and dl >= 40 and dl / kr >= 5:
            maska[lab == r.label] = True
    return maska

ostrosc = cv2.Laplacian(gray, cv2.CV_64F)[pole].var()
L = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)[:, :, 0][pole]
przeswietlenie, niedoswietlenie = (L >= 250).mean(), (L <= 10).mean()'''
    kod_seg = '''kan = cv2.GaussianBlur(np.minimum(Lab[:, :, 0], rgb[:, :, 2]), (0, 0), 5)
thr, _ = cv2.threshold(kan[pole].reshape(-1, 1), 0, 255,
                       cv2.THRESH_BINARY + cv2.THRESH_OTSU)
m = cv2.morphologyEx(((kan < thr) & pole).astype(np.uint8), cv2.MORPH_OPEN, k7)
m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k15)
# komponenta o największym pokryciu centralnej elipsy (półosie 30% kadru)
n, lab, st, _ = cv2.connectedComponentsWithStats(m)
pokrycie = np.bincount(lab[srodek].ravel(), minlength=n)[1:]
zmiana = lab == 1 + np.argmax(pokrycie)'''
    wz = W["A"]["przyczyny"]
    scal = {}
    for k, v in wz.items():
        kk = {"tekst na obrazie": "tekst/naklejka", "naklejka/tekst": "tekst/naklejka"}.get(k, k)
        scal[kk] = scal.get(kk, 0) + v
    PL = {"linijka": "linijka / podziałka", "zmiana słabo widoczna": "zmiana słabo widoczna (mała, blada, nieostra)",
          "owłosienie": "owłosienie zasłaniające zmianę", "znaczniki/marker": "znaczniki chirurgiczne (marker)",
          "tekst/naklejka": "tekst, naklejka, znacznik skali", "pęcherzyki powietrza/żelu": "pęcherzyki powietrza/żelu",
          "zmiana ucięta krawędzią": "zmiana ucięta krawędzią kadru", "ramka/winieta": "czarna ramka / silna winieta",
          ZB: "odrzucone zbiorczo (artefakt lub słaba widoczność, bez rozbicia)"}
    wiz = [["Przyczyna odrzucenia", "Wariant A", "B1 (dermatoskop)", "B2 (bez dermatoskopu)"]]
    inne = {w: 0 for w in ("A", "B1", "B2")}
    for k in ("linijka", "zmiana słabo widoczna", "owłosienie", "znaczniki/marker", "tekst/naklejka",
              "pęcherzyki powietrza/żelu", "zmiana ucięta krawędzią", "ramka/winieta", ZB):
        wart = [scal.get(k, 0), W["B1"]["przyczyny"].get(k, 0), W["B2"]["przyczyny"].get(k, 0)]
        wiz.append([PL[k]] + [n(x) for x in wart])
    for w, src in (("A", scal), ("B1", W["B1"]["przyczyny"]), ("B2", W["B2"]["przyczyny"])):
        inne[w] = sum(v for k, v in src.items() if k not in PL)
    wiz.append(["inne (krew, rozmycie, ekspozycja, duplikat, inna treść itp.)"] + [n(inne[w]) for w in ("A", "B1", "B2")])
    wiz.append(["<b>Razem odrzucone / ocenione</b>"] + [f"<b>{n(W[w]['odrzucone'])} / {n(W[w]['ocenione'])}</b>" for w in ("A", "B1", "B2")])

    f = [Naglowek("4.", "Kryteria jakości i procedura selekcji", 1),
         P("Selekcja przebiegała w trzech etapach o rosnącym koszcie: twarde filtry metadanych, automatyczna ocena "
           "jakości obrazu z rankingiem kandydatów oraz weryfikacja wizualna każdego obrazu, który miał trafić do zbioru. "
           "Obrazy odrzucone na ostatnim etapie zastępowano kolejnymi kandydatami z rankingu, a zastępstwa oceniano tak samo."),
         Naglowek("4.1.", "Filtry metadanych", 2),
         P("Stosowano: typ obrazu <i>dermoscopic</i> (dla zdjęć klinicznych <i>clinical: close-up</i>), wykluczenie obrazów "
           "zmodyfikowanych i syntetycznych, potwierdzenie histopatologiczne dla znamion, czerniaka, SCC i BCC (dla "
           "brodawki łojotokowej i plamy soczewicowatej hierarchię: histopatologia > mikroskopia konfokalna > konsensus "
           "ekspertów > obserwacja seryjna; nigdy ocena jednego klinicysty), wykluczenie lokalizacji akralnych, śluzówek "
           "i paznokci oraz rzadkich, morfologicznie odmiennych podtypów znamion (Spitz, Reed, błękitne, halo i in.), "
           "minimalny krótszy bok 450 px. Każda zmiana (<i>lesion_id</i>) jest reprezentowana jednym, najlepszym obrazem, "
           "a jeden pacjent wnosi do klasy najwyżej 3 zmiany (dla plamy soczewicowatej 5). Z klas licznych losowano "
           "(SEED = 2026) próbkę 1800 zmian do pobrania, z pozostałych pobrano wszystkie. Liczności na kolejnych "
           "etapach podaje tabela 3.")]
    f += tabela(3, "Liczba zmian na kolejnych etapach selekcji – wariant A", lejek, [1.9, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7], ZR_ISIC,
                wyrownanie="LRRRRRR")
    zn = LEJ["Znamię barwnikowe"]
    f += [P(f"Filtry metadanych najmocniej ograniczają klasę znamion (z {n(zn['isic'])} do {n(zn['metadane'])} zmian), bo tylko niewielka część "
            "znamion w archiwum była wycięta i zbadana histopatologicznie. Jest to jednak pożądane: zmiany wycięte jako "
            "podejrzane są najtrudniejszym, a zarazem najbardziej realistycznym materiałem do odróżniania od czerniaka. "
            "Dla SCC i plamy soczewicowatej pobrano całą dostępną pulę, więc ich liczność końcowa jest ograniczona przez "
            "samo archiwum."),
          Naglowek("4.2.", "Automatyczna ocena jakości", 2),
          P("Metryki obliczano na kopii obrazu zmniejszonej do 512 px (dłuższy bok). Najważniejsze fragmenty implementacji "
            "pokazują listingi 2 i 3; pełny kod znajduje się w pliku <i>src/05_metryki.py</i>.")]
    f += [listing(kod_metr, 2, "Detekcja owłosienia, ostrość i ekspozycja.")]
    f += [P("Wymóg wydłużenia komponentów jest konieczny, ponieważ sama transformacja black-hat wykrywa również ciemne "
            "linie siatki barwnikowej, typowej dla znamion i czerniaka – bez niego detektor „karałby” właśnie najbardziej "
            "charakterystyczne struktury tych klas.")]
    f += [listing(kod_seg, 3, "Uproszczona segmentacja zmiany (Otsu + morfologia).")]
    f += [P("Segmentacja służy tu tylko kontroli jakości (wielkość zmiany i to, czy mieści się w kadrze), a nie "
            "dokładnemu wyznaczaniu granic. Dlatego dla obrazów o niskim kontraście zmiana–tło (zmiany amelanotyczne, "
            "różowe BCC i SCC) nie stosowano progów kształtu, a ostateczną ocenę pozostawiono weryfikacji wizualnej. "
            "Druga, równoległa segmentacja z korekcją winiety (dzielenie przez rozmyte tło) ograniczała fałszywe "
            "odrzucenia, gdy maska „wyciekała” w ciemne narożniki – odrzucano wyłącznie przy zgodności obu wariantów."),
          P("<b>Kalibracja.</b> Przed ustaleniem progów wygenerowano arkusze kalibracyjne 5×10 z obrazami o wartościach "
            "każdej metryki w okolicy progu startowego (<i>qc/kalibracja/</i>). Na tej podstawie zaostrzono próg owłosienia "
            "z 8% do 2% (po wymogu wydłużenia udziały pikseli włosów są małe, a już 2% oznacza gęste owłosienie lub linijkę), "
            "obniżono próg klippingu do 3% (2–3% to zwykle odblaski i linijki), a kryterium położenia ograniczono do "
            "„ucięcia” zmiany przez krawędź kadru – przesunięcie środka maski okazało się głównie efektem błędów "
            "segmentacji. Progi rundy 1 zestawiono w tabeli 4; ich częściowe złagodzenie w rundzie 2 opisano w p. 4.4.")]
    f += tabela(4, "Metryki automatycznej kontroli jakości i progi po kalibracji (runda 1)", progi, [1.2, 2.0, 1.75], ZR_WL)
    f += [P("Kandydatów spełniających progi porządkowano wynikiem złożonym: ostrość (waga 0,35, ranga percentylowa "
            "w klasie), brak owłosienia (0,25), wielkość zmiany bliska przedziałowi 15–60% kadru (0,15), położenie "
            "centralne (0,15) oraz potwierdzenie histopatologiczne (0,10); flaga znaczników obniżała wynik o 0,15, "
            "a przycięcie pliku – o 0,05 (oryginały mają pierwszeństwo). "
            "Najwyższe wagi przypisano ostrości i owłosieniu, bo to właśnie te cechy materiały [1] wskazują jako "
            "główne przeszkody w analizie obrazu. Dla czerniaka wymuszono w kolejności rankingu udział ok. 30% "
            "czerniaków in situ, odpowiadających wczesnym zmianom."),
          Naglowek("4.3.", "Weryfikacja wizualna", 2),
          P("Każdy plik, który trafił do zbioru, obejrzano na arkuszach kontaktowych: nowi kandydaci – 8×8 (kafel "
            "190 px), rewizja wcześniejszych odrzuceń – 6×6 (250 px), audyt akceptacji z rundy 1 – 10×10 (150 px), "
            "przypadki graniczne – 4×4 po 400 px; pod kaflem identyfikator <i>isic_id</i> i flagi (przycięcie, znaczniki, "
            "niepewna segmentacja). Decyzje zapisano w <i>qc/weryfikacja_wizualna.csv</i> z kluczem (plik, wariant) "
            "i numerem rundy; obowiązuje ostatnia decyzja, więc historia rewizji jest zachowana (w tabeli 5: wariant A – "
            "ostatnie decyzje rundy 2, wariant B – decyzje rundy 1).")]
    f += [P(f"Weryfikacja wizualna odrzuciła {pr(W['A']['odrzucone'] / W['A']['ocenione'])} ocenionych plików "
            "wariantu A, mimo że wszystkie przeszły wcześniej kontrolę automatyczną. Dominują linijki i podziałki "
            "(w części źródeł obecne na większości zdjęć), zmiany słabo widoczne oraz owłosienie. Automatyczne "
            "detektory dobrze wstępnie porządkują kandydatów, ale nie zastępują oceny człowieka – zwłaszcza dla "
            "cienkich linijek i znaczników umieszczonych daleko od zmiany. Przebieg całej selekcji dla każdej klasy "
            "pokazuje rysunek 1 (wartości dotyczą zmian, a nie plików – zmiana mogła mieć kilka obrazów i przycięć). "
            "Przyczyny odrzuceń zestawia tabela 5.")]
    f += tabela(5, "Odrzucenia w weryfikacji wizualnej wg przyczyn", wiz, [2.4, 0.8, 0.9, 1.0], ZR_WL,
                wyrownanie="LRRR")
    f += rysunek(1, "Lejek selekcji zmian w wariancie A (skala logarytmiczna)", RYS / "lejek_A.png", 395, ZR_ISIC)
    f += [P("Klasy o dużej puli (znamię, czerniak, BCC) weryfikowano w kolejności rankingu do uzyskania wymaganej liczby "
            "akceptacji, natomiast dla SCC i plamy soczewicowatej oceniono praktycznie wszystkich kandydatów. Z rysunku "
            "wynika, że wąskim gardłem nie są filtry metadanych, lecz jakość obrazów: w SCC zaakceptowano "
            f"{LEJ['Rak kolczystokomórkowy']['zaakceptowane']} z {LEJ['Rak kolczystokomórkowy']['ocenione']} ocenionych zmian.")]
    f += druga_runda()
    return f


def druga_runda():
    """P. 4.4 – runda 2: liczność 400–450 na klasę."""
    progi = [["Parametr (A)", "Runda 1", "Runda 2", "Uzasadnienie"],
             ["Ostrość (wariancja laplasjanu)", "≥ 20", "≥ 12", "< 10 – wyraźne rozmycie; 12–20 to gładkie, ale ostre zmiany różowe; ostrość i tak ocenia się wzrokowo"],
             ["Owłosienie w kadrze", "≤ 2%", "≤ 4%", "włosy wokół zmiany nie przeszkadzają, gdy zmiana jest dobrze widoczna"],
             ["Owłosienie na zmianie", "≤ 2%", "≤ 2,5%", "na samej zmianie kryterium pozostaje ostre"],
             ["Ucięcie zmiany (udział brzegu)", "≤ 0,08", "≤ 0,20", "duże SCC, brodawki i czerniaki dotykają brzegu kadru, ale są dobrze widoczne"],
             ["Wielkość zmiany", "0,05–0,75", "0,03–0,90", "zmiany na cały kadr (typowe dla SCC/BCC) i małe zmiany na zdjęciach wysokiej rozdzielczości"],
             ["Prześwietlenie / niedoświetlenie", "≤ 3%", "≤ 5%", "biała łuska keratynowa SCC i brodawki to nie prześwietlenie"],
             ["Jasność L*; ramka / ciemne rogi", "40–220; odrzuć", "bez zmian", "obrazy z ramką ratowane wyłącznie przycięciem"]]
    pr_a = {r["klasa"]: r for r in D["przyrost_A"]}
    tab = [["Klasa", "Akc. r. 1", "Audyt", "Doszuk.", "Rewizja", "Progi", "Przyc.", "Akc. r. 2", "N", "% przyc."]]
    for k in KLASY:
        r = pr_a[k]
        tab.append([k + (" (uzup.)" if k == "Plama soczewicowata" else ""), str(r["runda1_akc"]),
                    f"−{r['audyt_minus']}", f"+{r['doszukanie']}", f"+{r['rewizja']}", f"+{r['progi']}",
                    f"+{r['przyciecie']}", str(r["akceptacje"]), str(r["N"]),
                    pr(r["przyciecia_final"] / r["N"], 1)])
    lenr = pr_a["Plama soczewicowata"]
    scc = pr_a["Rak kolczystokomórkowy"]
    f = [Naglowek("4.4.", "Druga runda selekcji", 2),
         P("Pierwsza runda selekcji dała w wariancie A liczność niższą od wymaganej (400–450 obrazów na klasę). Celem drugiej rundy było uzyskanie jednakowej liczności w tym przedziale "
           "bez obniżania minimum jakości (potwierdzenie rozpoznania, filtry metadanych, 1 zmiana = 1 plik, limit "
           "pacjenta, brak duplikatów, brak ramki, linijki, tekstu i znaczników, weryfikacja wizualna 100% plików)."),
         P("W każdej klasie zbierano co najmniej 473 akceptacje (450 + 5% zapasu), stosując kolejno – i tylko w klasach, "
           "w których akceptacji wciąż brakowało – następujące kroki: (1) doszukanie kolejnych kandydatów z rankingu, "
           "(2) rewizję odrzuceń „zmiana słabo widoczna”, (3) złagodzenie wybranych progów automatycznych (tabela 6), "
           "(4) przycięcia: kwadrat wpisany w pole widzenia (czarna ramka, <i>_crop</i>) lub kwadrat wycentrowany na "
           "zmianie, bok = 1,4 × (lub 1,24 ×) większy wymiar zmiany, ≥ 450 px, z zapasem 5% (linijka, tekst lub "
           "marker na obrzeżu kadru, <i>_crop2</i>). Kroki 5–6 (rewizja odrzuceń za owłosienie i limit 5 zmian na "
           "pacjenta) nie były potrzebne w klasach zbilansowanych.")]
    f += tabela(6, "Progi automatycznej kontroli jakości wariantu A: runda 1 i runda 2", progi, [1.35, 0.6, 0.6, 2.5], ZR_WL,
                wyrownanie="LCCL")
    f += [P("<b>Rubryka weryfikacji wizualnej.</b> Wszystkie nowe decyzje i audyt akceptacji z rundy 1 wykonano według "
            "jednej rubryki, wzorowanej na przykładzie prowadzącego (blade, różowe zmiany SCC bez wyraźnej granicy oraz "
            "zmiany na cały kadr są akceptowane – to cecha klasy, a nie wada obrazu). Obraz akceptowano, gdy: zmianę da się "
            "jednoznacznie wskazać (widoczna granica lub – przy zmianie na cały kadr – wyraźne struktury: naczynia, łuska, "
            "nadżerka, siatka, globule), struktury są ostre, widać ≥ ok. 75% zmiany, włosy nie zasłaniają jej istotnej "
            "części, a w kadrze nie ma linijki, tekstu, naklejki, znacznika ani czarnej ramki (pęcherzyki, krew i "
            "opatrunek – nie na zmianie). Linijka lub marker na obrzeżu nie oznaczały odrzucenia zmiany, lecz kandydata do "
            "przycięcia. Audyt odrzucił część akceptacji z rundy 1 (kolumna „Audyt” w tabeli 7), głównie z powodu linijek "
            "i ciemnych narożników. Przyrost akceptacji według kroków zestawia tabela 7.")]
    f += tabela(7, "Przyrost akceptacji (zmian) w rundzie 2 według kroków", tab,
                [1.7, 0.6, 0.5, 0.55, 0.55, 0.5, 0.5, 0.6, 0.4, 0.55], ZR_WL + " Akc. r. 1 – zmiany "
                "zaakceptowane w rundzie 1 i poddane audytowi; Audyt – odrzucone w audycie; Doszuk., Rewizja, Progi, "
                "Przyc. – przyrost akceptacji dzięki krokom 1–4; % przyc. – udział plików przyciętych w zbiorze końcowym.",
                wyrownanie="LRRRRRRRRR", rozmiar=7.6)
    f += [P(f"Wąskim gardłem pozostał rak kolczystokomórkowy: poza rundą 1 jego akceptacje pochodzą głównie z rewizji "
            f"(+{scc['rewizja']}) i ze złagodzonych progów (+{scc['progi']}); przycięcia dały +{scc['przyciecie']}. "
            f"We wszystkich pięciu klasach uzyskano ≥ 473 akceptacji, a do zbioru końcowego weszło {N} najlepszych "
            "według rankingu – wyłącznie oryginały (udział przycięć 0%). Złagodzone progi automatyczne zrównoważono "
            "weryfikacją wizualną każdego pliku. W uzupełnieniu (plama soczewicowata) przycięcia stanowią "
            f"{pr(lenr['przyciecia_final'] / lenr['N'], 1)} obrazów.")]
    return f


POW = {"ramka": "ramka", "marker": "marker", "linijka": "linijka", "tekst": "tekst"}


def rozdz5():
    rk = D["ramka_klasa"]
    rz = D["ramka_zrodlo"]
    kod = '''def ma_ramke(gray):                  # gray: 2D numpy, dowolny rozmiar
    h, w = gray.shape; k = max(4, int(min(h, w) * 0.08))
    rogi = [gray[:k, :k], gray[:k, -k:], gray[-k:, :k], gray[-k:, -k:]]
    return sum(r.mean() < 35 for r in rogi) >= 3'''
    f = [Naglowek("5.", "Artefakty: czarna ramka i znaczniki chirurgiczne", 1),
         P("Część obrazów dermoskopowych ma postać okręgu pola widzenia otoczonego czarną ramką, część – pełnej "
           "prostokątnej klatki. Na obrazach występują też włosy, linijki, znaczniki chirurgiczne (fioletowy marker) "
           "i pęcherzyki żelu immersyjnego. Przykłady przedstawia rysunek 2.")]
    f += rysunek(2, "Przykłady obrazów i artefaktów w archiwum ISIC", RYS / "artefakty.png", 470, ZR_ISIC)
    f += [P("Do wykrywania ramki zastosowano prostą regułę narożników (listing 4), sprawdzoną wizualnie na arkuszach "
            "kalibracyjnych.")]
    f += [listing(kod, 4, "Detekcja czarnej ramki pola widzenia.")]
    f += [P(f"Udział obrazów z ramką wśród {n(D['ramka_n'])} pobranych kandydatów dermoskopowych różni się wyraźnie "
            f"między klasami: od {pr(rk['Znamię'])} dla znamion do {pr(rk['Czerniak'])} dla czerniaka; średnio "
            f"{pr(D['ramka_lagodne_zlosliwe']['lagodne'])} dla klas łagodnych i {pr(D['ramka_lagodne_zlosliwe']['zlosliwe'])} "
            f"dla złośliwych (rys. 3). Wśród zdjęć klinicznych ramka praktycznie nie występuje ({pr(D['ramka_klinika'], 1)}).")]
    f += rysunek(3, "Udział obrazów z czarną ramką wg klasy i wg źródła (linia przerywana – zdjęcia kliniczne)",
                 RYS / "ramka.png", 420, ZR_ISIC)
    f += [P(f"Ramka pochodzi przede wszystkim od konkretnych ośrodków: w Hospital Clínic de Barcelona ma ją "
            f"{pr(rz['Hospital Clínic de Barcelona']['udzial'])} obrazów, w Imperial College London "
            f"{pr(rz['Imperial College London']['udzial'])}, a w pozostałych dużych źródłach 1–5%. Ramka jest więc "
            "cechą dermatoskopu i ośrodka, a nie podziału „z urządzeniem / bez urządzenia” – zdecydowana większość "
            "obrazów bez ramki to również obrazy dermoskopowe. Ponieważ jej udział koreluje z klasą, model mógłby "
            "nauczyć się rozpoznawać ramkę (ośrodek) zamiast zmiany – jest to tzw. <i>shortcut learning</i>, opisany "
            "dla ciemnych narożników przez Pewtona i Yap [3]. Podobnie znaczniki chirurgiczne przesuwają decyzje sieci "
            "splotowej w stronę rozpoznania czerniaka [4]."),
          P("Dlatego w wariancie A przyjęto wyłącznie obrazy pełnej klatki, bez ramki i bez silnej winiety, co "
            "zrywa związek „ramka ↔ klasa” i odpowiada przykładom prowadzącego. Dopuszczono jedynie „ratowanie” obrazów "
            "przez przycięcie (p. 4.4): do kwadratu wpisanego w pole widzenia (ramka) albo do kwadratu wycentrowanego na "
            "zmianie (linijka, tekst lub marker na obrzeżu kadru). W pięciu klasach zbilansowanych żadne przycięcie nie "
            "weszło do zbioru końcowego (oryginały mają pierwszeństwo w rankingu); w uzupełnieniu plamy soczewicowatej "
            "jest ich {0} ({1}). Znaczniki, linijki i naklejki nie występują w żadnym pliku końcowym."
            .format(K["lentigo_przyciete"], ", ".join(f"{POW.get(k, k)} {v}" for k, v in K["przyciecia_wg_powodu"].items())))]
    return f


def rozdz6():
    drzewo = f'''zbiory/
├── A_wariant_glowny/                         # 5 klas × {N} obrazów dermoskopowych
│   ├── 0_znamie_barwnikowe_nevus/            # ISIC_xxxxxxx.jpg × {N} + OPIS.txt
│   ├── 1_brodawka_lojotokowa_seborrheic_keratosis/
│   ├── 2_czerniak_zlosliwy_melanoma/
│   ├── 3_rak_kolczystokomorkowy_scc/
│   ├── 4_rak_podstawnokomorkowy_bcc/
│   ├── metadane.csv  atrybucje_licencje.csv  README.md
├── A_uzupelnienie_lentigo/                   # klasa dodatkowa, {LEN} obrazów
│   └── plama_soczewicowata_lentigo/
└── B_dermatoskop_vs_klinika/                 # 5 klas × {M} par
    ├── B1_z_dermatoskopem/<klasa>/           # obraz dermoskopowy
    ├── B2_bez_dermatoskopu/<klasa>/          # ta sama zmiana, zdjęcie kliniczne
    ├── pary.csv  metadane.csv  atrybucje_licencje.csv  README.md'''
    pa = K["podzial_A"]
    tab = [["Klasa", "ID", "A: obrazy", "B1: obrazy", "B2: obrazy", "Potwierdzenie histopat. (A)"]]
    for k, idk in zip(KLASY[:5], range(5)):
        tab.append([k, str(idk), n(K["A_liczebnosci"][k]), n(K["B1_liczebnosci"][k]), n(K["B2_liczebnosci"][k]),
                    pr(ST[k]["histo"])])
    tab.append(["Plama soczewicowata (uzupełnienie)", "–", n(LEN), "–", "–", pr(ST["Plama soczewicowata"]["histo"], 1)])
    tab.append(["<b>Razem</b>", "", f"<b>{n(5 * N)} + {LEN}</b>", f"<b>{n(5 * M)}</b>", f"<b>{n(5 * M)}</b>", ""])
    f = [Naglowek("6.", "Struktura przygotowanych zbiorów", 1),
         Naglowek("6.1.", "Wariant główny A", 2),
         P("Strukturę katalogów pokazuje listing 5. Obrazy są niezmienionymi oryginałami z archiwum ISIC o nazwach "
           "<i>ISIC_xxxxxxx.jpg</i>. Każdy katalog klasy zawiera plik <i>OPIS.txt</i> z nazwą polską, angielską "
           "i łacińską, krótkim opisem klinicznym, ogólnie przyjętymi cechami dermatoskopowymi, listą etykiet ISIC, "
           "liczbą obrazów, rozkładem sposobów potwierdzenia rozpoznania, źródłami i licencjami.")]
    f += [listing(drzewo, 5, "Struktura katalogów przygotowanych zbiorów.")]
    f += [P("Plik <i>metadane.csv</i> zawiera dla każdego obrazu metadane ISIC, wszystkie metryki jakości, pHash, "
            "SHA-256 oraz proponowany podział <i>podzial_proponowany</i> (70/15/15, stratyfikacja po klasie, "
            "grupowanie po pacjencie – pacjent obecny w kilku klasach trafia zawsze do jednego podzbioru): "
            f"{pa['train']} / {pa['val']} / {pa['test']} obrazów. Liczności wszystkich wariantów zawiera tabela 8.")]
    f += tabela(8, "Liczności przygotowanych zbiorów", tab, [2.0, 0.4, 0.9, 0.9, 0.9, 1.3], ZR_ISIC, wyrownanie="LCRRRR")
    f += [P(f"Wszystkie {n(K['pliki_razem'])} pliki otwierają się poprawnie; porównanie pHash (odległość Hamminga ≤ 6) "
            "wewnątrz klas, między klasami i między wariantami nie wykazało duplikatów (w trakcie selekcji odrzucono "
            f"{D['duplikaty_pHash_w_selekcji']} kandydatów będących duplikatami już wybranych obrazów). W wariancie A "
            f"każda zmiana występuje dokładnie raz, a jeden pacjent wnosi do klasy najwyżej {K['maks_zmian_pacjenta_A']} zmiany.")]
    f += [Naglowek("6.2.", "Wariant porównawczy: z dermatoskopem / bez dermatoskopu", 2),
          P("Wariant B składa się z par: ta sama zmiana (ten sam <i>lesion_id</i>) sfotografowana dermatoskopem (B1) "
            "i zwykłym aparatem z bliska (B2, typ <i>clinical: close-up</i>). Pary zapisano w pliku <i>pary.csv</i>. "
            "Identyczny zestaw zmian w obu podzbiorach pozwoli w kolejnych etapach porównać klasyfikację na obu "
            "rodzajach obrazów bez wpływu różnic w doborze przypadków. Wariant B nie ma żadnej wspólnej zmiany "
            "z wariantem A, może więc służyć także jako niezależny zbiór testowy dla modelu uczonego na A. "
            f"Pominięto plamę soczewicowatą – w archiwum jest tylko {int(DOST[DK['Plama soczewicowata']]['zmiany_klin'])} zmian tej klasy "
            "ze zdjęciem klinicznym."),
          P(f"Ze względu na mało dostępnych par (brodawka łojotokowa i SCC) dla zdjęć klinicznych złagodzono próg "
            f"owłosienia (4,5%) i akceptowano zmiany małe lub blade, ale jednoznacznie widoczne – tak wyglądają "
            f"zdjęcia bez dermatoskopu (zmieniono {D['wizualna_rewizja_B2']} decyzji). Mimo to uzyskano {M} par na klasę, "
            "mniej niż zakładane 150. Wszystkie pary pochodzą z jednego źródła (MILK study team), co eliminuje różnice "
            f"międzyośrodkowe; mediana rozdzielczości obu podzbiorów to {D['B1_rozdz_med']} px. Przykładowe pary pokazuje rysunek 4.")]
    f += rysunek(4, "Przykładowe pary wariantu B: ta sama zmiana z dermatoskopem (góra) i bez niego (dół)",
                 RYS / "pary_B.png", 370, ZR_ISIC + " Kadr wycentrowany na zmianie tylko na potrzeby rysunku.")
    f += [P("Już na tych przykładach widać, czego dostarcza dermatoskop: siatkę barwnikową, struktury naczyniowe i barwy "
            "niebieskoszare, niewidoczne lub ledwo widoczne na zdjęciu klinicznym. Z drugiej strony zdjęcie kliniczne "
            "pokazuje kontekst (wypukłość, otaczającą skórę), co uzasadnia porównanie obu wariantów.")]
    return f


def rozdz7():
    tab = [["Klasa", "Hist.", "Źródła", "Największe źródło", "Wiek (Q1–Q3)", "K / M", "Rozdz. [px]", "Licencja NC"]]
    for k in KLASY:
        s = ST[k]
        top = s["top_zrodlo"].replace("MILK study team", "MILK").replace("Anonymous", "anonimowe").replace("Memorial Sloan Kettering Cancer Center", "MSKCC")
        tab.append([k, pr(s["histo"]), str(s["zrodla"]), f"{top} ({pr(s['top_udzial'])})",
                    f"{s['wiek_med']:.0f} ({s['wiek_q1']:.0f}–{s['wiek_q3']:.0f})",
                    f"{pr(s['kobiety'])} / {pr(s['mezczyzni'])}", s["rozdz_med"], pr(s["cc_by_nc"])])
    f = [Naglowek("7.", "Charakterystyka uzyskanego zbioru", 1),
         P("Rysunek 5 przedstawia po pięć losowych przykładów z każdej klasy w układzie przykładu prowadzącego: "
           "nazwa klasy zielona dla zmian łagodnych i czerwona dla złośliwych, nazwa angielska kursywą, numer klasy "
           "na niebiesko. Kadr wycentrowany na zmianie zastosowano tylko na rysunku – pliki zbioru są niezmienione.")]
    f += [P("Na rysunku 5 widać, że znamiona w zbiorze nie są „podręcznikowo” symetryczne – to zmiany wycięte jako "
            "podejrzane, w tym znamiona dysplastyczne. Utrudnia to klasyfikację, ale odpowiada rzeczywistemu problemowi "
            f"odróżniania znamienia od wczesnego czerniaka. W klasie czerniaka znalazło się {INSITU} czerniaków in situ "
            f"({pr(INSITU / N)}), {CZ.get('Melanoma Invasive', 0)} inwazyjnych i {CZ.get('Melanoma, NOS', 0)} bez "
            "określonego podtypu. Statystyki klas zestawiono w tabeli 9.")]
    f += tabela(9, "Charakterystyka klas wariantu A i uzupełnienia", tab, [1.6, 0.5, 0.55, 1.3, 0.85, 0.85, 0.85, 0.7],
                ZR_ISIC + " Hist. – potwierdzenie histopatologiczne; wiek – mediana (Q1–Q3); K / M – kobiety / mężczyźni "
                "(reszta: brak danych); rozdz. – mediana rozdzielczości; licencja NC – udział CC-BY-NC.", wyrownanie="LRRLCCCR", rozmiar=7.6)
    f += rysunek(5, "Przykładowe obrazy klas wariantu A i uzupełnienia (kadr wycentrowany na zmianie)",
                 RYS / "przyklady_klas.png", 350, ZR_ISIC)
    f += [P(f"Klasy różnią się wiekiem pacjentów (rys. 6): znamiona dotyczą osób młodszych (mediana "
            f"{ST['Znamię barwnikowe']['wiek_med']:.0f} lat), a SCC i BCC – najstarszych (mediana "
            f"{ST['Rak kolczystokomórkowy']['wiek_med']:.0f} lat); różnią się też lokalizacją (SCC i BCC częściej na głowie, "
            "szyi i kończynach, znamiona głównie na tułowiu). Takie różnice są naturalne klinicznie, ale oznaczają, że "
            "model korzystający z metadanych mógłby opierać się na wieku zamiast na obrazie. Rozdzielczość jest różna "
            f"w zależności od źródła (mediany klas od {min((ST[k] for k in KLASY[:5]), key=lambda x: x['min_bok_med'])['rozdz_med']} do "
            f"{ST['Brodawka łojotokowa']['rozdz_med']} px), dlatego obrazy trzeba będzie ujednolicić we wstępnym "
            "przetwarzaniu. Ponad połowa obrazów ma licencję CC-BY-NC (wyłącznie użytek niekomercyjny), co wystarcza "
            "do celów dydaktycznych.")]
    f += rysunek(6, "Rozkład wieku i lokalizacji anatomicznej w klasach wariantu A", RYS / "rozklady.png", 345, ZR_ISIC)
    return f


def rozdz8():
    f = [Naglowek("8.", "Podsumowanie i wnioski", 1),
         P(f"Przygotowano udokumentowany, odtwarzalny zbiór obrazów zmian skórnych z archiwum ISIC: wariant główny A "
           f"(5 klas × {N} obrazów dermoskopowych – docelowo 400–450 na klasę – 2 łagodne i 3 złośliwe, plus uzupełnienie {LEN} obrazów plamy "
           f"soczewicowatej) oraz wariant porównawczy B (5 klas × {M} par „z dermatoskopem / bez dermatoskopu”). "
           "Każdy obraz przeszedł filtry metadanych, automatyczną kontrolę jakości i weryfikację wizualną; zbiory "
           "nie zawierają duplikatów, ramek, znaczników ani linijek, a jedna zmiana jest reprezentowana jednym obrazem. "
           "Wszystkie pliki wariantu A i uzupełnienia sprawdzono wzrokowo według jednej rubryki (runda 2)."),
         P("<b>Ograniczenia.</b>")]
    f += punkty([
        f"Liczność {N} obrazów na klasę mieści się w docelowym przedziale 400–450, ale w SCC wymagała wyczerpania "
        "praktycznie całej puli archiwum; plama soczewicowata pozostała poza zbiorem zbilansowanym, a wariant B ma "
        "100 zamiast 150 par na klasę.",
        f"Przycięcia zmieniają skalę zmiany w kadrze (zmiana zajmuje większą część obrazu niż w oryginale). W pięciu "
        f"klasach zbilansowanych ich udział wynosi 0%, w uzupełnieniu plamy soczewicowatej "
        f"{pr(K['lentigo_przyciete'] / LEN, 1)}; informację o przycięciu i położenie kadru zawiera <i>metadane.csv</i>.",
        "Progi automatycznej kontroli jakości w rundzie 2 złagodzono; skompensowano to weryfikacją wizualną 100% plików "
        "według jednej rubryki, ale ocena wzrokowa jest subiektywna i była wykonana przez jedną osobę.",
        "Etykiety ISIC zawierają szum (np. „Melanoma, NOS” bez podtypu, część brodawek potwierdzona konsensusem).",
        f"Udział źródeł jest nierówny (największe źródło stanowi {pr(min(ST[k]['top_udzial'] for k in KLASY))}–"
        f"{pr(max(ST[k]['top_udzial'] for k in KLASY))} klasy), a wariant B pochodzi z jednego ośrodka.",
        "Obrazy bez <i>lesion_id</i> / <i>patient_id</i> traktowano jako osobne zmiany i osobnych pacjentów – nie można "
        "wykluczyć, że część z nich dotyczy tej samej osoby.",
        "Weryfikację wizualną przeprowadzono na miniaturach 150–250 px (przypadki graniczne w powiększeniu); drobne artefakty "
        "mogą być niewidoczne w tej skali."])
    f += [P("<b>Dalsze kroki</b> (zgodnie ze schematem z rys. 2.6 materiałów [1]): wstępne przetwarzanie (ujednolicenie "
            "rozdzielczości i barw, usuwanie resztkowych włosów algorytmem DullRazor lub filtracją medianową), "
            "segmentacja zmiany, ekstrakcja cech ABCD, cech koloru i tekstury, a następnie klasyfikacja metodami SVM "
            "i k-NN oraz siecią splotową – z podziałem zbioru grupowanym po pacjencie. Wariant B posłuży do porównania "
            "skuteczności na obrazach dermoskopowych i klinicznych oraz jako niezależny zbiór testowy.")]
    lit = [
        "[1] <i>Wybrane problemy modelowania predykcyjnego</i>, rozdz. 2 „Diagnostyka techniczna i medyczna”, s. 15–25 "
        "(materiały do zajęć).",
        "[2] ISIC Archive, https://www.isic-archive.com; API: https://api.isic-archive.com/api/v2/ (dostęp: 19.10.2026).",
        "[3] Pewton S.W., Yap M.H., <i>Dark Corner on Skin Lesion Image Dataset: Does It Matter?</i>, "
        "CVPR Workshops 2022.",
        "[4] Winkler J.K., Fink C., Toberer F. i in., <i>Association Between Surgical Skin Markings in Dermoscopic Images "
        "and Diagnostic Performance of a Deep Learning Convolutional Neural Network for Melanoma Recognition</i>, "
        "JAMA Dermatology 2019, 155(10), s. 1135–1141."]
    f += [KeepTogether([Naglowek("", "Literatura", 1)] + [Paragraph(t, S_LIT) for t in lit])]
    return f


def tresc():
    return rozdz1() + rozdz2() + rozdz3() + rozdz4() + rozdz5() + rozdz6() + rozdz7() + rozdz8()


if __name__ == "__main__":
    wyj = TU / "Sprawozdanie_lab1_Kropyva_Lipsha.pdf"
    spis = zbuduj(wyj, META, tresc)
    for s in spis:
        print(s)
