"""Generator sprawozdania z lab 5 (ReportLab) – forma zgodna z lab 1–4 (uklad.py bez zmian).

Wszystkie liczby są czytane w czasie budowy z plików projektu: sprawozdanie/dane.json (07_wykresy.py),
qc/najlepsze.json i qc/tabele/<M>.csv (06_najlepsze.py), wyniki/najlepsze_modele.csv, pliki UCZENIE_<M>_<K>.csv
36 serii, qc/kontrola_uczenia.json (05), qc/przygotowanie.json (01), qc/szacunek_czasu.json (03), qc/kolejka.csv
i dzienniki serii qc/logi/uczenie_<M>_<K>.txt (04), konfiguracja.json oraz – tylko do odczytu – dane.json
i kontrola przetwarzania z lab 4 (uwagi o rankingach Fishera i ReliefF, pacjenci wspólni). Listingi są wycinane
w czasie budowy ze skryptu prowadzącego (materialy/PROGRAMY/uczenieModeli.py) i z qc/kopie_skryptu.md.
Zbiór testowy (DATA_*_TEST.csv) nie jest otwierany.

Gdy brakuje plików wynikowych (uczenie w toku albo nie uruchomiono 05–07), generator kończy pracę komunikatem
z listą brakujących plików i skryptów, które je tworzą. Wiersze „09 – kontrola końcowa” i „kontrola niezależna”
tabeli kontroli pochodzą z qc/kontrola_koncowa.json i qc/kontrola_niezalezna.json; gdy pliku brak, wiersz ma wynik
„w toku”, a na konsoli pojawia się ostrzeżenie.

Użycie: python generuj_sprawozdanie.py [--wyjscie PLIK.pdf] [--kontrola-niezalezna PLIK.json] [--bez-kontroli-pdf]
"""
import argparse
import ast
import csv
import json
import math
import re
import statistics
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, KeepTogether, Paragraph, Spacer, Table, TableStyle

TU = Path(__file__).resolve().parent
ROOT = TU.parent
sys.dont_write_bytecode = True  # bez katalogu __pycache__ obok uklad.py
sys.path.insert(0, str(TU))
sys.path.insert(0, str(ROOT / "src"))

from uklad import (S_KOM, S_KOM_N, S_LISTING, S_LIT, S_PODPIS, S_PUNKT, S_TEKST, S_TEKST_L, S_ZRODLO,  # noqa: E402
                   TAB_SZER, Listing, Naglowek, zbuduj)

try:  # moduł projektu (tylko odczyt: ścieżki, kody metod i klasyfikatorów, odczyt plików UCZENIE)
    import wspolne as W  # noqa: E402
except Exception as _e:  # pragma: no cover
    raise SystemExit(f"Nie można zaimportować src/wspolne.py: {_e}")

RYS = TU / "rysunki"
QC = ROOT / "qc"
PLIK_PDF = TU / "Sprawozdanie_lab5_Kropyva_Lipsha.pdf"
KN_PLIK = QC / "kontrola_niezalezna.json"
KK_PLIK = QC / "kontrola_koncowa.json"
SZARY = colors.HexColor("#D9D9D9")  # tło najlepszego modelu – jak w dokumencie wyników
MAKS_NAGLOWKOW = 27                 # tyle wierszy mieści jedna strona „Spisu treści” (uklad.SpisTresci)

META = dict(
    PRZEDMIOT="Naukowy projekt zespołowy",
    TYP_DOKUMENTU="Sprawozdanie z laboratorium nr 5",
    TYTUL="Trenowanie modeli klasyfikacyjnych i wybór najlepszych modeli",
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
ZR_SKRYPT = "skrypt prowadzącego (materialy\\PROGRAMY\\uczenieModeli.py)."
S_WZOR = ParagraphStyle("wzor", parent=S_TEKST, alignment=TA_CENTER, spaceBefore=1, spaceAfter=5)
S_ETYKIETA = ParagraphStyle("etykieta", parent=S_TEKST, keepWithNext=1)
ZAKAZANE = ["Lisek", "Wilczyńska", "Prowadząca", "ShelfSight", "2025/2026", "[DO UZUPEŁNIENIA]", "[BRAK DANYCH]"]


# ----------------------------------------------------------------------------------------------- formatowanie
def n(x):
    """Liczba całkowita z (niełamliwym) odstępem tysięcy – zapis polski."""
    return f"{int(round(x)):,}".replace(",", " ")


def dz(x, miejsca=1):
    """Liczba dziesiętna z przecinkiem i znakiem minus (U+2212)."""
    return f"{x:.{miejsca}f}".replace(".", ",").replace("-", "−")


def a2(x):
    """Dokładność walidacji z precyzją zapisu pliku UCZENIE (MIEJSCA miejsc po przecinku)."""
    return dz(x, MIEJSCA)


def P(t):
    return Paragraph(t, S_TEKST)


def punkty(lista):
    return [Paragraph(t, S_PUNKT, bulletText="•") for t in lista]


def kod_html(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wzor(t):
    return Paragraph(t, S_WZOR)


def lista_i(nazwy):
    return ", ".join(f"<i>{kod_html(c)}</i>" for c in nazwy)


def wylicz(el, spojnik="i"):
    """„a, b i c” – wyliczenie w zdaniu."""
    el = [str(x) for x in el]
    if len(el) <= 1:
        return "".join(el)
    return ", ".join(el[:-1]) + f" {spojnik} " + el[-1]


def odm(k, jeden, kilka, wiele):
    """Odmiana rzeczownika po liczebniku: 1 seria, 2–4 serie, 5+ serii (z wyjątkiem 12–14)."""
    if k == 1:
        return jeden
    return kilka if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else wiele


def zakresy(liczby):
    """[2, 3, 4, 7, 9, 10] → „2–4, 7, 9–10” (zwarte wyliczenie wartości N)."""
    liczby = sorted(set(int(x) for x in liczby))
    out, i = [], 0
    while i < len(liczby):
        j = i
        while j + 1 < len(liczby) and liczby[j + 1] == liczby[j] + 1:
            j += 1
        out.append(str(liczby[i]) if i == j else f"{liczby[i]}–{liczby[j]}")
        i = j + 1
    return ", ".join(out)


def od_do(a, b, fmt=n):
    """„a–b” albo samo „a”, gdy granice są równe."""
    return fmt(a) if a == b else f"{fmt(a)}–{fmt(b)}"


def minuty(x):
    """Czas w minutach: poniżej 10 min – 2 miejsca, dalej 1 miejsce."""
    return dz(x, 2 if x < 10 else 1)


class RysunekElastyczny(Flowable):
    """Rysunek jak uklad.rysunek() (podpis nad, „Źródło” pod, te same style), który – gdy nie mieści się
    w pozostałym miejscu strony – może zmniejszyć szerokość do MIN_SKALA nominalnej, zamiast zostawiać lukę."""
    MIN_SKALA = 0.75

    def __init__(self, nr, tytul, sciezka, szer, zrodlo):
        super().__init__()
        from PIL import Image as PI
        with PI.open(sciezka) as im:
            w, h = im.size
        self.sciezka, self.szer0, self.prop = str(sciezka), szer, h / w
        self.pod = Paragraph(f"Rysunek {nr}. {tytul}", S_PODPIS)
        self.zr = Paragraph(f"Źródło: {zrodlo}", S_ZRODLO)
        self.aw, self.szer, self.wys = 0, szer, 0

    def _h(self, aw, szer):
        hp = self.pod.wrap(aw, 1e6)[1]
        hz = self.zr.wrap(aw, 1e6)[1]
        return (S_PODPIS.spaceBefore + hp + S_PODPIS.spaceAfter + szer * self.prop + S_ZRODLO.spaceBefore + hz
                + S_ZRODLO.spaceAfter)

    def wrap(self, aw, ah):
        self.aw, s = aw, self.szer0
        if self._h(aw, s) > ah:
            s_fit = (ah - self._h(aw, 0)) / self.prop
            if s_fit >= self.szer0 * self.MIN_SKALA:
                s = s_fit
        self.szer = min(s, self.szer0)
        self.wys = self._h(aw, self.szer)
        return aw, self.wys

    def split(self, aw, ah):
        return []

    def draw(self):
        c, y = self.canv, self.wys - S_PODPIS.spaceBefore
        hp = self.pod.wrap(self.aw, 1e6)[1]
        y -= hp
        self.pod.drawOn(c, 0, y)
        y -= S_PODPIS.spaceAfter
        h = self.szer * self.prop
        y -= h
        c.drawImage(self.sciezka, (self.aw - self.szer) / 2, y, self.szer, h, mask="auto")
        y -= S_ZRODLO.spaceBefore + self.zr.wrap(self.aw, 1e6)[1]
        self.zr.drawOn(c, 0, y)


def rys(nr, tytul, sciezka, szer, zrodlo):
    return [RysunekElastyczny(nr, tytul, sciezka, szer, zrodlo)]


def lst_blok(linie, nr, opis, zrodlo):
    """Listing jak uklad.listing(), z akapitem „Źródło” w tej samej grupie KeepTogether."""
    return KeepTogether([Spacer(1, 3), Listing("\n".join(linie)), Paragraph(f"Listing {nr}. {opis}", S_LISTING),
                         Paragraph(f"Źródło: {zrodlo}", S_ZRODLO)])


def tabela(nr, tytul, dane, kolumny, zrodlo, wyrownanie=None, rozmiar=8.3, szare=()):
    """Tabela jak uklad.tabela() (ten sam wygląd), rozszerzona o szare tło wskazanych wierszy danych
    (szare – numery wierszy liczone od 1, bez nagłówka) – wyróżnienie najlepszego modelu jak w dokumencie wyników."""
    s = sum(kolumny)
    szer = [TAB_SZER * k / s for k in kolumny]
    sk = ParagraphStyle("k", parent=S_KOM, fontSize=rozmiar, leading=rozmiar * 1.16)
    skn = ParagraphStyle("kn", parent=S_KOM_N, fontSize=rozmiar, leading=rozmiar * 1.16)
    skr = ParagraphStyle("kr", parent=sk, alignment=2)
    skc = ParagraphStyle("kc", parent=sk, alignment=1)
    wiersze = [[Paragraph(str(x), skn) for x in dane[0]]]
    for w in dane[1:]:
        wiersz = []
        for j, x in enumerate(w):
            st = sk
            if wyrownanie and wyrownanie[j] == "R":
                st = skr
            elif wyrownanie and wyrownanie[j] == "C":
                st = skc
            wiersz.append(Paragraph(str(x), st))
        wiersze.append(wiersz)
    t = Table(wiersze, colWidths=szer, hAlign="LEFT", repeatRows=1)
    styl = [("GRID", (0, 0), (-1, -1), 0.45, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.2)]
    styl += [("BACKGROUND", (0, i), (-1, i), SZARY) for i in szare]
    t.setStyle(TableStyle(styl))
    return [KeepTogether([Paragraph(f"Tabela {nr}. {tytul}", S_PODPIS), t, Paragraph(f"Źródło: {zrodlo}", S_ZRODLO)])]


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


# ----------------------------------------------------------------------------------------------- dane z plików
def czytaj_csv(p, **kw):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, **kw))


def czytaj_json(p):
    p = Path(p)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


BRAKI = []  # (plik, skrypt, który go tworzy)


def _jest(p, skad):
    if Path(p).exists():
        return True
    BRAKI.append((str(p), skad))
    return False


def json_w(p, skad):
    return czytaj_json(p) if _jest(p, skad) else None


def csv_w(p, skad, **kw):
    return czytaj_csv(p, **kw) if _jest(p, skad) else None


def _stop_braki():
    """Czytelny komunikat, gdy nie ma jeszcze wyników uczenia (albo nie uruchomiono 05–07)."""
    stan = czytaj_json(QC / "kolejka_stan.json") or {}
    L = ["", "Nie można zbudować sprawozdania – brakuje plików wynikowych:"]
    L += [f"  - {W.wzgl(Path(p)) if Path(p).is_absolute() else p}   ← {skad}" for p, skad in BRAKI]
    if stan:
        akt = stan.get("aktualna") or {}
        L.append(f"Stan kolejki uczenia (qc/kolejka_stan.json): {stan.get('stan')}, gotowe serie "
                 f"{stan.get('gotowe')}/{stan.get('serie')}"
                 + (f", bieżąca: {akt.get('metoda')} × {akt.get('klasyfikator')}" if akt else "") + ".")
    L += ["Kolejność po zakończeniu kolejki (katalog src): 05_kontrola_uczenia.py → 06_najlepsze.py → 07_wykresy.py "
          "→ sprawozdanie\\generuj_sprawozdanie.py.", ""]
    raise SystemExit("\n".join(L))


KONF = W.wczytaj_konfiguracje()
M_SEL = list(W.METODY)                     # FISHER, ANOVA, RELIEF, SFS, SBS, RFE – kolejność menu skryptu
KL = list(W.KLASYFIKATORY)                 # LDA, SVM, KNN, DT, MLP, RF – kolejność funkcji skryptu
KL_ALF = sorted(KL)                        # DT, KNN, LDA, MLP, RF, SVM – kolejność wierszy tabel wyników
NM = W.NAZWY_METOD
PLIK_UCZ = W.MATERIALY / KONF["skrypt_uczenia"]
PLIK_KOPIE = QC / "kopie_skryptu.md"

D = json_w(TU / "dane.json", "src\\07_wykresy.py (wymaga 06_najlepsze.py)")
NJ = json_w(QC / "najlepsze.json", "src\\06_najlepsze.py (po zakończeniu 36 serii)")
KU = json_w(QC / "kontrola_uczenia.json", "src\\05_kontrola_uczenia.py")
PK = json_w(QC / "przygotowanie.json", "src\\01_przygotuj.py")
SZ = json_w(QC / "szacunek_czasu.json", "src\\03_szacuj_czas.py")
NAJ_CSV = csv_w(W.TABELA_NAJLEPSZYCH, "src\\06_najlepsze.py", delimiter=";")
TAB_M = {m: csv_w(QC / "tabele" / f"{m}.csv", "src\\06_najlepsze.py", delimiter=";") for m in M_SEL}
KOLEJKA = csv_w(W.KOLEJKA_CSV, "src\\04_kolejka.py")
_jest(PLIK_UCZ, "src\\01_przygotuj.py (kopia materiałów prowadzącego)")
_jest(PLIK_KOPIE, "src\\01_przygotuj.py")
RYS_WLASNE = (["schemat.png", "krzywe_przeglad.png", "mapa_acc.png", "mapa_k.png", "czasy.png"]
              + [f"krzywe_{m}.png" for m in M_SEL])
for _r in RYS_WLASNE:
    _jest(RYS / _r, "src\\07_wykresy.py")
for _m in M_SEL:
    _jest(W.WYKRESY / f"WYKRES_{_m}.png", "src\\07_wykresy.py (wykresUczenia.py prowadzącego)")
KLUCZE_D = ["d", "n_train", "n_test", "klasy_train", "rankingi", "k_min", "k_max", "liczba_k", "cv", "scoring",
            "siatki", "trenowan_lacznie", "odpowiedzi_menu", "funkcje", "serie", "najlepsze_metod",
            "najlepsze_ogolnie", "najlepsze_modele_folder", "czasy_serii_min", "czas_lacznie_h", "kontrola", "wersje"]
if D is not None:
    _bk = [k for k in KLUCZE_D if k not in D or D[k] in (None, {}, [])]
    if _bk:
        BRAKI.append((f"sprawozdanie/dane.json – brak kluczy: {', '.join(_bk)}",
                      "src\\07_wykresy.py (pełny przebieg, bez --tylko-prowadzacego)"))
if NJ is not None and not NJ.get("przebiegi"):
    BRAKI.append(("qc/najlepsze.json – brak klucza „przebiegi”", "src\\06_najlepsze.py"))
if BRAKI:
    _stop_braki()

KK = czytaj_json(KK_PLIK)          # kontrola końcowa (09) – opcjonalna w chwili budowy
KN = None                          # kontrola niezależna – ustawiana w __main__
KS_PROBNA = czytaj_json(QC / "kontrola_serii_RELIEF_LDA.json")   # przebieg próbny (faza 2) – opcjonalny


def _lab4():
    """Dane lab 4 (tylko odczyt): sprawozdanie/dane.json i qc/kontrola_przetwarzania.json; brak → None."""
    try:
        kat = W.znajdz_lab4()
    except SystemExit:
        return None, None
    return czytaj_json(kat / "sprawozdanie" / "dane.json"), czytaj_json(kat / "qc" / "kontrola_przetwarzania.json")


L4, L4_KP = _lab4()

d = int(D["d"])
N_TR, N_TE = int(D["n_train"]), int(D["n_test"])
KLASY = {int(k): int(v) for k, v in D["klasy_train"].items()}
C_KL = len(KLASY)
K_MIN, K_MAX, LICZBA_K = int(D["k_min"]), int(D["k_max"]), int(D["liczba_k"])
CV = int(D["cv"]) if re.fullmatch(r"\d+", str(D["cv"]).strip()) else None
SIATKI = D["siatki"]
WER = D["wersje"]
SERIE = {(w["metoda_selekcji"], w["klasyfikator"]): w for w in D["serie"]}
PRZEB = NJ["przebiegi"]
CZASY = {k: float(v) for k, v in D["czasy_serii_min"].items()}
TOL_ACC = W.TOL_ACC
_fm = [(v.get("format_uczenia") or {}).get("miejsca_po_przecinku") for v in (KU.get("serie") or {}).values()]
_fm = [x for x in _fm if isinstance(x, int) and x > 0]
MIEJSCA = Counter(_fm).most_common(1)[0][0] if _fm else 2      # precyzja zapisu ACC w plikach UCZENIE
KROK = 10 ** (-MIEJSCA)                                         # najmniejsza różnica ACC widoczna w pliku UCZENIE
POZIOM_LOS = 1 / C_KL                                           # zgadywanie przy równych klasach
POZIOM_WIEKSZ = max(KLASY.values()) / N_TR                      # zawsze najliczniejsza klasa
CECHY_B = odm(d, "cechę", "cechy", "cech")                      # „22 cechy”, „25 cech” (mianownik/biernik)


# ----------------------------------------------------------------------------------------------- fragmenty kodu
MAKS = 88


def wytnij(plik, nazwa):
    """Definicja funkcji z pliku źródłowego (od „def nazwa(” do następnego wiersza na poziomie modułu)."""
    lin = [l.rstrip() for l in Path(plik).read_text(encoding="utf-8").splitlines()]
    i0 = next(i for i, l in enumerate(lin) if l.startswith(f"def {nazwa}("))
    i1 = next((i for i in range(i0 + 1, len(lin)) if lin[i] and not lin[i][0].isspace()), len(lin))
    blok = lin[i0:i1]
    while blok and not blok[-1].strip():
        blok.pop()
    return blok


