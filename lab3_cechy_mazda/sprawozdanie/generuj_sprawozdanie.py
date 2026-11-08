"""Generator sprawozdania z lab 3 (ReportLab) – forma zgodna z lab 1–2 (uklad.py bez zmian).

Wszystkie liczby są czytane w czasie budowy z plików projektu: legendy zbioru (zbiory/A_mazda/legenda*.csv),
opcje MaZda (mazda/opcje_domyslne.ini lub opcje_lab3.ini), pliki qc/*.json|csv, raporty .par, sprawozdanie/dane.json.
Części zależne od wyników, których jeszcze nie ma (raporty .par, data_full.csv, rysunki, dane.json), są zastępowane
akapitem oznaczonym „[DO UZUPEŁNIENIA]” – dokument buduje się zawsze, a po uzupełnieniu plików wystarczy go
wygenerować ponownie.
"""
import configparser
import csv
import json
import math
import struct
import sys
from pathlib import Path
from statistics import median

from reportlab.platypus import KeepTogether, Paragraph

TU = Path(__file__).resolve().parent
ROOT = TU.parent
sys.path.insert(0, str(TU))
sys.path.insert(0, str(ROOT / "src"))

from uklad import (S_LIT, S_PUNKT, S_TEKST, S_TEKST_L, Naglowek, listing, rysunek, tabela, zbuduj)  # noqa: E402

try:  # moduły projektu (tylko odczyt: ścieżki, wzorce nazw, generowanie treści makra)
    import makra as M  # noqa: E402
    import wspolne as W  # noqa: E402
except Exception as _e:  # pragma: no cover
    raise SystemExit(f"Nie można zaimportować src/wspolne.py i src/makra.py: {_e}")

RYS = TU / "rysunki"
QC = ROOT / "qc"
KOD = "A"
BAZA = W.katalog_zbioru(KOD)
SKROT_ROOT = "C:\\…\\" + ROOT.name
BRAK = '<font color="#CC3311"><b>[DO UZUPEŁNIENIA]</b></font>'

