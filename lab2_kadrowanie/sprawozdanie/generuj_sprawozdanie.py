"""Generator sprawozdania z lab 2 (ReportLab) – forma zgodna z lab 1, liczby wyłącznie z dane.json."""
import json
from pathlib import Path

from reportlab.platypus import KeepTogether, Paragraph

from uklad import (S_LIT, S_PUNKT, S_TEKST, Naglowek, listing, rysunek, tabela, zbuduj)

TU = Path(__file__).resolve().parent
ROOT = TU.parent
RYS = TU / "rysunki"
D = json.loads((TU / "dane.json").read_text(encoding="utf-8"))

META = dict(
    PRZEDMIOT="Naukowy projekt zespołowy",
    TYP_DOKUMENTU="Sprawozdanie z laboratorium nr 2",
    TYTUL="Kadrowanie obszaru zmian skórnych i konwersja obrazów do skali szarości (8 bitów na piksel)",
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
ZR_WL = "opracowanie własne."
ZR_ISIC = "opracowanie własne na podstawie obrazów ISIC Archive."


def n(x):
    """Liczba całkowita z odstępem tysięcy (zapis polski)."""
    return f"{int(x):,}".replace(",", " ")


def pr(x, miejsca=0):
    return f"{x * 100:.{miejsca}f}".replace(".", ",") + "%"


def dz(x, miejsca=1):
    return f"{x:.{miejsca}f}".replace(".", ",")


def P(t):
    return Paragraph(t, S_TEKST)


def punkty(lista):
    return [Paragraph(t, S_PUNKT, bulletText="•") for t in lista]


PAR = D["parametry"]
TK = D["tabela_klas"]
WAR = {"A": "A – wariant główny", "L": "A – uzupełnienie (lentigo)", "B1": "B1 – z dermatoskopem",
       "B2": "B2 – bez dermatoskopu"}
BUD = D["budowa_podsumowanie"]
ZA, ZL, ZB = D["zbior_A"], D["zbior_L"], D["zbior_B"]
SKROT = {0: "Znamię", 1: "Brodawka łoj.", 2: "Czerniak", 3: "SCC", 4: "BCC", 5: "Lentigo"}
SUMA = {k: sum(r[k] for r in TK) for k in ["wejscie", "pewne_auto", "niepewne_auto", "przyjete", "odrzucone",
                                            "akc_zmiana", "tryb_Z", "tryb_T"]}
ODRZ_KODY = D["odrzucenia_kody"]
ODRZ_G = sum(v for k, v in ODRZ_KODY.items() if k.startswith("granica"))
PARY_B = ZB["pliki"] // 2
TA = [r for r in TK if r["wariant"] == "A"]
MIN_A = min(TA, key=lambda r: r["przyjete"])


def rozdz1():
    f = [Naglowek("1.", "Wstęp i cel pracy", 1),
         P("Laboratorium 2 kontynuuje pracę nad zbiorem obrazów zmian skórnych przygotowanym w laboratorium 1 "
           "z archiwum ISIC. Celem było wycięcie z każdego obrazu obszaru zmiany wraz z niewielkim fragmentem "
           "otaczającej skóry, konwersja kadrów do skali szarości o głębi 8 bitów na piksel oraz utworzenie nowego, "
           "udokumentowanego zbioru z indeksami i legendą."),
         Naglowek("1.1.", "Cel i zakres zadania", 2),
         P("Zgodnie z wytycznymi prowadzącego: (1) wycinany jest obszar, w którym znajduje się zmiana, z niewielkim "
           "marginesem wokół niej; (2) obrazy wynikowe są monochromatyczne, 8 bitów na piksel; (3) powstaje nowy "
           "projekt z tymi samymi obrazami opatrzonymi dopiskiem <i>crop</i>, z indeksami zamiast długich nazw "
           "i legendą opisującą, co oznacza każdy indeks; (4) kadry mogą mieć różny rozmiar – sprowadzenie do ok. "
           "100×100 px nastąpi na kolejnych zajęciach; (5) obrazy, na których nie da się określić, gdzie zaczyna się "
           "zmiana (np. z linijką przy zmianie), są usuwane; (6) gdy zmiana zajmuje cały kadr, wycinany jest kwadrat "
           "w całości wypełniony zmianą – na potrzeby późniejszej analizy tekstury."),
         Naglowek("1.2.", "Miejsce w schemacie automatycznej diagnostyki", 2),
         P("W materiałach do zajęć [1] ogólna budowa automatycznego systemu diagnostyki medycznej (rys. 2.6) obejmuje: "
           "akwizycję obrazów, wstępne przetwarzanie, ekstrakcję istotnych cech diagnostycznych, model klasyfikacyjny "
           "i diagnozę; dla dermatoskopii wymieniono etapy: akwizycja obrazu, przetwarzanie wstępne, segmentacja, "
           "ekstrakcja cech oraz klasyfikacja. Laboratorium 1 odpowiadało akwizycji, niniejsza praca – wstępnemu "
           "przetwarzaniu i segmentacji. Cechy tekstury oparte są głównie na macierzy gradientu obrazu oraz macierzy "
           "przejść tonalnych [1]; liczy się je na obrazie jednokanałowym o skończonej liczbie poziomów jasności. "
           "Głębia 8 bitów daje 256 poziomów – standardowy rozmiar macierzy przejść tonalnych [10].")]
    return f


def rozdz2():
    wiersze = [["Wariant", "Klasy", "Obrazy", "Rodzaj obrazów"]]
    for w, opis in [("A", "dermoskopowe, 5 klas"), ("L", "dermoskopowe, plama soczewicowata"),
                    ("B1", "dermoskopowe (pary z B2)"), ("B2", "kliniczne, 600×450 px")]:
        g = [r for r in TK if r["wariant"] == w]
        wiersze.append([WAR[w], ", ".join(str(r["klasa_id"]) for r in g), n(sum(r["wejscie"] for r in g)), opis])
    wiersze.append(["Razem", "", n(D["wejscie"]), ""])
    f = [Naglowek("2.", "Dane wejściowe", 1),
         P(f"Danymi wejściowymi są wszystkie {n(D['wejscie'])} obrazy zbiorów z laboratorium 1 [8], pochodzące z archiwum ISIC [2] (tabela 1). Przed "
           "przetwarzaniem sprawdzono, że każdy plik istnieje i ma sumę SHA-256 zgodną z metadanymi z lab 1 "
           f"({n(D['wejscie'])}/{n(D['wejscie'])} zgodnych); projekt z lab 1 pozostał niezmieniony (tylko odczyt).")]
    f += tabela(1, "Zbiory wejściowe z laboratorium 1", wiersze, [1.6, 0.7, 0.6, 1.6], ZR_ISIC, "LCRL")
    f += [P("Obrazy pochodzą z wielu ośrodków i dermatoskopów, a ich rozdzielczość waha się od 600×450 do 6801×4460 px. "
            "Ta sama zmiana zajmuje więc na różnych obrazach od kilkudziesięciu do kilku tysięcy pikseli – dlatego "
            "kadry mają różne rozmiary, a ich ujednolicenie zaplanowano na kolejne zajęcia.")]
    return f


def rozdz3():
    met = [["Metoda", "Zasada działania", "Zastosowanie"],
           ["K1 „ciemność”", "próg Otsu [3] na min(L*, B) – metoda z lab 1", "zmiany ciemne, barwnikowe"],
           ["K2 „kolor”", "ΔE76 (CIELAB) od mediany skóry w pierścieniu brzegowym, próg Otsu", "zmiany różowe, czerwone"],
           ["K3 GrabCut", "modele GMM koloru + gładkość granicy [4], inicjalizacja zgodnością K1 i K2", "doprecyzowanie granicy"],
           ["K4 „od środka”", "wyrównanie oświetlenia (mediana tła), ΔE, Otsu w oknie centralnym, składowa najbliższa "
                              "środka + lokalny GrabCut", "zdjęcia kliniczne B2"]]
    progi = [["Kryterium", "Próg", "Znaczenie"],
             ["zgodność metod (IoU z inną metodą)", f"≥ {dz(PAR['PROG_ZGODNOSCI'], 2)}", "co najmniej dwie metody wskazują ten sam obszar"],
             ["kontrast granicy", f"≥ {dz(PAR['PROG_KONTRASTU'])} ΔE", "granica zmiany widoczna"],
             ["zwartość maski", "≥ 0,15", "maska nie jest postrzępiona"],
             ["wielkość zmiany", f"≥ {PAR['MIN_ZMIANA_PX']} px", "zmiana nie jest artefaktem"],
             ["kwadrat T", "nie za mały względem zmiany", "kadr tekstury reprezentatywny"]]
    pow_ = sorted(D["powody_niepewnosci"].items(), key=lambda kv: -kv[1])[:4]
    kod = '''if dot <= prog_dotyku and max(bw, bh) <= min(W, H):      # tryb Z
    bok = max(max(bw, bh) * (1 + 2 * margines), min_bok)
    bok = min(bok, min(W, H))
    cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
    x0 = int(round(np.clip(cx - bok / 2, 0, W - bok)))
    y0 = int(round(np.clip(cy - bok / 2, 0, H - bok)))
    b = min(int(round(bok)), W - x0, H - y0)
    return (x0, y0, x0 + b, y0 + b), "Z", met
k = kwadrat_w_masce(m, pokrycie_t)                     # tryb T
x, y, b = k                                            # kwadrat ≥ 97% w masce
x0, y0, bb = int(round(x * s)), int(round(y * s)), int(round(b * s))
return (x0, y0, x0 + bb, y0 + bb), "T", met'''
    f = [Naglowek("3.", "Metoda wyznaczania kadru", 1),
         P("Kadr wyznaczano automatycznie w czterech krokach: przetwarzanie wstępne, segmentacja kilkoma metodami, "
           "ocena pewności i wyznaczenie kwadratowego kadru (rys. 1). Zastosowano wyłącznie klasyczne metody "
           "przetwarzania obrazów (biblioteka OpenCV [9]), zgodnie z materiałami do zajęć.")]
    f += rysunek(1, "Schemat przetwarzania obrazu", RYS / "schemat.png", 440, ZR_WL)
    f += [Naglowek("3.1.", "Przetwarzanie wstępne", 2),
          P(f"Analizę prowadzono na obrazie roboczym zmniejszonym do {PAR['DL']} px (dłuższy bok); kadr wycinano potem "
            "z oryginału w pełnej rozdzielczości. Wyznaczano maskę pola widzenia (bez czarnej ramki i winiety "
            "dermatoskopu). Włosy wykrywano filtrem morfologicznym black-hat z odrzuceniem składowych niewydłużonych "
            "i usuwano metodą inpaintingu Telei [6] – analogicznie do algorytmu DullRazor [5]. Usunięcie włosów służy "
            "wyłącznie segmentacji: zapisany kadr nie jest retuszowany.")]
    f += [Naglowek("3.2.", "Segmentacja i wybór maski", 2),
          P("Żadna pojedyncza metoda nie jest poprawna dla wszystkich klas: ciemne znamiona i czerniaki dobrze "
            "wydziela próg jasności, a różowe, rozlane SCC i BCC – dopiero odległość barwna od skóry. Dlatego dla "
            "każdego obrazu liczono cztery maski (tabela 2) i wybierano tę o największej sumie IoU z pozostałymi; "
            "dla zdjęć klinicznych B2 – maskę K4. Małe maski przyklejone do krawędzi (odblaski lampy) odrzucano.")]
    f += tabela(2, "Metody segmentacji", met, [1.0, 2.6, 1.3], ZR_WL)
    wa = D["wybor_auto_metoda"]
    f += [P(f"Wybór automatyczny padł na K1 w {n(wa.get('1', 0))}, K2 w {n(wa.get('2', 0))}, K3 w {n(wa.get('3', 0))} "
            f"i K4 w {n(wa.get('4', 0))} przypadkach. Przewaga GrabCut (K3) wynika z tego, że zwykle zgadza się zarówno "
            "z K1, jak i z K2. Rysunek 2 pokazuje kandydatów kadru dla przykładowych obrazów.")]
    f += rysunek(2, "Kandydaci kadru wyznaczeni różnymi metodami segmentacji", RYS / "kandydaci.png", 440, ZR_ISIC)
    f += [Naglowek("3.3.", "Ocena pewności", 2),
          P("Kadr uznawano za „pewny”, gdy spełnione były wszystkie kryteria z tabeli 3; w przeciwnym razie za "
            "„niepewny” z listą przyczyn.")]
    f += tabela(3, "Kryteria pewności kadru", progi, [1.6, 1.1, 2.2], ZR_WL, "LCL")
    f += [P(f"Automatycznie jako pewne oceniono {n(D['pewne_auto'])} obrazów ({pr(D['pewne_auto'] / D['wejscie'])}), "
            f"jako niepewne {n(D['niepewne_auto'])}. Najczęstsze przyczyny niepewności: "
            + "; ".join(f"{k} ({n(v)})" for k, v in pow_) + ". Niski kontrast granicy dotyczył głównie SCC i BCC.")]
    f += [Naglowek("3.4.", "Kadr kwadratowy: tryby Z i T", 2),
          P(f"Kadr jest zawsze kwadratem, aby późniejsze skalowanie do ok. 100×100 px nie zniekształcało proporcji. "
            f"<b>Tryb Z</b> (zmiana + margines): cała zmiana i margines {pr(PAR['MARGINES'])} dłuższego boku prostokąta "
            f"otaczającego z każdej strony, bok co najmniej {PAR['MIN_BOK']} px. <b>Tryb T</b> (tekstura): gdy zmiana "
            f"dotyka krawędzi pola widzenia (≥ {pr(PAR['PROG_DOTYKU'])} obwodu maski) lub jest większa od krótszego boku "
            f"obrazu – największy kwadrat leżący w ≥ {pr(PAR['POKRYCIE_T'])} wewnątrz maski (polecenie 6). Dodatkowo "
            f"do ręcznego wyboru dostępny był kandydat C – kwadrat centralny o boku {pr(PAR['CENTRAL_FRAKCJA'])} "
            "krótszego boku obrazu (listing 1, rys. 3).")]
    f += [listing(kod, 1, "Wyznaczanie kadru w trybach Z i T (fragment funkcji wyznacz_kadr).")]
    f += rysunek(3, "Przykłady kadrów w trybie Z (zmiana + margines) i T (tekstura)", RYS / "tryby.png", 420, ZR_ISIC)
    return f


def rozdz4():
    f = [Naglowek("4.", "Konwersja do skali szarości (8 bitów na piksel)", 1),
         P("Wycięty kadr konwertowano do skali szarości wg zalecenia ITU-R BT.601 [7]: "
           "L = 0,299·R + 0,587·G + 0,114·B (funkcja <i>convert(\"L\")</i> biblioteki Pillow). Wynik zapisano w formacie "
           f"PNG w trybie „L” – 8 bitów na piksel, 256 poziomów, bezstratnie. Kadry o boku większym niż {PAR['MAKS_BOK']} px "
           f"zmniejszano do {PAR['MAKS_BOK']} px filtrem Lanczosa; współrzędne kadru w oryginale zapisano w legendzie, "
           "więc kadr można odtworzyć w pełnej rozdzielczości (także w kolorze).")]
    f += rysunek(4, "Kadr barwny i ten sam kadr po konwersji do skali szarości", RYS / "konwersja.png", 400, ZR_ISIC)
    f += [P("Zmiany ciemne (znamiona, czerniaki) zachowują w luminancji wysoki kontrast. Zmiany różowe i czerwone "
            "(część SCC i BCC) różnią się od skóry głównie barwą, a nie jasnością, dlatego w skali szarości ich granica "
            "i struktury naczyniowe są słabiej widoczne – to istotne ograniczenie dla dalszej klasyfikacji.")]
    return f


def rozdz5():
    kody = [["Kod", "Przyczyna odrzucenia", "Liczba"]]
    skr = {"granica": "G", "zmiana zbyt mała": "S", "linijka": "L", "pęcherzyki": "P", "marker": "M", "tekst": "X"}
    for k, v in sorted(ODRZ_KODY.items(), key=lambda kv: -kv[1]):
        kod = next((c for p, c in skr.items() if k.startswith(p)), "–")
        kody.append([kod, k, n(v)])
    kody.append(["", "Razem", n(sum(ODRZ_KODY.values()))])
    f = [Naglowek("5.", "Weryfikacja wizualna i kryteria odrzucenia", 1),
         P(f"Wyniki automatyczne naniesiono na {D['arkusze']} arkusze kontrolne: arkusze P (kadry pewne, 35 na arkusz: "
           "oryginał z kadrem i konturem maski oraz kadr w skali szarości) i arkusze D (kadry niepewne, 20 na arkusz: "
           "oryginał ze wszystkimi kandydatami K1–K4, T, C). Ocenę prowadzono według jednej rubryki dla wszystkich "
           "klas: akceptacja kadru automatycznego, wybór innego kandydata albo odrzucenie z kodem przyczyny "
           "(G – niejednoznaczna granica zmiany, L – linijka, M – marker, X – tekst/data, S – zmiana zbyt mała, "
           "P – pęcherzyki itd.). Zgodnie z poleceniem prowadzącego wątpliwość prowadziła do odrzucenia, natomiast "
           "rozlana zmiana wypełniająca kadr – do wyboru kadru tekstury (T/C), a nie do odrzucenia."),
         P("<b>Zakres weryfikacji.</b> Ze względu na ograniczony czas weryfikacja wizualna objęła wyłącznie "
           f"{n(D['niepewne_auto'])} kadrów niepewnych (arkusze D). {n(D['pewne_auto'])} kadrów pewnych przyjęto "
           "automatycznie, bez oglądania. Arkusze D oceniano równolegle w sześciu porcjach z przemieszanymi klasami; "
           "dwa arkusze (40 kafli) sprawdzono krzyżowo – zgodność wyniosła ok. 90%, rozbieżności dotyczyły wyboru "
           "kandydata w przypadkach granicznych. Kadry pewne mogą więc zawierać pojedyncze artefakty (np. linijkę), "
           "których kryteria automatyczne nie wykrywają.")]
    f += tabela(4, "Odrzucenia w weryfikacji wizualnej według przyczyn", kody, [0.4, 3.6, 0.7], ZR_WL, "CLR")
    f += [P(f"Dominującą przyczyną odrzucenia była niejednoznaczna granica zmiany (kod G: {n(ODRZ_G)} obrazów). "
            f"W {n(SUMA['akc_zmiana'])} przypadkach zaakceptowano innego kandydata niż automatyczny – najczęściej "
            "ciaśniejszą ramkę obejmującą zmianę albo kadr C dla zmiany rozlanej. Rysunek 5 przedstawia wynik "
            f"w klasach wariantu A; najwięcej odrzucono w SCC (przyjęto {MIN_A['przyjete']} z {MIN_A['wejscie']}) "
            "i BCC – zmiany te mają najsłabszy kontrast z otaczającą skórą.")]
    f += rysunek(5, "Wynik weryfikacji w klasach wariantu A i uzupełnienia", RYS / "lejek.png", 430, ZR_WL)
    return f


def rozdz6():
    drzewo = '''zbiory/
├── A_wariant_glowny_crop/          (+ A_wariant_glowny_crop.zip)
│   ├── 0_znamie_barwnikowe_nevus/0_0001_crop.png …
│   ├── 1_brodawka_lojotokowa_seborrheic_keratosis/ …
│   ├── 2_czerniak_zlosliwy_melanoma/ …
│   ├── 3_rak_kolczystokomorkowy_scc/ …
│   ├── 4_rak_podstawnokomorkowy_bcc/ …
│   ├── legenda.csv, legenda_klas.csv, odrzucone.csv
│   └── atrybucje_licencje.csv, README.md   (OPIS.txt w każdej klasie)
├── A_uzupelnienie_lentigo_crop/    (+ ZIP)
└── B_dermatoskop_vs_klinika_crop/  (+ ZIP)
    ├── B1_z_dermatoskopem/ …   B2_bez_dermatoskopu/ …
    └── pary.csv, legenda.csv, …'''
    lic = [["Wariant / klasa", "Wejście", "Przyjęte", "Odrzucone", "Z", "T"]]
    for r in TK:
        lic.append([f"{r['wariant']} {r['klasa_id']} {SKROT[r['klasa_id']]}", r["wejscie"], r["przyjete"],
                    r["odrzucone"], r["tryb_Z"], r["tryb_T"]])
    lic.append(["Razem", n(SUMA["wejscie"]), n(SUMA["przyjete"]), n(SUMA["odrzucone"]), n(SUMA["tryb_Z"]),
                n(SUMA["tryb_T"])])
    kol = [["Kolumna legendy", "Zawartość"],
           ["indeks, plik, klasa_id, nr_w_klasie", "indeks kadru, ścieżka PNG, klasa i numer w klasie"],
           ["isic_id, plik_lab1, lesion_id, patient_id", "obraz źródłowy ISIC i plik z lab 1"],
           ["x0, y0, x1, y1, bok_zrodlowy_px, bok_px", "kadr w pikselach oryginału, bok przed i po skalowaniu"],
           ["tryb_kadru, kandydat, zmiana_kandydata", "Z/T, metoda (1–4, T, C), czy zmieniono wybór automatyczny"],
           ["zgodnosc_metod, kontrast_granicy, pewny_auto", "metryki pewności automatycznej"],
           ["weryfikacja", "arkusz:pozycja decyzji wizualnej"],
           ["podzial_proponowany, podzbior_zbilansowany", "podział z lab 1; propozycja podzbioru zbilansowanego (A)"],
           ["sha256_png, copyright_license, attribution", "suma kontrolna kadru, licencja i źródło"]]
    f = [Naglowek("6.", "Struktura przygotowanych zbiorów", 1),
         P("Utworzono nowy katalog <i>zbiory/</i> z trzema zbiorami o nazwach z dopiskiem <i>_crop</i> (listing 2). "
           "Pliki nazwano indeksami <i>&lt;k&gt;_&lt;NNNN&gt;_crop.png</i> (k – identyfikator klasy, NNNN – numer w klasie "
           "według isic_id; w wariancie B według lesion_id). Plama soczewicowata otrzymała identyfikator klasy 5.")]
    f += [listing(drzewo, 2, "Struktura katalogów przygotowanych zbiorów.")]
    f += tabela(5, "Najważniejsze kolumny pliku legenda.csv", kol, [2.0, 2.6], ZR_WL)
    f += [P(f"W wariancie B ta sama nazwa pliku w B1 i B2 oznacza tę samą zmianę; para trafiała do zbioru tylko wtedy, "
            f"gdy przyjęto oba kadry – uzyskano {n(PARY_B)} kompletnych par. Liczności zbiorów zawiera tabela 6.")]
    f += tabela(6, "Liczności kadrów według wariantów i klas", lic, [1.8, 0.7, 0.7, 0.75, 0.6, 0.6], ZR_WL,
                "LRRRRR", rozmiar=8.0)
    f += [P(f"Łącznie przyjęto {n(SUMA['przyjete'])} z {n(SUMA['wejscie'])} obrazów ({pr(SUMA['przyjete'] / SUMA['wejscie'])}). "
            f"W wariancie B liczba plików ({n(ZB['pliki'])}) jest mniejsza od sumy przyjętych kadrów B1 i B2, bo pary "
            "niekompletne usunięto w całości. Końcowa kontrola (skrypt 06_kontrola.py) potwierdziła dla wszystkich "
            "zbiorów: PNG 8 bit w skali szarości, kwadrat, zgodność legendy z plikami, sumy SHA-256, brak duplikatów, "
            "rozliczenie wszystkich obrazów wejściowych i poprawność archiwów ZIP.")]
    return f


def rozdz7():
    roz = [["Zbiór", "Pliki", "Bok min [px]", "Bok mediana [px]", "Bok maks. [px]", f"Zmniejszone do {PAR['MAKS_BOK']} px"]]
    for nazwa, z in [("A_wariant_glowny_crop", ZA), ("A_uzupelnienie_lentigo_crop", ZL),
                     ("B_dermatoskop_vs_klinika_crop", ZB)]:
        roz.append([nazwa, n(z["pliki"]), z["bok_px_min"], dz(z["bok_px_med"], 0), z["bok_px_max"], n(z["zmniejszone"])])
    f = [Naglowek("7.", "Charakterystyka uzyskanych kadrów", 1),
         P("Rysunek 6 pokazuje losowe kadry z każdej klasy w układzie przykładu z zajęć, już w skali szarości.")]
    f += rysunek(6, "Przykładowe kadry klas 0–5 w skali szarości", RYS / "przyklady_klas.png", 400, ZR_ISIC)
    f += tabela(7, "Rozmiary kadrów", roz, [2.0, 0.6, 0.7, 0.8, 0.7, 0.9], ZR_WL, "LRRRRR")
    f += [P(f"Rozmiar kadru zależy od wielkości zmiany i rozdzielczości źródła: mediana boku wynosi "
            f"{dz(ZA['bok_px_med'], 0)} px w wariancie A, {dz(ZL['bok_px_med'], 0)} px dla plamy soczewicowatej i "
            f"{dz(ZB['bok_px_med'], 0)} px w wariancie B (zdjęcia kliniczne 600×450 px). Najmniejszy kadr ma "
            f"{min(ZA['bok_px_min'], ZL['bok_px_min'], ZB['bok_px_min'])} px, więc docelowe ~100×100 px będzie wymagało "
            "w kilku przypadkach powiększenia (rys. 7).")]
    f += rysunek(7, "Rozkład boku kadrów w klasach", RYS / "rozmiary.png", 420, ZR_WL)
    f += rysunek(8, "Przykładowe pary kadrów wariantu B: z dermatoskopem (B1) i bez (B2)", RYS / "pary_B.png", 400, ZR_ISIC)
    f += [P("W parach B kadr dermoskopowy pokazuje strukturę zmiany w dużym powiększeniu, a kadr kliniczny – tę samą "
            "zmianę z mniejszą liczbą szczegółów; zbiór pozwoli porównać klasyfikację obu rodzajów obrazów.")]
    return f


def rozdz8():
    f = [Naglowek("8.", "Podsumowanie i wnioski", 1),
         P(f"Wszystkie {n(D['wejscie'])} obrazy z laboratorium 1 poddano automatycznej segmentacji i kadrowaniu; "
           f"przyjęto {n(SUMA['przyjete'])} kadrów kwadratowych w skali szarości (PNG, 8 bitów na piksel), w tym "
           f"{n(SUMA['tryb_T'])} kadrów tekstury. Powstały trzy zbiory z indeksami, legendą, listą odrzuconych obrazów "
           f"i archiwami ZIP. W każdej klasie wariantu A pozostało co najmniej {MIN_A['przyjete']} kadrów."),
         P("<b>Ograniczenia.</b>")]
    f += punkty([
        "Weryfikacją wizualną objęto tylko kadry niepewne; kadry pewne przyjęto automatycznie, więc mogą zawierać "
        "pojedyncze artefakty (np. linijkę przy zmianie). Wskazane jest uzupełnienie przeglądu arkuszy P.",
        "Segmentacja klasyczna jest zawodna dla rozlanych, różowych SCC i BCC – stąd najwięcej odrzuceń w tych klasach "
        "i nierówne liczności klas; kolumna <i>podzbior_zbilansowany</i> wskazuje zbilansowany podzbiór (SEED = 2026).",
        "Konwersja do luminancji obniża kontrast zmian różowych i czerwonych względem skóry.",
        "Skala (mm/px) różni się między dermatoskopami, więc rozmiar kadru nie odpowiada rozmiarowi zmiany."])
    f += [P("<b>Dalsze kroki:</b> skalowanie kadrów do ok. 100×100 px (dobór interpolacji, osobne traktowanie kadrów "
            "Z i T), ekstrakcja cech tekstury z macierzy przejść tonalnych [10] i gradientu, klasyfikacja metodami "
            "z materiałów [1] z podziałem grupowanym po pacjencie (lab 1).")]
    lit = [
        "[1] <i>Wybrane problemy modelowania predykcyjnego</i>, rozdz. 2 „Diagnostyka techniczna i medyczna”, s. 16–26 "
        "(materiały do zajęć).",
        "[2] ISIC Archive, https://www.isic-archive.com (dostęp: 19.10.2026).",
        "[3] Otsu N., <i>A Threshold Selection Method from Gray-Level Histograms</i>, IEEE Transactions on Systems, Man, "
        "and Cybernetics, 9(1), 1979, s. 62–66.",
        "[4] Rother C., Kolmogorov V., Blake A., <i>„GrabCut” – Interactive Foreground Extraction Using Iterated Graph "
        "Cuts</i>, ACM Transactions on Graphics, 23(3), 2004, s. 309–314.",
        "[5] Lee T., Ng V., Gallagher R., Coldman A., McLean D., <i>DullRazor: A software approach to hair removal from "
        "images</i>, Computers in Biology and Medicine, 27(6), 1997, s. 533–543.",
        "[6] Telea A., <i>An Image Inpainting Technique Based on the Fast Marching Method</i>, Journal of Graphics Tools, "
        "9(1), 2004, s. 23–34.",
        "[7] Recommendation ITU-R BT.601-7, <i>Studio encoding parameters of digital television for standard 4:3 and "
        "wide-screen 16:9 aspect ratios</i>, ITU, 2011.",
        "[8] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 1: Przygotowanie zbioru obrazów zmian skórnych "
        "łagodnych i złośliwych z archiwum ISIC</i>, Politechnika Lubelska, 2026.",
        "[9] Bradski G., <i>The OpenCV Library</i>, Dr. Dobb's Journal of Software Tools, 2000.",
        "[10] Haralick R.M., Shanmugam K., Dinstein I., <i>Textural Features for Image Classification</i>, IEEE "
        "Transactions on Systems, Man, and Cybernetics, SMC-3(6), 1973, s. 610–621."]
    f += [KeepTogether([Naglowek("", "Literatura", 1)] + [Paragraph(t, S_LIT) for t in lit])]
    return f


def tresc():
    return rozdz1() + rozdz2() + rozdz3() + rozdz4() + rozdz5() + rozdz6() + rozdz7() + rozdz8()


if __name__ == "__main__":
    wyj = TU / "Sprawozdanie_lab2_Kropyva_Lipsha.pdf"
    spis = zbuduj(wyj, META, tresc)
    for s in spis:
        print(s)