def dopasuj(lin, maks=MAKS):
    """Długie wiersze kodu dzielone po przecinku (wcięcie + 8) – tak, by listing mieścił się w ramce."""
    out = []
    for l in lin:
        wc = len(l) - len(l.lstrip())
        while len(l) > maks:
            i = l.rfind(", ", 0, maks)
            if i <= wc:
                l = l[:maks - 2] + " …"
                break
            out.append(l[:i + 1])
            l = " " * (wc + 8) + l[i + 2:]
        out.append(l)
    return out


def zastap(lin, wzorzec):
    """Wiersze pasujące do wzorca zastąpione jednym wierszem „…” (kolejne – jednym)."""
    out = []
    for l in lin:
        if re.match(wzorzec, l.strip()):
            if not out or out[-1].strip() != "…":
                out.append(" " * (len(l) - len(l.lstrip())) + "…")
            continue
        out.append(l)
    return out


def bez_wciecia(lin):
    wc = min(len(l) - len(l.lstrip()) for l in lin if l.strip())
    return [l[wc:] for l in lin]


def _idx(lin, wz):
    return next(i for i, l in enumerate(lin) if re.search(wz, l))


def _separator(l):
    """Wiersz samego komentarza-separatora skryptu (# ***, # *** TO ZMIENIAĆ ***, # ********)."""
    return re.fullmatch(r"\s*#\s*\*+.*", l) is not None


def diff_kopii(kl):
    """Blok ```diff sekcji „## uczenieModeli_<K>.py” z qc/kopie_skryptu.md (wiersze bez końcowych spacji)."""
    lin = PLIK_KOPIE.read_text(encoding="utf-8").splitlines()
    i0 = next(i for i, l in enumerate(lin) if l.startswith("## ") and f"_{kl}.py" in l)
    i1 = next(i for i in range(i0, len(lin)) if lin[i].startswith("```"))
    i2 = next(i for i in range(i1 + 1, len(lin)) if lin[i].startswith("```"))
    return [l.rstrip() for l in lin[i1 + 1:i2] if l.strip()]


def estymatory_skryptu(plik, funkcje):
    """{kod klasyfikatora: konstruktor kroku 'clf' potoku} – odczyt z drzewa składni skryptu (bez uruchamiania)."""
    drzewo = ast.parse(Path(plik).read_text(encoding="utf-8"))
    odw = {v: k for k, v in funkcje.items()}
    wynik = {}
    for wz in drzewo.body:
        if not (isinstance(wz, ast.FunctionDef) and wz.name in odw):
            continue
        for el in ast.walk(wz):
            if (isinstance(el, ast.Call) and getattr(el.func, "id", getattr(el.func, "attr", "")) == "Pipeline"
                    and el.args and isinstance(el.args[0], ast.List) and el.args[0].elts
                    and isinstance(el.args[0].elts[-1], ast.Tuple) and len(el.args[0].elts[-1].elts) == 2):
                wynik[odw[wz.name]] = ast.unparse(el.args[0].elts[-1].elts[1])
                break
    return wynik


def wywolania_main(plik):
    """(aktywne, zakomentowane) wywołania funkcji klasyfikatorów w main() skryptu prowadzącego."""
    akt, zak = [], []
    for l in wytnij(plik, "main")[1:]:
        m1 = re.match(r"^\s+(\w+)\(\)", l)
        m2 = re.match(r"^\s+#\s*(\w+)\(\)", l)
        if m1 and m1[1] in KONF["funkcje"].values():
            akt.append(m1[1])
        elif m2 and m2[1] in KONF["funkcje"].values():
            zak.append(m2[1])
    return akt, zak


try:
    LST_MENU = dopasuj(zastap(wytnij(PLIK_UCZ, "konfiguracja"),
                              r"^print\('(?:[2-9]\. |\\n\*\*\* USTAWIENIA|METODA SELEKCJI)"))
    _svm = wytnij(PLIK_UCZ, KONF["funkcje"]["SVM"])
    _ip, _if = _idx(_svm, r"pipe\s*=\s*Pipeline"), _idx(_svm, r"gs\s*=\s*gs\.fit")
    _id, _ix = _idx(_svm, r"df\s*=\s*pd\.DataFrame"), _idx(_svm, r"X_train_temp\s*=")
    _ic = _idx(_svm, r"clf\s*=\s*gs\.best_estimator_")
    LST_SIATKA = dopasuj(bez_wciecia([l for l in _svm[_ip:_if + 1] if l.strip() and not _separator(l)]))
    _wc = len(_svm[_ix]) - len(_svm[_ix].lstrip())
    LST_PETLA = dopasuj([_svm[0], "    …"] + [l for l in _svm[_id:_ix + 1] if l.strip()] + [" " * _wc + "…"]
                        + [l for l in _svm[_ic:] if l.strip() and not _separator(l)])
    DIFF = {kl: diff_kopii(kl) for kl in KL}
    MAIN_AKT, MAIN_ZAK = wywolania_main(PLIK_UCZ)
    ESTYM = estymatory_skryptu(PLIK_UCZ, KONF["funkcje"])
except StopIteration:
    raise SystemExit(f"Nie znaleziono oczekiwanego fragmentu w {PLIK_UCZ} lub {PLIK_KOPIE} – skrypt prowadzącego "
                     "albo opis kopii ma inną budowę niż w chwili pisania generatora (sprawdź konfiguracja.json).")
KOPIE_ZMIENIONE = [kl for kl in KL if any(l.startswith(("-", "+")) for l in DIFF[kl])]
KOPIE_BEZ_ZMIAN = [kl for kl in KL if kl not in KOPIE_ZMIENIONE]
LST_KOPIE = dopasuj([l for kl in ("SVM", "RF") if kl in KOPIE_ZMIENIONE for l in DIFF[kl]])
ZMIAN_W_KOPII = sorted({sum(1 for l in DIFF[kl] if l.startswith("-") and not l.startswith("---"))
                        for kl in KOPIE_ZMIENIONE})
_as = (QC / "analiza_skryptow.md").read_text(encoding="utf-8") if (QC / "analiza_skryptow.md").exists() else ""
_ms = re.search(r"jedno dopasowanie potoku SVM = (\d+) dopasowa", _as)
SVC_NA_POTOK = int(_ms[1]) if _ms else None      # 5 foldów kalibracji + 1 dopasowanie końcowe (analiza skryptu)


# ----------------------------------------------------------------------------------------------- siatki i liczby
def siatka_slownik(kl):
    """Siatka hiperparametrów klasyfikatora (dane.json["siatki"][K]["siatka"]) jako słownik; None, gdy nieczytelna."""
    try:
        v = ast.literal_eval(str(SIATKI[kl].get("siatka")))
    except Exception:
        return None
    if isinstance(v, (list, tuple)):
        if len(v) != 1:
            return None
        v = v[0]
    return v if isinstance(v, dict) else None


def wartosci_txt(v):
    """Wartości parametru w zapisie zwartym: ciągi kolejnych liczb jako „1, 2, …, 10”."""
    if not isinstance(v, (list, tuple)):
        return kod_html(v)
    el = list(v)
    calk = all(isinstance(x, int) and not isinstance(x, bool) for x in el)
    if len(el) > 6 and calk and el == list(range(el[0], el[-1] + 1)):
        return f"{el[0]}, {el[1]}, …, {el[-1]}"
    krot = all(isinstance(x, tuple) and len(x) == 1 and isinstance(x[0], int) for x in el)
    if len(el) > 6 and krot and [x[0] for x in el] == list(range(el[0][0], el[-1][0] + 1)):
        return f"({el[0][0]},), ({el[1][0]},), …, ({el[-1][0]},)"
    return ", ".join(kod_html(x if isinstance(x, str) else repr(x)) for x in el)


KOMB = {kl: int(SIATKI[kl]["kombinacje"]) for kl in KL}
TREN_SERIA = {kl: int(SIATKI[kl]["trenowan_na_serie"]) for kl in KL}
TREN_METODA = sum(TREN_SERIA.values())
TREN_LACZ = int(D["trenowan_lacznie"])
LICZBA_SERII = len(M_SEL) * len(KL)
MODELI = LICZBA_SERII * LICZBA_K
SIATKA_OK = {kl: (siatka_slownik(kl) is not None
                  and math.prod(len(v) if isinstance(v, (list, tuple)) else 1
                                for v in siatka_slownik(kl).values()) == KOMB[kl]) for kl in KL}


# ----------------------------------------------------------------------------------------------- czasy serii
PROG_ANOM = 5.0     # seria uznana za zawyżoną, gdy trwa ponad PROG_ANOM × mediana pozostałych serii klasyfikatora
OK_KOLEJKI = {}
for _w in KOLEJKA:
    if _w.get("status") == "OK":
        OK_KOLEJKI[(_w["metoda"], _w["klasyfikator"])] = _w       # ostatni poprawny przebieg serii


def czas(m, kl):
    return CZASY.get(f"{m}_{kl}")


def _dt(t):
    return datetime.fromisoformat(str(t).replace(" ", "T"))


def kroki_dziennika(m, kl):
    """Czasy kolejnych kroków k serii z dziennika qc/logi/uczenie_<M>_<K>.txt (ostatni przebieg):
    lista (k, sekundy od poprzedniego znacznika). None, gdy dziennika nie da się odczytać."""
    p = W.LOGI / f"uczenie_{m}_{kl}.txt"
    if not p.exists():
        return None
    bloki, akt = [], None
    for l in p.read_text(encoding="utf-8", errors="replace").splitlines():
        ms = re.match(r"^# .*\| start (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", l)
        if ms:
            akt = [("start", _dt(ms[1]))]
            bloki.append(akt)
            continue
        mk = re.match(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] N: (\d+) ", l)
        if mk and akt is not None:
            akt.append((int(mk[2]), _dt(mk[1])))
    if not bloki or len(bloki[-1]) < 3:
        return None
    b = bloki[-1]
    return [(b[i][0], (b[i][1] - b[i - 1][1]).total_seconds()) for i in range(1, len(b))]


PROG_KROK = 20.0    # ... albo gdy jeden krok pętli trwa ponad PROG_KROK × mediana pozostałych kroków serii
PROG_KROK_MIN = 30  # ... i ponad 30 min (przerwa w obrębie serii – np. uśpienie systemu)


def _najdluzszy_krok(kr):
    """(k, sekundy) najdłuższego kroku i mediana pozostałych kroków [s]; None, gdy brak dziennika."""
    if not kr or len(kr) < 3:
        return None, None
    naj = max(kr, key=lambda x: x[1])
    return naj, statistics.median([s for k, s in kr if (k, s) != naj])


def _przerwa_w_serii(m, kl):
    naj, med = _najdluzszy_krok(kroki_dziennika(m, kl))
    return bool(naj) and naj[1] > 60 * PROG_KROK_MIN and med > 0 and naj[1] > PROG_KROK * med


_ANOM_KLUCZE = set()
for _kl in KL:
    for _m in M_SEL:
        _t = czas(_m, _kl)
        _inne = [czas(x, _kl) for x in M_SEL if x != _m and czas(x, _kl) is not None]
        if _t is None or len(_inne) < 3:
            continue
        _med = statistics.median(_inne)
        if (_t > PROG_ANOM * _med and _t - _med > 10) or _przerwa_w_serii(_m, _kl):
            _ANOM_KLUCZE.add((_m, _kl))

ANOMALIE = []       # serie o zawyżonym czasie zegarowym: dict(m, kl, min, mediana, krok, krok_min, reszta_min)
for _kl in KL:
    for _m in M_SEL:
        if (_m, _kl) not in _ANOM_KLUCZE:
            continue
        _t = czas(_m, _kl)
        # mediana pozostałych serii klasyfikatora – bez innych serii o zawyżonym czasie
        _inne = [czas(x, _kl) for x in M_SEL if (x, _kl) not in _ANOM_KLUCZE and czas(x, _kl) is not None]
        _med = statistics.median(_inne)
        _kr = kroki_dziennika(_m, _kl)
        _naj = max(_kr, key=lambda x: x[1]) if _kr else None
        ANOMALIE.append(dict(m=_m, kl=_kl, min=_t, mediana=_med, krok=_naj[0] if _naj else None,
                             krok_min=_naj[1] / 60 if _naj else None,
                             reszta_min=(sum(s for _, s in _kr) - _naj[1]) / 60 if _naj else None,
                             krokow=len(_kr) if _kr else None))


def czasy_klas(kl, bez_anomalii=True):
    return [czas(m, kl) for m in M_SEL if czas(m, kl) is not None
            and not (bez_anomalii and (m, kl) in _ANOM_KLUCZE)]


T_ZEGAR_MIN = sum(CZASY.values())                                          # suma czasów zegarowych 36 serii
_MED_ANOM = {(x["m"], x["kl"]): x["mediana"] for x in ANOMALIE}
# suma po zastąpieniu serii o zawyżonym czasie medianą pozostałych serii tego samego klasyfikatora
T_SKOR_MIN = sum(_MED_ANOM.get((m_, k_), czas(m_, k_)) for m_ in M_SEL for k_ in KL if czas(m_, k_) is not None)
PROGN_SERIA_MIN = {kl: 60 * float(SZ["seria_h"][kl]) for kl in KL if kl in (SZ.get("seria_h") or {})}
PROGN_H, PROGN_H_GORNA = SZ.get("lacznie_h"), SZ.get("lacznie_h_gorna")
_st = [_dt(w["start"]) for w in OK_KOLEJKI.values() if w.get("start")]
_ko = [_dt(w["koniec"]) for w in OK_KOLEJKI.values() if w.get("koniec")]
KOLEJKA_OD, KOLEJKA_DO = (min(_st), max(_ko)) if _st and _ko else (None, None)


# ----------------------------------------------------------------------------------------------- wyniki pomocnicze
def przebieg(m, kl):
    p = PRZEB[f"{m}_{kl}"]
    return [(int(x), float(a)) for x, a in zip(p["N"], p["ACC"])]


def regula(pary):
    """Reguła wyboru w serii: największa ACC (wartość z pliku UCZENIE); przy remisie – najmniejsze N."""
    mx = max(a for _, a in pary)
    return min(x for x, a in pary if mx - a <= TOL_ACC), mx


def regula_metody(wiersze):
    """Ta sama reguła wśród najlepszych modeli serii jednej metody; remis ACC i N → wszystkie."""
    mx = max(w["ACC"] for w in wiersze)
    kand = [w for w in wiersze if mx - w["ACC"] <= TOL_ACC]
    nmin = min(w["N"] for w in kand)
    return [w for w in kand if w["N"] == nmin]


def analiza(m, kl):
    """Opis krzywej ACC(N) serii: maksimum, remisy, przebieg po maksimum."""
    pary = przebieg(m, kl)
    w = SERIE[(m, kl)]
    nb, ab = int(w["N"]), float(w["ACC"])
    po = [(x, a) for x, a in pary if x > nb]
    dno = min(po, key=lambda t: (t[1], t[0])) if po else None
    if not po:
        ksz = "koniec"                      # maksimum przy największym N
    elif ab - dno[1] <= TOL_ACC:
        ksz = "plateau"                     # po maksimum bez zmian
    elif ab - dno[1] <= KROK + 1e-9:
        ksz = "wahania"                     # po maksimum najwyżej jeden krok zaokrąglenia w dół
    else:
        ksz = "spadek"
    return dict(m=m, kl=kl, pary=pary, N=nb, ACC=ab, a_pocz=pary[0][1], n_pocz=pary[0][0], a_konc=pary[-1][1],
                n_konc=pary[-1][0], remis=[x for x, a in pary if abs(a - ab) <= TOL_ACC], dno=dno, ksztalt=ksz,
                a_min=min(a for _, a in pary))


AN = {(m, kl): analiza(m, kl) for m in M_SEL for kl in KL}
NAJ_M = {m: [w for w in D["serie"] if w["metoda_selekcji"] == m and w["najlepszy_dla_metody"]] for m in M_SEL}
NAJ_OG = [w for w in D["serie"] if w.get("najlepszy_ogolnie")]
ACC_MAX = max(w["ACC"] for w in D["serie"])
ACC_MIN_NAJL = min(w["ACC"] for w in D["serie"])


def srednia_krzywa(m, zbior=None):
    """Średnia ACC klasyfikatorów (domyślnie sześciu) dla kolejnych N – lista (N, średnia)."""
    zbior = zbior or KL
    siatka_n = [x for x, _ in przebieg(m, zbior[0])]
    sl = {kl: dict(przebieg(m, kl)) for kl in zbior}
    return [(x, statistics.mean(sl[kl][x] for kl in zbior)) for x in siatka_n if all(x in sl[kl] for kl in zbior)]


def symbol(w):
    """Symbol modelu jak w dokumencie wyników: nazwa pliku bez „MODEL_”."""
    s = str(w["model"])
    return s[len("MODEL_"):] if s.upper().startswith("MODEL_") else s


def parametry_dok(w):
    """Optymalne parametry jak w dokumencie wyników: słownik z pliku UCZENIE bez nawiasów klamrowych."""
    t = str(w.get("hiperparametry") or "").strip()
    sl = W.parsuj_parametry(t)
    if sl and not W.parametry_bez_nazw(sl):
        return ", ".join(f"{k!r}: {v!r}" for k, v in sl.items())
    if str(w.get("hiperparametry_zrodlo", "")).startswith("model"):
        return str(w.get("hiperparametry_czytelnie", t))
    return t[1:-1] if t.startswith("{") and t.endswith("}") else t


def parametry_zdanie(w):
    """Hiperparametry w zdaniu: „max_depth = 7; n_estimators = 50” (nazwy bez przedrostka potoku)."""
    return kod_html(w.get("hiperparametry_czytelnie") or parametry_dok(w))


def _uczenie_z_pliku(m, kl):
    """Przebieg ACC(N) wprost z pliku UCZENIE_<M>_<K>.csv serii; None, gdy pliku nie da się odczytać."""
    p = W.folder_serii(KONF, m, kl) / W.nazwa_uczenia(KONF, m, kl)
    if not p.exists():
        return None
    try:
        df, _ = W.czytaj_uczenie(p, KONF)
        return [(int(x), float(a)) for x, a in zip(df["N"], df["ACC"])]
    except Exception:
        return None


def _prawda(x):
    return str(x).strip().lower() in ("true", "1", "tak")