META = dict(
    PRZEDMIOT="Naukowy projekt zespołowy",
    TYP_DOKUMENTU="Sprawozdanie z laboratorium nr 3",
    TYTUL="Konwersja kadrów do formatu BMP i ekstrakcja cech tekstury w programie MaZda",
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


# ----------------------------------------------------------------------------------------------- formatowanie
def n(x):
    """Liczba całkowita z odstępem tysięcy (zapis polski)."""
    return f"{int(x):,}".replace(",", " ")


def dz(x, miejsca=1):
    return f"{x:.{miejsca}f}".replace(".", ",")


def P(t):
    return Paragraph(t, S_TEKST)


def punkty(lista):
    return [Paragraph(t, S_PUNKT, bulletText="•") for t in lista]


def PH(opis, pliki=()):
    """Akapit-zaślepka dla części zależnych od wyników, których jeszcze nie ma."""
    t = f"{BRAK} {opis}"
    if pliki:
        t += " Potrzebne pliki: " + ", ".join(f"<i>{p}</i>" for p in pliki) + "."
    return Paragraph(t, S_TEKST_L)


def kod_html(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ----------------------------------------------------------------------------------------------- numeracja obiektów
class _Licznik:
    def __init__(self):
        self.zeruj()

    def zeruj(self):
        self.rys = self.tab = self.lst = 0

    def r(self):
        self.rys += 1
        return self.rys

    def t(self):
        self.tab += 1
        return self.tab

    def l(self):
        self.lst += 1
        return self.lst


NR = _Licznik()


def rys_jesli(nazwa):
    """Numer rysunku, jeśli plik istnieje (inaczej None – rysunek pomijany)."""
    return NR.r() if (RYS / nazwa).exists() else None


# ----------------------------------------------------------------------------------------------- dane z plików
def czytaj_csv(p):
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def czytaj_json(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


LK = czytaj_csv(BAZA / "legenda_klas.csv")
LEG = czytaj_csv(BAZA / "legenda.csv")
KOLUMNY_LEG = list(LEG[0].keys())
BMP_POD = czytaj_json(QC / f"bmp_podsumowanie_{KOD}.json") or {}
D = czytaj_json(TU / "dane.json")                         # po fazie 8 (06_statystyki.py)
KPAR = czytaj_json(QC / f"kontrola_par_{KOD}.json")       # po fazie 6
POR = czytaj_json(QC / f"porownanie_{KOD}.json")          # po fazie 7
KKON = czytaj_json(QC / f"kontrola_koncowa_{KOD}.json")   # po fazie 9
TEST = czytaj_json(QC / "test_mazda.json")                # po fazie 4

N_OBR = len(LEG)
BOKI = [int(r["szer_px"]) for r in LEG]
MB_BMP = BMP_POD.get("MB_bmp", round(sum(int(r["rozmiar_bmp_B"]) for r in LEG) / 2 ** 20, 1))

# legenda lab 2 (tylko odczyt) – liczba kadrów wejściowych
try:
    _LAB2 = Path(BMP_POD["wejscie_lab2"]) if BMP_POD.get("wejscie_lab2") else W.znajdz_lab2() / "zbiory" / \
        W.ZBIORY_LAB2[KOD]["wej"]
    N_LAB2 = len(czytaj_csv(_LAB2 / "legenda.csv"))
except Exception:  # pragma: no cover
    _LAB2, N_LAB2 = None, None

# opcje MaZda: plik wczytywany w makrze (opcje_lab3.ini), w przeciwnym razie opcje domyślne programu
PLIK_OPCJI = W.PLIK_OPCJI if W.PLIK_OPCJI.exists() else W.PLIK_OPCJI_DOMYSLNYCH
_cp = configparser.ConfigParser()
_cp.optionxform = str
_cp.read(PLIK_OPCJI, encoding="utf-8")
OPC = dict(_cp["Mazda_COST"]) if _cp.has_section("Mazda_COST") else {}


def opc(k):
    return OPC.get(k, "–")


def naglowek_bmp(p):
    """Pola BITMAPFILEHEADER + BITMAPINFOHEADER i paleta (odczyt z pliku)."""
    b = Path(p).read_bytes()
    bf_size, bf_off = struct.unpack_from("<I", b, 2)[0], struct.unpack_from("<I", b, 10)[0]
    bi_size, szer, wys, plany, bity, kompr, rozm_obr, _, _, uzyte, _ = struct.unpack_from("<IiiHHIIiiII", b, 14)
    n_pal = uzyte or (1 << bity if bity <= 8 else 0)
    pal = b[14 + bi_size: 14 + bi_size + 4 * n_pal]
    szara = n_pal == 256 and all(pal[4 * i] == pal[4 * i + 1] == pal[4 * i + 2] == i for i in range(256))
    return dict(sygn=b[:2].decode("ascii", "replace"), rozmiar=bf_size, plik=len(b), offset=bf_off,
                bi_size=bi_size, szer=szer, wys=wys, plany=plany, bity=bity, kompr=kompr, n_pal=n_pal,
                szara=szara, wiersz=((szer * bity + 31) // 32) * 4)


def pierwszy_par():
    """Pierwszy istniejący raport .par: zbiór docelowy, a w razie braku – raporty testu (qc/test_par)."""
    for r in LEG:
        p = BAZA / r["plik_par"]
        if p.exists() and p.stat().st_size > 0:
            return p
    t = sorted((QC / "test_par").glob("klasa*-par/*.par")) if (QC / "test_par").exists() else []
    return t[0] if t else None


def policz(katalog, wzorzec):
    return len(list(katalog.glob(wzorzec))) if katalog.exists() else 0


# ======================================================================================================== rozdziały
def rozdz1():
    f = [Naglowek("1.", "Wstęp i cel pracy", 1),
         P("Laboratorium 3 kontynuuje pracę nad zbiorem kwadratowych kadrów zmian skórnych w skali szarości, "
           "przygotowanym w laboratorium 2 [11] z obrazów archiwum ISIC [12] zgromadzonych w laboratorium 1 [10]. "
           "Celem było przygotowanie kadrów do analizy w programie MaZda, obliczenie w tym programie cech tekstury "
           "dla każdego kadru i zebranie wszystkich cech w jednej tabeli danych, która posłuży do budowy "
           "klasyfikatorów na kolejnych zajęciach."),
         Naglowek("1.1.", "Cel i zakres zadania", 2),
         P("Zgodnie z wytycznymi prowadzącego: (1) kwadratowe kadry z laboratorium 2 przekonwertowano do formatu "
           "BMP, a pliki nazwano kolejnymi liczbami 1, 2, 3, …, n w obrębie każdej klasy; (2) dla każdej klasy "
           f"przygotowano katalog <i>{W.WZOR_KAT_PAR.format(k=0)}</i> (i analogiczne dla pozostałych klas) z plikami "
           "o rozszerzeniu <i>.par</i> – raportami analizy wygenerowanymi w programie MaZda; (3) raporty "
           "uporządkowano skryptem prowadzącego <i>ekstrakcjaDanych</i>; (4) wynikiem jest plik "
           f"<i>{W.NAZWA_DATA_FULL}</i> zawierający wszystkie cechy obliczone dla kadrów, czyli obiektów "
           "zainteresowania; (5) całość udokumentowano tak jak w laboratoriach 1 i 2. Obiektem zainteresowania "
           "jest cały kwadratowy kadr, dlatego obszar analizy (ROI) obejmuje cały obraz. Rozmiary kadrów nie były "
           "zmieniane – sprowadzenie ich do ok. 100×100 px zapowiedziano na kolejne zajęcia."),
         Naglowek("1.2.", "Miejsce w schemacie automatycznej diagnostyki", 2),
         P("W materiałach do zajęć [1] ogólna budowa automatycznego systemu diagnostyki medycznej (rys. 2.6) "
           "obejmuje: akwizycję obrazów, wstępne przetwarzanie, ekstrakcję istotnych cech diagnostycznych, model "
           "klasyfikacyjny i diagnozę. Laboratorium 1 odpowiadało akwizycji, laboratorium 2 – wstępnemu "
           "przetwarzaniu (kadrowanie i konwersja do skali szarości), a niniejsza praca – ekstrakcji cech. "
           "W opisie diagnostyki dermatologicznej (p. 2.2.3) wskazano, że cechy tekstury oparte są głównie na "
           "macierzy gradientu obrazu oraz macierzy przejść tonalnych [1]. Obie grupy cech oblicza program MaZda "
           "[2, 3] – jego nazwa pochodzi od „macierzy zdarzeń”, czyli macierzy współwystępowania poziomów jasności "
           "(ang. <i>co-occurrence matrix</i>) [6], obok której program wyznacza m.in. cechy histogramu, gradientu, "
           "macierzy długości serii [7], modelu autoregresji i transformaty falkowej [5].")]
    return f


def rozdz2():
    typ = {}
    for r in LEG:
        typ.setdefault(r["klasa"], r["typ"])
    wiersze = [["Klasa", "Nazwa", "Typ zmiany", "Kadry", "Bok min [px]", "Bok mediana [px]", "Bok maks. [px]",
                "BMP [MiB]"]]
    for r in LK:
        wiersze.append([r["klasa"], r["nazwa_pl"], typ.get(r["klasa"], ""), n(r["liczba"]), r["bok_min"],
                        dz(float(r["bok_mediana"]), 1), r["bok_max"], dz(float(r["MB_bmp"]), 1)])
    wiersze.append(["", "Razem", "", n(sum(int(r["liczba"]) for r in LK)), min(BOKI), dz(median(BOKI), 1),
                    max(BOKI), dz(MB_BMP, 1)])
    tryby = {}
    for r in LEG:
        tryby[r["tryb_kadru"]] = tryby.get(r["tryb_kadru"], 0) + 1
    nmax = max(LK, key=lambda r: int(r["liczba"]))
    nmin = min(LK, key=lambda r: int(r["liczba"]))
    zgod = "" if N_LAB2 is None else (f" Legenda zbioru z lab 2 obejmuje {n(N_LAB2)} kadrów, a przekonwertowano "
                                      f"{n(N_OBR)} – {'wszystkie' if N_LAB2 == N_OBR else 'nie wszystkie'}.")
    t1 = NR.t()
    f = [Naglowek("2.", "Dane wejściowe", 1),
         P(f"Danymi wejściowymi jest zbiór główny z laboratorium 2 [11] <i>{W.ZBIORY_LAB2[KOD]['wej']}</i>: "
           f"{n(N_OBR)} kwadratowych kadrów w formacie PNG, 8 bitów na piksel, w skali szarości, w {len(LK)} klasach "
           f"(tabela {t1}). Pliki mają nazwy <i>&lt;k&gt;_&lt;NNNN&gt;_crop.png</i>, gdzie k – identyfikator klasy, "
           "NNNN – numer kadru w klasie. Przed konwersją sprawdzono sumę SHA-256 każdego pliku z wartością zapisaną "
           f"w legendzie lab 2; projekt lab 2 pozostał niezmieniony (tylko odczyt).{zgod}")]
    f += tabela(t1, "Klasy zbioru wejściowego", wiersze, [0.45, 1.6, 0.7, 0.55, 0.65, 0.75, 0.65, 0.6], ZR_ISIC,
                "CLCRRRRR", rozmiar=8.0)
    f += [P(f"Liczności klas są nierówne: od {n(nmin['liczba'])} kadrów ({nmin['nazwa_pl'].lower()}) do "
            f"{n(nmax['liczba'])} ({nmax['nazwa_pl'].lower()}). Bok kadru waha się od {min(BOKI)} do {max(BOKI)} px "
            f"(mediana {dz(median(BOKI), 1)} px), ponieważ zależy od wielkości zmiany i rozdzielczości obrazu "
            f"źródłowego. W zbiorze jest {n(tryby.get('Z', 0))} kadrów w trybie Z (zmiana z marginesem) i "
            f"{n(tryby.get('T', 0))} w trybie T (kwadrat tekstury w całości wypełniony zmianą) [11]. "
            "Uzupełnienie z plamą soczewicowatą (klasa 5) i zbiór par B z laboratorium 2 nie były przetwarzane.")]
    k = rys_jesli("schemat.png")
    if k:
        f += [P(f"Przebieg przetwarzania w laboratorium 3 przedstawia rysunek {k}.")]
        f += rysunek(k, "Schemat przetwarzania w laboratorium 3", RYS / "schemat.png", 440, ZR_WL)
        f += [P("Pierwsze trzy etapy (konwersja, numeracja, legenda) wykonano w Pythonie bez udziału programu "
                "MaZda; cechy oblicza wyłącznie MaZda, a skrypt prowadzącego porządkuje jej raporty w tabelę.")]
    else:
        f += [PH("Rysunek ze schematem przetwarzania (konwersja → numeracja → MaZda → kontrola → skrypt "
                 "prowadzącego → data_full.csv).", ["sprawozdanie/rysunki/schemat.png (06_statystyki.py)"])]
    return f


def rozdz3():
    r0 = LEG[0]
    h = naglowek_bmp(BAZA / r0["plik_bmp"])
    nieparz = next((r for r in LEG if int(r["szer_px"]) % 4), None)
    zgodne_rozm = sum(1 for r in LEG if int(r["rozmiar_bmp_B"]) == h["offset"] +
                      ((int(r["szer_px"]) * 8 + 31) // 32) * 4 * int(r["wys_px"]))
    kwadraty = sum(1 for r in LEG if r["szer_px"] == r["wys_px"])
    bledy = BMP_POD.get("bledy")
    t_bmp = NR.t()
    hdr = [["Struktura / pole", "Rozmiar", f"Wartość w pliku {r0['plik_bmp']}", "Znaczenie"],
           ["BITMAPFILEHEADER", "14 B", f"„{h['sygn']}”, {n(h['rozmiar'])} B, offset {n(h['offset'])} B",
            "sygnatura, rozmiar pliku, początek danych pikseli"],
           ["BITMAPINFOHEADER", f"{h['bi_size']} B", f"{h['szer']} × {h['wys']} px, {h['plany']} płaszczyzna",
            "szerokość i wysokość (dodatnia – zapis od dołu)"],
           ["biBitCount, biCompression", "2 + 4 B", f"{h['bity']} bit/piksel, {h['kompr']} (BI_RGB)",
            "głębia, brak kompresji"],
           ["paleta (RGBQUAD)", f"{h['n_pal']} × 4 B", "(i, i, i, 0), i = 0…255" if h["szara"] else "inna",
            "256 odcieni szarości: indeks = jasność"],
           ["dane pikseli", f"{h['wys']} × {h['wiersz']} B", "wiersze od dołu obrazu",
            "1 bajt na piksel, wiersz wyrównany do 4 B"]]
    przyklad = ""
    if nieparz is not None:
        w = int(nieparz["szer_px"])
        przyklad = (f" Na przykład kadr <i>{nieparz['plik_bmp']}</i> ma szerokość {w} px, więc każdy jego wiersz "
                    f"zajmuje w pliku {((w * 8 + 31) // 32) * 4} B.")
    ostatnia = h["offset"] + h["wiersz"] * h["wys"]
    f = [Naglowek("3.", "Konwersja do BMP i numeracja", 1),
         Naglowek("3.1.", "Format BMP 8 bitów na piksel", 2),
         P("Plik BMP (ang. <i>bitmap</i>, DIB) składa się z nagłówka pliku BITMAPFILEHEADER, nagłówka informacyjnego "
           "BITMAPINFOHEADER, tablicy kolorów (palety) złożonej ze struktur RGBQUAD oraz tablicy indeksów pikseli "
           "[9]. Przy głębi 8 bitów na piksel każdy piksel jest jednobajtowym indeksem palety. Kadry z lab 2 są "
           "jednokanałowe, dlatego zapisano je z paletą 256 odcieni szarości, w której pozycja i ma składowe "
           "R = G = B = i – indeks piksela jest więc wprost jego jasnością. Format BMP jest obsługiwany przez "
           "program MaZda [8]. Dane nie są kompresowane (BI_RGB); każdy wiersz pikseli jest uzupełniany do "
           "wielokrotności 4 bajtów, a przy dodatniej wysokości w nagłówku wiersze zapisane są od dołu obrazu "
           f"(ang. <i>bottom-up</i>) [9]. Strukturę przykładowego pliku odczytaną z nagłówka przedstawia tabela "
           f"{t_bmp}.")]
    f += tabela(t_bmp, "Struktura pliku BMP 8 bitów na piksel", hdr, [1.25, 0.65, 1.55, 1.75], ZR_WL, "LCLL")
    f += [P(f"Rozmiar pliku wynosi zatem {n(h['offset'])} B nagłówków i palety (14 + {h['bi_size']} + "
            f"{h['n_pal']}·4) plus wysokość × szerokość wiersza wyrównana do 4 B: dla pliku z tabeli "
            f"{t_bmp} daje to {n(ostatnia)} B, co jest równe rzeczywistemu rozmiarowi pliku ({n(h['plik'])} B)."
            f"{przyklad} Zależność ta jest spełniona dla {n(zgodne_rozm)} z {n(N_OBR)} plików zapisanych w "
            f"legendzie. Łączny rozmiar zbioru BMP wynosi {dz(MB_BMP, 1)} MiB – znacznie więcej niż PNG, ponieważ "
            "BMP nie stosuje kompresji.")]
    f += [Naglowek("3.2.", "Konwersja i kontrola piksel w piksel", 2),
          P("Konwersję wykonano skryptem <i>01_bmp.py</i> z użyciem biblioteki Pillow: kadr PNG w trybie „L” "
            "(8 bitów, skala szarości) zapisywano w formacie BMP bez zmiany rozmiaru i wartości pikseli. Każdy "
            "zapisany plik był natychmiast sprawdzany: (1) odczyt zwrotny BMP i porównanie wszystkich pikseli "
            "z kadrem PNG; (2) analiza nagłówka – sygnatura „BM”, 8 bitów na piksel, brak kompresji, jedna "
            "płaszczyzna, paleta 256 odcieni szarości, rozmiar pliku zgodny z nagłówkiem i wyrównaniem wierszy; "
            "(3) zapis sumy SHA-256 pliku BMP i statystyk jasności (średnia, wariancja, minimum, maksimum, "
            "mediana), które posłużą do sprawdzenia, że raport MaZda dotyczy właściwego obrazu.")]
    if bledy is not None:
        f += [P(f"Kontrola objęła {n(BMP_POD.get('obrazy', N_OBR))} plików; liczba błędów: {len(bledy)}"
                + (" – wszystkie pliki BMP są zgodne piksel w piksel z kadrami z lab 2 i mają poprawny nagłówek"
                   if not bledy else "") +
                f". Wszystkie kadry są kwadratami ({n(kwadraty)} z {n(N_OBR)}). Czas konwersji wyniósł "
                f"{dz(BMP_POD.get('czas_s', 0), 1)} s.")]
    else:
        f += [PH("Wynik kontroli konwersji.", ["qc/bmp_podsumowanie_A.json (01_bmp.py)"])]

    f += [Naglowek("3.3.", "Numeracja 1…n i legenda", 2),
          P(f"Obrazy klasy K zapisano w katalogu <i>{W.WZOR_KAT_BMP.format(k='K')}</i> pod nazwami "
            f"<i>{W.WZOR_BMP.format(n='N')}</i>, gdzie N = 1, 2, …, n, a n jest licznością klasy. Numer N jest numerem kadru w klasie z lab 2, "
            "więc kolejność plików jest taka sama jak w lab 2 (według identyfikatora ISIC), np. "
            f"<i>{r0['plik_png_lab2'].split('/')[-1]}</i> → <i>{r0['plik_bmp']}</i>. Raport MaZda dla obrazu N "
            f"zapisywany jest jako <i>{W.WZOR_KAT_PAR.format(k='K')}/{W.WZOR_PAR.format(k='K', n='N')}</i>. "
            "Długie nazwy z lab 2 i metadane zastąpiono plikiem <i>legenda.csv</i> (jeden wiersz na obraz), "
            f"którego kolumny opisuje tabela {NR.tab + 1}, oraz plikiem <i>legenda_klas.csv</i> (jeden wiersz na "
            "klasę: katalogi, nazwy polska i angielska, liczność, bok kadru, rozmiar).")]
    opisy = [
        (["klasa", "nr"], "identyfikator klasy k i numer obrazu N w klasie"),
        (["plik_bmp", "plik_par"], "ścieżki względne obrazu BMP i raportu MaZda (.par)"),
        (["klasa_pl", "klasa_en", "typ", "etykieta_binarna"], "nazwa klasy, typ zmiany, etykieta 0/1 (złośliwa)"),
        (["szer_px", "wys_px", "rozmiar_bmp_B", "sha256_bmp"], "wymiary kadru, rozmiar i suma SHA-256 pliku BMP"),
        (["jasnosc_srednia", "jasnosc_wariancja", "jasnosc_min", "jasnosc_max", "jasnosc_mediana"],
         "statystyki jasności z BMP (kontrola raport ↔ obraz)"),
        (["plik_png_lab2", "indeks_lab2", "sha256_png_lab2"], "kadr źródłowy z lab 2 i jego suma SHA-256"),
        (["isic_id", "lesion_id", "patient_id", "image_type"], "identyfikatory i typ obrazu w archiwum ISIC"),
        (["tryb_kadru", "bok_zrodlowy_px"], "tryb kadru Z/T i bok kadru w oryginale (lab 2)"),
        (["podzial_proponowany"], "proponowany podział train/val/test z lab 1"),
    ]
    kol = [["Kolumny legendy", "Zawartość"]]
    uzyte = set()
    for nazwy, opis in opisy:
        ist = [c for c in nazwy if c in KOLUMNY_LEG]
        if ist:
            kol.append([", ".join(ist), opis])
            uzyte.update(ist)
    reszta = [c for c in KOLUMNY_LEG if c not in uzyte]
    if reszta:
        kol.append([", ".join(reszta), "pozostałe kolumny"])
    t_leg = NR.t()
    f += tabela(t_leg, "Kolumny pliku legenda.csv", kol, [2.1, 2.5], ZR_WL)
    f += [P(f"Legenda ma {len(KOLUMNY_LEG)} kolumn i {n(N_OBR)} wierszy. Kolumny <i>isic_id</i> i "
            "<i>patient_id</i> pozwalają odtworzyć pochodzenie każdego obrazu i w dalszych pracach dzielić zbiór "
            "z grupowaniem po pacjencie, a statystyki jasności – niezależnie sprawdzić raporty MaZda.")]

    # drzewo katalogów z rzeczywistej zawartości zbioru
    lin = [f"zbiory/{BAZA.name}/"]
    elem = []
    for r in LK:
        kb, kp = BAZA / r["katalog_bmp"], BAZA / r["katalog_par"]
        nb, np_ = policz(kb, "*.bmp"), policz(kp, "*.par")
        kk = r["katalog_bmp"]
        elem.append(f"{kk + '/':<13}" + f"{f'1.bmp … {nb}.bmp':<31}" + f"({n(nb)} plików BMP)")
        elem.append(f"{r['katalog_par'] + '/':<13}" + (f"{f'{kk}-1.par … {kk}-{np_}.par':<31}"
                                                       f"({n(np_)} raportów MaZda)" if np_
                                                       else "(raporty .par programu MaZda)"))
    pliki = [p.name for p in sorted(BAZA.iterdir()) if p.is_file()]
    brak_pl = [x for x in [W.NAZWA_DATA_FULL, "legenda_wierszy.csv", "README.md"] if x not in pliki]
    elem.append(", ".join(pliki[:3]))
    if pliki[3:]:
        elem.append(", ".join(pliki[3:]))
    for i, e in enumerate(elem):
        lin.append(("└── " if i == len(elem) - 1 else "├── ") + e)
    zip_ = W.ZBIORY / f"{BAZA.name}.zip"
    if zip_.exists():
        lin.append(f"zbiory/{BAZA.name}.zip")
    else:
        brak_pl.append(f"zbiory/{BAZA.name}.zip")
    nl = NR.l()
    f += [P(f"Strukturę katalogów zbioru wynikowego przedstawia listing {nl} (liczby plików odczytane z dysku "
            "w chwili generowania sprawozdania).")]
    f += [listing("\n".join(lin), nl, "Struktura katalogów zbioru wynikowego.")]
    if brak_pl:
        f += [PH("Listing przedstawia stan bieżący; po fazach 7–9 dojdą pliki: "
                 + ", ".join(f"<i>{x}</i>" for x in brak_pl) + " – sprawozdanie należy wygenerować ponownie.")]
    k = rys_jesli("przyklady_bmp.png")
    if k:
        f += [P(f"Rysunek {k} pokazuje losowe obrazy BMP z każdej klasy wraz z nazwami plików i bokiem kadru.")]
        f += rysunek(k, "Przykładowe obrazy BMP klas 0–4 z nazwami plików", RYS / "przyklady_bmp.png", 420, ZR_ISIC)
        f += [P("Nazwy plików nie niosą już informacji o klasie – klasę określa wyłącznie katalog, a powiązanie "
                "z obrazem źródłowym – legenda.")]
    else:
        f += [PH("Rysunek z przykładowymi obrazami BMP każdej klasy (nazwa pliku N.bmp i bok kadru).",
                 ["sprawozdanie/rysunki/przyklady_bmp.png (06_statystyki.py)"])]
    return f


def rozdz4():
    # --- 4.1 program
    exe = None
    try:
        p = Path(W.PLIK_SCIEZKI_MAZDA.read_text(encoding="utf-8").strip())
        exe = p if p.exists() else None
    except Exception:
        pass
    f = [Naglowek("4.", "Ekstrakcja cech w programie MaZda", 1),
         Naglowek("4.1.", "Program MaZda", 2),
         P("Cechy obliczono programem <b>MaZda w wersji 4.6</b> (MaZda.exe, Windows), opracowanym w Instytucie "
           "Elektroniki Politechniki Łódzkiej przez P.M. Szczypińskiego, M. Strzeleckiego, A. Materkę i "
           "A. Klepaczkę [2, 3, 4], pierwotnie w ramach europejskiej akcji COST B11 poświęconej ilościowej analizie "
           "tekstury obrazów medycznych [5]. Program wylicza cechy tekstury dla zaznaczonych obszarów "
           "zainteresowania (ROI), zapisuje je w raportach i udostępnia mechanizm makr do przetwarzania wsadowego "
           "[8]. Zgodnie z licencją programu (p. 5b) w publikacjach wyników należy podać nazwę i wersję programu "
           "oraz cytować prace [2] i [3]. Program pobrano z oficjalnej witryny "
           "https://qmazda.p.lodz.pl i zainstalowano poza katalogiem projektu."
           + (f" Użyto pliku <i>MaZda.exe</i> o rozmiarze {n(exe.stat().st_size)} B." if exe else ""))]
    k = rys_jesli("mazda_okno.png")
    if k:
        f += rysunek(k, "Okno programu MaZda 4.6 z wczytanym obrazem BMP i obszarem ROI obejmującym cały kadr",
                     RYS / "mazda_okno.png", 420, "opracowanie własne – zrzut ekranu programu MaZda 4.6.")
        f += [P("Po wczytaniu obrazu program automatycznie tworzy jeden obszar ROI obejmujący cały kadr – ten "
                "domyślny ROI wykorzystano bez zmian, ponieważ cały kwadrat jest obiektem zainteresowania.")]
    else:
        f += [P("Po wczytaniu obrazu program automatycznie tworzy jeden obszar ROI obejmujący cały kadr – ten "
                "domyślny ROI wykorzystano bez zmian, ponieważ cały kwadrat jest obiektem zainteresowania. Zrzut "
                "głównego okna programu okazał się nieczytelny (okno częściowo zasłonięte), dlatego w sprawozdaniu "
                "zamieszczono jedynie zrzut okna raportu (p. 4.4).")]

    # --- 4.2 opcje i grupy cech
    pp = pierwszy_par()
    NAGL = W.czytaj_par(pp)["naglowek"] if pp is not None else {}
    wz = W.cechy_wzorcowe()
    if wz:
        licz = {}
        for c in wz:
            g = W.grupa_cechy(c)
            licz[g] = licz.get(g, 0) + 1
        zrodlo_l = "lista cech z raportów testowych"
    else:
        licz = dict(W.OCZEKIWANE_GRUPY)
        zrodlo_l = "lista cech MaZda (FeaturerList)"
    d_com = [d for d in range(1, 6) if opc(f"Do_mz{d}") == "1"]
    dirs = 4
    com_na = licz.get("COM", 0) // max(len(d_com) * dirs, 1)
    t_opc = NR.t()
    gr = [["Grupa cech / parametr", "Klucz w pliku opcji", "Wartość", "Liczba cech / znaczenie"],
          ["histogram", "Do_hist", opc("Do_hist"), f"{licz.get('histogram', 0)} cech"],
          ["gradient bezwzględny", "Do_grad, Ng_gr", f"{opc('Do_grad')}, {opc('Ng_gr')} bit",
           f"{licz.get('gradient', 0)} cech"],
          ["macierz długości serii (RLM)", "Do_rl, Ng_rl", f"{opc('Do_rl')}, {opc('Ng_rl')} bit",
           f"{licz.get('RLM', 0)} cech (4 kierunki)"],
          ["macierz współwystępowania (COM)", "Do_co, Ng_mz", f"{opc('Do_co')}, {opc('Ng_mz')} bit",
           f"{licz.get('COM', 0)} cech = {com_na} × {dirs} kierunki × {len(d_com)} odległości"],
          ["odległości COM d", "Do_mz1 … Do_mz5", " ".join(opc(f"Do_mz{d}") for d in range(1, 6)),
           "d = " + ", ".join(str(d) for d in d_com) + " piksele"],
          ["model autoregresji (AR)", "Do_arm", opc("Do_arm"), f"{licz.get('AR', 0)} cech"],
          ["transformata falkowa Haara", "Do_wavF1, Do_wavF2, Ng_wav",
           f"{opc('Do_wavF1')}, {opc('Do_wavF2')}, {opc('Ng_wav')} bit", f"{licz.get('falkowe', 0)} cech"],
          ["normalizacja jasności", "Do_normal", opc("Do_normal"),
           f"nagłówek raportu: Normalisation = {NAGL['Normalisation']}" if "Normalisation" in NAGL
           else "opcja domyślna programu"],
          ["mapy cech", "Do_normap, Do_wavMap", f"{opc('Do_normap')}, {opc('Do_wavMap')}", "wyłączone"],
          ["geometria ROI", "Sg_DoGeometry", opc("Sg_DoGeometry"), "wyłączona"]]
    razem = sum(v for g, v in licz.items() if g in W.OCZEKIWANE_GRUPY)
    gr.append(["Razem cechy tekstury 2D", "", "", f"{razem} cech"])
    f += [Naglowek("4.2.", "Opcje analizy i grupy cech", 2),
          P(f"Zastosowano opcje analizy zapisane przez program w pliku <i>{PLIK_OPCJI.name}</i> (polecenie "
            "<i>Analysis → Save options…</i>, sekcja <i>[Mazda_COST]</i>). Włączono wszystkie sześć grup cech "
            "tekstury 2D, natomiast wyłączono cechy geometrii ROI – dla kwadratowego kadru niosłyby wyłącznie "
            "informację o jego rozmiarze – oraz mapy cech, zbędne przy jednym ROI na obraz. Normalizacji jasności "
            "i liczby bitów na piksel dla macierzy nie zmieniano, ponieważ prowadzący nie zalecił innych "
            f"ustawień. Wartości odczytane z pliku opcji zestawiono w tabeli {t_opc}.")]
    f += tabela(t_opc, "Opcje analizy MaZda i liczby cech w grupach", gr, [1.75, 1.45, 0.75, 1.75],
                f"opracowanie własne na podstawie pliku {PLIK_OPCJI.name}; liczby cech – {zrodlo_l}.", "LLCL")
    f += [P(f"Łącznie każdy obraz opisuje {razem} cech tekstury"
            + (f" (przy 6 skalach falkowych; wraz z {KPAR['liczba_cech'] - razem} cechami pomocniczymi "
               f"<i>_Area…</i> raport zawiera {KPAR['liczba_cech']} wartości)" if KPAR else "")
            + f". Najliczniejszą grupą są cechy macierzy "
            f"współwystępowania (COM) – {com_na} cech Haralicka [6] liczonych dla {dirs} kierunków i "
            f"{len(d_com)} odległości. Macierze COM i RLM liczone są na obrazie o zredukowanej liczbie poziomów "
            f"jasności (Ng_mz = {opc('Ng_mz')}, Ng_rl = {opc('Ng_rl')} bitów), co ogranicza rozmiar macierzy i "
            "wpływ szumu [5, 7]."
            + (f" Nagłówek raportu potwierdza te ustawienia: „CO matrix analysis = {NAGL['CO matrix analysis']}”, "
               f"„RL matrix analysis = {NAGL['RL matrix analysis']}”."
               if "CO matrix analysis" in NAGL and "RL matrix analysis" in NAGL else ""))]
    if wz is None:
        f += [PH("Liczby cech w tabeli pochodzą z dokumentacji (FeaturerList); po teście MaZda (faza 4) zostaną "
                 "zastąpione listą cech z rzeczywistych raportów.", ["mazda/cechy_wzorcowe.txt"])]

    # --- 4.3 automatyzacja makrami
    zad = M.zadania(KOD)
    opcje_m = M.opcje_do_makra()
    plik_m = W.MAKRA / f"{KOD}_auto_001.txt"   # rzeczywiste makro 1. partii (03_mazda.py uruchom), jeśli już jest
    if plik_m.exists():
        tresc_m = plik_m.read_text(encoding="ascii", errors="replace")
    else:                                      # to samo makro wygenerowane tak jak w 03_mazda.py (partia 1)
        tresc_m = M.tresc_makra(zad[:W.PARTIA], opcje=opcje_m, opis=f"zbiór {KOD}, partia automatyczna 1")
    wsz = [l.rstrip() for l in tresc_m.splitlines()]
    i0 = next(i for i, l in enumerate(wsz) if l.startswith("LoadImage"))
    wyb = wsz[:i0 + 8] + ["..."] + [l for l in wsz[-1:] if l == "Exit"]
    lin = []
    for l in wyb:
        l = l.replace(str(ROOT), SKROT_ROOT)       # skrócona ścieżka projektu (opis w tekście)
        while len(l) > 88 and l.startswith("//"):  # zawijanie długich komentarzy
            cut = l.rfind(" ", 0, 88)
            lin.append(l[:cut])
            l = "//  " + l[cut + 1:]
        lin.append(l)
    n_part = math.ceil(len(zad) / W.PARTIA)
    nl = NR.l()
    f += [Naglowek("4.3.", "Automatyzacja analizy makrami MaZda", 2),
          P(f"Ręczne wczytanie {n(len(zad))} obrazów, uruchomienie analizy i zapis raportu byłyby czasochłonne "
            "i podatne na pomyłki w numeracji. Wykorzystano więc wbudowany mechanizm makr programu "
            "(<i>File → Run macro…</i>) [8]. Makro jest plikiem tekstowym z poleceniami: <i>LoadImage</i> – "
            "wczytanie obrazu (ROI = cały obraz), <i>RunAnalysis</i> – obliczenie cech, <i>SaveReport</i> – zapis "
            "raportu .par, <i>CloseReport</i> – zamknięcie zakładki raportu, <i>Exit</i> – zakończenie programu"
            + (", a na początku <i>LoadOptions</i> – wczytanie pliku opcji" if opcje_m else "")
            + ". Makra generuje moduł <i>makra.py</i> (ASCII, końce wierszy CRLF). W obrębie makra obrazy "
            "ułożone są od największego do najmniejszego, ponieważ MaZda przy kolejnym <i>LoadImage</i> przycina ROI "
            "poprzedniego obrazu do nowego – przy malejących rozmiarach ROI nadal obejmuje cały kadr. Początek "
            f"makra pierwszej partii przedstawia listing {nl} (ścieżkę katalogu projektu skrócono do "
            f"<i>{SKROT_ROOT}</i>)."),
          ]
    f += [listing("\n".join(lin), nl, "Fragment makra MaZda wygenerowanego przez makra.py.")]
    f += [P(f"Obrazy podzielono na partie po {W.PARTIA} (dla {n(len(zad))} obrazów – {n_part} makr). Skrypt "
            "<i>03_mazda.py</i> uruchamia program, wybiera polecenie <i>Run macro…</i> i wskazuje plik makra "
            "wyłącznie za pomocą komunikatów systemu Windows (bez symulowania myszy i klawiatury), a następnie co "
            "sekundę liczy gotowe raporty. Polecenie <i>Exit</i> na końcu makra zamyka program, co sygnalizuje "
            f"koniec partii. Brak nowego raportu przez {W.LIMIT_BEZ_POSTEPU_S} s oznacza zawieszenie – proces jest "
            "wtedy zamykany, a kolejne uruchomienie przetwarza tylko brakujące lub niekompletne raporty. "
            "Obliczenia cech wykonuje w całości program MaZda.")]
    log_p = QC / "mazda_log.csv"
    if log_p.exists():
        log = [r for r in czytaj_csv(log_p) if r.get("zbior", KOD) == KOD]
        try:
            ok = [r for r in log if r["status"] == "ok"]
            zaw = [r for r in log if r["status"] != "ok"]
            czas = sum(float(r["czas_s"]) for r in log)
            ost = [r for r in ok if r["czas"][:10] == max(x["czas"][:10] for x in log)]
            cz_o = sum(float(r["czas_s"]) for r in ost)
            ob_o = sum(int(float(r["zapisane"])) for r in ost)
            sp = [float(r["s_na_obraz"]) for r in ok]
            f += [P(f"Dziennik przebiegu (<i>qc/mazda_log.csv</i>) zawiera {len(log)} wpisów partii: {len(ok)} "
                    f"zakończonych poprawnie i {len(zaw)} przerwanych z powodu braku postępu (zapisano w nich "
                    f"odpowiednio {', '.join(r['zapisane'] for r in zaw)} poprawnych raportów). Zrzuty ekranu z chwili "
                    "przerwania były całkowicie czarne, a jeden z wpisów zapisano dopiero następnego dnia – przyczyną "
                    "było uśpienie komputera (wygaszony ekran), a nie błąd programu MaZda lub obrazu. Dlatego "
                    "w ostatnim przebiegu skrypt na czas pracy blokował wygaszanie ekranu i usypianie systemu "
                    "(funkcja <i>SetThreadExecutionState</i>), a brakujące raporty uzupełniono bez powtarzania "
                    f"gotowych. Ostatni przebieg objął {len(ost)} partii ({n(ob_o)} obrazów) i trwał "
                    f"{dz(cz_o / 60, 1)} min, tj. średnio {dz(cz_o / max(ob_o, 1), 2)} s na obraz; w partiach "
                    f"zakończonych poprawnie czas na obraz wynosił {dz(min(sp), 2)}–{dz(max(sp), 2)} s. Łączny czas "
                    f"pracy programu we wszystkich wpisach dziennika wyniósł {dz(czas / 60, 1)} min. Dziennik nie obejmuje "
                    "pierwszego przebiegu, zatrzymanego ręcznie po 289 raportach w celu zmiany nazw plików na "
                    "<i>klasaK-N.par</i> (treść raportów bez zmian) – ręczne zatrzymanie nie jest odnotowywane "
                    "w dzienniku, dlatego suma raportów z jego wpisów jest mniejsza niż liczba obrazów.")]
        except (KeyError, ValueError):
            f += [PH("Czas przebiegu MaZda (format dziennika do sprawdzenia).", ["qc/mazda_log.csv"])]
    else:
        f += [PH("Liczba partii faktycznie uruchomionych i czas obliczeń MaZda (łącznie i na obraz).",
                 ["qc/mazda_log.csv (03_mazda.py uruchom)"])]

    # --- 4.4 struktura raportu
    n44 = Naglowek("4.4.", "Struktura raportu .par", 2)
    if pp is None:
        f += [n44]
    if pp is not None:
        surowy = pp.read_bytes()
        try:
            txt = surowy.decode("utf-8")
        except UnicodeDecodeError:
            txt = surowy.decode("cp1250", errors="replace")
        wiersze = [l.rstrip() for l in txt.splitlines()]
        frag = [l.expandtabs(2) for l in wiersze[:22]]
        frag = [(l[:86] + " …") if len(l) > 88 else l for l in frag]
        r = W.czytaj_par(pp)
        nl = NR.l()
        wzgl = pp.relative_to(ROOT).as_posix()
        f += [KeepTogether([n44,
            Paragraph(f"Raport analizy jest plikiem tekstowym. Listing {nl} przedstawia początek raportu "
                      f"<i>{wzgl}</i> ({len(wiersze)} wierszy, {len(r['cechy'])} nazwanych wartości; tabulatory "
                      "zastąpiono w listingu spacjami, długie wiersze skrócono).", S_TEKST_L),
            listing("\n".join(frag), nl, "Początek raportu MaZda (.par).")])]
        f += [P("Pierwsze 18 wierszy raportu stanowi nagłówek: nazwa pliku obrazu i pliku ROI, rozmiar obrazu, "
                "minimalna i maksymalna jasność, liczba bitów na piksel oraz użyte opcje analizy (normalizacja, "
                "parametry macierzy COM i RLM, gradient, model AR, transformata falkowa), a na końcu nazwy klas "
                "i nagłówek tabeli cech. Dalej każdy wiersz zawiera nazwę cechy i jej wartości oddzielone "
                "tabulatorami – po jednej kolumnie na każdy z 16 możliwych obszarów ROI. Ponieważ na obrazie "
                "zdefiniowano jeden ROI (cały kadr), wartości niezerowe zawiera tylko pierwsza kolumna. Cechy "
                "z prefiksem <i>_Area</i> są pomocnicze (liczba pikseli lub par pikseli, z których liczono daną "
                "grupę cech) – kontrola potwierdziła, że we wszystkich raportach <i>_Area</i> równa się polu "
                "całego kadru. Liczba cech transformaty falkowej zależy od rozmiaru obrazu: MaZda oblicza tyle "
                "skal, ile mieści się w kadrze (3–6 skal po 4 cechy), dlatego raporty mniejszych kadrów są "
                "krótsze.")]
    else:
        f += [PH("Opis struktury raportu .par (nagłówek z opcjami analizy, tabela: wiersze = cechy, kolumny = ROI) "
                 "z listingiem fragmentu rzeczywistego raportu.",
                 [f"zbiory/{BAZA.name}/klasa0-par/1.par lub qc/test_par/klasa*-par/*.par (03_mazda.py test)"])]
    k = rys_jesli("mazda_raport.png")
    if k:
        f += rysunek(k, "Okno raportu programu MaZda", RYS / "mazda_raport.png", 420,
                     "opracowanie własne – zrzut ekranu programu MaZda 4.6.")
        f += [P(f"Rysunek {k} przedstawia okno raportu programu dla przykładowego obrazu: w górnej części widoczny "
                "jest nagłówek z opcjami analizy (ten sam, który zapisywany jest w pliku <i>.par</i>), a poniżej "
                "tabela cech, w której wartości obliczono wyłącznie dla ROI nr 1 (cały kadr); kolumny 2–16 "
                "zawierają zera. Niebieskie znaczniki oznaczają cechy pomocnicze <i>_Area…</i>, zielone – cechy "
                "tekstury.")]
    return f


def rozdz5():
    f = [Naglowek("5.", "Porządkowanie danych skryptem prowadzącego", 1)]
    f += [P("Raporty <i>.par</i> scalono w jeden plik danych skryptem prowadzącego <i>ekstrakcjaDanych.py</i> "
            "(Python 3, biblioteka <i>pandas</i>). Skrypt wczytuje z katalogu roboczego raporty o nazwach "
            "<i>klasaK-N.par</i> (N = 1…n<sub>K</sub>, w kolejności liczbowej) funkcją <i>read_csv</i> z separatorem "
            "tabulacji, kropką dziesiętną i pominięciem 18 wierszy nagłówka raportu. Nazwy cech (kolumna 0) pobiera "
            "wyłącznie z pierwszego raportu <i>klasa0-1.par</i>, a z każdego raportu – wartości pierwszego ROI "
            "(kolumna 1), transponowane do jednego wiersza. Cechy są więc wiązane pozycyjnie, co jest poprawne, "
            "ponieważ kolejność cech we wszystkich raportach jest wspólna."),
          P("Wynikowy plik <i>DATA_FULL.csv</i> ma w pierwszym wierszu nazwy cech (łącznie z pomocniczymi "
            "<i>_Area…</i>), w kolejnych wierszach obrazy klasy 0, 1, …, 4 (w każdej klasie w kolejności numerów "
            "1…n<sub>K</sub>), a w ostatniej kolumnie <i>F</i> etykietę klasy nadawaną według zakresów wierszy "
            "wynikających z liczebności klas. Separatorem jest średnik, liczby zapisywane są formatem <i>%g</i> "
            "(6 cyfr znaczących)."),
          P("Raporty obrazów o boku mniejszym niż 513 px zawierają mniej skal transformaty falkowej Haara "
            "(3–5 zamiast 6), a cechy <i>WavEn…</i> leżą na końcu raportu – w takich wierszach skrypt pozostawia "
            "na końcu puste pola. Nagłówek pochodzi z raportu <i>klasa0-1.par</i> obrazu o boku 1024 px "
            "(6 skal), dlatego obejmuje wszystkie kolumny."),
          P("Logiki skryptu nie zmieniano. W kopii roboczej (<i>src/ekstrakcja_prowadzacego.py</i>) ustawiono "
            "jedynie liczebności klas <i>LICZEBNOSC_KLASY_0…4</i> zgodnie z legendą klas, odkomentowano wiersze "
            "klas 2 i 3 oraz dopisano analogiczne wiersze klasy 4. Raporty skopiowano płasko do katalogu "
            "roboczego, a wynik zapisano jako <i>zbiory/A_mazda/data_full.csv</i>. Powiązanie numeru wiersza "
            "z obrazem (klasa, numer N, plik źródłowy) zawiera plik <i>legenda_wierszy.csv</i>.")]
    df = BAZA / W.NAZWA_DATA_FULL
    if POR:
        t = NR.t()
        lista = lambda v: ", ".join(v) if v else "brak"
        wiersze = [["Właściwość", "Wartość"],
                   ["układ", "wiersz = obraz, kolumna = cecha"],
                   ["wiersze danych × kolumny", f"{n(POR['wiersze_data_full'])} × {n(POR['kolumny_data_full'])}"],
                   ["separator / znak dziesiętny", f"„{POR['separator']}” / „{POR['dziesietny']}”"],
                   ["kodowanie", POR["kodowanie"]],
                   ["kolejność wierszy", POR["kolejnosc_wierszy"]],
                   ["kolumna etykiety klasy", POR["kolumna_etykiety_klasy"]],
                   ["cechy raportu bez kolumny", lista(POR["cechy_bez_kolumny_w_data_full"])],
                   ["kolumny bez cechy raportu", lista(POR["kolumny_data_full_bez_cechy"])]]
        f += tabela(t, f"Struktura pliku {W.NAZWA_DATA_FULL} (wynik porównania z raportami)", wiersze, [1.6, 3.0],
                    f"opracowanie własne na podstawie qc/porownanie_{KOD}.json.")
        f += [P(f"Plik <i>{W.NAZWA_DATA_FULL}</i> zawiera {n(POR['wiersze_data_full'])} wierszy danych (jeden "
                f"wiersz = jeden obraz) i {n(POR['kolumny_data_full'])} kolumn: {n(POR['cechy_zmapowane'])} cech "
                "z raportów (w tym pomocnicze <i>_Area…</i>) oraz kolumnę etykiety klasy "
                f"<i>{POR['kolumna_etykiety_klasy']}</i>. Każdej cesze raportu odpowiada kolumna o tej samej nazwie, "
                "a jedyną kolumną bez odpowiednika w raportach jest etykieta klasy. Plik nie zawiera numeru obrazu – "
                "wiersz wiąże się z obrazem wyłącznie przez kolejność (klasami, w klasie rosnąco według numeru N), "
                "dlatego powiązanie wiersz → obraz zapisano dodatkowo w <i>legenda_wierszy.csv</i>. Puste pola "
                f"({n(POR['pola_puste_zgodnie'])}) odpowiadają skalom falkowym niepoliczonym dla mniejszych kadrów; "
                "ich liczba jest zgodna z rozkładem liczby skal w raportach (rozdział 6).")]
    else:
        f += [PH(f"Struktura pliku <i>{W.NAZWA_DATA_FULL}</i> (liczba wierszy i kolumn, separator, znak dziesiętny, "
                 "etykieta klasy, kolejność wierszy) i opis pliku <i>legenda_wierszy.csv</i> (wiersz → obraz).",
                 [f"zbiory/{BAZA.name}/{W.NAZWA_DATA_FULL}" + (" (istnieje)" if df.exists() else ""),
                  f"qc/porownanie_{KOD}.json (05_dane.py porownaj)", f"zbiory/{BAZA.name}/legenda_wierszy.csv"])]
    return f


def rozdz6():
    def stan(obj, opis_ok):
        if obj is None:
            return BRAK
        return opis_ok(obj)

    bledy = BMP_POD.get("bledy")
    t = NR.t()
    wiersze = [["Obszar kontroli", "Sprawdzenie", "Wynik"],
               ["BMP", "nagłówek 8 bit, paleta szarości, brak kompresji; odczyt zwrotny piksel w piksel; SHA-256 "
                       "wejścia", (f"{n(BMP_POD.get('obrazy', 0))} plików, błędów: {len(bledy)}"
                                   if bledy is not None else BRAK)],
               ["raporty .par", "kompletność, jednakowa lista cech, wartości skończone",
                stan(KPAR, lambda o: f"{n(o['raporty_ok'])}/{n(o['raporty_oczekiwane'])} poprawnych, "
                                     f"{o['liczba_cech']} wartości")],
               ["raport ↔ obraz", "nazwa obrazu w nagłówku; średnia i wariancja jasności z .par = z BMP",
                stan(KPAR, lambda o: f"nazwa zgodna: {n(o['naglowek_z_nazwa_obrazu'])}; ROI = kadr: "
                                     f"{n(o['roi_caly_kadr'])}; ΔMean = {dz(o['przesuniecie_sredniej'], 0)} (stałe)")],
               [W.NAZWA_DATA_FULL, "dopasowanie wierszy do raportów, wartości w granicach zaokrąglenia",
                stan(POR, lambda o: ("zgodny" if o["zgodne"] else "NIEZGODNY")
                                    + f": {n(o['wiersze_dopasowane'])}/{n(o['wiersze_data_full'])} wierszy")],
               ["ZIP i kontrola końcowa", "kompletność archiwum, zgodność z legendą",
                stan(KKON, lambda o: ("poprawna" if o["wszystko_ok"] else "BŁĘDY")
                                     + f"; ZIP: {n(o.get('zip_pliki', 0))} plików, {dz(o.get('zip_MB', 0), 1)} MiB")]]
    f = [Naglowek("6.", "Kontrola poprawności", 1),
         P(f"Poprawność wszystkich etapów sprawdzano automatycznie; podsumowanie zawiera tabela {t}.")]
    f += tabela(t, "Kontrole poprawności zbioru", wiersze, [1.1, 2.6, 1.2], ZR_WL)
    if KPAR and POR and KKON:
        sk = KPAR["skale_falkowe"]
        puste_ocz = sum(int(v) * 4 * (6 - int(s)) for s, v in sk.items())
        f += [P(f"Kontrola raportów (<i>04_kontrola_par.py</i>) potwierdziła {n(KPAR['raporty_ok'])} poprawnych "
                f"raportów z {n(KPAR['raporty_oczekiwane'])} oczekiwanych, bez plików nadmiarowych. Każdy raport "
                f"zawiera {KPAR['liczba_cech']} nazwanych wartości (przy 6 skalach falkowych), nagłówek z nazwą "
                f"właściwego obrazu ({n(KPAR['naglowek_z_nazwa_obrazu'])} raportów) oraz ROI równe polu całego "
                f"kadru ({n(KPAR['roi_caly_kadr'])} raportów). Zgodność raportu z obrazem sprawdzono, porównując "
                "średnią jasność <i>Mean</i> z raportu ze średnią obliczoną bezpośrednio z pliku BMP: różnica jest "
                f"stała i wynosi {dz(KPAR['przesuniecie_sredniej'], 0)} we wszystkich raportach. Stała różnica "
                "świadczy o systematycznym przesunięciu skali jasności w programie (taką samą obserwowano w teście "
                "na 7 obrazach), natomiast pomyłka obrazu dawałaby różnice zmienne, zwykle znacznie większe. "
                "Rozkład liczby skal falkowych: "
                + ", ".join(f"{s} skale – {n(v)} raportów" if int(s) < 5 else f"{s} skal – {n(v)} raportów"
                            for s, v in sk.items()) + "."),
              P(f"Porównanie pliku <i>{W.NAZWA_DATA_FULL}</i> z raportami (<i>05_dane.py porownaj</i>) dopasowało "
                f"{n(POR['wiersze_dopasowane'])} z {n(POR['wiersze_data_full'])} wierszy do właściwych obrazów, bez "
                "wierszy niejednoznacznych i powtórzonych. Żadna wartość nie wykracza poza błąd zaokrąglenia do "
                "6 cyfr znaczących (maksymalna różnica względna do zakresu cechy: "
                f"{dz(POR['max_roznica_wzgl_do_zakresu'] * 1e6, 1)}·10<super>−6</super>). Liczba pustych pól po obu stronach "
                f"({n(POR['pola_puste_zgodnie'])}) równa się liczbie wynikającej z rozkładu skal falkowych "
                f"({n(puste_ocz)}). Kontrola końcowa (<i>07_zbuduj.py</i>) potwierdziła kompletność katalogów, "
                f"legendy wierszy oraz archiwum ZIP ({n(KKON.get('zip_pliki', 0))} plików, "
                f"{dz(KKON.get('zip_MB', 0), 1)} MiB, test CRC poprawny).")]
    else:
        f += [PH("Opis wyników kontroli raportów .par, porównania data_full.csv z raportami oraz kontroli końcowej.",
                 [f"qc/kontrola_par_{KOD}.json", f"qc/porownanie_{KOD}.json", f"qc/kontrola_koncowa_{KOD}.json"])]
    return f


def rozdz7():
    f = [Naglowek("7.", "Charakterystyka zbioru cech", 1)]
    if D is None:
        f += [PH("Opis zbioru cech: ranking współczynnika Fishera, rozkłady wybranych cech w klasach, korelacje "
                 "(redundancja cech COM dla różnych odległości i kierunków), PCA, zależność cech od boku kadru "
                 "(argument za sprowadzeniem kadrów do ok. 100×100 px). Bez klasyfikacji.",
                 ["sprawozdanie/dane.json", "sprawozdanie/rysunki/fisher.png, rozklady.png, korelacje.png, pca.png, "
                  "rozmiar.png (06_statystyki.py)"])]
    interp = {}
    if D is not None:
        c = D["cechy"]
        rz = D["rozmiar"]
        top = D["fisher_top"]
        pca = D["pca_wariancja"]
        nf = c["tekstury"] - c["niestale_skonczone"]
        n_cor = sum(1 for r in top if r["cecha"].endswith("Correlat"))
        f += [P(f"Zbiór opisano statystycznie, bez budowy klasyfikatora. Spośród {c['tekstury']} cech tekstury "
                f"(bez {len(c['pomocnicze'])} pomocniczych <i>_Area…</i>) do analizy wzięto {c['niestale_skonczone']} "
                f"cech obliczonych dla wszystkich {n(D['obrazy'])} obrazów. Pominięto {nf} cech falkowych skal 4–6, "
                "których MaZda nie liczy dla mniejszych kadrów – w przeciwnym razie analiza objęłaby tylko część "
                "obrazów. Zdolność rozróżniania klas oceniono współczynnikiem Fishera (stosunek wariancji "
                "międzyklasowej do wewnątrzklasowej, uogólniony na 5 klas), a zależność cechy od rozmiaru "
                "kadru – współczynnikiem korelacji rang Spearmana ρ między wartością cechy a bokiem kadru.")]
        interp = {
            "fisher.png": f"Najwyższe wartości współczynnika Fishera osiągają cechy macierzy współwystępowania: "
                          f"{n_cor} z 20 najlepszych to korelacja (<i>Correlat</i>) dla odległości 3–5 pikseli, "
                          "a pozostałe – entropia sumy (<i>SumEntrp</i>) i wariancja sumy (<i>SumVarnc</i>). "
                          f"Maksymalna wartość ({dz(top[0]['fisher'], 3)} dla <i>{top[0]['cecha']}</i>) jest "
                          "niewielka: pojedyncza cecha nie rozdziela klas, a różnice dotyczą głównie położenia "
                          f"rozkładów. Żadna z 20 najlepszych cech nie przekracza progu |ρ| ≥ {dz(rz['prog'], 1)} "
                          "zależności od boku kadru.",
            "rozklady.png": "Rozkłady czterech cech o wysokim współczynniku Fishera, wzajemnie słabo skorelowanych "
                            f"i niezależnych od rozmiaru kadru (<i>{'</i>, <i>'.join(D['rozklady_cechy'])}</i>), "
                            "pokazują ten sam układ: znamiona barwnikowe i czerniaki mają wyższą korelację i "
                            "entropię sumy (teksturę gładszą – silniej skorelowaną na odległość 5 pikseli) oraz niższy 10. percentyl "
                            "jasności (ciemniejsze obszary barwnika). Natomiast SCC i BCC są jaśniejsze, mają większą "
                            "kurtozę i szerszy rozrzut. Rozkłady klas silnie się nakładają, a znamię i czerniak – "
                            "klasy najtrudniejsze klinicznie – mają niemal identyczne rozkłady.",
            "korelacje.png": "Macierz korelacji 20 najlepszych cech ma wyraźną strukturę blokową: korelacja COM dla "
                             "różnych odległości i kierunków tworzy jeden blok, a entropia i wariancja sumy – drugi. "
                             f"Wartość |ρ| ≥ 0,9 ma {dz(100 * D['korelacje_top20_frakcja_par_rho_ge_0_9'], 1)}% par "
                             "cech, więc ranking Fishera wskazuje w praktyce dwie grupy informacji "
                             "powtórzone dla wielu kierunków i odległości. Przed klasyfikacją konieczna jest selekcja cech "
                             "usuwająca redundancję.",
            "pca.png": f"Pierwsze dwie składowe główne (cechy standaryzowane) wyjaśniają {dz(100 * pca[0], 1)}% "
                       f"i {dz(100 * pca[1], 1)}% wariancji, a pierwsze pięć – {dz(100 * sum(pca[:5]), 1)}%. To "
                       "kolejny dowód silnej redundancji zbioru. Na płaszczyźnie PC1–PC2 klasy tworzą jedną "
                       "wspólną chmurę; widoczne jest jedynie przesunięcie SCC i BCC w stronę dodatnich wartości "
                       "PC2 względem znamion i czerniaków. Liniowy rzut bez nadzoru nie rozdziela więc klas.",
            "rozmiar.png": f"Zależność od boku kadru (|ρ| ≥ {dz(rz['prog'], 1)}) wykazuje {rz['zalezne']} cech, "
                           "wszystkie z grupy RLM – niejednorodność długości serii (<i>RLNonUni</i>) i poziomów "
                           "jasności (<i>GLevNonU</i>). Cechy te nie są normalizowane liczbą serii, więc rosną "
                           "z liczbą pikseli. Mediana |ρ| w grupie RLM wynosi "
                           f"{dz(rz['mediana_rho_wg_grup']['RLM'], 2)}, a w grupie histogramu tylko "
                           f"{dz(rz['mediana_rho_wg_grup']['histogram'], 2)}. Rozmiar kadru zależy od dermatoskopu "
                           "i powiększenia, a nie od rodzaju zmiany – stąd planowane na kolejnych zajęciach "
                           "sprowadzenie kadrów do ok. 100×100 px.",
        }
    for nazwa, tytul in [("fisher.png", "Ranking cech według współczynnika Fishera"),
                         ("rozklady.png", "Rozkłady wybranych cech w klasach"),
                         ("korelacje.png", "Korelacje między cechami o najwyższym współczynniku Fishera"),
                         ("pca.png", "Analiza składowych głównych zbioru cech"),
                         ("rozmiar.png", "Zależność cech od boku kadru")]:
        k = rys_jesli(nazwa)
        if k:
            f += rysunek(k, tytul, RYS / nazwa, 420, ZR_WL)
            f += [P(interp[nazwa]) if nazwa in interp else PH(f"Interpretacja rysunku {k}.")]
    return f


def rozdz8():
    nmax = max(LK, key=lambda r: int(r["liczba"]))
    nmin = min(LK, key=lambda r: int(r["liczba"]))
    f = [Naglowek("8.", "Podsumowanie i wnioski", 1),
         P(f"Wszystkie kadry zbioru głównego z laboratorium 2 ({n(N_OBR)} plików) przekonwertowano do formatu BMP "
           f"(8 bitów na piksel, paleta 256 odcieni szarości) bez zmiany wartości pikseli i ponumerowano 1…n "
           f"w {len(LK)} katalogach klas; powiązanie z obrazami źródłowymi zapewnia legenda. Przygotowano "
           "automatyczną ekstrakcję cech w programie MaZda 4.6 za pomocą jego makr."),
         (P(f"Dla wszystkich {n(KPAR['raporty_ok'])} obrazów uzyskano poprawne raporty <i>.par</i> z "
            f"{D['cechy']['tekstury']} cechami tekstury (przy 6 skalach falkowych) i {len(D['cechy']['pomocnicze'])} "
            "cechami pomocniczymi. Kontrola potwierdziła powiązanie każdego raportu z właściwym obrazem i ROI "
            f"obejmujące cały kadr. Skrypt prowadzącego, uruchomiony bez zmian logiki, scalił raporty w plik "
            f"<i>{W.NAZWA_DATA_FULL}</i> ({n(POR['wiersze_data_full'])} wierszy × {n(POR['kolumny_data_full'])} "
            "kolumn), zgodny z raportami w granicach zaokrąglenia. Wstępna analiza zbioru wskazała, że najlepiej "
            "rozróżniają klasy cechy macierzy współwystępowania dla większych odległości, że zbiór jest silnie "
            "redundantny i że część cech RLM zależy od rozmiaru kadru.")
          if (KPAR and POR and D) else
          PH("Wyniki ekstrakcji: liczba raportów .par, liczba cech, wynik skryptu prowadzącego i kontroli.",
             ["sprawozdanie/dane.json", "qc/*.json"])),
         P("<b>Ograniczenia.</b>")]
    f += punkty([
        "Cechy liczone są wyłącznie z jasności – informacja o barwie zmian (istotna dla różowych SCC i BCC) "
        "została utracona w laboratorium 2.",
        f"Kadry mają różne rozmiary ({min(BOKI)}–{max(BOKI)} px), a skala (mm/px) różni się między "
        "dermatoskopami, więc część cech (np. pole ROI, cechy niejednorodności RLM) może zależeć od rozmiaru "
        "kadru, a nie od rodzaju zmiany.",
        f"Liczności klas są nierówne ({n(nmin['liczba'])}–{n(nmax['liczba'])} obrazów).",
        "Liczba skal transformaty falkowej zależy od rozmiaru kadru, więc w pliku danych występują puste pola "
        "(skale 4–6 dla mniejszych obrazów), które przed klasyfikacją trzeba pominąć lub uzupełnić.",
        "Skrypt prowadzącego wiąże cechy pozycyjnie i bierze nagłówek z pierwszego raportu – działa poprawnie, "
        "ponieważ ten raport pochodzi z obrazu o największej liczbie skal.",
    ])
    f += [P("<b>Dalsze kroki:</b> sprowadzenie kadrów do ok. 100×100 px, selekcja cech (współczynnik Fishera, "
            "POE+ACC, informacja wzajemna – dostępne w programie MaZda i B11 [2]), budowa klasyfikatorów "
            "wymienionych w materiałach [1] (SVM, k-NN, naiwny klasyfikator Bayesa, regresja logistyczna, drzewa "
            "decyzyjne) z podziałem zbioru grupowanym po pacjencie.")]
    lit = [
        "[1] <i>Wybrane problemy modelowania predykcyjnego</i>, rozdz. 2 „Diagnostyka techniczna i medyczna”, "
        "s. 16–26 (materiały do zajęć).",
        "[2] Szczypiński P.M., Strzelecki M., Materka A., Klepaczko A., <i>MaZda – A software package for image "
        "texture analysis</i>, Computer Methods and Programs in Biomedicine, 94(1), 2009, s. 66–76.",
        "[3] Szczypiński P., Strzelecki M., Materka A., <i>MaZda – a Software for Texture Analysis</i>, Proc. of "
        "ISITC 2007, Republic of Korea, 2007, s. 245–249.",
        "[4] Strzelecki M., Szczypiński P., Materka A., Klepaczko A., <i>A software tool for automatic "
        "classification and segmentation of 2D/3D medical images</i>, Nuclear Instruments and Methods in Physics "
        "Research A, 702, 2013, s. 137–140.",
        "[5] Materka A., Strzelecki M., <i>Texture Analysis Methods – A Review</i>, Technical University of Lodz, "
        "Institute of Electronics, COST B11 report, Brussels 1998.",
        "[6] Haralick R.M., Shanmugam K., Dinstein I., <i>Textural Features for Image Classification</i>, IEEE "
        "Transactions on Systems, Man, and Cybernetics, SMC-3(6), 1973, s. 610–621.",
        "[7] Galloway M.M., <i>Texture analysis using gray level run lengths</i>, Computer Graphics and Image "
        "Processing, 4(2), 1975, s. 172–179.",
        "[8] <i>MaZda User's Manual</i>; <i>Script Instructions for MaZda 4.5</i>, Politechnika Łódzka, Instytut "
        "Elektroniki, https://qmazda.p.lodz.pl (dostęp: 26.10.2026).",
        "[9] Microsoft, <i>Bitmap Storage</i>, Win32 apps, https://learn.microsoft.com/en-us/windows/win32/gdi/"
        "bitmap-storage (dostęp: 26.10.2026).",
        "[10] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 1: Przygotowanie zbioru obrazów zmian "
        "skórnych łagodnych i złośliwych z archiwum ISIC</i>, Politechnika Lubelska, 2026.",
        "[11] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 2: Kadrowanie obszaru zmian skórnych "
        "i konwersja obrazów do skali szarości (8 bitów na piksel)</i>, Politechnika Lubelska, 2026.",
        "[12] ISIC Archive, https://www.isic-archive.com (dostęp: 26.10.2026)."]
    f += [KeepTogether([Naglowek("", "Literatura", 1)] + [Paragraph(t, S_LIT) for t in lit])]
    return f


def tresc():
    NR.zeruj()  # zbuduj() wywołuje tresc() wielokrotnie – numeracja od nowa w każdym przebiegu
    return rozdz1() + rozdz2() + rozdz3() + rozdz4() + rozdz5() + rozdz6() + rozdz7() + rozdz8()


if __name__ == "__main__":
    wyj = TU / "Sprawozdanie_lab3_Kropyva_Lipsha.pdf"
    spis = zbuduj(wyj, META, tresc)
    for s in spis:
        print(s)
    print(f"Zapisano: {wyj}")