def sprawdz_spojnosc():
    """Kontrole wykonywane przez generator w czasie budowy: lista dict(nazwa, ok, opis, uwagi)."""
    wyn = []
    # 1. reguła wyboru przeliczona z plików UCZENIE i porównana z dane.json oraz qc/najlepsze.json
    zle, brak = [], 0
    for (m, kl), w in SERIE.items():
        pary = _uczenie_z_pliku(m, kl)
        if pary is None:
            brak += 1
            continue
        nb, ab = regula(pary)
        if nb != int(w["N"]) or abs(ab - float(w["ACC"])) > TOL_ACC:
            zle.append(f"{m} × {kl}: plik {nb}/{ab}, dane.json {w['N']}/{w['ACC']}")
        if pary != przebieg(m, kl):
            zle.append(f"{m} × {kl}: przebieg w qc/najlepsze.json ≠ plik UCZENIE")
    wyn.append(dict(nazwa="reguła w serii", ok=not zle and not brak, ile=len(SERIE) - brak,
                    uwagi=zle + ([f"nie odczytano {brak} plików UCZENIE"] if brak else [])))
    # 2. najlepszy model metody i ogółem
    zle = []
    for m in M_SEL:
        wyb = sorted(w["model"] for w in regula_metody([w for w in D["serie"] if w["metoda_selekcji"] == m]))
        if wyb != sorted(D["najlepsze_metod"].get(m, [])) or wyb != sorted(w["model"] for w in NAJ_M[m]):
            zle.append(f"{m}: {wyb} ≠ {D['najlepsze_metod'].get(m)}")
    og = sorted(w["model"] for w in regula_metody([w for m in M_SEL for w in NAJ_M[m]]))
    if og != sorted(D["najlepsze_ogolnie"]):
        zle.append(f"ogółem: {og} ≠ {D['najlepsze_ogolnie']}")
    wyn.append(dict(nazwa="reguła dla metody", ok=not zle, ile=len(M_SEL), uwagi=zle))
    # 3. wyniki/najlepsze_modele.csv
    zle = []
    if len(NAJ_CSV) != len(SERIE):
        zle.append(f"{len(NAJ_CSV)} wierszy zamiast {len(SERIE)}")
    for r in NAJ_CSV:
        w = SERIE.get((r.get("metoda_selekcji"), r.get("klasyfikator")))
        if (w is None or r.get("model") != w["model"] or int(float(r["N"])) != int(w["N"])
                or abs(float(r["ACC"]) - float(w["ACC"])) > TOL_ACC
                or _prawda(r.get("najlepszy_dla_metody")) != bool(w["najlepszy_dla_metody"])
                or _prawda(r.get("najlepszy_ogolnie")) != bool(w.get("najlepszy_ogolnie"))):
            zle.append(f"{r.get('metoda_selekcji')} × {r.get('klasyfikator')}")
    wyn.append(dict(nazwa="najlepsze_modele.csv", ok=not zle, ile=len(NAJ_CSV), uwagi=zle))
    # 4. qc/tabele/<M>.csv
    zle = []
    for m in M_SEL:
        for r in TAB_M[m]:
            w = SERIE.get((m, r.get("Metoda klasyfikacji")))
            if (w is None or r.get("Nazwa modelu") != w["model"] or int(float(r["Optymalna liczba cech"])) != int(w["N"])
                    or abs(float(r["Dokładność"]) - float(w["ACC"])) > TOL_ACC
                    or _prawda(r.get("Najlepszy")) != bool(w["najlepszy_dla_metody"])):
                zle.append(f"{m} × {r.get('Metoda klasyfikacji')}")
        if len(TAB_M[m]) != len(KL):
            zle.append(f"{m}: {len(TAB_M[m])} wierszy")
    wyn.append(dict(nazwa="qc/tabele", ok=not zle, ile=sum(len(v) for v in TAB_M.values()), uwagi=zle))
    # 5. zawartość folderu NAJLEPSZE MODELE
    w_folderze = sorted(p.name for p in W.NAJLEPSZE.iterdir() if p.is_file()) if W.NAJLEPSZE.exists() else []
    ok = w_folderze == sorted(D["najlepsze_modele_folder"])
    wyn.append(dict(nazwa="NAJLEPSZE MODELE", ok=ok, ile=len(w_folderze),
                    uwagi=[] if ok else [f"w folderze {len(w_folderze)} plików, w dane.json "
                                         f"{len(D['najlepsze_modele_folder'])}"]))
    return wyn


SPOJNOSC = sprawdz_spojnosc()


# ----------------------------------------------------------------------------------------------- zdania z danych
def _zdania_czasy(ilorazy):
    """Akapit po tabeli czasów: czas łączny, udział klasyfikatorów, porównanie z prognozą."""
    zeg_h, skor_h = T_ZEGAR_MIN / 60, T_SKOR_MIN / 60
    sumy = {k: sum(_MED_ANOM.get((m, k), czas(m, k)) for m in M_SEL if czas(m, k) is not None) for k in KL}
    por = sorted(sumy, key=lambda k: -sumy[k])
    z = [f"Łączny czas {len(CZASY)} serii wyniósł {dz(skor_h, 2)} h"
         + (f" po korekcie opisanej poniżej (suma czasów zegarowych: {dz(zeg_h, 2)} h)" if ANOMALIE else "") + ".",
         f"Najwięcej czasu zajęły serie klasyfikatora {por[0]} ({dz(100 * sumy[por[0]] / T_SKOR_MIN, 0)}% czasu "
         f"łącznego) i {por[1]} ({dz(100 * sumy[por[1]] / T_SKOR_MIN, 0)}%), najmniej – {por[-1]} "
         f"({minuty(sumy[por[-1]])} min na {len(M_SEL)} serii)."]
    if PROGN_H:
        z.append(f"Czas rzeczywisty stanowi {dz(100 * skor_h / PROGN_H, 0)}% prognozy ({dz(PROGN_H, 1)} h)"
                 + ((" i mieści się w oszacowaniu górnym" if skor_h <= PROGN_H_GORNA else
                     " i przekracza oszacowanie górne") + f" ({dz(PROGN_H_GORNA, 1)} h)"
                    if PROGN_H_GORNA is not None else "") + ".")
    if ilorazy:
        kmx = max(ilorazy, key=lambda k: ilorazy[k])
        kmn = min(ilorazy, key=lambda k: ilorazy[k])
        z.append(f"Iloraz mediany czasu serii i prognozy wynosi od {dz(ilorazy[kmn], 2)} ({kmn}) do "
                 f"{dz(ilorazy[kmx], 2)} ({kmx}). Prognoza opiera się na pomiarze dla kilku pierwszych wartości N "
                 "i ekstrapolacji liniowej, dlatego dla klasyfikatorów, których czas uczenia zależy od zbieżności "
                 "algorytmu optymalizacji, ma charakter orientacyjny.")
    return " ".join(z)


def _zdania_czasy_rys():
    """Akapit po rysunku czasów: rozrzut między klasyfikatorami i w obrębie klasyfikatora."""
    zwykle = {k: v for k, v in CZASY.items() if tuple(k.split("_", 1)) not in _ANOM_KLUCZE}
    kmx = max(zwykle, key=lambda k: zwykle[k])
    kmn = min(zwykle, key=lambda k: zwykle[k])

    def et(k):
        m, kl = k.split("_", 1)
        return f"{NM.get(m, m)} × {kl}"

    rozrzut = {kl: max(czasy_klas(kl)) / min(czasy_klas(kl)) for kl in KL if czasy_klas(kl) and min(czasy_klas(kl)) > 0}
    krz = max(rozrzut, key=lambda k: rozrzut[k])
    z = [f"Czas serii zależy przede wszystkim od klasyfikatora: od {minuty(zwykle[kmn])} min ({et(kmn)}) do "
         f"{minuty(zwykle[kmx])} min ({et(kmx)})"
         + (", z pominięciem serii o zawyżonym czasie zegarowym" if ANOMALIE else "") + ".",
         f"W obrębie jednego klasyfikatora czasy dla sześciu metod selekcji są zbliżone – iloraz najdłuższej "
         f"i najkrótszej serii nie przekracza {dz(rozrzut[krz], 2)} ({krz}). Wynika to z budowy zadania: liczba "
         "trenowań w serii zależy tylko od siatki klasyfikatora, a pliki wszystkich metod mają tę samą liczbę "
         "obrazów i cech."]
    if KOLEJKA_OD and KOLEJKA_DO:
        z.append(f"Od uruchomienia pierwszej serii ({KOLEJKA_OD:%d.%m.%Y, %H:%M}) do zakończenia ostatniej "
                 f"({KOLEJKA_DO:%d.%m.%Y, %H:%M}) upłynęło {dz((KOLEJKA_DO - KOLEJKA_OD).total_seconds() / 3600, 1)} h.")
    return " ".join(z)


def _zdanie_anomalia(a):
    """Akapit o serii z zawyżonym czasem zegarowym (wykrytej na podstawie danych)."""
    inne = czasy_klas(a["kl"])
    w = OK_KOLEJKI.get((a["m"], a["kl"])) or {}
    t = (f"Seria {NM[a['m']]} × {a['kl']} ma czas zegarowy {minuty(a['min'])} min, podczas gdy pozostałe serie tego "
         f"klasyfikatora trwały {od_do(min(inne), max(inne), minuty)} min (mediana {minuty(a['mediana'])} min). ")
    if a["krok"] is not None:
        reszta = a["krokow"] - 1
        t += (f"Według dziennika serii jeden krok pętli (N = {a['krok']}) trwał {minuty(a['krok_min'])} min, "
              f"a {reszta} {odm(reszta, 'pozostały krok', 'pozostałe kroki', 'pozostałych kroków')} łącznie "
              f"{minuty(a['reszta_min'])} min. ")
    t += ("Tak długa, jednorazowa przerwa nie wynika z kosztu obliczeń – najpewniej praca komputera została w tym "
          "czasie wstrzymana (uśpienie systemu). ")
    if w:
        t += f"Seria zakończyła się poprawnie (kod wyjścia {w.get('kod')}, {w.get('modeli')} modeli), a wynik "
    else:
        t += "Wynik "
    t += ("uczenia nie zależy od czasu jego trwania, dlatego serii nie powtarzano; w zestawieniu z prognozą jej czas "
          f"zastąpiono medianą pozostałych serii klasyfikatora {a['kl']}.")
    return t


N_MALE = [x for x in range(K_MIN, K_MIN + 4) if x <= K_MAX]        # „mała liczba cech”: cztery pierwsze wartości N


def sr_male(m):
    """Średnia dokładność sześciu klasyfikatorów dla małych N (N_MALE) – miara jakości początku rankingu."""
    sl = dict(srednia_krzywa(m))
    return statistics.mean(sl[x] for x in N_MALE if x in sl)


SR_MALE = {m: sr_male(m) for m in M_SEL}


def _zdanie_ksztalt(a):
    """Przebieg krzywej po maksimum – zdanie podrzędne."""
    if a["ksztalt"] == "koniec":
        return f"maksimum przypada na koniec zakresu (N = {a['N']}), więc krzywa nie ma części opadającej"
    if a["ksztalt"] == "plateau":
        return f"po maksimum krzywa pozostaje na tym samym poziomie aż do N = {a['n_konc']}"
    if a["ksztalt"] == "wahania":
        return (f"po maksimum krzywa nie obniża się o więcej niż {dz(KROK, MIEJSCA)} (najniżej {a2(a['dno'][1])} "
                f"dla N = {a['dno'][0]}; dla N = {a['n_konc']}: {a2(a['a_konc'])})")
    return (f"po maksimum krzywa spada – najniżej do {a2(a['dno'][1])} dla N = {a['dno'][0]}, a dla "
            f"N = {a['n_konc']} wynosi {a2(a['a_konc'])}")


def akapit_krzywe(m):
    """Interpretacja rysunku krzywe_<M>.png: zakres ACC, „górka” średniej, krzywa najlepszego klasyfikatora."""
    naj = NAJ_M[m]
    sr = srednia_krzywa(m)
    sr_max = max(v for _, v in sr)
    n_sr = min(x for x, v in sr if sr_max - v <= 1e-9)
    amin = min(AN[(m, kl)]["a_min"] for kl in KL)
    amax = max(AN[(m, kl)]["ACC"] for kl in KL)
    z = [f"Dokładność walidacji modeli metody {NM[m]} mieści się w przedziale {a2(amin)}–{a2(amax)} (sześć "
         f"klasyfikatorów, N = {K_MIN}, …, {K_MAX}).",
         f"Średnia dokładność sześciu klasyfikatorów rośnie od {dz(sr[0][1], 3)} dla N = {sr[0][0]} do największej "
         f"wartości {dz(sr_max, 3)} dla N = {n_sr}"
         + (f", a dla N = {sr[-1][0]} wynosi {dz(sr[-1][1], 3)}" if n_sr != sr[-1][0] else "") + "."]
    for w in naj:
        a = AN[(m, w["klasyfikator"])]
        z.append(f"Krzywa klasyfikatora {w['klasyfikator']} – najlepszego dla tej metody – zaczyna się od "
                 f"{a2(a['a_pocz'])} (N = {a['n_pocz']}) i osiąga maksimum {a2(a['ACC'])} dla N = {a['N']}; "
                 f"{_zdanie_ksztalt(a)}.")
        if len(a["remis"]) > 1:
            z.append(f"Wartość {a2(a['ACC'])} krzywa przyjmuje dla {len(a['remis'])} wartości N "
                     f"({zakresy(a['remis'])}); zgodnie z regułą wybrano najmniejszą.")
    grupy = {"spadek": f"spadek po maksimum o więcej niż {dz(KROK, MIEJSCA)}",
             "wahania": f"obniżenie po maksimum najwyżej o {dz(KROK, MIEJSCA)}",
             "plateau": "stały poziom po maksimum",
             "koniec": f"maksimum dopiero dla N = {K_MAX}"}
    czesci = [f"{opis} – {wylicz(kl for kl in KL if AN[(m, kl)]['ksztalt'] == ksz)}"
              for ksz, opis in grupy.items() if any(AN[(m, kl)]["ksztalt"] == ksz for kl in KL)]
    z.append("Przebieg sześciu krzywych po maksimum: " + "; ".join(czesci) + ".")
    return " ".join(z)


def akapit_wykres_prow(m, r_pr):
    """Interpretacja wykresu skryptu prowadzącego (te same dane co na rysunku własnym)."""
    sl = {kl: dict(przebieg(m, kl)) for kl in KL}
    siatka_n = [x for x, _ in przebieg(m, KL[0])]
    wspolne = sum(1 for x in siatka_n
                  if len({round(sl[kl].get(x, -1), 9) for kl in KL}) < len(KL))
    zgodne = SPOJNOSC[0]["ok"]
    return (f"Rysunek {r_pr} przedstawia te same dane w postaci wykresu skryptu prowadzącego "
            f"<i>wykresUczenia.py</i>: skrypt wczytuje sześć plików <i>UCZENIE_{W.kod_m(KONF, m)}_&lt;KLASYFIKATOR&gt;"
            f".csv</i> i rysuje dokładność walidacji w funkcji liczby cech. W tej postaci wykres zamieszczono "
            f"w dokumencie wyników. Oba rysunki powstały z tych samych {len(KL) * len(siatka_n)} wartości ACC"
            + (" (zgodność przebiegów z plikami <i>UCZENIE</i> sprawdzono w czasie budowy sprawozdania)"
               if zgodne else "")
            + f". Ponieważ wartości są zaokrąglone do {MIEJSCA} miejsc po przecinku, krzywe zmieniają się skokami co "
            f"{dz(KROK, MIEJSCA)} i miejscami się pokrywają: dla {wspolne} z {len(siatka_n)} wartości N co najmniej "
            "dwa klasyfikatory mają tę samą ACC.")


NAGL_TAB = ["Symbol modelu", "Metoda klasyfikacji", "Dokładność walidacji", "Optymalna liczba cech",
            "Optymalne parametry modelu"]          # nagłówki jak w dokumencie wyników (przykład prowadzącego)


def tabela_metody(m, nr):
    """Tabela 6 wierszy jak w dokumencie wyników: wiersze alfabetycznie, najlepszy model metody na szarym tle."""
    w, szare = [NAGL_TAB], []
    for i, kl in enumerate(KL_ALF, 1):
        s = SERIE[(m, kl)]
        w.append([kod_html(symbol(s)), kl, a2(s["ACC"]), str(s["N"]), kod_html(parametry_dok(s))])
        if s["najlepszy_dla_metody"]:
            szare.append(i)
    return tabela(nr, f"Wyniki optymalizacji hiperparametrów metodą przeszukiwania siatki – metoda selekcji {NM[m]}",
                  w, [1.15, 0.85, 0.85, 0.85, 2.9],
                  f"opracowanie własne na podstawie plików UCZENIE_{W.kod_m(KONF, m)}_&lt;KLASYFIKATOR&gt;.csv "
                  f"i qc/tabele/{m}.csv; szare tło – najlepszy model metody.", "LCCCL", szare=szare)


def _uwaga_rankingu(m):
    """Zdania o jakości początku rankingu (średnia ACC dla małych N) i neutralne uwagi o rankingach z lab 4."""
    sr_wsz = statistics.mean(SR_MALE.values())
    zakres_n = od_do(N_MALE[0], N_MALE[-1], str)
    z = [f"Średnia dokładność sześciu klasyfikatorów dla małej liczby cech (N = {zakres_n}) wynosi "
         f"{dz(SR_MALE[m], 3)}, przy średniej {dz(sr_wsz, 3)} dla wszystkich metod selekcji."]
    if m == "FISHER" and "ANOVA" in SR_MALE:
        z.append("Kolejność cech w oficjalnym pliku tej metody jest praktycznie losowa (rozdział 2), dlatego "
                 "punktem odniesienia jest metoda ANOVA, czyli poprawiony ranking Fishera: dla N = "
                 f"{zakres_n} jej średnia dokładność wynosi {dz(SR_MALE['ANOVA'], 3)}, a najlepszy model ma "
                 f"ACC = {a2(NAJ_M['ANOVA'][0]['ACC'])} wobec {a2(NAJ_M['FISHER'][0]['ACC'])} dla pliku Fishera.")
    elif m == "RELIEF":
        z.append("Ranking ReliefF w oficjalnym pliku jest zdegenerowany (rozdział 2), więc kolejność dodawania cech "
                 "jest w dużej mierze przypadkowa i wynik należy odnosić do tego konkretnego pliku, a nie do metody "
                 "ReliefF jako takiej.")
    elif m == "ANOVA":
        z.append("Ranking ANOVA jest identyczny z poprawionym rankingiem Fishera (rozdział 2), więc powyższe wyniki "
                 "są zarazem wynikami dla poprawionego wariantu metody Fishera.")
    return " ".join(z)


def akapit_tabela(m):
    """Interpretacja tabeli metody: najlepszy model, remisy, pozostałe klasyfikatory, liczby cech."""
    naj = NAJ_M[m]
    ab = naj[0]["ACC"]
    wiersze = sorted((SERIE[(m, kl)] for kl in KL), key=lambda s: (-s["ACC"], s["N"], s["klasyfikator"]))
    z = []
    if len(naj) == 1:
        w = naj[0]
        z.append(f"Najlepszym modelem metody {NM[m]} jest <i>{kod_html(symbol(w))}</i>: klasyfikator "
                 f"{w['klasyfikator']} ({W.NAZWY_KLAS.get(w['klasyfikator'], '')}), ACC = {a2(w['ACC'])}, "
                 f"N = {w['N']}, parametry: {parametry_zdanie(w)}.")
    else:
        z.append(f"Dla metody {NM[m]} regułę wyboru spełnia jednocześnie {len(naj)} "
                 f"{odm(len(naj), 'model', 'modele', 'modeli')} o tej samej dokładności (ACC = {a2(ab)}) i tej "
                 f"samej liczbie cech (N = {naj[0]['N']}): {lista_i(symbol(w) for w in naj)}; w tabeli wyróżniono "
                 "wszystkie.")
    rem = [s for s in wiersze if abs(s["ACC"] - ab) <= TOL_ACC and not s["najlepszy_dla_metody"]]
    if rem:
        z.append(f"Taką samą dokładność {'ma' if len(rem) == 1 else 'mają'} także "
                 + wylicz(f"{s['klasyfikator']} (N = {s['N']})" for s in rem)
                 + "; o wyborze zdecydowała mniejsza liczba cech.")
    poz = [s for s in wiersze if not s["najlepszy_dla_metody"] and s not in rem]
    if poz:
        z.append("Pozostałe klasyfikatory uzyskały: "
                 + ", ".join(f"{s['klasyfikator']} – {a2(s['ACC'])} (N = {s['N']})" for s in poz) + ".")
    z.append(f"Rozstęp dokładności sześciu modeli wynosi {dz(wiersze[0]['ACC'] - wiersze[-1]['ACC'], MIEJSCA)}.")
    nmin = min(wiersze, key=lambda s: s["N"])
    nmax = max(wiersze, key=lambda s: s["N"])
    pelne = sum(1 for s in wiersze if s["N"] == K_MAX)
    z.append(f"Optymalne liczby cech wynoszą od {nmin['N']} ({nmin['klasyfikator']}) do {nmax['N']} "
             f"({nmax['klasyfikator']})"
             + (f"; {pelne} z {len(wiersze)} modeli korzysta ze wszystkich {K_MAX} cech" if pelne else "") + ".")
    z.append(_uwaga_rankingu(m))
    return " ".join(z)


# ======================================================================================================== rozdziały
def rozdz1():
    k = NR.r()
    ile_najl = len(D["najlepsze_modele_folder"])
    cv_txt = f"{CV}-krotną walidacją krzyżową" if CV else "walidacją krzyżową"
    cv_mian = f"{CV}-krotna walidacja krzyżowa" if CV else "walidacja krzyżowa"
    f = [Naglowek("1.", "Wstęp i cel pracy", 1),
         P("Laboratorium 5 kontynuuje pracę nad rozpoznawaniem zmian skórnych na podstawie cech tekstury obrazu. "
           "W laboratoriach 1–3 [14–16] przygotowano obrazy z archiwum ISIC, ich kadry w skali szarości i cechy "
           "tekstury obliczone w programie MaZda, a w laboratorium 4 [17] dane podzielono na zbiór treningowy "
           f"i testowy, standaryzowano i uszeregowano {d} {CECHY_B} sześcioma metodami selekcji. Celem niniejszej "
           "pracy było wytrenowanie modeli klasyfikacyjnych dla każdej metody selekcji i każdego z sześciu "
           "klasyfikatorów oraz wybór najlepszych modeli na podstawie dokładności walidacji krzyżowej."),
         Naglowek("1.1.", "Cel i zakres zadania", 2),
         P(f"Zgodnie z wytycznymi prowadzącego [2] zadanie obejmowało: (1) uruchomienie skryptu "
           f"<i>uczenieModeli.py</i> dla każdej z {len(M_SEL)} metod selekcji ({wylicz(NM[m] for m in M_SEL)}) "
           f"i każdego z {len(KL)} klasyfikatorów ({wylicz(KL)}) – razem {LICZBA_SERII} serii uczenia; w każdej serii "
           f"skrypt buduje modele dla N = {K_MIN}, {K_MIN + 1}, …, {K_MAX} pierwszych cech rankingu, a dla każdego N "
           f"dobiera hiperparametry metodą przeszukiwania siatki z {cv_txt}; (2) wybór w każdej serii najlepszego "
           "modelu – o największej dokładności walidacji, a przy równej dokładności o mniejszej liczbie cech, "
           "„bo jest prostszy”; (3) przygotowanie dla każdej metody selekcji strony wyników: wykresu dokładności "
           "walidacji w funkcji liczby cech (skrypt <i>wykresUczenia.py</i>) i tabeli sześciu modeli z wyróżnionym "
           "najlepszym modelem metody; (4) zebranie najlepszych modeli w folderze <i>NAJLEPSZE MODELE</i> – na "
           "potrzeby ewaluacji; (5) udokumentowanie prac tak jak w laboratoriach 1–4."),
         P(f"Skrypty prowadzącego uruchomiono bez zmian logiki i bez zmian siatek hiperparametrów. Wynikiem jest "
           f"{n(MODELI)} zapisanych modeli ({LICZBA_SERII} serii × {LICZBA_K} wartości N), {LICZBA_SERII} plików "
           f"<i>UCZENIE_&lt;METODA&gt;_&lt;KLASYFIKATOR&gt;.csv</i>, folder <i>NAJLEPSZE MODELE</i> "
           f"({ile_najl} {odm(ile_najl, 'model', 'modele', 'modeli')}), dokument wyników w układzie przykładu "
           f"prowadzącego ({len(M_SEL)} stron: wykres i tabela) oraz niniejsze sprawozdanie."),
         Naglowek("1.2.", "Miejsce w schemacie automatycznej diagnostyki", 2),
         P("W materiałach do zajęć [1] ogólna budowa automatycznego systemu diagnostyki medycznej (rys. 2.6) obejmuje: "
           "akwizycję obrazów, wstępne przetwarzanie, ekstrakcję istotnych cech diagnostycznych, cechy diagnostyczne, "
           "model klasyfikacyjny i diagnozę. Laboratoria 1–4 objęły etapy od akwizycji obrazów do wyboru istotnych "
           "cech, a niniejsza praca dotyczy bloku „model klasyfikacyjny”: na podstawie cech uszeregowanych "
           "w laboratorium 4 buduje się modele i wybiera te, które zostaną poddane ocenie na zbiorze testowym. "
           f"Przebieg prac przedstawia rysunek {k}.")]
    f += rys(k, "Schemat prac w laboratorium 5", RYS / "schemat.png", 430, ZR_WL)
    f += [P(f"Górny wiersz schematu to praca skryptu prowadzącego: pliki treningowe sześciu rankingów są wejściem "
            f"skryptu <i>uczenieModeli.py</i>, który dla każdego klasyfikatora i każdej liczby cech N przeszukuje "
            f"siatkę hiperparametrów i zapisuje model oraz wiersz pliku <i>UCZENIE</i>. Dolny wiersz to wybór: "
            f"z każdej serii pozostaje jeden model, z sześciu modeli metody – model wyróżniony w tabeli, a folder "
            f"<i>NAJLEPSZE MODELE</i> jest wejściem ewaluacji na następnych zajęciach. Łączna liczba trenowań "
            f"modeli w walidacji krzyżowej wynosi {n(TREN_LACZ)} (podrozdział 3.4)."),
          Naglowek("1.3.", "Walidacja a ewaluacja", 2),
          P(f"Walidacja i ewaluacja to dwa różne etapy oceny modelu. <b>Walidacja</b> służy do wyboru modelu – jego "
            f"hiperparametrów i liczby cech. W niniejszej pracy jest to {cv_mian} "
            f"wykonywana wyłącznie na zbiorze treningowym ({n(N_TR)} obrazów): model jest wielokrotnie uczony na "
            "części zbioru i sprawdzany na części pozostałej, a wynikiem jest średnia dokładność ze wszystkich "
            "podziałów (podrozdział 3.3). <b>Ewaluacja</b> to ocena wybranych modeli na danych, które nie brały "
            f"udziału ani w uczeniu, ani w wyborze – na zbiorze testowym ({n(N_TE)} obrazów). Zostanie ona wykonana na "
            "następnych zajęciach; w tym laboratorium zbiór testowy nie był używany – skrypt <i>uczenieModeli.py</i> "
            f"wczytuje wyłącznie plik <i>{kod_html(KONF['plik_danych'].format(M='<METODA>'))}</i>. Ostatnim etapem, "
            "po ewaluacji, jest predykcja, czyli klasyfikacja nowych obrazów wybranym modelem."),
          P("Rozróżnienie to ma znaczenie przy interpretacji wyników: dokładność walidacji jest podstawą wyboru "
            "modelu, ale nie jest ostateczną oceną jego jakości. Ponieważ na tych samych podziałach wybierane są "
            "i hiperparametry, i liczba cech, wartości podane w rozdziale 5 mogą być nieco zawyżone względem "
            "dokładności, jaką modele uzyskają na zbiorze testowym [10, 13].")]
    return f


def rozdz2():
    t1, t2 = NR.t(), NR.t()
    rank = D["rankingi"]
    te_same = all(sorted(rank[m]) == sorted(rank[M_SEL[0]]) for m in M_SEL)
    sha = len(((PK.get("lab4") or {}).get("sha256")) or {})
    f = [Naglowek("2.", "Dane wejściowe", 1),
         P(f"Danymi wejściowymi są pliki <i>DATA_&lt;METODA&gt;_TRAIN.csv</i> z folderu <i>WYNIKI SELEKCJI CECH</i> "
           f"laboratorium 4 [17] – wynik skryptów prowadzącego do selekcji cech. Każdej z {len(M_SEL)} metod "
           f"selekcji odpowiada jeden plik treningowy: {n(N_TR)} wierszy (obrazów), {d} "
           f"{odm(d, 'kolumna', 'kolumny', 'kolumn')} cech uporządkowanych od najważniejszej według rankingu metody "
           "i kolumna <i>F</i> z etykietą klasy (ostatnia; separator „;”). "
           + (f"Wszystkie pliki zawierają te same {d} {CECHY_B} i różnią się wyłącznie kolejnością kolumn. "
              if te_same else "")
           + "Pliki skopiowano do folderu <i>dane</i> bez zmian"
           + (f" (sumy kontrolne sha256 {sha} plików zapisano w <i>qc/przygotowanie.json</i>)" if sha else "")
           + f". Odpowiadające im pliki testowe (<i>DATA_&lt;METODA&gt;_TEST.csv</i>, {n(N_TE)} wierszy) skopiowano "
           "na potrzeby następnych zajęć; w tym laboratorium ich danych nie wczytywano. Projekt laboratorium 4 "
           f"pozostał niezmieniony (tylko odczyt). Liczności klas zbioru treningowego przedstawia tabela {t1}.")]
    w1 = [["Klasa", "Nazwa", "Obrazy treningowe", "Udział [%]"]]
    for kk, v in sorted(KLASY.items()):
        w1.append([kk, W.KLASY[kk]["pl"] if kk in W.KLASY else "", n(v), dz(100 * v / N_TR, 1)])
    w1.append(["", "Razem", n(sum(KLASY.values())), dz(100 * sum(KLASY.values()) / N_TR, 1)])
    f += tabela(t1, "Klasy zbioru treningowego", w1, [0.5, 2.2, 1.1, 0.8],
                "opracowanie własne na podstawie sprawozdanie/dane.json (klucz klasy_train).", "CLRR")
    kmax = max(KLASY, key=lambda x: KLASY[x])
    kmin = min(KLASY, key=lambda x: KLASY[x])
    f += [P(f"Klasy są nierówne: od {n(KLASY[kmin])} obrazów ({W.KLASY[kmin]['pl'].lower()}) do {n(KLASY[kmax])} "
            f"({W.KLASY[kmax]['pl'].lower()}); iloraz liczności największej i najmniejszej klasy wynosi "
            f"{dz(KLASY[kmax] / KLASY[kmin], 2)}. Wyznacza to dwa poziomy odniesienia dla dokładności walidacji: "
            f"losowe przypisywanie jednej z {C_KL} klas daje dokładność ok. {dz(POZIOM_LOS, 2)}, a klasyfikator "
            f"wskazujący zawsze najliczniejszą klasę – {dz(POZIOM_WIEKSZ, 3)} "
            f"({n(KLASY[kmax])}/{n(N_TR)}).")]

    w2 = [["Pozycja"] + [NM[m] for m in M_SEL]]
    for i in range(5):
        w2.append([str(i + 1)] + [kod_html(rank[m][i]) for m in M_SEL])
    f += [P(f"Skrypt uczenia bierze zawsze N pierwszych kolumn pliku, dlatego o tym, które cechy trafiają do modelu "
            f"przy danym N, decyduje ranking metody selekcji. Pięć pierwszych cech każdego rankingu zestawiono "
            f"w tabeli {t2}.")]
    f += tabela(t2, "Pięć pierwszych cech każdego z sześciu rankingów", w2, [0.55] + [1.0] * len(M_SEL),
                "opracowanie własne na podstawie sprawozdanie/dane.json (klucz rankingi; nagłówki plików "
                "DATA_&lt;METODA&gt;_TRAIN.csv).", "C" + "L" * len(M_SEL), rozmiar=7.6)
    licz = Counter(c for m in M_SEL for c in rank[m][:5])
    naj_c, naj_ile = licz.most_common(1)[0]
    rowne = [c for c, v in licz.items() if v == naj_ile]
    f += [P(f"Rankingi różnią się między sobą: pierwsze pięć pozycji sześciu rankingów obejmuje łącznie {len(licz)} "
            f"z {d} cech. "
            + (f"Najczęściej powtarza się cecha <i>{kod_html(naj_c)}</i> ({naj_ile} z {len(M_SEL)} rankingów). "
               if len(rowne) == 1 else
               f"Najczęściej powtarzają się cechy {lista_i(rowne)} (każda w {naj_ile} z {len(M_SEL)} rankingów). ")
            + "Różnice między metodami selekcji mogą więc ujawniać się przede wszystkim przy małych N"
            + (f"; dla N = {d} każdy plik zawiera ten sam komplet cech." if te_same and K_MAX == d else "."))]

    # uwagi o rankingach Fishera i ReliefF (lab 4) – neutralnie; liczby z plików lab 4 (tylko odczyt)
    sp = ((L4 or {}).get("selekcja") or {}).get("spearman") or {}
    rp = ((L4 or {}).get("selekcja") or {}).get("ranking_pelny") or {}
    rho_f = (sp.get("fisher") or {}).get("fisher_popr")
    rho_r = (sp.get("relief") or {}).get("relief_popr")
    ident = bool(rp.get("fisher_popr")) and rp.get("fisher_popr") == rank.get("ANOVA")
    f += [P("Z laboratorium 4 [17] wynikają dwie uwagi potrzebne przy interpretacji wyników. Po pierwsze, kolejność "
            "cech w oficjalnym pliku metody Fishera nie odpowiada wartościom kryterium Fishera: funkcja biblioteczna "
            "jest wywoływana w trybie <i>mode='rank'</i>, a jej wynik jest ponownie sortowany, przez co ranking jest "
            "praktycznie losowy"
            + (f" (korelacja rang Spearmana z rankingiem poprawionym: ρ = {dz(rho_f, 2)})" if rho_f is not None
               else "")
            + ". Po drugie, ranking ReliefF jest zdegenerowany: użyty pakiet <i>ReliefF</i> porównuje wartości cech "
            "operatorem równości, właściwym dla cech dyskretnych, i cechom ciągłym nadaje niemal jednakowe oceny"
            + (f" (korelacja rang z wariantem poprawionym: ρ = {dz(rho_r, 2)})" if rho_r is not None else "")
            + ". Modele trenowano na plikach oficjalnych, czyli takich, jakie powstają ze skryptów prowadzącego. "
            + ("Poprawiony ranking Fishera jest identyczny z rankingiem ANOVA (porównano kolejność wszystkich "
               f"{d} cech), " if ident else "Poprawiony ranking Fishera jest – zgodnie z teorią – równoważny "
               "rankingowi ANOVA, ")
            + "dlatego wyniki metody ANOVA są zarazem wynikami dla poprawionego rankingu Fishera. Krzywe metod "
            "Fisher i ReliefF w rozdziale 5 opisują więc modele zbudowane na tych konkretnych rankingach i nie są "
            "oceną samych metod selekcji.")]
    return f


def rozdz3():
    t1, l1, t2 = NR.t(), NR.l(), NR.t()
    kolejnosc = [k for k in ("LDA", "SVM", "RF", "MLP", "KNN", "DT") if k in KL] + \
                [k for k in KL if k not in ("LDA", "SVM", "RF", "MLP", "KNN", "DT")]
    f = [Naglowek("3.", "Metody klasyfikacji i dobór hiperparametrów", 1),
         P(f"Każdą metodę selekcji połączono z sześcioma klasyfikatorami z biblioteki scikit-learn "
           f"{kod_html(WER.get('scikit_learn'))} [3]. Wszystkie pracują na cechach standaryzowanych w laboratorium 4 "
           "parametrami zbioru treningowego, co ma znaczenie zwłaszcza dla metod opartych na odległościach (KNN, "
           "SVM) i dla uczenia sieci neuronowej. Potok (<i>Pipeline</i>) w skrypcie prowadzącego zawiera wyłącznie "
           "krok klasyfikatora, bez dodatkowego skalowania lub selekcji."),
         Naglowek("3.1.", "Klasyfikatory", 2)]
    opisy = {
        "LDA": "<b>Liniowa analiza dyskryminacyjna (LDA)</b> [4, 12] zakłada, że cechy każdej klasy mają rozkład "
               "normalny o wspólnej macierzy kowariancji. Granice między klasami są wtedy liniowe, a obraz jest "
               "przypisywany klasie o największym prawdopodobieństwie a posteriori. Metoda nie ma hiperparametru "
               "sterującego złożonością modelu – w siatce zmienia się wyłącznie algorytm obliczeń (<i>solver</i>).",
        "SVM": "<b>Maszyna wektorów nośnych (SVM)</b> [5] wyznacza granicę decyzyjną o największym marginesie między "
               "klasami; dzięki funkcji jądra granica może być nieliniowa w przestrzeni cech. Parametr <i>C</i> "
               "określa kompromis między szerokością marginesu a błędami na zbiorze uczącym, a <i>gamma</i> – "
               "zasięg wpływu pojedynczego obrazu. W skrypcie klasyfikator <i>SVC</i> jest opakowany w "
               "<i>CalibratedClassifierCV</i>: wyniki SVC są kalibrowane, dzięki czemu model zwraca także "
               "prawdopodobieństwa klas.",
        "RF": "<b>Las losowy (RF)</b> [6] jest zespołem drzew decyzyjnych uczonych na losowych próbach zbioru "
              "treningowego (bootstrap), z losowym podzbiorem cech rozpatrywanym w każdym węźle. O klasie decyduje "
              "głosowanie drzew, a uśrednianie wielu drzew zmniejsza wariancję pojedynczego drzewa. W siatce zmienia "
              "się liczbę drzew i ich maksymalną głębokość.",
        "MLP": "<b>Perceptron wielowarstwowy (MLP)</b> [9] to sieć neuronowa o jednej warstwie ukrytej: neurony "
               "obliczają ważoną sumę wejść i przekształcają ją nieliniową funkcją aktywacji, a wagi dobiera się, "
               "minimalizując funkcję straty z gradientem wyznaczanym metodą wstecznej propagacji błędu. W siatce "
               "zmienia się liczbę neuronów warstwy ukrytej i współczynnik regularyzacji <i>alpha</i>.",
        "KNN": "<b>Metoda k najbliższych sąsiadów (KNN)</b> [8] nie buduje jawnego modelu: obraz otrzymuje klasę "
               "najczęstszą wśród k najbliższych obrazów zbioru treningowego. Mała liczba sąsiadów daje granice "
               "nieregularne i wrażliwe na szum, duża – granice wygładzone.",
        "DT": "<b>Drzewo decyzyjne (DT)</b> [7] dzieli przestrzeń cech kolejnymi progami pojedynczych cech, "
              "wybierając w każdym węźle podział, który najbardziej zmniejsza nieczystość (indeks Giniego lub "
              "entropię). Maksymalna głębokość ogranicza złożoność drzewa: drzewa płytkie są prostsze i mniej "
              "podatne na przeuczenie.",
    }
    f += [P(opisy[k]) for k in kolejnosc if k in opisy]

    # 3.2 siatki
    w1 = [["Klasyfikator", "Estymator (krok „clf” potoku)", "Parametry siatki i wartości", "Liczba kombinacji"]]
    for k in KL:
        sl = siatka_slownik(k)
        par = ("; ".join(f"<i>{kod_html(str(nazwa).split('__')[-1])}</i>: {wartosci_txt(v)}" for nazwa, v in sl.items())
               if sl else kod_html(SIATKI[k].get("siatka")))
        w1.append([k, kod_html(ESTYM.get(k) or SIATKI[k].get("konstruktor") or "")
                   .replace("CalibratedClassifierCV(", "CalibratedClassifierCV(<br/>"), par, n(KOMB[k])])
    w1.append(["Razem", "", "", n(sum(KOMB.values()))])
    sl_svm = siatka_slownik("SVM") or {}
    pref = sorted({str(x).rsplit("__", 1)[0] + "__" for x in sl_svm if "__" in str(x)})
    cv_arg = SIATKI[KL[0]].get("cv") or D["cv"]
    stale = {k: [(str(nz).split("__")[-1], v[0]) for nz, v in (siatka_slownik(k) or {}).items()
                 if isinstance(v, (list, tuple)) and len(v) == 1] for k in KL}
    zd_stale = "".join(f"W siatce {k} parametry o jednej wartości ("
                       + ", ".join(f"<i>{kod_html(a)}</i> = {kod_html(b)}" for a, b in st)
                       + ") są w istocie ustawieniami stałymi. " for k, st in stale.items() if st)
    f += [Naglowek("3.2.", "Siatki hiperparametrów", 2),
          P(f"Hiperparametry dobiera funkcja <i>GridSearchCV</i> [3] metodą przeszukiwania siatki: dla każdej "
            f"kombinacji wartości z siatki oblicza się średnią dokładność walidacji krzyżowej i wybiera kombinację "
            f"najlepszą. Jest to przeszukiwanie wyczerpujące (<i>brute force</i>) – liczba kombinacji jest "
            f"iloczynem liczb wartości poszczególnych parametrów. Siatki zapisane w skrypcie prowadzącego zestawiono "
            f"w tabeli {t1}; nie były zmieniane.")]
    f += tabela(t1, "Klasyfikatory i siatki hiperparametrów skryptu uczenieModeli.py", w1, [0.75, 2.15, 2.35, 0.75],
                "opracowanie własne na podstawie sprawozdanie/dane.json (klucz siatki) i skryptu prowadzącego "
                "(materialy\\PROGRAMY\\uczenieModeli.py).", "CLLR", rozmiar=7.9)
    kmx = max(KL, key=lambda k: KOMB[k])
    kmn = min(KL, key=lambda k: KOMB[k])
    f += [P(f"Siatki różnią się wielkością: od {n(KOMB[kmn])} ({kmn}) do {n(KOMB[kmx])} ({kmx}) kombinacji, łącznie "
            f"{n(sum(KOMB.values()))} kombinacji na jedną wartość N. " + zd_stale
            + (f"Klasyfikator SVM ma postać <i>{kod_html(ESTYM['SVM'])}</i>" if ESTYM.get("SVM") else
               "Klasyfikator SVM jest opakowany w <i>CalibratedClassifierCV</i>")
            + (f", dlatego nazwy jego parametrów mają w skrypcie przedrostek <i>{kod_html(pref[0])}</i>"
               if len(pref) == 1 else "")
            + ". Fragment funkcji <i>svm()</i> z definicją potoku, siatki i przeszukiwania przedstawia listing "
            f"{l1}.")]
    f += [lst_blok(LST_SIATKA, l1, "Potok, siatka hiperparametrów i przeszukiwanie siatki dla klasyfikatora SVM "
                   "(fragment funkcji svm()).", ZR_SKRYPT)]
    f += [P(f"Wywołanie <i>GridSearchCV</i> jest jednakowe we wszystkich sześciu funkcjach: miarą jakości jest "
            f"dokładność (<i>scoring='{kod_html(D['scoring'])}'</i>), walidacja krzyżowa ma {kod_html(cv_arg)} "
            f"podziałów (<i>cv={kod_html(cv_arg)}</i>), a obliczenia są rozdzielane na wszystkie rdzenie procesora "
            f"(<i>n_jobs={kod_html(SIATKI[KL[0]].get('n_jobs'))}</i>). Przeszukiwanie wyczerpujące jest proste "
            "i powtarzalne, ale kosztowne: przy większej liczbie hiperparametrów efektywniejsze bywa przeszukiwanie "
            "losowe [11].")]

    # 3.3 walidacja krzyżowa
    f += [Naglowek("3.3.", "Walidacja krzyżowa", 2),
          P("W k-krotnej walidacji krzyżowej [10, 12] zbiór treningowy dzieli się na k rozłącznych części "
            "o zbliżonej liczności. Model jest uczony k razy – za każdym razem na k − 1 częściach – i sprawdzany na "
            "części pominiętej. Miarą jakości jest średnia dokładność:"),
          wzor("ACC = (1/k) · Σ<sub>i = 1, …, k</sub> ACC<sub>i</sub>,"),
          P("gdzie ACC<sub>i</sub> oznacza udział poprawnie sklasyfikowanych obrazów i-tej części. "
            + (f"W skrypcie k = {CV}. Ponieważ parametr <i>cv</i> jest liczbą całkowitą, a estymator – "
               "klasyfikatorem, scikit-learn stosuje podział warstwowy (<i>StratifiedKFold</i>) bez tasowania: udział "
               "klas w każdej części jest zbliżony do udziału w całym zbiorze, a podział jest taki sam przy każdym "
               f"uruchomieniu. Przy {n(N_TR)} obrazach część walidacyjna liczy "
               f"{od_do(N_TR // CV, -(-N_TR // CV))} obrazów, a model jest uczony na pozostałych "
               f"{od_do(N_TR - -(-N_TR // CV), N_TR - N_TR // CV)}. " if CV else "")
            + "Dla każdej liczby cech N funkcja <i>GridSearchCV</i> wybiera kombinację o największej średniej "
            "dokładności (<i>best_score_</i>) i tę wartość skrypt zapisuje w pliku <i>UCZENIE</i> jako ACC; "
            "najlepszy model jest następnie uczony ponownie na całym zbiorze treningowym i zapisywany do pliku.")]

    # 3.4 liczba trenowanych modeli
    w2 = [["Klasyfikator", "Kombinacje", "Podziały (cv)", "Wartości N", "Trenowań na serię",
           f"Trenowań dla {len(M_SEL)} metod selekcji"]]
    for k in KL:
        w2.append([k, n(KOMB[k]), str(CV) if CV else kod_html(D["cv"]), str(LICZBA_K), n(TREN_SERIA[k]),
                   n(TREN_SERIA[k] * len(M_SEL))])
    w2.append(["Razem", n(sum(KOMB.values())), "", "", n(TREN_METODA), n(TREN_METODA * len(M_SEL))])
    f += [Naglowek("3.4.", "Liczba trenowanych modeli", 2),
          P(f"W jednej serii (metoda selekcji × klasyfikator) liczba trenowań modelu w walidacji krzyżowej jest "
            f"iloczynem liczby kombinacji siatki, liczby podziałów i liczby wartości N (N = {K_MIN}, …, {K_MAX}, "
            f"czyli {LICZBA_K} wartości). Zestawienie zawiera tabela {t2}.")]
    f += tabela(t2, "Liczba trenowań modeli w walidacji krzyżowej", w2, [0.9, 0.8, 0.8, 0.8, 1.0, 1.3],
                "opracowanie własne na podstawie sprawozdanie/dane.json (klucze siatki, liczba_k, cv, "
                "trenowan_lacznie).", "CRRRRR")
    zgodne = TREN_METODA * len(M_SEL) == TREN_LACZ
    f += [P(f"Dla jednej metody selekcji daje to {n(TREN_METODA)} trenowań, a dla {len(M_SEL)} metod – "
            f"{n(TREN_LACZ if zgodne else TREN_METODA * len(M_SEL))}. Najwięcej przypada na klasyfikator "
            f"{max(KL, key=lambda k: TREN_SERIA[k])} ({n(max(TREN_SERIA.values()))} na serię), najmniej na "
            f"{min(KL, key=lambda k: TREN_SERIA[k])} ({n(min(TREN_SERIA.values()))}). Liczby te nie obejmują "
            f"końcowego uczenia najlepszego modelu na całym zbiorze treningowym dla każdego N"
            + (f" ani wewnętrznej kalibracji SVM: jedno dopasowanie potoku SVM oznacza {SVC_NA_POTOK} dopasowań "
               f"klasyfikatora SVC, czyli {n(TREN_SERIA['SVM'] * SVC_NA_POTOK)} dopasowań SVC na serię"
               if SVC_NA_POTOK and "SVM" in TREN_SERIA else "")
            + f". Na dysku zapisywany jest jeden model dla każdego N: {LICZBA_SERII} serii × {LICZBA_K} wartości N "
            f"= {n(MODELI)} plików <i>.sav</i>.")]
    return f


def rozdz4():
    l1, l2, l3 = NR.l(), NR.l(), NR.l()
    t1, r1, t2 = NR.t(), NR.r(), NR.t()
    fun = [f"<i>{kod_html(KONF['funkcje'][k])}()</i>" for k in KL]
    odp = D["odpowiedzi_menu"]
    wz_model = KONF["wzorzec_modelu"].format(k="<N>", M="<METODA>", K="<KLASYFIKATOR>")
    wz_ucz = KONF["wzorzec_uczenia"].format(M="<METODA>", K="<KLASYFIKATOR>")
    f = [Naglowek("4.", "Przebieg uczenia", 1),
         Naglowek("4.1.", "Skrypt prowadzącego", 2),
         P(f"Skrypt <i>uczenieModeli.py</i> [2] składa się z funkcji <i>konfiguracja()</i> (menu wyboru metody "
           f"selekcji), <i>wczytajDane()</i> i sześciu funkcji klasyfikatorów: {wylicz(fun)}. Menu (listing {l1}) "
           "pyta o numer metody selekcji i o potwierdzenie; na tej podstawie skrypt ustala nazwę pliku wejściowego "
           f"<i>{kod_html(KONF['plik_danych'].format(M='<METODA>'))}</i> i początek nazwy pliku wyników."),
         lst_blok(LST_MENU, l1, "Menu wyboru metody selekcji (funkcja konfiguracja(); pominięte wiersze "
                  "oznaczono „…”).", ZR_SKRYPT),
         P("Metodę selekcji wybiera się więc wyłącznie odpowiedziami w menu – skryptu nie trzeba w tym celu "
           "zmieniać. Odpowiedź spoza listy powoduje ponowne wyświetlenie menu, a odpowiedź „q” na drugie pytanie "
           "kończy program bez uczenia."),
         P(f"Każda funkcja klasyfikatora ma tę samą budowę (listing {l2}): pętla po liczbie cech N, w każdym "
           "przebiegu – wybór N pierwszych kolumn pliku, przeszukanie siatki hiperparametrów (podrozdział 3.2), "
           "ponowne uczenie najlepszego modelu na całym zbiorze treningowym i zapis modelu modułem <i>pickle</i> do "
           f"pliku <i>{kod_html(wz_model)}</i>. Po zakończeniu pętli zapisywany jest plik "
           f"<i>{kod_html(wz_ucz)}</i> z kolumnami N (liczba cech), ACC (dokładność walidacji) i Par (najlepsze "
           "hiperparametry)."),
         lst_blok(LST_PETLA, l2, "Pętla po liczbie cech z zapisem modelu i wiersza pliku UCZENIE (funkcja svm(); "
                  "pominięte wiersze oznaczono „…”).", ZR_SKRYPT),
         P(f"Z listingu wynikają trzy właściwości ważne dla dalszej pracy. Zakres pętli <i>range(2, LICZBA_KOLUMN)"
           f"</i> przy {d} cechach i kolumnie <i>F</i> daje N = {K_MIN}, …, {K_MAX} ({LICZBA_K} modeli w serii). "
           f"Dokładność jest zapisywana z formatem <i>float_format='%.2f'</i>, czyli z {MIEJSCA} miejscami po "
           "przecinku; dokładniejsza wartość nie jest nigdzie zachowana, dlatego w jednej serii ta sama ACC często "
           "powtarza się dla kilku wartości N. Plik <i>UCZENIE</i> powstaje dopiero po zakończeniu całej pętli, "
           "więc przerwanej serii nie można wznowić – trzeba ją powtórzyć w całości."),
         P(f"Obliczenia wykonano w środowisku Python {kod_html(WER.get('python'))}, scikit-learn "
           f"{kod_html(WER.get('scikit_learn'))}, pandas {kod_html(WER.get('pandas'))}, numpy "
           f"{kod_html(WER.get('numpy'))}"
           + (f" (system {kod_html(D['system'])})" if D.get("system") else "")
           + f". Pliki <i>.sav</i> zawierają cały potok zapisany modułem <i>pickle</i>, dlatego należy je wczytywać "
           f"tą samą wersją scikit-learn ({kod_html(WER.get('scikit_learn'))}), w której powstały – dotyczy to także "
           "ewaluacji na następnych zajęciach. Wersja biblioteki pandas ma znaczenie dla zapisu ACC: w użytej wersji "
           f"kolumna ACC jest liczbowa i zapisuje się z {MIEJSCA} miejscami po przecinku, tak jak w przykładowych "
           "plikach prowadzącego."),
         Naglowek("4.2.", "Uruchamianie po jednym klasyfikatorze", 2)]
    akt = wylicz(f"<i>{kod_html(x)}()</i>" for x in MAIN_AKT)
    zak = wylicz(f"<i>{kod_html(x)}()</i>" for x in MAIN_ZAK)
    odp_txt = "; ".join(f"{NM[m]} – {', '.join('„' + kod_html(x) + '”' for x in odp[m])}" for m in M_SEL if m in odp)
    f += [P(f"W oryginalnym skrypcie w funkcji <i>main()</i> aktywne jest wywołanie {akt}, a wywołania {zak} są "
            "zakomentowane – klasyfikator wybiera się, przenosząc znak komentarza, tak jak pokazano na zajęciach. "
            f"Aby nie zmieniać oryginału, przygotowano {len(KL)} kopii roboczych "
            "<i>uczenieModeli_&lt;KLASYFIKATOR&gt;.py</i> (folder <i>praca\\uczenie</i>); w każdej aktywne jest "
            "wywołanie jednego klasyfikatora. "
            + (f"Kopia {wylicz(KOPIE_BEZ_ZMIAN)} jest identyczna z oryginałem, a w " if len(KOPIE_BEZ_ZMIAN) == 1
               else "W ")
            + f"{len(KOPIE_ZMIENIONE)} {'pozostałych ' if KOPIE_BEZ_ZMIAN else ''}kopiach zmieniono "
            + (f"po {ZMIAN_W_KOPII[0]} wiersze" if len(ZMIAN_W_KOPII) == 1 and ZMIAN_W_KOPII[0] in (2, 3, 4)
               else "wyłącznie wiersze wywołań")
            + f" w funkcji <i>main()</i>; reszta pliku pozostała bez zmian. Różnice względem oryginału dla kopii "
            f"SVM i RF przedstawia listing {l3}."),
          lst_blok(LST_KOPIE, l3, "Różnice między oryginałem skryptu a kopiami roboczymi dla klasyfikatorów SVM "
                   "i RF (format diff: „−” wiersz oryginału, „+” wiersz kopii).",
                   "opracowanie własne (qc\\kopie_skryptu.md)."),
          P("Każdą serię uruchamiano w osobnym procesie, w katalogu roboczym zawierającym kopię skryptu i plik "
            "treningowy bieżącej metody selekcji. Odpowiedzi w menu podawał program uruchamiający – zawsze numer "
            f"metody i potwierdzenie ({odp_txt}) – a każde pytanie skryptu i udzieloną odpowiedź zapisywano "
            "w dzienniku serii (<i>qc\\logi\\uczenie_&lt;METODA&gt;_&lt;KLASYFIKATOR&gt;.txt</i>). Poprawność "
            "odpowiedzi sprawdzono przed uczeniem (rozdział 6). Komunikaty ostrzegawcze bibliotek wyciszono; nie "
            "wpływają one na wyniki.")]

    # 4.3 kolejka i czasy
    kolejnosc = SZ.get("kolejnosc") or KONF.get("kolejnosc_klasyfikatorow") or KL
    w1 = [["Klasyfikator", "Prognoza serii [min]", "Czas serii – mediana [min]", "Czas serii – zakres [min]",
           f"Suma {len(M_SEL)} serii [min]", "Mediana / prognoza"]]
    ilorazy = {}
    for k in kolejnosc:
        cz = czasy_klas(k)
        if not cz:
            continue
        med = statistics.median(cz)
        suma = sum(_MED_ANOM.get((m, k), czas(m, k)) for m in M_SEL if czas(m, k) is not None)
        pr = PROGN_SERIA_MIN.get(k)
        if pr:
            ilorazy[k] = med / pr
        w1.append([k + ("*" if any(a["kl"] == k for a in ANOMALIE) else ""), minuty(pr) if pr is not None else "–",
                   minuty(med), od_do(min(cz), max(cz), minuty), minuty(suma),
                   dz(ilorazy[k], 2) if k in ilorazy else "–"])
    w1.append(["Razem", minuty(sum(PROGN_SERIA_MIN.values())) if PROGN_SERIA_MIN else "–", "", "",
               minuty(T_SKOR_MIN), ""])
    pom = (f"skrypt prowadzącego uruchomiono dla każdego klasyfikatora na pliku metody "
           f"{NM.get(SZ.get('metoda_pomiaru'), SZ.get('metoda_pomiaru'))} przyciętym do {SZ.get('cechy_w_pomiarze')} "
           f"pierwszych cech, a zmierzony czas kroku ekstrapolowano liniowo na N = {K_MIN}, …, {K_MAX}"
           if SZ.get("metoda_pomiaru") and SZ.get("cechy_w_pomiarze") else
           "skrypt prowadzącego uruchomiono na danych przyciętych do kilku cech, a czas ekstrapolowano")
    f += [Naglowek("4.3.", "Kolejka 36 serii i czas obliczeń", 2),
          P(f"{LICZBA_SERII} serii wykonano w kolejce działającej w tle (<i>src\\04_kolejka.py</i>), ściśle jedna po "
            "drugiej: każda seria wykorzystuje wszystkie rdzenie procesora, więc uruchamianie równoległe nie "
            f"skróciłoby obliczeń. Serie uporządkowano od najszybszych klasyfikatorów ({', '.join(kolejnosc)}), co "
            f"pozwala wcześnie wykryć ewentualne błędy. Przed uruchomieniem kolejki oszacowano czas: {pom}. "
            + (f"Prognoza łączna wyniosła {dz(PROGN_H, 1)} h" if PROGN_H is not None else "")
            + (f" (oszacowanie górne {dz(PROGN_H_GORNA, 1)} h)" if PROGN_H_GORNA is not None else "")
            + f". Prognozę i czasy rzeczywiste zestawiono w tabeli {t1} i na rysunku {r1}.")]
    f += tabela(t1, "Prognozowany i rzeczywisty czas serii uczenia", w1, [0.9, 0.9, 1.0, 1.1, 1.0, 0.9],
                "opracowanie własne na podstawie qc/szacunek_czasu.json, qc/kolejka.csv i sprawozdanie/dane.json "
                "(klucz czasy_serii_min)"
                + ("; * – serię o zawyżonym czasie zegarowym pominięto w zakresie, a w sumie zastąpiono medianą "
                   "(opis w tekście)." if ANOMALIE else "."), "CRRRRR")
    f += [P(_zdania_czasy(ilorazy))]
    f += rys(r1, f"Czas {LICZBA_SERII} serii uczenia według klasyfikatora i metody selekcji", RYS / "czasy.png",
             440, "opracowanie własne na podstawie qc/kolejka.csv.")
    f += [P(_zdania_czasy_rys())]
    for a_ in ANOMALIE:
        f += [P(_zdanie_anomalia(a_))]

    # 4.4 pliki i foldery
    fm = KONF.get("foldery_metod") or W.FOLDERY_METOD
    sav = sum(len(list(W.folder_serii(KONF, m, k).glob("*.sav"))) for m in M_SEL for k in KL)
    ucz = sum(1 for m in M_SEL for k in KL if (W.folder_serii(KONF, m, k) / W.nazwa_uczenia(KONF, m, k)).exists())
    najl = len([p for p in W.NAJLEPSZE.iterdir() if p.is_file()]) if W.NAJLEPSZE.exists() else 0
    wyk = len(list(W.WYKRESY.glob("WYKRES_*.png")))
    dok = sorted(p.name for p in W.WYNIKI.glob("*.docx"))
    w2 = [["Ścieżka", "Zawartość", "Liczba plików"],
          ["dane\\DATA_&lt;METODA&gt;_TRAIN.csv", "dane wejściowe – kopie plików treningowych z laboratorium 4",
           str(sum(1 for m in M_SEL if W.plik_train(m).exists()))],
          ["praca\\uczenie\\", "katalog roboczy: kopie <i>uczenieModeli_&lt;KLASYFIKATOR&gt;.py</i> i plik danych "
           "bieżącej serii", str(len(KL)) + " kopii skryptu"],
          [f"wyniki\\{W.WYNIKI_UM.name}\\&lt;NN Metoda&gt;\\&lt;KLASYFIKATOR&gt;\\",
           f"{LICZBA_SERII} folderów serii ({', '.join(kod_html(fm[m]) for m in M_SEL)}): modele "
           f"<i>{kod_html(wz_model)}</i> i plik <i>{kod_html(wz_ucz)}</i>", f"{n(sav)} modeli, {ucz} plików UCZENIE"],
          [f"wyniki\\{W.NAJLEPSZE.name}\\", "kopie najlepszych modeli serii – wejście ewaluacji", str(najl)],
          [f"wyniki\\{W.WYKRESY.name}\\WYKRES_&lt;METODA&gt;.png", "wykresy skryptu prowadzącego "
           "<i>wykresUczenia.py</i>", str(wyk)],
          [f"wyniki\\{W.TABELA_NAJLEPSZYCH.name}", "najlepszy model każdej serii z oznaczeniem najlepszych modeli "
           "metod i modelu najlepszego ogółem", f"1 ({len(NAJ_CSV)} wierszy)"]]
    if dok:
        w2.append([f"wyniki\\{kod_html(dok[0])}", f"dokument wyników: {len(M_SEL)} stron (wykres i tabela) "
                   "w układzie przykładu prowadzącego", str(len(dok))])
    w2.append(["qc\\logi\\uczenie_&lt;METODA&gt;_&lt;KLASYFIKATOR&gt;.txt, qc\\kolejka.csv",
               "dzienniki serii (pytania menu, odpowiedzi, wiersz na każde N) i czasy serii",
               f"{len(list(W.LOGI.glob('uczenie_*.txt')))} + 1"])
    f += [Naglowek("4.4.", "Nazewnictwo plików i struktura folderów", 2),
          P(f"Układ folderów wyników odwzorowuje materiały prowadzącego: osobny folder dla każdej metody selekcji, "
            f"a w nim – dla każdego klasyfikatora. Zestawienie przedstawia tabela {t2}.")]
    f += tabela(t2, "Pliki i foldery laboratorium 5", w2, [2.3, 2.6, 0.9],
                "opracowanie własne (stan folderów projektu w chwili budowy sprawozdania; konfiguracja.json).",
                "LLC", rozmiar=7.9)
    w = (NAJ_OG or D["serie"])[0]
    f += [P(f"Nazwa pliku modelu koduje liczbę cech, metodę selekcji i klasyfikator: na przykład "
            f"<i>{kod_html(w['plik'])}</i> to model klasyfikatora {w['klasyfikator']} zbudowany na {w['N']} "
            f"pierwszych cechach rankingu {NM[w['metoda_selekcji']]}. Dzięki temu do wczytania modelu i przygotowania "
            "dla niego danych testowych (te same N pierwszych kolumn pliku tej samej metody) wystarcza sama nazwa "
            f"pliku. Wszystkie {n(sav)} modeli pozostawiono na dysku; do folderu <i>{W.NAJLEPSZE.name}</i> trafiły "
            "kopie modeli wybranych regułą opisaną w rozdziale 5.")]
    return f


def _przyklad_prowadzacego():
    """Zakres dokładności w przykładowym dokumencie prowadzącego (qc/przyklad_wynikow.md) – (min, max) albo None."""
    p = QC / "przyklad_wynikow.md"
    if not p.exists():
        return None
    acc = [float(x) for x in re.findall(r"^\|\s*\d+_\w+\s*\|\s*\w+\s*\|\s*([01][.,]\d+)\s*\|",
                                        p.read_text(encoding="utf-8").replace(",", "."), flags=re.M)]
    return (min(acc), max(acc)) if acc else None


def rozdz5():
    p_regula = P("Najlepszy model wybierano regułą podaną na zajęciach, zastosowaną dwukrotnie. <b>W serii</b> "
               "(jedna metoda selekcji i jeden klasyfikator) najlepszy jest model o największej dokładności "
               f"walidacji ACC; porównywane są wartości z pliku <i>UCZENIE</i>, czyli zaokrąglone do {MIEJSCA} miejsc "
               "po przecinku, tak jak zapisuje je skrypt prowadzącego. Przy równej dokładności wybierany jest model "
               "o mniejszej liczbie cech, „bo jest prostszy”. <b>Dla metody selekcji</b> tę samą regułę stosuje się "
               f"do {len(KL)} najlepszych modeli serii (wierszy tabeli); jeżeli kilka modeli ma tę samą dokładność "
               "i tę samą, najmniejszą liczbę cech, wyróżnia się wszystkie.")
    f = [Naglowek("5.", "Wyniki walidacji", 1), p_regula,
         P(f"Wyniki każdej metody selekcji przedstawiono w jednakowym układzie: wykres dokładności walidacji "
           f"w funkcji liczby cech (opracowanie własne, z zaznaczonymi modelami wybranymi w seriach – okręgi – "
           f"i najlepszym modelem metody – gwiazdka), wykres skryptu prowadzącego oraz tabela {len(KL)} modeli "
           "w układzie dokumentu wyników: wiersze w kolejności alfabetycznej klasyfikatorów, najlepszy model "
           "metody na szarym tle. Symbol modelu to nazwa pliku bez początkowego „MODEL_”; dokładności podano "
           f"z {MIEJSCA} miejscami po przecinku, a parametry – w zapisie skryptu.")]
    for i, m in enumerate(M_SEL, 1):
        r1, r2, t1 = NR.r(), NR.r(), NR.t()
        f += [Naglowek(f"5.{i}.", f"Metoda selekcji {NM[m]}", 2),
              P(f"Przebieg dokładności walidacji dla rankingu metody {NM[m]} przedstawiają rysunki {r1} i {r2}, "
                f"a najlepsze modele sześciu serii – tabela {t1}.")]
        f += rys(r1, f"Dokładność walidacji w funkcji liczby cech – metoda selekcji {NM[m]}",
                 RYS / f"krzywe_{m}.png", 440,
                 f"opracowanie własne na podstawie plików UCZENIE_{W.kod_m(KONF, m)}_&lt;KLASYFIKATOR&gt;.csv.")
        f += [P(akapit_krzywe(m))]
        f += rys(r2, f"Wykres uczenia skryptu wykresUczenia.py – metoda selekcji {NM[m]}",
                 W.WYKRESY / f"WYKRES_{m}.png", 300,
                 "wynik skryptu prowadzącego wykresUczenia.py (wyniki\\WYKRESY UCZENIA\\"
                 f"WYKRES_{m}.png).")
        f += [P(akapit_wykres_prow(m, r2))]
        f += tabela_metody(m, t1)
        f += [P(akapit_tabela(m))]

    # 5.7 zestawienie 6 × 6
    i7, i8 = len(M_SEL) + 1, len(M_SEL) + 2
    r_acc, r_k, r_prz, t_naj = NR.r(), NR.r(), NR.r(), NR.t()
    sr_kl = {kl: statistics.mean(SERIE[(m, kl)]["ACC"] for m in M_SEL) for kl in KL}
    sr_m = {m: statistics.mean(SERIE[(m, kl)]["ACC"] for kl in KL) for m in M_SEL}

    def skrajne(sl, fun, nazwa=str):
        w = fun(sl.values())
        return wylicz(nazwa(k) for k in sl if abs(sl[k] - w) <= 1e-9), w

    kl_g, kl_gw = skrajne(sr_kl, max)
    kl_d, kl_dw = skrajne(sr_kl, min)
    m_g, m_gw = skrajne(sr_m, max, lambda x: NM[x])
    m_d, m_dw = skrajne(sr_m, min, lambda x: NM[x])
    roz_kl, roz_m = kl_gw - kl_dw, m_gw - m_dw
    zwyc = Counter(w["klasyfikator"] for m in M_SEL for w in NAJ_M[m])
    f += [Naglowek(f"5.{i7}.", f"Zestawienie {len(M_SEL)} × {len(KL)}", 2),
          P(f"Najlepsze modele wszystkich {LICZBA_SERII} serii zestawiono na dwóch mapach: rysunek {r_acc} "
            f"przedstawia największą dokładność walidacji w serii, a rysunek {r_k} – odpowiadającą jej liczbę cech. "
            "Ramką oznaczono najlepsze modele metod selekcji (grubszą – model najlepszy ogółem).")]
    f += rys(r_acc, "Największa dokładność walidacji w każdej serii (metoda selekcji × klasyfikator)",
             RYS / "mapa_acc.png", 400, "opracowanie własne na podstawie wyniki/najlepsze_modele.csv.")
    f += [P(f"Największe dokładności serii mieszczą się w przedziale {a2(ACC_MIN_NAJL)}–{a2(ACC_MAX)}. Średnio po "
            f"{len(M_SEL)} metodach selekcji najwyższą dokładność ma {kl_g} ({dz(kl_gw, 3)}), a najniższą {kl_d} "
            f"({dz(kl_dw, 3)}); średnio po {len(KL)} klasyfikatorach najwyższą dokładność daje ranking {m_g} "
            f"({dz(m_gw, 3)}), a najniższą {m_d} ({dz(m_dw, 3)}). Rozstęp średnich między klasyfikatorami "
            f"({dz(roz_kl, 3)}) jest "
            + ("większy niż" if roz_kl > roz_m + 1e-9 else "mniejszy niż" if roz_kl < roz_m - 1e-9 else "taki sam jak")
            + f" między metodami selekcji ({dz(roz_m, 3)})"
            + (", czyli w tych danych wybór klasyfikatora wpływa na dokładność silniej niż wybór rankingu cech"
               if roz_kl > roz_m + 1e-9 else
               ", czyli w tych danych wybór rankingu cech wpływa na dokładność silniej niż wybór klasyfikatora"
               if roz_kl < roz_m - 1e-9 else "")
            + ". Najlepszym modelem metody jest: "
            + ", ".join(f"{kl} – {v} {odm(v, 'raz', 'razy', 'razy')}" for kl, v in zwyc.most_common()) + ".")]
    ns = sorted(int(w["N"]) for w in D["serie"])
    pelne = sum(1 for x in ns if x == K_MAX)
    polowa = sum(1 for x in ns if x <= d / 2)
    med_kl = {kl: statistics.median(SERIE[(m, kl)]["N"] for m in M_SEL) for kl in KL}
    med_m = {m: statistics.median(SERIE[(m, kl)]["N"] for kl in KL) for m in M_SEL}
    wiele = [a_ for a_ in AN.values() if len(a_["remis"]) > 1]
    f += rys(r_k, "Optymalna liczba cech w każdej serii (metoda selekcji × klasyfikator)", RYS / "mapa_k.png", 400,
             "opracowanie własne na podstawie wyniki/najlepsze_modele.csv.")
    f += [P(f"Optymalne liczby cech wynoszą od {ns[0]} do {ns[-1]} (mediana {dz(statistics.median(ns), 1)}). "
            f"{pelne} z {len(ns)} najlepszych modeli serii korzysta ze wszystkich {K_MAX} cech, a {polowa} – "
            f"z nie więcej niż połowy. Mediana optymalnej liczby cech według klasyfikatora: "
            + ", ".join(f"{kl} – {dz(med_kl[kl], 1)}" for kl in KL) + "; według metody selekcji: "
            + ", ".join(f"{NM[m]} – {dz(med_m[m], 1)}" for m in M_SEL)
            + f". Wartości te są wyznaczone mało stabilnie: dokładność jest zaokrąglona do {dz(KROK, MIEJSCA)}, "
            f"a w {len(wiele)} z {len(AN)} serii największą ACC ma więcej niż jedna wartość N"
            + (f" (średnio {dz(statistics.mean(len(a_['remis']) for a_ in wiele), 1)} wartości)" if wiele else "")
            + f"; o wyborze decyduje wtedy reguła mniejszej liczby cech. Wszystkie krzywe zestawiono na rysunku "
            f"{r_prz}.")]
    f += rys(r_prz, f"Dokładność walidacji w funkcji liczby cech – przegląd {len(M_SEL)} metod selekcji",
             RYS / "krzywe_przeglad.png", 440,
             "opracowanie własne na podstawie plików UCZENIE_&lt;METODA&gt;_&lt;KLASYFIKATOR&gt;.csv.")
    # średnia ze wszystkich serii i zachowanie dla N = d
    wsz = [dict(przebieg(m, kl)) for m in M_SEL for kl in KL]
    siatka_n = sorted(set.intersection(*[set(x) for x in wsz]))
    sr_wsz = [(x, statistics.mean(s[x] for s in wsz)) for x in siatka_n]
    sw_max = max(v for _, v in sr_wsz)
    sw_n = min(x for x, v in sr_wsz if sw_max - v <= 1e-9)
    te_same = all(sorted(D["rankingi"][m]) == sorted(D["rankingi"][M_SEL[0]]) for m in M_SEL) and K_MAX == d
    konc = {kl: [AN[(m, kl)]["a_konc"] for m in M_SEL] for kl in KL}
    rowne = [kl for kl in KL if max(konc[kl]) - min(konc[kl]) <= TOL_ACC]
    rozne = [kl for kl in KL if kl not in rowne]
    t = (f"Układ krzywych jest we wszystkich metodach podobny: dokładność rośnie wraz z liczbą cech, najszybciej "
         f"dla małych N, a następnie się stabilizuje. Średnia ze wszystkich {len(wsz)} serii rośnie od "
         f"{dz(sr_wsz[0][1], 3)} dla N = {sr_wsz[0][0]} do {dz(sw_max, 3)} dla N = {sw_n}"
         + (f" i wynosi {dz(sr_wsz[-1][1], 3)} dla N = {sr_wsz[-1][0]}" if sw_n != sr_wsz[-1][0] else "") + ". ")
    if te_same:
        t += (f"Dla N = {d} wszystkie pliki zawierają ten sam komplet cech i różnią się tylko kolejnością kolumn. "
              + (f"Dla {odm(len(rowne), 'klasyfikatora', 'klasyfikatorów', 'klasyfikatorów')} {wylicz(rowne)} "
                 f"dokładność przy N = {d} jest wtedy jednakowa we wszystkich metodach selekcji ("
                 + ", ".join(f"{kl}: {a2(konc[kl][0])}" for kl in rowne) + "). " if rowne else "")
              + (f"Dla {wylicz(rozne)} wartości te różnią się między metodami najwyżej o "
                 f"{dz(max(max(konc[kl]) - min(konc[kl]) for kl in rozne), MIEJSCA)}, co może wynikać z zależności "
                 "algorytmu uczenia od kolejności cech (np. losowanie cech w węzłach drzew, inicjalizacja wag "
                 "sieci). " if rozne else ""))
    f += [P(t + f"Najlepsze modele metod selekcji zestawiono w tabeli {t_naj}.")]
    w = [["Metoda selekcji", "Symbol modelu", "Metoda klasyfikacji", "Dokładność walidacji", "Optymalna liczba cech",
          "Optymalne parametry modelu"]]
    szare = []
    for m in M_SEL:
        for s in NAJ_M[m]:
            w.append([NM[m], kod_html(symbol(s)), s["klasyfikator"], a2(s["ACC"]), str(s["N"]),
                      kod_html(parametry_dok(s))])
            if s.get("najlepszy_ogolnie"):
                szare.append(len(w) - 1)
    f += tabela(t_naj, "Najlepsze modele metod selekcji", w, [0.8, 1.3, 0.8, 0.8, 0.8, 2.2],
                "opracowanie własne na podstawie wyniki/najlepsze_modele.csv; szare tło – model najlepszy ogółem.",
                "LLCCCL", szare=szare)
    acc_m = {m: NAJ_M[m][0]["ACC"] for m in M_SEL}
    mg = [m for m in M_SEL if abs(acc_m[m] - max(acc_m.values())) <= TOL_ACC]
    md = [m for m in M_SEL if abs(acc_m[m] - min(acc_m.values())) <= TOL_ACC]
    if len(mg) == len(M_SEL):
        t = (f"Najlepsze modele wszystkich metod selekcji mają tę samą dokładność {a2(max(acc_m.values()))}; "
             "różni je tylko liczba cech. ")
    else:
        t = (f"Najlepsze modele metod selekcji mają dokładność od {a2(min(acc_m.values()))} do "
             f"{a2(max(acc_m.values()))} – różnica między najlepszą i najsłabszą metodą wynosi "
             f"{dz(max(acc_m.values()) - min(acc_m.values()), MIEJSCA)}. ")
        t += (f"Największą dokładność {'osiąga metoda' if len(mg) == 1 else 'osiągają metody'} "
              f"{wylicz(NM[m] for m in mg)}, najmniejszą – {wylicz(NM[m] for m in md)}. ")
    if "FISHER" in acc_m and "ANOVA" in acc_m:
        rf_, ra_ = NAJ_M["FISHER"][0], NAJ_M["ANOVA"][0]
        t += (f"Plik metody Fishera (ranking praktycznie losowy) daje ACC = {a2(rf_['ACC'])} przy N = {rf_['N']}, "
              f"a ranking ANOVA, równoważny poprawionemu rankingowi Fishera – ACC = {a2(ra_['ACC'])} przy "
              f"N = {ra_['N']}. ")
    med_naj = statistics.median(s["N"] for m in M_SEL for s in NAJ_M[m])
    if med_naj > d / 2:
        t += (f"Najlepsze modele metod korzystają z większości cech (mediana N = {dz(med_naj, 1)} z {d}); dla tak "
              "dużych N rankingi obejmują w znacznej części ten sam zestaw cech, co ogranicza różnice między "
              "metodami selekcji.")
    else:
        t += (f"Najlepsze modele metod korzystają z mniejszej części cech (mediana N = {dz(med_naj, 1)} z {d}), "
              "czyli o wyniku decydują pierwsze pozycje rankingów.")
    f += [P(t)]

    # 5.8 najlepszy model ogółem i folder NAJLEPSZE MODELE
    t_fol = NR.t()
    og = NAJ_OG
    f += [Naglowek(f"5.{i8}.", "Najlepszy model ogółem i folder NAJLEPSZE MODELE", 2)]
    if len(og) == 1:
        s = og[0]
        t = (f"Najlepszym modelem ogółem – według tej samej reguły zastosowanej do najlepszych modeli metod – jest "
             f"<i>{kod_html(s['model'])}</i>: metoda selekcji {NM[s['metoda_selekcji']]}, klasyfikator "
             f"{s['klasyfikator']} ({W.NAZWY_KLAS.get(s['klasyfikator'], '')}), ACC = {a2(s['ACC'])}, N = {s['N']}, "
             f"parametry: {parametry_zdanie(s)}. ")
    else:
        t = (f"Regułę zastosowaną do najlepszych modeli metod spełnia jednocześnie {len(og)} "
             f"{odm(len(og), 'model', 'modele', 'modeli')} (ACC = {a2(og[0]['ACC'])}, N = {og[0]['N']}): "
             + "; ".join(f"<i>{kod_html(s['model'])}</i> ({NM[s['metoda_selekcji']]}, {s['klasyfikator']}, "
                         f"{parametry_zdanie(s)})" for s in og) + ". ")
    bliskie = sum(1 for s in D["serie"] if ACC_MAX - s["ACC"] <= KROK + 1e-9)
    se = math.sqrt(ACC_MAX * (1 - ACC_MAX) / N_TR)
    t += (f"Dokładność {a2(ACC_MAX)} jest {dz(ACC_MAX / POZIOM_LOS, 1)} razy większa od poziomu losowego "
          f"({dz(POZIOM_LOS, 2)}) i o {dz(ACC_MAX - POZIOM_WIEKSZ, 2)} większa od dokładności klasyfikatora "
          f"wskazującego zawsze najliczniejszą klasę ({dz(POZIOM_WIEKSZ, 2)})"
          + (f", ale oznacza błędną klasyfikację {dz(100 * (1 - ACC_MAX), 0)}% obrazów w walidacji"
             if ACC_MAX < 0.5 else "") + ". "
          f"Przewaga najlepszego modelu jest niewielka: {bliskie} z {LICZBA_SERII} najlepszych modeli serii ma "
          f"dokładność nie mniejszą niż {a2(ACC_MAX - KROK)}. Przy {n(N_TR)} obrazach przybliżony błąd standardowy "
          f"dokładności, √(p(1 − p)/n), wynosi {dz(se, 3)} (dla p = {a2(ACC_MAX)}), więc różnice rzędu "
          f"{dz(KROK, MIEJSCA)} nie rozstrzygają, który model jest rzeczywiście lepszy – rozstrzygnie to ewaluacja "
          "na zbiorze testowym.")
    f += [P(t)]
    prz = _przyklad_prowadzacego()
    kon = D.get("kontrola") or {}
    f += [P(f"Dokładności rzędu {a2(ACC_MIN_NAJL)}–{a2(ACC_MAX)} są niskie"
            + (f" (w przykładowym dokumencie prowadzącego, dla innego zbioru danych: {a2(prz[0])}–{a2(prz[1])})"
               if prz else "")
            + ", lecz nie wynikają z błędu obliczeń. "
            + (f"Kontrolne przeliczenie dokładności odtworzyło wartości z plików <i>UCZENIE</i> w "
               f"{kon.get('przeliczen_zgodnych')} z {kon.get('przeliczen')} sprawdzonych serii (rozdział 6). "
               if kon.get("przeliczen") else "")
            + f"Zbliżony poziom uzyskało {len(KL)} różnych klasyfikatorów na {len(M_SEL)} rankingach. Jest to "
            f"właściwość danych i cech: {C_KL} klas zmian skórnych opisano {d} cechami tekstury obrazu w skali "
            "szarości, bez informacji o barwie i kształcie zmiany. Taki opis pozwala rozróżniać klasy wyraźnie "
            "lepiej niż losowo, ale nie wystarcza do ich pewnego rozpoznania. Wyników nie korygowano: nie "
            "zmieniano siatek hiperparametrów ani danych.")]
    zakres = NJ.get("najlepsze_modele_zakres", KONF.get("najlepsze_modele_zakres", "serie"))
    folder = set(D["najlepsze_modele_folder"])
    w = [["Metoda selekcji", f"Modele w folderze {W.NAJLEPSZE.name} (pogrubiony – najlepszy model metody)", "Liczba"]]
    for m in M_SEL:
        el = [SERIE[(m, kl)] for kl in KL_ALF if SERIE[(m, kl)]["plik"] in folder]
        w.append([NM[m], ", ".join((f"<b>{kod_html(s['model'])}</b>" if s["najlepszy_dla_metody"]
                                    else kod_html(s["model"])) for s in el), str(len(el))])
    w.append(["Razem", "", str(len(folder))])
    f += [P(f"Folder <i>{W.NAJLEPSZE.name}</i> zawiera {len(folder)} {odm(len(folder), 'model', 'modele', 'modeli')} "
            + ("– najlepszy model każdej serii, czyli wiersze sześciu tabel wyników. Tak samo zbudowany jest "
               "przykładowy folder prowadzącego, w którym dla jednej metody selekcji znajduje się po jednym modelu "
               "każdego klasyfikatora; na zajęciach wskazano, że modeli może być „co najmniej sześć, a może być "
               "ich więcej”. " if zakres == "serie" else "– najlepsze modele metod selekcji. ")
            + f"Zawartość folderu przedstawia tabela {t_fol}.")]
    f += tabela(t_fol, f"Zawartość folderu {W.NAJLEPSZE.name}", w, [0.9, 4.3, 0.5],
                "opracowanie własne na podstawie sprawozdanie/dane.json (klucz najlepsze_modele_folder) "
                "i wyniki/najlepsze_modele.csv.", "LLC", rozmiar=7.6)
    ok_fol = next((x for x in SPOJNOSC if x["nazwa"] == "NAJLEPSZE MODELE"), {}).get("ok")
    f += [P("Pliki w folderze są kopiami modeli z folderów serii; oryginały pozostały na miejscu. "
            + ("Lista plików w folderze jest zgodna z listą wybranych modeli (sprawdzono w czasie budowy "
               "sprawozdania). " if ok_fol else "")
            + "Każdy model należy stosować do tylu pierwszych kolumn pliku danych swojej metody selekcji, ile "
            "wskazuje liczba w jego nazwie – w tej samej kolejności, w jakiej cechy występowały podczas uczenia. "
            "Folder jest gotowym wejściem ewaluacji na zbiorze testowym.")]
    return f


def rozdz6():
    t = NR.t()
    l4 = PK.get("lab4") or {}
    sonda = PK.get("sonda") or {}
    sonda_ok = sum(1 for m in M_SEL if (sonda.get(m) or {}).get("ok")
                   and (sonda.get(m) or {}).get("brakujacy_plik") == KONF["plik_danych"].format(M=W.kod_m(KONF, m)))
    serie_ku = KU.get("serie") or {}
    wczytane = sum(len(v.get("sprawdzone_modele") or []) for v in serie_ku.values())
    prz = {k: v["przeliczenie"] for k, v in serie_ku.items() if v.get("przeliczenie")}
    prz_zg = sum(1 for v in prz.values() if v.get("zgodne"))
    prz_max = max((abs(v["acc_przeliczona"] - v["acc_plik"]) for v in prz.values()), default=None)
    prz_tol = max((v.get("tolerancja") or 0 for v in prz.values()), default=None)
    prz_kl = Counter(k.split("_", 1)[1] for k in prz)
    kol_ok = len(OK_KOLEJKI)
    kol_kod0 = sum(1 for w in OK_KOLEJKI.values() if str(w.get("kod")) == "0")
    kol_modeli = sorted({str(w.get("modeli")) for w in OK_KOLEJKI.values()})
    kol_inne = sum(1 for w in KOLEJKA if w.get("status") != "OK")
    sp_ok = all(x["ok"] for x in SPOJNOSC)
    sp = {x["nazwa"]: x for x in SPOJNOSC}
    if KN:
        zakres_kn = "; ".join(KN.get("zakres", [])) or "przegląd wyników i sprawozdania"
        rozb = KN.get("rozbieznosci") or []
        wyn_kn = f"{KN.get('wynik', '')} ({KN.get('data', '')})" + (f"; rozbieżności: {len(rozb)}" if rozb else "")
    else:
        zakres_kn, rozb, wyn_kn = ("niezależne przeliczenie najlepszych modeli z plików UCZENIE, zawartość folderu "
                                   "NAJLEPSZE MODELE, wczytanie wybranych modeli, liczby w sprawozdaniu"), [], "w toku"
    if KK:
        zipi = KK.get("zip") or {}
        wyn_kk = (("WSZYSTKO OK" if KK.get("wszystko_ok") else f"problemy: {len(KK.get('problemy') or [])}")
                  + (f"; zbiór testowy: {KK.get('zbior_testowy')}" if KK.get("zbior_testowy") else "")
                  + (f"; archiwum ZIP: {zipi.get('plikow')} plików, {dz(float(zipi.get('MiB')), 2)} MiB"
                     if zipi.get("plikow") and zipi.get("MiB") is not None else ""))
    else:
        wyn_kk = "w toku"
    w = [["Kontrola", "Zakres sprawdzenia", "Wynik"],
         ["01 – dane z laboratorium 4",
          "komplet plików selekcji cech, liczba cech i wierszy, te same cechy w plikach wszystkich metod, wynik "
          "kontroli końcowej laboratorium 4, sumy kontrolne sha256",
          f"{l4.get('plikow')} plików; {l4.get('liczba_cech')} cech; {n(l4.get('wierszy_train', 0))} wierszy "
          f"treningowych i {n(l4.get('wierszy_test', 0))} testowych; kontrola końcowa lab 4: "
          + ("poprawna" if l4.get("kontrola_koncowa_lab4") else "BRAK POTWIERDZENIA")],
         ["01 – sonda menu",
          "przejście przez menu skryptu prowadzącego bez uczenia (pusty katalog roboczy): odpowiedzi dla każdej "
          "metody selekcji muszą prowadzić do żądania pliku danych tej metody",
          f"{sonda_ok}/{len(M_SEL)} metod zgodnych"]]
    if KS_PROBNA and (KS_PROBNA.get("serie") or {}):
        kp_, vp_ = next(iter(KS_PROBNA["serie"].items()))
        pp_ = vp_.get("przeliczenie") or {}
        w.append(["05 – seria próbna (" + kp_.replace("_", " × ") + ")",
                  "pełna seria jednego klasyfikatora przed uruchomieniem kolejki: komplet modeli, zapis pliku "
                  "UCZENIE, przeliczenie ACC",
                  ("poprawna" if KS_PROBNA.get("wszystko_ok") else "BŁĘDY") + f"; {vp_.get('modeli')} modeli"
                  + (f"; ACC przeliczona {dz(pp_['acc_przeliczona'], 4)} wobec {a2(pp_['acc_plik'])} w pliku"
                     if pp_ else "")])
    w += [["04 – kolejka serii", f"status, kod wyjścia i liczba modeli każdej z {LICZBA_SERII} serii",
           f"{kol_ok}/{LICZBA_SERII} serii ze statusem OK; kod wyjścia 0: {kol_kod0}; modeli w serii: "
           f"{', '.join(kol_modeli)}" + (f"; przebiegi powtórzone lub przerwane: {kol_inne}" if kol_inne else "")],
          ["05 – kontrola uczenia",
           f"kompletność serii (N = {K_MIN}, …, {K_MAX}, model dla każdego N, ACC w przedziale [0, 1], niepuste "
           "hiperparametry); wczytanie modeli: liczba i nazwy cech = pierwsze N kolumn rankingu, hiperparametry "
           "zgodne z plikiem UCZENIE, działanie <i>predict</i> na zbiorze treningowym; kontrolne przeliczenie ACC",
           ("WSZYSTKO OK" if KU.get("wszystko_ok") else f"PROBLEMY: {len(KU.get('problemy') or [])}")
           + f"; serie kompletne: {KU.get('kompletnych')}/{KU.get('serii')}; wczytane modele: {wczytane}; "
           f"przeliczenie zgodne: {prz_zg}/{len(prz)} serii"
           + (f" (największa różnica {dz(prz_max, 4)})" if prz_max is not None else "")],
          ["06 – reguła wyboru (ponownie w generatorze sprawozdania)",
           "zastosowanie reguły do plików UCZENIE: najlepszy model serii, metody i ogółem; zgodność "
           "z <i>najlepsze_modele.csv</i>, tabelami <i>qc/tabele</i> i folderem <i>NAJLEPSZE MODELE</i>",
           ("zgodne" if sp_ok else "ROZBIEŻNOŚCI")
           + f": serie {sp['reguła w serii']['ile']}/{LICZBA_SERII}; metody {sp['reguła dla metody']['ile']}/"
           f"{len(M_SEL)}; wiersze tabeli zbiorczej: {sp['najlepsze_modele.csv']['ile']}; modele w folderze: "
           f"{sp['NAJLEPSZE MODELE']['ile']}"],
          ["09 – kontrola końcowa",
           "zatwierdzona konfiguracja, komplet serii, aktualność kontroli 05 i wyboru 06, kopie w folderze "
           "<i>NAJLEPSZE MODELE</i> identyczne z oryginałami, wykresy, rysunki, dokument wyników, niezmienione "
           "pliki zbioru testowego (sha256)", kod_html(wyn_kk)],
          ["kontrola niezależna", kod_html(zakres_kn), kod_html(wyn_kn)]]
    f = [Naglowek("6.", "Kontrola poprawności", 1),
         P(f"Poprawność każdego etapu sprawdzano automatycznie skryptami kontrolnymi, niezależnymi od skryptu "
           f"prowadzącego (tabela {t}). Kontrole nie korzystają ze zbioru testowego: modele sprawdzano wyłącznie "
           "na danych treningowych"
           + (f" (zapis kontroli 05: zbiór testowy – {kod_html(KU.get('zbior_testowy'))})"
              if KU.get("zbior_testowy") else "") + ".")]
    zr = ["qc/przygotowanie.json", "qc/kolejka.csv", "qc/kontrola_uczenia.json"]
    zr += ["qc/kontrola_serii_RELIEF_LDA.json"] if KS_PROBNA else []
    zr += ["qc/kontrola_koncowa.json"] if KK else []
    zr += ["qc/kontrola_niezalezna.json"] if KN else []
    f += tabela(t, "Kontrole poprawności", w, [1.0, 2.5, 1.6],
                "opracowanie własne na podstawie " + ", ".join(zr) + " oraz porównań wykonanych w czasie budowy "
                "sprawozdania.", "LLL", rozmiar=7.9)
    wsz_ok = bool(KU.get("wszystko_ok")) and sp_ok and sonda_ok == len(M_SEL) and kol_ok == LICZBA_SERII
    f += [P(("Wszystkie wykonane kontrole zakończyły się wynikiem poprawnym. " if wsz_ok else
             "Nie wszystkie kontrole zakończyły się wynikiem poprawnym – szczegóły podano poniżej. ")
            + "Najważniejszym sprawdzeniem jest kontrolne przeliczenie dokładności: dla najlepszego modelu serii "
            "wczytany model jest klonowany i oceniany funkcją <i>cross_val_score</i> na tych samych N cechach, "
            "z tym samym podziałem walidacji krzyżowej, a wynik porównuje się z wartością ACC z pliku "
            "<i>UCZENIE</i>"
            + (f" z tolerancją zaokrąglenia ({dz(prz_tol, 3)})" if prz_tol else "")
            + ". Przeliczenie wykonuje się dla modeli, których uczenie jest powtarzalne (algorytm deterministyczny "
            "lub ustalone ziarno generatora liczb losowych)"
            + (": " + ", ".join(f"{kl} – {prz_kl[kl]} {odm(prz_kl[kl], 'seria', 'serie', 'serii')}"
                                for kl in KL if prz_kl.get(kl)) if prz_kl else "")
            + ". Zgodność przeliczenia potwierdza jednocześnie trzy rzeczy: że zapisany model odpowiada wierszowi "
            "pliku <i>UCZENIE</i>, że do modelu trafiło N pierwszych cech rankingu oraz że niskie wartości ACC są "
            "rzeczywistym wynikiem walidacji, a nie skutkiem błędu w przetwarzaniu.")]
    problemy = [f"05: {kod_html(x)}" for x in (KU.get("problemy") or [])]
    problemy += [f"generator ({x['nazwa']}): {kod_html(u)}" for x in SPOJNOSC for u in x["uwagi"]]
    problemy += [f"09: {kod_html(x)}" for x in ((KK or {}).get("problemy") or [])]
    problemy += [f"kontrola niezależna: {kod_html(x)}" for x in rozb]
    if problemy:
        f += [Paragraph("<b>Stwierdzone rozbieżności:</b>", S_ETYKIETA)] + punkty(problemy[:20])
    f += [P("Druga grupa sprawdzeń dotyczy wyboru modeli. Regułę wyboru zastosowano dwukrotnie i niezależnie: "
            "w skrypcie <i>06_najlepsze.py</i>, który tworzy folder <i>NAJLEPSZE MODELE</i> i tabele, oraz "
            "w generatorze niniejszego sprawozdania, który czyta pliki <i>UCZENIE</i> wszystkich serii bezpośrednio "
            "z folderów wyników. Dzięki temu tabele w rozdziale 5 nie są przepisane, lecz wynikają z tych samych "
            "plików, które ocenia prowadzący."
            + ("" if KK else " Kontrola końcowa (09) jest wykonywana po zbudowaniu sprawozdania.")
            + ("" if KN else " Kontrola niezależna zostanie przeprowadzona po zakończeniu prac."))]
    return f


def rozdz7():
    ile_najl = len(D["najlepsze_modele_folder"])
    sr_kl = {kl: statistics.mean(SERIE[(m, kl)]["ACC"] for m in M_SEL) for kl in KL}
    sr_m = {m: statistics.mean(SERIE[(m, kl)]["ACC"] for kl in KL) for m in M_SEL}
    por_kl = sorted(KL, key=lambda k: -sr_kl[k])
    por_m = sorted(M_SEL, key=lambda m: -sr_m[m])
    ns = sorted(int(w["N"]) for w in D["serie"])
    ksz = Counter(a_["ksztalt"] for a_ in AN.values())
    zwyc = Counter(w["klasyfikator"] for m in M_SEL for w in NAJ_M[m])
    og = NAJ_OG
    kon = D.get("kontrola") or {}
    f = [Naglowek("7.", "Podsumowanie i wnioski", 1),
         P(f"Skryptem prowadzącego, bez zmian logiki i siatek hiperparametrów, wytrenowano modele dla "
           f"{len(M_SEL)} metod selekcji i {len(KL)} klasyfikatorów: {LICZBA_SERII} serii, {n(MODELI)} zapisanych "
           f"modeli, {n(TREN_LACZ)} trenowań w walidacji krzyżowej, {dz(T_SKOR_MIN / 60, 1)} h obliczeń. W każdej "
           f"serii wybrano najlepszy model, dla każdej metody selekcji – model wyróżniony w tabeli, a folder "
           f"<i>NAJLEPSZE MODELE</i> zawiera {ile_najl} {odm(ile_najl, 'model', 'modele', 'modeli')} "
           "przygotowanych do ewaluacji. Wyniki zestawiono w dokumencie wyników w układzie przykładu prowadzącego "
           "i w niniejszym sprawozdaniu."
           + (" Kontrola uczenia zakończyła się wynikiem poprawnym"
              + (f" (przeliczenie ACC zgodne w {kon.get('przeliczen_zgodnych')} z {kon.get('przeliczen')} serii)"
                 if kon.get("przeliczen") else "") + "." if kon.get("wszystko_ok") else "")),
         Paragraph("<b>Obserwacje.</b>", S_ETYKIETA)]
    obs = [
        ("Najlepszy model ogółem (walidacja): "
         + "; ".join(f"<i>{kod_html(s['model'])}</i> – {NM[s['metoda_selekcji']]}, {s['klasyfikator']}, "
                     f"ACC = {a2(s['ACC'])}, N = {s['N']}" for s in og)
         + f". Poziom losowy dla {C_KL} klas wynosi {dz(POZIOM_LOS, 2)}, a udział najliczniejszej klasy – "
         f"{dz(POZIOM_WIEKSZ, 2)}."),
        ("Klasyfikatory uporządkowane według średniej z największych dokładności serii: "
         + ", ".join(f"{kl} ({dz(sr_kl[kl], 3)})" for kl in por_kl)
         + ". Najlepszy model metody selekcji pochodzi z klasyfikatora: "
         + ", ".join(f"{kl} – {v} {odm(v, 'raz', 'razy', 'razy')}" for kl, v in zwyc.most_common()) + "."),
        ("Metody selekcji uporządkowane według tej samej średniej: "
         + ", ".join(f"{NM[m]} ({dz(sr_m[m], 3)})" for m in por_m)
         + f". Rozstęp między metodami ({dz(sr_m[por_m[0]] - sr_m[por_m[-1]], 3)}) jest "
         + ("mniejszy" if sr_m[por_m[0]] - sr_m[por_m[-1]] < sr_kl[por_kl[0]] - sr_kl[por_kl[-1]] else "nie mniejszy")
         + f" niż między klasyfikatorami ({dz(sr_kl[por_kl[0]] - sr_kl[por_kl[-1]], 3)})."),
        (f"Optymalne liczby cech: od {ns[0]} do {ns[-1]}, mediana {dz(statistics.median(ns), 1)} z {d}. "
         f"W {ksz.get('koniec', 0)} z {len(AN)} serii maksimum przypada na N = {K_MAX}; w {ksz.get('spadek', 0)} "
         f"krzywa po maksimum spada o więcej niż {dz(KROK, MIEJSCA)} (wyraźna „górka”), a w "
         f"{ksz.get('plateau', 0) + ksz.get('wahania', 0)} utrzymuje się w granicach {dz(KROK, MIEJSCA)} od "
         "maksimum."),
    ]
    if "FISHER" in SR_MALE and "ANOVA" in SR_MALE:
        zn = od_do(N_MALE[0], N_MALE[-1], str)
        obs.append(f"Porównanie pliku Fishera (ranking praktycznie losowy) z rankingiem ANOVA (równoważnym "
                   f"poprawionemu rankingowi Fishera): najlepszy model – ACC = {a2(NAJ_M['FISHER'][0]['ACC'])} "
                   f"(N = {NAJ_M['FISHER'][0]['N']}) wobec {a2(NAJ_M['ANOVA'][0]['ACC'])} "
                   f"(N = {NAJ_M['ANOVA'][0]['N']}); średnia dokładność sześciu klasyfikatorów dla N = {zn} – "
                   f"{dz(SR_MALE['FISHER'], 3)} wobec {dz(SR_MALE['ANOVA'], 3)}"
                   + (f"; dla pliku ReliefF (ranking zdegenerowany) – {dz(SR_MALE['RELIEF'], 3)}"
                      if "RELIEF" in SR_MALE else "") + ".")
    f += punkty(obs)
    f += [Paragraph("<b>Ograniczenia.</b>", S_ETYKIETA)]
    pac = (L4_KP or {}).get("pacjenci") or {}
    ogr = [
        "Podane dokładności są wynikami walidacji krzyżowej na zbiorze treningowym. Hiperparametry i liczbę cech "
        "wybrano na tych samych podziałach, na których oszacowano dokładność, więc wartości te są optymistyczne "
        "względem wyniku na zbiorze testowym [13]; także rankingi cech wyznaczono w laboratorium 4 na całym zbiorze "
        "treningowym, przed walidacją krzyżową.",
        (f"Podział danych nie jest grupowany po pacjencie: {pac.get('pacjenci_wspolni')} pacjentów ma zdjęcia "
         f"w zbiorze treningowym i testowym ({pac.get('zdjecia_test_pacjenta_z_train')} zdjęć testowych; dane "
         "z laboratorium 4). Zdjęcia jednego pacjenta mogą też trafiać do różnych części walidacji krzyżowej, co "
         "sprzyja zawyżeniu dokładności." if pac.get("pacjenci_wspolni") is not None else
         "Podział danych nie jest grupowany po pacjencie, więc zdjęcia jednego pacjenta mogą trafiać do różnych "
         "części walidacji krzyżowej i do obu zbiorów, co sprzyja zawyżeniu dokładności."),
        f"Klasy są nierówne ({n(min(KLASY.values()))}–{n(max(KLASY.values()))} obrazów), a jedyną miarą jest "
        "dokładność; nie pokazuje ona, które klasy są mylone.",
        "Kolejność cech w oficjalnych plikach metod Fisher i ReliefF nie odpowiada ocenom tych metod (rozdział 2), "
        "dlatego wyniki dla tych plików nie są oceną samych metod selekcji.",
        f"Dokładność jest zapisywana z {MIEJSCA} miejscami po przecinku, bez rozrzutu między podziałami walidacji; "
        "remisy są częste, a wybór liczby cech bywa rozstrzygany regułą, nie różnicą jakości.",
        (f"Przeszukiwanie siatki jest kosztowne: {n(TREN_LACZ)} trenowań i {dz(T_SKOR_MIN / 60, 1)} h obliczeń"
         + (f"; czas zegarowy {odm(len(ANOMALIE), 'jednej serii', f'{len(ANOMALIE)} serii', f'{len(ANOMALIE)} serii')} "
            "był dodatkowo zawyżony, najpewniej przez wstrzymanie pracy komputera (podrozdział 4.3)"
            if ANOMALIE else "")
         + "."),
    ]
    f += punkty(ogr)
    f += [P(f"<b>Dalsze kroki:</b> w laboratorium 6 – ewaluacja modeli z folderu <i>NAJLEPSZE MODELE</i> na zbiorze "
            f"testowym ({n(N_TE)} obrazów, dotąd nieużywanym): wczytanie modeli tą samą wersją scikit-learn "
            f"({kod_html(WER.get('scikit_learn'))}), obliczenie dokładności i pozostałych miar jakości oraz wybór "
            "modelu końcowego; następnie predykcja, czyli klasyfikacja nowych obrazów wybranym modelem.")]
    lit = [
        "[1] <i>Wybrane problemy modelowania predykcyjnego</i>, rozdz. 2 „Diagnostyka techniczna i medyczna” "
        "(materiały do zajęć).",
        "[2] Skrypty prowadzącego do laboratorium 5 (folder „Lab06 – Zmiany skórne – Trenowanie modeli "
        "klasyfikacyjnych”): <i>uczenieModeli.py</i>, <i>wykresUczenia.py</i>, przykładowy dokument wyników "
        "(materiały do zajęć).",
        "[3] Pedregosa F. i in., <i>Scikit-learn: Machine Learning in Python</i>, JMLR, 12, 2011, s. 2825–2830.",
        "[4] Fisher R.A., <i>The use of multiple measurements in taxonomic problems</i>, Annals of Eugenics, 7(2), "
        "1936, s. 179–188.",
        "[5] Cortes C., Vapnik V., <i>Support-vector networks</i>, Machine Learning, 20, 1995, s. 273–297.",
        "[6] Breiman L., <i>Random Forests</i>, Machine Learning, 45, 2001, s. 5–32.",
        "[7] Breiman L., Friedman J.H., Olshen R.A., Stone C.J., <i>Classification and Regression Trees</i>, "
        "Wadsworth, 1984.",
        "[8] Cover T., Hart P., <i>Nearest neighbor pattern classification</i>, IEEE Trans. Information Theory, "
        "13(1), 1967, s. 21–27.",
        "[9] Rumelhart D.E., Hinton G.E., Williams R.J., <i>Learning representations by back-propagating errors</i>, "
        "Nature, 323, 1986, s. 533–536.",
        "[10] Kohavi R., <i>A study of cross-validation and bootstrap for accuracy estimation and model "
        "selection</i>, IJCAI, 1995, s. 1137–1143.",
        "[11] Bergstra J., Bengio Y., <i>Random Search for Hyper-Parameter Optimization</i>, JMLR, 13, 2012, "
        "s. 281–305.",
        "[12] Hastie T., Tibshirani R., Friedman J., <i>The Elements of Statistical Learning</i>, 2nd ed., Springer, "
        "2009.",
        "[13] Cawley G.C., Talbot N.L.C., <i>On Over-fitting in Model Selection and Subsequent Selection Bias in "
        "Performance Evaluation</i>, JMLR, 11, 2010, s. 2079–2107.",
        "[14] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 1: Przygotowanie zbioru obrazów zmian "
        "skórnych łagodnych i złośliwych z archiwum ISIC</i>, Politechnika Lubelska, 2026.",
        "[15] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 2: Kadrowanie obszaru zmian skórnych "
        "i konwersja obrazów do skali szarości (8 bitów na piksel)</i>, Politechnika Lubelska, 2026.",
        "[16] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 3: Konwersja kadrów do formatu BMP "
        "i ekstrakcja cech tekstury w programie MaZda</i>, Politechnika Lubelska, 2026.",
        "[17] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 4: Przetwarzanie wstępne danych i selekcja "
        "cech metodami filtrów i metodami opakowującymi</i>, Politechnika Lubelska, 2026."]
    f += [KeepTogether([Naglowek("", "Literatura", 1)] + [Paragraph(x, S_LIT) for x in lit[:3]])]
    f += [Paragraph(x, S_LIT) for x in lit[3:]]
    return f


def tresc():
    NR.zeruj()  # zbuduj() wywołuje tresc() wielokrotnie – numeracja od nowa w każdym przebiegu
    f = rozdz1() + rozdz2() + rozdz3() + rozdz4() + rozdz5() + rozdz6() + rozdz7()
    ile = sum(isinstance(x, Naglowek) for x in f)
    if ile > MAKS_NAGLOWKOW:
        raise SystemExit(f"Spis treści: {ile} nagłówków nie mieści się na jednej stronie (maks. {MAKS_NAGLOWKOW}).")
    return f


def ostrzezenia():
    """Uwagi o stanie plików wejściowych wypisywane na konsoli przed budową (nie przerywają budowy)."""
    u = []
    if len(SERIE) != LICZBA_SERII:
        u.append(f"dane.json zawiera {len(SERIE)} serii zamiast {LICZBA_SERII}.")
    if len(CZASY) != LICZBA_SERII:
        u.append(f"czasy_serii_min: {len(CZASY)} serii zamiast {LICZBA_SERII} (qc/kolejka.csv niepełny?).")
    if not KU.get("wszystko_ok"):
        u.append("qc/kontrola_uczenia.json: brak „WSZYSTKO OK” – sprawdź 05_kontrola_uczenia.py.")
    if KU.get("tryb") == "szybki":
        u.append("qc/kontrola_uczenia.json pochodzi z trybu --szybko (bez wczytania modeli i przeliczeń).")
    dane_p, nj_p = TU / "dane.json", QC / "najlepsze.json"
    if dane_p.stat().st_mtime < nj_p.stat().st_mtime:
        u.append("sprawozdanie/dane.json jest starsze niż qc/najlepsze.json – uruchom ponownie 07_wykresy.py.")
    for x in SPOJNOSC:
        if not x["ok"]:
            u.append(f"kontrola spójności „{x['nazwa']}”: " + "; ".join(x["uwagi"][:5]))
    for kl in KL:
        if not SIATKA_OK[kl]:
            u.append(f"siatka {kl}: liczba kombinacji z dane.json nie zgadza się z iloczynem liczności wartości.")
        if kl not in ESTYM:
            u.append(f"nie odczytano konstruktora klasyfikatora {kl} ze skryptu prowadzącego.")
    if TREN_METODA * len(M_SEL) != TREN_LACZ:
        u.append(f"trenowan_lacznie = {TREN_LACZ} ≠ {len(M_SEL)} × {TREN_METODA}.")
    for nazwa, lin in (("menu", LST_MENU), ("siatka SVM", LST_SIATKA), ("pętla", LST_PETLA), ("kopie", LST_KOPIE)):
        if len(lin) > 20:
            u.append(f"listing „{nazwa}” ma {len(lin)} wierszy (zalecane ≤ 20).")
        if any(len(l) > MAKS for l in lin):
            u.append(f"listing „{nazwa}” zawiera wiersz dłuższy niż {MAKS} znaków.")
    if L4 is None:
        u.append("nie znaleziono danych lab 4 (sprawozdanie/dane.json) – uwagi o rankingach bez wartości ρ.")
    if KK is None:
        u.append(f"brak {W.wzgl(KK_PLIK)} – wiersz „09 – kontrola końcowa” ma wynik „w toku”; po 09_zbuduj.py "
                 "zbuduj sprawozdanie ponownie.")
    if KN is None:
        u.append("brak pliku kontroli niezależnej – wiersz „kontrola niezależna” ma wynik „w toku”; po dodaniu "
                 "pliku zbuduj sprawozdanie ponownie.")
    for a_ in ANOMALIE:
        u.append(f"seria {a_['m']} × {a_['kl']}: czas zegarowy {a_['min']:.1f} min przy medianie pozostałych "
                 f"{a_['mediana']:.1f} min – opisana w podrozdziale 4.3 jako zawyżona.")
    return u


def kontrola_pdf(sciezka, spis):
    """Sprawdzenie gotowego PDF (PyMuPDF): format A4, czcionki, numery stron spisu, frazy zakazane."""
    try:
        import fitz
    except Exception:
        print("Kontrola PDF pominięta (brak PyMuPDF).")
        return
    dozwolone = {"TimesNewRomanPSMT", "TimesNewRomanPS-BoldMT", "TimesNewRomanPS-ItalicMT", "CourierNewPSMT",
                 "Helvetica"}
    uwagi = []
    with fitz.open(str(sciezka)) as doc:
        strony = [" ".join(s.get_text().split()) for s in doc]
        czcionki = {f[3].split("+")[-1] for s in doc for f in s.get_fonts()}
        if any(abs(s.rect.width - 595.28) > 1 or abs(s.rect.height - 841.89) > 1 for s in doc):
            uwagi.append("strona o formacie innym niż A4")
        liczba = len(doc)
    if czcionki - dozwolone:
        uwagi.append(f"czcionki spoza listy: {sorted(czcionki - dozwolone)}")
    calosc = " ".join(strony)
    for fraza in ZAKAZANE:
        if fraza in calosc:
            uwagi.append(f"fraza zakazana „{fraza}” (strony: "
                         f"{[i + 1 for i, s in enumerate(strony) if fraza in s]})")
    ile_l4 = calosc.count("laboratorium nr 4")
    ile_lit = calosc.count("Sprawozdanie z laboratorium nr 4:")
    if ile_l4 > ile_lit:
        uwagi.append(f"„laboratorium nr 4” poza pozycją literatury: {ile_l4 - ile_lit} wystąpień")
    for numer, tytul, _, strona in spis:
        if not 1 <= strona <= liczba or tytul not in strony[strona - 1]:
            uwagi.append(f"spis treści: „{numer} {tytul}” nie znajduje się na stronie {strona}")
    print(f"Kontrola PDF: {liczba} stron, czcionki: {', '.join(sorted(czcionki))}; "
          + ("bez uwag." if not uwagi else "UWAGI:"))
    for x in uwagi:
        print("  -", x)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Budowa sprawozdania z lab 5.")
    ap.add_argument("--wyjscie", type=Path, default=PLIK_PDF)
    ap.add_argument("--kontrola-niezalezna", type=Path, default=KN_PLIK)
    ap.add_argument("--bez-kontroli-pdf", action="store_true", help="pomiń sprawdzenie gotowego PDF (PyMuPDF)")
    a = ap.parse_args()
    KN = czytaj_json(a.kontrola_niezalezna)
    for x in ostrzezenia():
        print("OSTRZEŻENIE:", x)
    spis = zbuduj(a.wyjscie, META, tresc)
    for s in spis:
        print(s)
    print(f"Zapisano: {a.wyjscie}")
    if not a.bez_kontroli_pdf:
        kontrola_pdf(a.wyjscie, spis)
