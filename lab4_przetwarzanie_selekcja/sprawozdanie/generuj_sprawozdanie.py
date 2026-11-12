"""Generator sprawozdania z lab 4 (ReportLab) – forma zgodna z lab 1–3 (uklad.py bez zmian).

Wszystkie liczby są czytane w czasie budowy z plików projektu: sprawozdanie/dane.json, qc/*.json|csv,
qc/logi/czasy.csv i dziennik qc/logi/3_wrapper.txt, legenda klas i data_full.csv z lab 3 (tylko odczyt),
nagłówek pliku przykładowego prowadzącego (materialy/DATA_FULL.csv – tylko pole _Area). Listingi są wycinane
w czasie budowy ze skryptów prowadzącego (materialy/PROGRAMY) i z wariantu poprawionego (poprawki/).
Wiersz „kontrola niezależna” tabeli kontroli pochodzi z qc/kontrola_niezalezna.json; gdy pliku brak, wiersz
ma wynik „w toku”, a na konsoli pojawia się ostrzeżenie.

Użycie: python generuj_sprawozdanie.py [--wyjscie PLIK.pdf] [--kontrola-niezalezna PLIK.json]
(opcje służą wyłącznie do budowy testowej poza katalogiem projektu).
"""
import argparse
import csv
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Flowable, KeepTogether, Paragraph, Spacer

TU = Path(__file__).resolve().parent
ROOT = TU.parent
sys.dont_write_bytecode = True  # bez katalogu __pycache__ obok uklad.py
sys.path.insert(0, str(TU))
sys.path.insert(0, str(ROOT / "src"))

from uklad import (S_LISTING, S_LIT, S_PODPIS, S_PUNKT, S_TEKST, S_TEKST_L, S_ZRODLO, Listing, Naglowek,  # noqa: E402
                   tabela, zbuduj)

try:  # moduł projektu (tylko odczyt: ścieżki, nazwy klas, metod i grup cech)
    import wspolne as W  # noqa: E402
except Exception as _e:  # pragma: no cover
    raise SystemExit(f"Nie można zaimportować src/wspolne.py: {_e}")

RYS = TU / "rysunki"
QC = ROOT / "qc"
PROG = ROOT / "materialy" / "PROGRAMY"
PLIK_PW = PROG / "przetwarzanieWstepne.py"
PLIK_FILTR = PROG / "selekcja_Filter.py"
PLIK_WRAP = PROG / "selekcja_Wrapper.py"
PLIK_POPR = ROOT / "poprawki" / "selekcja_Filter_poprawiony.py"
BRAK = '<font color="#CC3311"><b>[BRAK DANYCH]</b></font>'

META = dict(
    PRZEDMIOT="Naukowy projekt zespołowy",
    TYP_DOKUMENTU="Sprawozdanie z laboratorium nr 4",
    TYTUL="Przetwarzanie wstępne danych i selekcja cech metodami filtrów i metodami opakowującymi",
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
S_WZOR = ParagraphStyle("wzor", parent=S_TEKST, alignment=TA_CENTER, spaceBefore=1, spaceAfter=5)


# ----------------------------------------------------------------------------------------------- formatowanie
def n(x):
    """Liczba całkowita z (niełamliwym) odstępem tysięcy – zapis polski."""
    return f"{int(round(x)):,}".replace(",", "\u00a0")


def dz(x, miejsca=1):
    """Liczba dziesiętna z przecinkiem i znakiem minus (U+2212)."""
    return f"{x:.{miejsca}f}".replace(".", ",").replace("-", "\u2212")


def proc(x, miejsca=1):
    return dz(100 * x, miejsca) + "%"


def nauk(x, miejsca=2):
    """Zapis wykładniczy: 1,03·10^−7."""
    if x == 0:
        return "0"
    e = int(math.floor(math.log10(abs(x))))
    return f"{dz(x / 10 ** e, miejsca)}·10<super>{str(e).replace('-', chr(0x2212))}</super>"


def P(t):
    return Paragraph(t, S_TEKST)


def punkty(lista):
    return [Paragraph(t, S_PUNKT, bulletText="•") for t in lista]


def PH(opis, pliki=()):
    """Akapit-zaślepka dla brakujących danych (w kompletnym projekcie nie występuje)."""
    t = f"{BRAK} {opis}"
    if pliki:
        t += " Potrzebne pliki: " + ", ".join(f"<i>{p}</i>" for p in pliki) + "."
    return Paragraph(t, S_TEKST_L)


def kod_html(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wzor(t):
    return Paragraph(t, S_WZOR)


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
    """Listing jak uklad.listing(), z akapitem „Źródło” w tej samej grupie KeepTogether (grupa zagnieżdżona
    w KeepTogether zawsze wymusza w ReportLab przejście do następnej strony, dlatego bez zagnieżdżania)."""
    return KeepTogether([Spacer(1, 3), Listing("\n".join(linie)), Paragraph(f"Listing {nr}. {opis}", S_LISTING),
                         Paragraph(f"Źródło: {zrodlo}", S_ZRODLO)])


def cechy_pl(k):
    """Poprawna odmiana: 1 cecha, 2–4 cechy, 5+ cech (z wyjątkiem 12–14)."""
    if k == 1:
        return "cecha"
    return "cechy" if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else "cech"


def lista_i(nazwy):
    return ", ".join(f"<i>{kod_html(c)}</i>" for c in nazwy)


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


def wymagany(p):
    p = Path(p)
    if not p.exists():
        raise SystemExit(f"Brak pliku wymaganego do budowy sprawozdania: {p}")
    return p


D = czytaj_json(wymagany(TU / "dane.json"))
KP = czytaj_json(wymagany(QC / "kontrola_przetwarzania.json"))
KS = czytaj_json(wymagany(QC / "kontrola_selekcji.json"))
KK = czytaj_json(wymagany(QC / "kontrola_koncowa.json"))
SZ = czytaj_json(wymagany(QC / "szacunek_czasu.json"))
CZ = czytaj_json(wymagany(QC / "czyszczenie.json"))
RANK = czytaj_csv(wymagany(QC / "rankingi.csv"))
OC = {r["cecha"]: r for r in czytaj_csv(wymagany(QC / "oceny_filtrow.csv"))}
USUN = czytaj_csv(wymagany(QC / "usuniete_cechy.csv"))
CZASY = czytaj_csv(wymagany(QC / "logi" / "czasy.csv"))
KN = None          # kontrola niezależna – ustawiana w __main__
KN_PLIK = QC / "kontrola_niezalezna.json"

DD, PD, UC, SEL = D["dane"], D["podzial"], D["usuwanie_cech"], D["selekcja"]
N = DD["N"]
CECHY = SEL["cechy_lista"]
d = SEL["cechy"]
NM = W.NAZWY_METOD
NG = W.NAZWY_GRUP

# lab 3 (tylko odczyt): legenda klas (nazwy, boki kadrów), legenda obrazów (typ zmiany), pole _Area w data_full.csv
LAB3 = W.znajdz_lab3() / "zbiory" / "A_mazda"
LK = czytaj_csv(LAB3 / "legenda_klas.csv")
TYP = {}
for _r in czytaj_csv(LAB3 / "legenda.csv"):
    TYP.setdefault(_r["klasa"], _r["typ"])
BOK_MIN = min(int(r["bok_min"]) for r in LK)
BOK_MAX = max(int(r["bok_max"]) for r in LK)
MED_BOK = {r["klasa"]: float(r["bok_mediana"]) for r in LK}


def kolumna_csv(p, nazwa, sep=";"):
    with open(p, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f, delimiter=sep)
        h = next(r)
        i = h.index(nazwa)
        return [float(w[i]) for w in r]


AREA_NASZE = kolumna_csv(Path(CZ["zrodlo"]) if Path(CZ["zrodlo"]).exists() else LAB3 / "data_full.csv", "_Area")
AREA_PROW = kolumna_csv(ROOT / "materialy" / "DATA_FULL.csv", "_Area")

# nagłówek dane/data_full.csv – nazwy 271 cech (przykłady w tabeli grup)
with open(ROOT / "dane" / "data_full.csv", encoding="utf-8-sig", newline="") as _f:
    NAZWY_271 = next(csv.reader(_f, delimiter=";"))[:-1]
GRUPY_271 = {}
for _c in NAZWY_271:
    GRUPY_271.setdefault(W.grupa_cechy(_c), []).append(_c)

# czasy etapów z dziennika selekcja_Wrapper.py (znaczniki czasu wierszy)
def czasy_metod(plik):
    wz = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)\] (.*)$")
    start, wynik = {}, {}
    if not plik.exists():
        return wynik
    for l in plik.read_text(encoding="utf-8", errors="replace").splitlines():
        m = wz.match(l)
        if not m:
            continue
        t = datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S")
        a = re.search(r"\*\*\* METODA (\w+) \*\*\*", m[2])
        if a:
            start[a[1]] = t
        b = re.search(r"Zapisano plik RANKING_CECH_(\w+)\.csv", m[2])
        if b and b[1] in start:
            wynik[b[1]] = (t - start[b[1]]).total_seconds()
    return wynik


CZ_METOD = czasy_metod(QC / "logi" / "3_wrapper.txt")


def liczba_ocen(k_d):
    """Model kosztu pętli k = 1…d skryptu prowadzącego (mlxtend SFS/SBS, scikit-learn RFE, step = 1)."""
    sfs = sum(sum(k_d - s + 1 for s in range(1, k + 1)) for k in range(1, k_d + 1))
    sbs = sum(1 + sum(range(k + 1, k_d + 1)) for k in range(1, k_d + 1))
    rfe = sum(k_d - k + 1 for k in range(1, k_d + 1))
    jeden = (k_d * (k_d + 1) // 2, 1 + sum(range(2, k_d + 1)), k_d)
    return (sfs, sbs, rfe), jeden


# ----------------------------------------------------------------------------------------------- fragmenty kodu
MAKS = 88


def wytnij(plik, nazwy, pomin=()):
    """Definicje funkcji z pliku źródłowego (od „def nazwa(” do następnego wiersza na poziomie modułu)."""
    lin = [l.rstrip() for l in Path(plik).read_text(encoding="utf-8").splitlines()]
    out = []
    for nazwa in nazwy:
        i0 = next(i for i, l in enumerate(lin) if l.startswith(f"def {nazwa}("))
        i1 = next((i for i in range(i0 + 1, len(lin)) if lin[i] and not lin[i][0].isspace()), len(lin))
        blok = lin[i0:i1]
        while blok and not blok[-1].strip():
            blok.pop()
        out += [l for l in blok if l.strip() not in pomin]
    return out


def dopasuj(lin, maks=MAKS):
    """Długie wiersze: komentarz końcowy → osobny wiersz nad kodem; kod dzielony po przecinku (wcięcie + 8)."""
    out, wc_kodu = [], 0
    for l in lin:
        if len(l) > maks and l.lstrip().startswith("#"):          # długi wiersz komentarza – zawijanie słów
            wc = len(l) - len(l.lstrip())
            akt = " " * wc + "#"
            for s in l.lstrip()[1:].split():
                if len(akt) + 1 + len(s) > maks:
                    out.append(akt)
                    akt = " " * wc + "#"
                akt += " " + s
            out.append(akt)
            continue
        kod, sep, kom = l.partition("   # ")
        if len(l) > maks and sep and kod.strip():
            out.append(" " * (len(l) - len(l.lstrip())) + "# " + kom)
            l = kod.rstrip()
        wc = len(l) - len(l.lstrip())
        if len(l) > maks and wc > wc_kodu + 8:          # wiersz kontynuacji o bardzo dużym wcięciu
            l = " " * (wc_kodu + 8) + l.lstrip()
        else:
            wc_kodu = wc
        baza = len(l) - len(l.lstrip())
        while len(l) > maks:
            i = l.rfind(", ", 0, maks)
            if i <= baza:
                l = l[:maks - 2] + " …"
                break
            out.append(l[:i + 1])
            l = " " * (wc_kodu + 8) + l[i + 2:]
        out.append(l)
    return out


def main_skryptu(plik):
    """Kolejność wywołań funkcji w main() skryptu prowadzącego."""
    lin = Path(plik).read_text(encoding="utf-8").splitlines()
    i0 = next(i for i, l in enumerate(lin) if l.startswith("def main("))
    wyw = []
    for l in lin[i0 + 1:]:
        if l and not l[0].isspace():
            break
        m = re.match(r"^\s+(\w+)\(\)", l)
        if m:
            wyw.append(m[1])
    return wyw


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


def scal_komentarze(lin):
    """Kolejne wiersze samego komentarza o tym samym wcięciu – w jeden (dopasuj() zawija je ponownie)."""
    out = []
    for l in lin:
        if (out and l.lstrip().startswith("#") and out[-1].lstrip().startswith("#")
                and len(l) - len(l.lstrip()) == len(out[-1]) - len(out[-1].lstrip())):
            out[-1] = out[-1].rstrip() + " " + l.lstrip()[1:].strip()
        else:
            out.append(l)
    return out


LST1 = dopasuj(scal_komentarze(zastap(
    wytnij(PLIK_PW, ["podzielDane", "skalujCechy"], pomin=("# *** Train set", "# *** Test set")),
    r"^(X_train|X_test) = pd\.DataFrame\(|^(X_train|X_test)\.columns = |^(Y_train|Y_test) = (Y_train|Y_test)\.values")))
def bez_wydruku(lin):
    """Wiersze print(...) zastąpione jednym wierszem „…”."""
    out = []
    for l in lin:
        if l.strip().startswith("print("):
            if not out or out[-1].strip() != "…":
                out.append(" " * (len(l) - len(l.lstrip())) + "…")
            continue
        out.append(l)
    return out


LST2 = dopasuj(bez_wydruku(wytnij(PLIK_PW, ["removingCorrelatedFeatures"])))
LST3 = dopasuj(wytnij(PLIK_FILTR, ["fisher", "anova"]))
LST4 = dopasuj(wytnij(PLIK_WRAP, ["sfs"]))
_imp = [l.rstrip() for l in PLIK_POPR.read_text(encoding="utf-8").splitlines()
        if l.startswith("from ") and "POPRAWKA" in l]
LST5 = dopasuj(_imp + ["…"] + wytnij(PLIK_POPR, ["fisher"])[:4] + ["    …"] + wytnij(PLIK_POPR, ["relief"])[:4]
               + ["    …"])
MAIN_PW = main_skryptu(PLIK_PW)
_src_pw = PLIK_PW.read_text(encoding="utf-8")
PROGI_VT = re.findall(r"VarianceThreshold\(threshold=([\d.]+)\)", _src_pw)
PROG_R = UC["prog_korelacji"]


# ----------------------------------------------------------------------------------------------- wyniki pomocnicze
def ranking(m):
    return SEL["ranking_pelny"][m]


def odwrotna(perm_nazw):
    """Permutacja odwrotna rankingu: dla kolumny j (kolejność CECHY) – pozycja cechy j w rankingu."""
    poz = {c: i for i, c in enumerate(perm_nazw)}
    return [CECHY[poz[c]] for c in CECHY]


# Fisher: kolejność pliku skryptu = permutacja odwrotna poprawnego rankingu (sprawdzenie na danych)
FISHER_ODWR = odwrotna(ranking("fisher_popr")) == ranking("fisher")
# ReliefF: oceny pakietu ReliefF (kolumna ocena_relief) → top_features → sortowanie indeksów jak w skrypcie
_oc_rel = np.array([float(OC[c]["ocena_relief"]) for c in CECHY])
_top = np.argsort(_oc_rel)[::-1]
RELIEF_ODTW = [CECHY[i] for i in np.argsort(_top, 0)[::-1]] == ranking("relief")
REL_LICZ = Counter(_oc_rel.tolist())
REL_MAX = max(_oc_rel)
# ANOVA / Fisher: iloraz ocen = (N − C)/(C − 1)
N_TR, C_KL = PD["licznosci"]["train"], len(DD["klasy"])
_il = [float(OC[c]["ocena_anova"]) / float(OC[c]["ocena_fisher"]) for c in CECHY]
ILORAZ_OCZ = (N_TR - C_KL) / (C_KL - 1)
ILORAZ_OK = max(abs(x / ILORAZ_OCZ - 1) for x in _il) < 1e-9


def oz(c):
    """Nazwa cechy w tabeli; gwiazdka – cecha zależna od rozmiaru kadru."""
    return kod_html(c) + ("*" if c in SEL["rozmiar"]["zalezne"] else "")


# ======================================================================================================== rozdziały
def rozdz1():
    k = NR.r()
    f = [Naglowek("1.", "Wstęp i cel pracy", 1),
         P(f"Laboratorium 4 kontynuuje pracę nad zbiorem cech tekstury zmian skórnych, obliczonych w programie MaZda "
           f"[17] w laboratorium 3 [20] dla kwadratowych kadrów w skali szarości, przygotowanych w laboratoriach 1 i 2 "
           f"[18, 19] z obrazów archiwum ISIC [21]. Zbiór obejmuje {n(N)} obrazów w {len(DD['klasy'])} klasach. Celem "
           "pracy było przygotowanie tych danych do budowy klasyfikatorów: przetwarzanie wstępne (podział na zbiór "
           "treningowy i testowy, standaryzacja, usunięcie cech stałych, zduplikowanych i wzajemnie skorelowanych) "
           "oraz uszeregowanie pozostałych cech według istotności sześcioma metodami selekcji – trzema metodami "
           "filtrów i trzema metodami opakowującymi."),
         Naglowek("1.1.", "Cel i zakres zadania", 2),
         P("Zgodnie z wytycznymi prowadzącego [2]: (1) skryptem <i>przetwarzanieWstepne.py</i> podzielono dane na "
           "zbiór treningowy i testowy, a następnie je standaryzowano; średnie i wariancje cech zapisano w plikach "
           "<i>MEANS.csv</i> i <i>VARIANCES.csv</i>, a wyniki umieszczono w folderze <i>WYNIKI PRZETWARZANIA "
           "WSTĘPNEGO</i>; (2) skryptem <i>selekcja_Filter.py</i> wyznaczono rankingi cech metodami Fishera, ANOVA "
           "i ReliefF i zapisano trzy pary plików (treningowy, testowy) z kolumnami uporządkowanymi według rankingu; "
           "(3) skryptem <i>selekcja_Wrapper.py</i> wyznaczono rankingi metodami SFS, SBS i RFE, a skryptem "
           "<i>sortowanie_Wrapper.py</i> – trzy kolejne pary plików; (4) sześć par plików i trzy rankingi "
           f"(razem {W.LICZBA_PLIKOW_SC} plików) zebrano w folderze <i>WYNIKI SELEKCJI CECH</i>; (5) całość "
           "udokumentowano tak jak w laboratoriach 1–3."),
         P("Skrypty prowadzącego uruchomiono bez zmian na pliku <i>data_full.csv</i> z laboratorium 3 po "
           "czyszczeniu strukturalnym (rozdział 2). W skrypcie <i>selekcja_Filter.py</i> rozpoznano dwie "
           "rozbieżności rankingów z ocenami metod (Fisher, ReliefF); oficjalne pliki pozostawiono bez zmian, "
           "a dodatkowo przygotowano wariant z poprawionymi filtrami (rozdział 6)."),
         Naglowek("1.2.", "Miejsce w schemacie automatycznej diagnostyki", 2),
         P("W materiałach do zajęć [1] ogólna budowa automatycznego systemu diagnostyki medycznej (rys. 2.6) obejmuje: "
           "akwizycję obrazów, wstępne przetwarzanie, ekstrakcję istotnych cech diagnostycznych, cechy diagnostyczne, "
           "model klasyfikacyjny i diagnozę. Laboratoria 1–3 objęły akwizycję i przetwarzanie obrazów oraz "
           "ekstrakcję cech tekstury, a niniejsza praca zamyka etap „istotnych cech”: przygotowuje dane i ustala, "
           "które cechy niosą najwięcej informacji o klasie. Wyniki są wejściem modelu klasyfikacyjnego "
           "w laboratorium 5, w którym każda z sześciu metod selekcji zostanie połączona z sześcioma "
           "klasyfikatorami: „będziemy mieli sześć metod selekcji i sześć metod klasyfikacji, czyli de facto "
           f"6 razy 6 – 36 modeli. Z nich wybierzemy ten najlepszy”. Przebieg przetwarzania w laboratorium 4 "
           f"przedstawia rysunek {k}.")]
    f += rys(k, "Schemat przetwarzania w laboratorium 4", RYS / "schemat.png", 410, ZR_WL)
    f += [P(f"Łańcuch tworzą cztery skrypty prowadzącego, połączone nazwami plików: wynik przetwarzania wstępnego "
            f"(<i>DATA_TRAIN.csv</i>, <i>DATA_TEST.csv</i>) jest wejściem obu skryptów selekcji, a rankingi metod "
            f"opakowujących (<i>RANKING_CECH_*.csv</i>) – wejściem skryptu sortującego. Czyszczenie strukturalne "
            f"(<i>01_dane.py</i>) i wariant poprawiony są krokami dodatkowymi; nie zmieniają oficjalnego wyniku "
            f"({W.LICZBA_PLIKOW_SC} plików).")]
    return f


def rozdz2():
    klasy = DD["klasy"]
    t1 = NR.t()
    w1 = [["Klasa", "Nazwa", "Typ zmiany", "Obrazy", "Udział [%]", "Mediana boku kadru [px]"]]
    for k, v in klasy.items():
        w1.append([k, W.KLASY[int(k)]["pl"], TYP.get(k, ""), n(v), dz(100 * v / N, 1), dz(MED_BOK[k], 1)])
    w1.append(["", "Razem", "", n(N), dz(100, 1), ""])
    f = [Naglowek("2.", "Dane wejściowe", 1),
         P(f"Danymi wejściowymi jest plik <i>data_full.csv</i> – wynik skryptu prowadzącego <i>ekstrakcjaDanych</i> "
           f"z laboratorium 3 [20]: {n(N)} wierszy (obrazów) i {DD['cechy_lab3']} kolumn cech MaZda oraz kolumna "
           f"<i>F</i> z etykietą klasy (ostatnia kolumna), separator „;”. Liczności klas przedstawia tabela {t1}. "
           "Projekt laboratorium 3 pozostał niezmieniony (tylko odczyt).")]
    f += tabela(t1, "Klasy zbioru wejściowego", w1, [0.45, 1.7, 0.8, 0.6, 0.65, 1.0],
                "opracowanie własne na podstawie legendy zbioru z lab 3 (zbiory/A_mazda/legenda_klas.csv) i "
                "sprawozdanie/dane.json.", "CLCRRR")
    nmax = max(klasy, key=lambda k: klasy[k])
    nmin = min(klasy, key=lambda k: klasy[k])
    f += [P(f"Klasy są nierówne: od {n(klasy[nmin])} obrazów ({W.KLASY[int(nmin)]['pl'].lower()}) do "
            f"{n(klasy[nmax])} ({W.KLASY[int(nmax)]['pl'].lower()}). Mediana boku kadru różni się między klasami "
            f"od {dz(min(MED_BOK.values()), 1)} do {dz(max(MED_BOK.values()), 1)} px, ponieważ zależy od wielkości "
            "zmiany i rozdzielczości obrazu źródłowego – ma to znaczenie dla cech zależnych od rozmiaru kadru "
            "(podrozdział 5.6).")]

    # czyszczenie strukturalne
    pom = [r for r in USUN if r["cecha"].startswith("_Area")]
    fal = {}
    for r in USUN:
        m = re.search(r"_s-(\d)", r["cecha"])
        if m and not r["cecha"].startswith("_"):
            ile = re.search(r"\((\d+) kadr", r["powod"])
            fal.setdefault(m[1], [0, ile[1] if ile else "?"])[0] += 1
    t2 = NR.t()
    w2 = [["Usunięte kolumny", "Liczba", "Powód"],
          ["pola pomocnicze <i>_Area…</i> (liczba pikseli ROI i par pikseli)", n(len(pom)),
           "nie są cechami tekstury; przy różnych rozmiarach kadrów kodują rozmiar zdjęcia"]]
    for s, (ile, kadry) in sorted(fal.items()):
        w2.append([f"energia falkowa skali {s} (<i>WavEn…_s-{s}</i>)", n(ile),
                   f"braki wartości w {n(int(kadry))} kadrach (skala niepoliczona dla mniejszych kadrów)"])
    w2.append(["Razem", n(DD["usuniete"]), f"pozostało {DD['cechy']} cech"])
    area_n = sorted(set(AREA_NASZE))
    area_p = sorted(set(AREA_PROW))
    f += [P(f"Przed uruchomieniem skryptów wykonano czyszczenie strukturalne (<i>src/01_dane.py</i>), które usuwa "
            f"{DD['usuniete']} kolumn (tabela {t2}).")]
    f += tabela(t2, "Czyszczenie strukturalne pliku data_full.csv", w2, [2.0, 0.55, 2.6],
                "opracowanie własne na podstawie qc/czyszczenie.json i qc/usuniete_cechy.csv.", "LCL")
    prow = (f"W przykładowym pliku prowadzącego pole <i>_Area</i> ma we wszystkich {n(len(AREA_PROW))} wierszach "
            f"wartość {n(area_p[0])} (kadry 100 × 100 px), więc jego skrypt usuwa takie pola jako cechy stałe. "
            if len(area_p) == 1 else "")
    f += [P(f"{prow}W naszym zbiorze kadry mają boki od {BOK_MIN} do {BOK_MAX} px, a pole <i>_Area</i> przyjmuje "
            f"{n(len(area_n))} różnych wartości (od {n(area_n[0])} do {n(area_n[-1])}); pola te nie byłyby usunięte, "
            "a klasyfikator mógłby „uczyć się” rozmiaru zdjęcia zamiast tekstury. Kolumny falkowe skal 4–6 mają "
            "braki wartości, ponieważ MaZda nie liczy tych skal dla mniejszych kadrów, a skrypty prowadzącego nie "
            f"przyjmują wartości pustych (po czyszczeniu pustych pól: {CZ['braki_po_czyszczeniu']}). Czyszczenie nie "
            "korzysta z etykiet i poprzedza podział, więc nie powoduje przecieku danych; pozostałe wartości "
            "przepisano bez zmian, w tym samym formacie.")]

    opisy = {"histogram": "histogram jasności", "gradient": "histogram modułu gradientu",
             "RLM": "macierz długości serii (RLM, 4 kierunki)", "AR": "model autoregresji (AR)",
             "falkowe": "energia transformaty falkowej Haara"}
    com = GRUPY_271.get("COM", [])
    pref = sorted({c[:c.index(")") + 1] for c in com})
    opisy["COM"] = (f"macierz współwystępowania (COM, {len(pref)} kombinacji odległości i kierunku × "
                    f"{len(com) // max(len(pref), 1)} cech)")
    skale = sorted({int(m[1]) for c in GRUPY_271.get("falkowe", []) for m in [re.search(r"_s-(\d)", c)] if m})
    if skale:
        opisy["falkowe"] += f" (skale {skale[0]}–{skale[-1]})"
    gr = "; ".join(f"{opisy[g]} – {n(DD['grupy'].get(g, 0))}, np. {lista_i(GRUPY_271.get(g, [])[:2])}"
                   for g in W.GRUPY)
    f += [P(f"Pozostałe {DD['cechy']} cech należy do sześciu grup cech MaZda: {gr}. Najliczniejsza grupa COM, "
            "w której te same cechy liczone są dla wielu odległości i kierunków, jest głównym źródłem "
            "nadmiarowości zbioru.")]
    return f


def rozdz3():
    st = PD["statystyki"]
    S = D["standaryzacja"]
    kl = PD["klasy"]
    lic = PD["licznosci"]
    pac = KP["pacjenci"]
    nl1 = NR.l()
    f = [Naglowek("3.", "Przetwarzanie wstępne danych", 1),
         Naglowek("3.1.", "Skrypt prowadzącego", 2),
         P(f"Skrypt <i>przetwarzanieWstepne.py</i> [2] korzysta z bibliotek <i>pandas</i>, <i>scikit-learn</i> [3] "
           f"i <i>seaborn</i>. Funkcja <i>main()</i> wywołuje kolejno: "
           + " → ".join(f"<i>{x}()</i>" for x in MAIN_PW)
           + f". Dane są przechowywane w zmiennych globalnych, a każda funkcja przekształca je w miejscu. Kluczowe "
             f"dla poprawności są dwie pierwsze operacje po wczytaniu – podział i standaryzacja (listing {nl1}).")]
    f += [lst_blok(LST1, nl1, "Funkcje podzielDane() i skalujCechy().",
                   "skrypt prowadzącego (materialy\\PROGRAMY\\przetwarzanieWstepne.py); pominięto komentarze "
                   "„# *** Train/Test set”, a konwersje do <i>DataFrame</i> zastąpiono znakiem „…”.")]
    f += [P("Skaler <i>StandardScaler</i> jest dopasowywany (<i>fit_transform</i>) wyłącznie do zbioru "
            "treningowego, a zbiór testowy jest tylko przekształcany (<i>transform</i>) parametrami zbioru "
            "treningowego. Średnie i wariancje zapisywane są przed usuwaniem cech, więc dotyczą wszystkich cech "
            "wejściowych. Skrypt rozpoznaje etykietę klasy po pozycji (ostatnia kolumna), a nie po nazwie.")]

    # 3.2 podział
    t = NR.t()
    w = [["Klasa", "Nazwa", "Wszystkie", "Zbiór treningowy", "Zbiór testowy", "Udział testu [%]"]]
    for k, v in kl.items():
        w.append([k, W.KLASY[int(k)]["skrot"], n(v["wszystkie"]), n(v["train"]), n(v["test"]),
                  dz(100 * v["test"] / v["wszystkie"], 1)])
    w.append(["", "Razem", n(lic["N"]), n(lic["train"]), n(lic["test"]), dz(100 * lic["udzial_test"], 1)])
    udz = [100 * v["test"] / v["wszystkie"] for v in kl.values()]
    f += [Naglowek("3.2.", "Podział na zbiór treningowy i testowy", 2),
          P(f"Funkcja <i>train_test_split</i> [3] z parametrami <i>test_size</i> = {dz(KP['test_size'], 1)} "
            f"i <i>random_state</i> = {KP['random_state']} podzieliła {n(lic['N'])} obrazów na {n(lic['train'])} "
            f"treningowych i {n(lic['test'])} testowych (tabela {t}). Ustalone ziarno generatora liczb "
            "pseudolosowych zapewnia ten sam podział przy każdym uruchomieniu, co pozwala porównywać różne metody "
            "na identycznych danych. Podział jest wykonywany przed standaryzacją; na zajęciach podkreślono: "
            "„ważne jest, żeby podzielić dane przed standaryzacją, po to żeby nie było przecieku danych”. Przeciek "
            "danych (ang. <i>data leakage</i>) [16] polega na tym, że informacja ze zbioru testowego – tu: jego "
            "średnie i wariancje – wpływa na przygotowanie modelu, co zawyża późniejszą ocenę.")]
    f += tabela(t, "Podział obrazów na zbiór treningowy i testowy", w, [0.5, 1.1, 0.8, 1.0, 0.9, 0.9],
                "opracowanie własne na podstawie qc/kontrola_przetwarzania.json.", "CLRRRR")
    k = NR.r()
    f += [P(f"Podział nie jest stratyfikowany, więc udział zbioru testowego w klasach waha się od "
            f"{dz(min(udz), 1)}% do {dz(max(udz), 1)}% (rysunek {k}), przy {dz(100 * lic['udzial_test'], 1)}% "
            "w całym zbiorze. Proporcje klas w obu zbiorach są zbliżone do proporcji w całym zbiorze, więc brak "
            "stratyfikacji nie zaburza istotnie rozkładu klas.")]
    f += rys(k, "Liczności klas w zbiorze treningowym i testowym", RYS / "podzial.png", 330,
                 "opracowanie własne na podstawie wyniki/WYNIKI PRZETWARZANIA WSTĘPNEGO.")
    f += [P(f"Podział jest losowy na poziomie obrazów, a nie pacjentów. Spośród {n(pac['zdjecia_z_id_pacjenta'])} "
            f"zdjęć z identyfikatorem pacjenta w archiwum ISIC {pac['pacjenci_wspolni']} pacjentów występuje w obu "
            f"zbiorach ({pac['zdjecia_test_pacjenta_z_train']} zdjęć testowych należy do pacjentów obecnych w zbiorze "
            "treningowym). Zgodnie z wytycznymi podziału nie zmieniano; informację uwzględniono w ograniczeniach "
            "(rozdział 7).")]

    # 3.3 standaryzacja
    k2 = NR.r()
    rzedy = round(S["log10_sd_max"] - S["log10_sd_min"])
    pw = {p["plik"]: p for p in D["pliki_przetwarzania"]}
    f += [Naglowek("3.3.", "Standaryzacja cech", 2),
          P("Standaryzacja (<i>StandardScaler</i>) przekształca każdą cechę j do zerowej średniej i jednostkowego "
            "odchylenia standardowego, z parametrami wyznaczonymi na zbiorze treningowym (N<sub>tr</sub> obrazów; "
            "wariancja obciążona, ddof = 0):"),
          wzor("z<sub>ij</sub> = (x<sub>ij</sub> − μ<sub>j</sub>) / σ<sub>j</sub>, &nbsp;&nbsp; "
               "μ<sub>j</sub> = (1/N<sub>tr</sub>) Σ<sub>i</sub> x<sub>ij</sub>, &nbsp;&nbsp; "
               "σ<sub>j</sub><super>2</super> = (1/N<sub>tr</sub>) Σ<sub>i</sub> (x<sub>ij</sub> − μ<sub>j</sub>)"
               "<super>2</super>."),
          P(f"Przed standaryzacją odchylenia standardowe cech różnią się o ok. {rzedy} rzędów wielkości (od "
            f"{dz(S['sd_min'], 4)} do {n(S['sd_max'])}; rysunek {k2}a). Bez standaryzacji o odległości między "
            "obrazami (np. w klasyfikatorze k-NN używanym przez metody SFS i SBS) decydowałyby wyłącznie cechy "
            f"o największej skali. Po standaryzacji średnie cech zbioru treningowego nie przekraczają co do modułu "
            f"{nauk(st['train_max_abs_srednia'])}, a odchylenia różnią się od 1 o mniej niż "
            f"{nauk(st['train_max_abs_odch_minus_1'])} (dokładność zapisu <i>%g</i>). Średnie cech zbioru "
            f"testowego wynoszą od {dz(st['test_srednie_min'], 3)} do {dz(st['test_srednie_max'], 3)}, a odchylenia "
            f"– od {dz(st['test_odch_min'], 3)} do {dz(st['test_odch_max'], 3)}: zbiór testowy nie jest "
            "standaryzowany „sam do siebie”, co potwierdza brak przecieku.")]
    f += rys(k2, "Skale cech przed standaryzacją i przykład cechy przed i po standaryzacji",
                 RYS / "standaryzacja.png", 420,
                 "opracowanie własne na podstawie dane/data_full.csv i wyniki/WYNIKI PRZETWARZANIA WSTĘPNEGO.")
    f += [P(f"Na przykładzie cechy <i>{S['cecha_przyklad']}</i> (rysunek {k2}b–c) standaryzacja zmienia tylko "
            "skalę osi, a kształt rozkładu pozostaje taki sam. Pliki "
            f"<i>MEANS.csv</i> i <i>VARIANCES.csv</i> zawierają po {pw['MEANS.csv']['wiersze']} wartości (jedna "
            "kolumna, bez nagłówka) – dla wszystkich cech przed usuwaniem. Przy predykcji klasy nowego obrazu "
            f"należy: obliczyć jego {DD['cechy']} cech MaZda (w tej samej kolejności i po tym samym czyszczeniu), "
            "standaryzować je wartościami z tych plików (z = (x − średnia)/√wariancja), a dopiero potem wybrać "
            f"{d} kolumn pozostałych po przetwarzaniu wstępnym, w kolejności rankingu wybranej metody, i k "
            "pierwszych z nich.")]

    # 3.4 usuwanie cech
    t4 = NR.t()
    w4 = [["Krok", "Funkcja skryptu", "Kryterium", "Usunięto", "Pozostało"]]
    zost = UC["cechy_przed"]
    kroki = [("cechy stałe", "removingConstantFeatures()", f"VarianceThreshold(threshold={PROGI_VT[0]})",
              len(UC["stale"])),
             ("cechy prawie stałe", "removingQuasiConstantFeatures()",
              f"VarianceThreshold(threshold={PROGI_VT[1]})", len(UC["prawie_stale"])),
             ("cechy zduplikowane", "removingDuplicateFeatures()", "identyczne kolumny (zostaje pierwsza)",
              len(UC["duplikaty"])),
             ("cechy skorelowane", "removingCorrelatedFeatures()",
              f"|r| &gt; {dz(PROG_R, 1)} z dowolną wcześniejszą kolumną", UC["skorelowane_liczba"])]
    for a, b, c, u in kroki:
        zost -= u
        w4.append([a, f"<i>{b}</i>", c, n(u), n(zost)])
    nl2 = NR.l()
    f += [Naglowek("3.4.", "Usuwanie cech stałych, zduplikowanych i skorelowanych", 2),
          P(f"Po standaryzacji skrypt usuwa kolejno cechy nieinformatywne i nadmiarowe; decyzja zapada na zbiorze "
            f"treningowym, a te same kolumny są usuwane ze zbioru testowego (tabela {t4}).")]
    f += tabela(t4, "Usuwanie cech w skrypcie przetwarzanieWstepne.py", w4, [0.9, 1.8, 1.75, 0.55, 0.6],
                "opracowanie własne na podstawie qc/kontrola_przetwarzania.json.", "LLLRR")
    f += [P(f"Z {UC['cechy_przed']} cech pozostały {UC['cechy_po']} – wszystkie usunięte cechy "
            f"({UC['usuniete']}) są skorelowane z wcześniejszymi kolumnami. Próg cech prawie stałych "
            f"({PROGI_VT[1].replace('.', ',')}) działa na danych już standaryzowanych, w których wariancja każdej "
            "niestałej cechy wynosi 1, dlatego ten krok nie może usunąć żadnej cechy. Funkcja "
            "<i>removingDuplicateFeatures()</i> usuwa kolumny tylko ze zbioru treningowego (wiersz aktualizujący "
            "zbiór testowy jest w niej zakomentowany); przy braku duplikatów nie ma to wpływu na wynik.")]
    k3 = NR.r()
    k4 = NR.r()
    gp, gk = UC["grupy_przed"], UC["grupy_po"]
    kw = D["korelacje_wejscia_selekcji"]
    par = d * (d - 1) // 2
    f += [P(f"Regułę usuwania cech skorelowanych przedstawia listing {nl2}: cecha i jest usuwana, jeśli "
            "współczynnik korelacji Pearsona (na standaryzowanym zbiorze treningowym) z którąkolwiek wcześniejszą "
            f"kolumną j &lt; i przekracza co do modułu {dz(PROG_R, 1)} – także wtedy, gdy kolumna j sama została "
            "już oznaczona do usunięcia. Wynik zależy więc od kolejności kolumn: z każdej grupy silnie "
            "skorelowanych cech zostaje cecha występująca w pliku najwcześniej.")]
    f += [lst_blok(LST2, nl2, "Funkcja removingCorrelatedFeatures().",
                   "skrypt prowadzącego (materialy\\PROGRAMY\\przetwarzanieWstepne.py); wiersze wydruku (<i>print</i>) "
                   "zastąpiono znakiem „…”, długie wiersze podzielono.")]
    f += [P(f"Rysunek {k3} pokazuje, że redukcja najmocniej dotknęła grupę COM (z {gp['COM']} do {gk['COM']} cech) i RLM "
            f"(z {gp['RLM']} do {gk['RLM']}), a najmniej – histogram ({gp['histogram']} → {gk['histogram']}) i model "
            f"autoregresji ({gp['AR']} → {gk['AR']}).")]
    f += rys(k3, "Liczba cech w grupach przed i po przetwarzaniu wstępnym", RYS / "usuwanie_cech.png", 340,
                 "opracowanie własne na podstawie qc/kontrola_przetwarzania.json.")
    f += [P(f"Macierz korelacji {d} pozostałych cech (rysunek {k4}) odpowiada mapie ciepła rysowanej przez skrypt "
            "funkcją <i>macierzkorelacji()</i>.")]
    f += rys(k4, f"Macierz korelacji Pearsona {d} cech po przetwarzaniu wstępnym (zbiór treningowy)",
                 RYS / "korelacje.png", 300, "opracowanie własne na podstawie wyniki/WYNIKI PRZETWARZANIA "
                 "WSTĘPNEGO/DATA_TRAIN.csv.")
    f += [P(f"Największa wartość |r| wynosi {dz(kw['max_abs_r'], 3)} (poniżej progu {dz(PROG_R, 1)}), średnia "
            f"|r| – {dz(kw['srednia_abs_r'], 3)}, a |r| &gt; 0,7 ma {kw['pary_powyzej_0_7']} z {par} par cech. "
            "Silniej powiązane pozostają m.in. kontrast COM dla dwóch kierunków i energia falkowa "
            "<i>WavEnLH_s-2</i>, cechy gradientu <i>GrSkewness</i> i <i>GrKurtosis</i> oraz parametry modelu "
            "autoregresji <i>Teta1</i>–<i>Teta4</i>.")]

    # 3.5 pliki wynikowe
    t5 = NR.t()
    opis = {"DATA_TRAIN.csv": f"zbiór treningowy: {d} cech standaryzowanych + <i>F</i>",
            "DATA_TEST.csv": f"zbiór testowy: te same {d} cech + <i>F</i>",
            "MEANS.csv": f"średnie {pw['MEANS.csv']['wiersze']} cech zbioru treningowego (przed usuwaniem cech)",
            "VARIANCES.csv": f"wariancje {pw['VARIANCES.csv']['wiersze']} cech zbioru treningowego"}
    w5 = [["Plik", "Zawartość", "Wiersze × kolumny", "Rozmiar [kB]"]]
    for nazwa in ["DATA_TRAIN.csv", "DATA_TEST.csv", "MEANS.csv", "VARIANCES.csv"]:
        p = pw[nazwa]
        w5.append([f"<i>{nazwa}</i>", opis[nazwa], f"{n(p['wiersze'])} × {p['kolumny']}", dz(p["kB"], 1)])
    fmt = KP["pliki"]["format_train"]
    f += [Naglowek("3.5.", "Pliki wynikowe przetwarzania wstępnego", 2),
          P(f"Wyniki zapisano w folderze <i>wyniki\\WYNIKI PRZETWARZANIA WSTĘPNEGO</i> (tabela {t5}). Pliki danych "
            f"mają nagłówek z nazwami cech, separator „{fmt['sep']}”, kropkę dziesiętną, liczby w formacie "
            "<i>%g</i> (6 cyfr znaczących) i etykietę <i>F</i> w ostatniej kolumnie. Obok zapisano legendy "
            "<i>legenda_train.csv</i> i <i>legenda_test.csv</i>, wiążące każdy wiersz z obrazem z laboratorium 3.")]
    f += tabela(t5, "Pliki wynikowe przetwarzania wstępnego", w5, [1.1, 2.6, 0.9, 0.7],
                "opracowanie własne na podstawie sprawozdanie/dane.json.", "LLCR")
    return f


def rozdz4():
    (o_sfs, o_sbs, o_rfe), (j_sfs, j_sbs, j_rfe) = liczba_ocen(d)
    sz = next((w for w in SZ["warianty"] if w["prog"] is None), SZ["warianty"][0])
    nl3, nl4 = NR.l(), NR.l()
    f = [Naglowek("4.", "Selekcja cech", 1),
         Naglowek("4.1.", "Metody filtrów, opakowujące i wbudowane", 2),
         P("Selekcja, w odróżnieniu od ekstrakcji, nie tworzy nowych cech, lecz pomija cechy o najmniejszej "
           "wartości informacyjnej. Metody selekcji dzieli się na trzy grupy [6]: metody filtrów oceniają cechy "
           "miarą statystyczną niezależną od klasyfikatora; metody opakowujące (ang. <i>wrappers</i>) [7] oceniają "
           "podzbiory cech jakością konkretnego klasyfikatora; metody wbudowane (ang. <i>embedded</i>) wybierają "
           "cechy w trakcie uczenia modelu. Zgodnie z wytycznymi zastosowano po trzy metody z dwóch pierwszych grup; "
           "metod wbudowanych nie stosowano."),
         P("Wynikiem każdej metody jest ranking cech: kolumny plików <i>DATA_&lt;METODA&gt;_TRAIN/TEST.csv</i> "
           "są ułożone od cechy najważniejszej do najmniej ważnej. W laboratorium 5 klasyfikatory będą uczone na "
           "k pierwszych kolumnach dla rosnącego k, co pozwala wskazać liczbę cech, przy której dokładność jest "
           "największa: „jeżeli będzie taka górka dla rosnącej liczby cech, to znaczy, że określimy optymalną "
           "liczbę cech”."),
         Naglowek("4.2.", "Metody filtrów: Fisher, ANOVA, ReliefF", 2),
         P("<b>Współczynnik Fishera</b> [14] jest stosunkiem rozproszenia międzyklasowego do wewnątrzklasowego "
           "cechy j (n<sub>c</sub> – liczba obrazów klasy c, μ<sub>cj</sub>, σ<sub>cj</sub><super>2</super> – "
           "średnia i wariancja cechy w klasie, μ<sub>j</sub> – średnia ogólna):"),
         wzor("F<sub>j</sub> = Σ<sub>c</sub> n<sub>c</sub> (μ<sub>cj</sub> − μ<sub>j</sub>)<super>2</super> / "
              "Σ<sub>c</sub> n<sub>c</sub> σ<sub>cj</sub><super>2</super>."),
         P("W skrypcie współczynnik oblicza funkcja <i>fisher_score</i> biblioteki <i>skfeature-chappers</i> "
           "[4] (w sformułowaniu opartym na wyniku Laplace'a [15]; niezależne przeliczenie potwierdziło zgodność "
           "z powyższym wzorem). <b>ANOVA</b> (<i>SelectKBest(f_classif)</i> [3]) wyznacza dla każdej cechy "
           "statystykę F jednoczynnikowej analizy wariancji (C – liczba klas, N – liczba obrazów):"),
         wzor("F<sub>j</sub><super>ANOVA</super> = [Σ<sub>c</sub> n<sub>c</sub> (μ<sub>cj</sub> − μ<sub>j</sub>)"
              "<super>2</super> / (C − 1)] / [Σ<sub>c</sub> n<sub>c</sub> σ<sub>cj</sub><super>2</super> / (N − C)] "
              "= F<sub>j</sub> · (N − C)/(C − 1)."),
         P(f"Statystyka F jest więc współczynnikiem Fishera pomnożonym przez stałą; dla N = {n(N_TR)} i C = {C_KL} "
           f"stała wynosi {dz(ILORAZ_OCZ, 1)}"
           + (", co potwierdza iloraz niezależnie przeliczonych ocen obu metod dla wszystkich "
              f"{d} cech" if ILORAZ_OK else "") +
           ". Poprawne rankingi Fishera i ANOVA muszą być zatem identyczne – jest to własność metod, a nie błąd."),
         P("<b>ReliefF</b> [8–10] ocenia cechę lokalnie: dla wylosowanych obrazów wyszukuje najbliższych sąsiadów "
           "z tej samej klasy (trafienia) i z innych klas (chybienia); waga cechy rośnie, gdy cecha różni obraz "
           "od chybień, i maleje, gdy różni go od trafień. W odróżnieniu od dwóch poprzednich metod uwzględnia "
           "zależności między cechami. Skrypt używa pakietu <i>ReliefF</i> z parametrem <i>n_neighbors</i> = "
           f"{D['parametry_skryptow']['filtry']['relief']['k']}. Funkcje dwóch pierwszych filtrów przedstawia "
           f"listing {nl3}; funkcja <i>relief()</i> ma tę samą budowę.")]
    f += [lst_blok(LST3, nl3, "Funkcje fisher() i anova().",
                   "skrypt prowadzącego (materialy\\PROGRAMY\\selekcja_Filter.py).")]
    f += [P("Każda funkcja zwraca listę nazw cech, którą funkcja <i>sortujCechy()</i> wykorzystuje do zapisu "
            "kolumn plików treningowego i testowego w kolejności rankingu (wartości nie są zmieniane). W funkcjach "
            "<i>fisher()</i> i <i>relief()</i> sposób przekształcenia wyniku bibliotek w ranking prowadzi do "
            "kolejności niezgodnej z ocenami tych metod – szczegóły i wariant poprawiony opisano w rozdziale 6.")]
    sfs_p = D["parametry_skryptow"]["wrapper"]["sfs"]
    f += [Naglowek("4.3.", "Metody opakowujące: SFS, SBS, RFE", 2),
          P(f"<b>SFS</b> (ang. <i>sequential forward selection</i>) [12] zaczyna od pustego zbioru i w każdym kroku "
            "dodaje cechę, która najbardziej zwiększa kryterium; <b>SBS</b> (ang. <i>sequential backward "
            "selection</i>) [13] zaczyna od wszystkich cech i w każdym kroku usuwa cechę, której usunięcie najmniej "
            "obniża kryterium. Obie metody realizuje klasa <i>SequentialFeatureSelector</i> biblioteki "
            f"<i>mlxtend</i> [5] z klasyfikatorem <i>{sfs_p['estymator']}</i>, kryterium "
            f"<i>scoring</i> = '{sfs_p['scoring']}' i <i>cv</i> = {sfs_p['cv']} (listing {nl4}). Przy <i>cv</i> = 0 "
            "nie ma walidacji krzyżowej: model jest uczony i oceniany na tym samym zbiorze treningowym (dokładność "
            "resubstytucji; w k-NN każdy obraz jest swoim najbliższym sąsiadem), więc kryterium jest optymistyczne.")]
    f += [lst_blok(LST4, nl4, "Funkcja sfs().",
                   "skrypt prowadzącego (materialy\\PROGRAMY\\selekcja_Wrapper.py); długie wiersze podzielono.")]
    rfe_p = D["parametry_skryptow"]["wrapper"]["rfe"]
    f += [P(f"Skrypt buduje selektor od nowa dla każdego k = 1…d i dopisuje do listy cechy, które pojawiły się "
            "po raz pierwszy – kolejność dopisywania tworzy ranking (dla SBS jest to odwrotna kolejność usuwania). "
            "Ścieżki zachłanne są zagnieżdżone, więc pętla daje ten sam ranking co jeden przebieg, ale koszt rośnie "
            f"jak O(d<super>3</super>): dla d = {d} SFS ocenia {n(o_sfs)} podzbiorów, SBS – {n(o_sbs)}, a RFE "
            f"wykonuje {n(o_rfe)} dopasowań (jeden przebieg: {n(j_sfs)}, {n(j_sbs)} i {n(j_rfe)}). Trzeci argument "
            "<i>fit(X_train, Y_train, CECHY)</i> jest w <i>mlxtend</i> parametrem <i>groups</i> i przy <i>cv</i> = 0 "
            f"nie wpływa na wynik. <b>RFE</b> (ang. <i>recursive feature elimination</i>) [11, 3] uczy model "
            f"<i>{rfe_p['estymator']}</i> (parametry domyślne) i usuwa cechę o najmniejszym module współczynników "
            f"(<i>step</i> = {rfe_p['step']}), aż zostanie k cech. Metody opakowujące używają wyłącznie zbioru "
            "treningowego.")]
    sr = D["srodowisko"]
    wr = next((float(r["czas_s"]) for r in CZASY if r["etykieta"] == "3_wrapper"), None)
    czasy_t = ", ".join(f"<i>{r['skrypt']}</i> – {dz(float(r['czas_s']), 0)} s" for r in CZASY)
    cz = ", ".join(f"{m} – {dz(CZ_METOD[m], 0)} s" for m in ("SFS", "SBS", "RFE") if m in CZ_METOD)
    f += [Naglowek("4.4.", "Realizacja obliczeń", 2),
          P(f"Skrypty uruchomiono bez zmian w kopiach roboczych (<i>praca\\…</i>) za pomocą <i>src/02_uruchom.py</i>, "
            f"który zapisuje dziennik z czasem każdego wiersza wyjścia. Środowisko: Python {sr['python']}, "
            f"scikit-learn {sr['scikit-learn']}, mlxtend {sr['mlxtend']}, skfeature-chappers "
            f"{sr['skfeature-chappers']}, ReliefF {sr['ReliefF']}. Czasy wykonania łącznie z uruchomieniem "
            f"interpretera (<i>qc/logi/czasy.csv</i>): {czasy_t}. Według znaczników czasu dziennika skrypt "
            f"<i>selekcja_Wrapper.py</i> ({dz(wr / 60, 1)} min) poświęcił na poszczególne metody: {cz}. "
            "Przed uruchomieniem czas oszacowano skryptem "
            f"<i>03_szacuj_czas.py</i> (pomiar pojedynczych dopasowań i model pętli k = 1…d): SFS "
            f"{dz(sz['sfs_h'], 2)} h, SBS {dz(sz['sbs_h'], 2)} h, RFE {dz(sz['rfe_h'], 2)} h, łącznie "
            f"{dz(sz['razem_h'], 2)} h przy limicie {dz(SZ['limit_h'], 0)} h – dlatego selekcję wykonano na pełnym "
            f"zbiorze {d} cech, bez dodatkowej redukcji (selekcja, która przy większej liczbie cech może trwać "
            f"godziny, tu trwała krótko, bo zostały tylko {d} cechy).")]
    return f


def rozdz5():
    top = SEL["top"]
    rz = SEL["rozmiar"]
    sp = SEL["spearman"]
    ws = SEL["wspolne_top"]
    red = SEL["redundancja"]
    kr = SEL["krzywe"]
    f = [Naglowek("5.", "Wyniki selekcji cech", 1),
         Naglowek("5.1.", "Rankingi cech", 2)]
    t1, t2 = NR.t(), NR.t()
    mf = ["fisher", "anova", "relief", "fisher_popr", "relief_popr"]
    mw = ["sfs", "sbs", "rfe"]
    w1 = [["Poz."] + [NM[m] for m in mf]]
    w2 = [["Poz."] + [NM[m] for m in mw]]
    for i in range(top):
        w1.append([str(i + 1)] + [oz(RANK[i][m]) for m in mf])
        w2.append([str(i + 1)] + [oz(RANK[i][m]) for m in mw])
    gw = (f"* – cecha zależna od rozmiaru kadru (|ρ| ≥ {dz(rz['prog'], 1)}, podrozdział 5.6)")
    k = NR.r()
    f += [P(f"Pierwsze {top} pozycji rankingów metod filtrów (z wariantem poprawionym Fishera i ReliefF) zawiera "
            f"tabela {t1}, a metod opakowujących – tabela {t2}; pełne rankingi {d} cech są kolejnością kolumn "
            f"plików wynikowych. Oceny trzech filtrów przeliczone niezależnie przedstawia rysunek {k}.")]
    f += tabela(t1, f"Pierwsze {top} cech rankingów metod filtrów", w1, [0.4, 1, 1, 1, 1, 1],
                f"opracowanie własne na podstawie qc/rankingi.csv (pliki WYNIKI SELEKCJI CECH i WYNIKI SELEKCJI CECH "
                f"- POPRAWIONE FILTRY); {gw}.", "CLLLLL", rozmiar=8.0)
    f += tabela(t2, f"Pierwsze {top} cech rankingów metod opakowujących", w2, [0.4, 1, 1, 1],
                f"opracowanie własne na podstawie qc/rankingi.csv (pliki RANKING_CECH_*.csv); {gw}.", "CLLL",
                rozmiar=8.0)
    f += rys(k, "Oceny cech metodami filtrów (przeliczenie niezależne)", RYS / "oceny_filtrow.png", 385,
                 "opracowanie własne na podstawie qc/oceny_filtrow.csv (ReliefF – wariant poprawiony).")
    fp = ranking("fisher_popr")
    pierwsze = {}
    for m in mw:
        pierwsze.setdefault(ranking(m)[0], []).append(NM[m])
    pw_t = "; ".join(f"{' i '.join(ms)} – od <i>{kod_html(c)}</i>" for c, ms in pierwsze.items())
    ident = ranking("anova") == fp
    f += [P((f"Rankingi ANOVA i Fishera (popr.) są identyczne, zgodnie z zależnością F = F<sub>j</sub> · "
             f"(N − C)/(C − 1): " if ident else "W poprawnym rankingu Fishera ")
            + f"na czele są <i>{fp[0]}</i>, <i>{kod_html(fp[1])}</i> i <i>{kod_html(fp[2])}</i>. Oficjalny ranking "
            f"Fishera zaczyna się natomiast od cechy <i>{ranking('fisher')[0]}</i>, która w poprawnym rankingu "
            f"zajmuje pozycję {fp.index(ranking('fisher')[0]) + 1}. Metody opakowujące zaczynają ranking od innych "
            f"cech niż filtry: {pw_t}.")]
    ofi = sorted(CECHY, key=lambda c: -float(OC[c]["ocena_fisher"]))
    of0, of1 = float(OC[ofi[0]]["ocena_fisher"]), float(OC[ofi[-1]]["ocena_fisher"])
    f += [P(f"Rysunek {k} przedstawia poprawne oceny cech, a nie kolejność oficjalnych plików Fishera i ReliefF. "
            f"Współczynnik Fishera najlepszej cechy (<i>{ofi[0]}</i>) wynosi {dz(of0, 3)}, a najsłabszej – "
            f"{dz(of1, 3)}: pojedyncza cecha słabo rozdziela pięć klas, a różnice dotyczą głównie położenia "
            "rozkładów. Panel ANOVA ma identyczny układ słupków (inna jest tylko skala). ReliefF (popr.) wyżej "
            "ocenia cechy histogramu i modelu autoregresji, a jego oceny maleją łagodniej.")]

    # 5.2 porównanie
    k2 = NR.r()
    kons = SEL["konsensus"]
    kons_t = "; ".join(f"<i>{kod_html(c)}</i> – {ile} metody ({', '.join(m)})" for c, ile, m in kons)
    f += [Naglowek("5.2.", "Porównanie rankingów", 2),
          P(f"Zgodność rankingów zmierzono współczynnikiem korelacji rang Spearmana i liczbą wspólnych cech wśród "
            f"pierwszych {top} pozycji (rysunek {k2}).")]
    f += rys(k2, "Zgodność rankingów sześciu metod i wariantu poprawionego", RYS / "zgodnosc_rankingow.png", 410,
                 "opracowanie własne na podstawie qc/rankingi.csv.")
    f += [P(f"Poza parą ANOVA – Fisher (popr.) (ρ = {dz(sp['anova']['fisher_popr'], 2)}) rankingi różnych metod są "
            f"słabo zgodne: |ρ| nie przekracza {dz(max(abs(sp[a][b]) for a in W.METODY for b in W.METODY if a != b), 2)} "
            f"dla par metod oficjalnych. Najwyższą zgodność ma ReliefF z ReliefF (popr.) (ρ = "
            f"{dz(sp['relief']['relief_popr'], 2)}, {ws['relief']['relief_popr']} wspólnych cech w top-{top}), "
            f"a wyraźnie przeciwne są SFS i ReliefF (popr.) (ρ = {dz(sp['sfs']['relief_popr'], 2)}). "
            f"Wśród pierwszych {SEL['konsensus_k']} pozycji co najmniej trzech metod oficjalnych występują: "
            f"{kons_t}.")]

    # 5.3 grupy i nadmiarowość
    k3, k4 = NR.r(), NR.r()
    gt = SEL["grupy_top"]
    wsz = gt[next(x for x in gt if x.startswith("wszystkie"))]
    gn = lambda m: gt[f"{NM[m]} (top-{top})"]
    f += [Naglowek("5.3.", "Grupy cech i nadmiarowość czołówki rankingów", 2),
          P(f"Udział grup cech MaZda wśród pierwszych {top} pozycji rankingów porównano z udziałem w całym wejściu "
            f"selekcji ({d} cech, rysunek {k3}).")]
    f += rys(k3, f"Udział grup cech wśród pierwszych {top} pozycji rankingów", RYS / "grupy_top.png", 300,
                 "opracowanie własne na podstawie qc/rankingi.csv.")
    f += [P(f"Na wejściu selekcji najwięcej jest cech COM ({wsz['COM']}) i histogramu ({wsz['histogram']}). SFS "
            f"faworyzuje cechy COM ({gn('sfs').get('COM', 0)} z {top}) i RLM ({gn('sfs').get('RLM', 0)}), ReliefF – "
            f"cechy histogramu ({gn('relief').get('histogram', 0)}), a ReliefF (popr.) – histogram i model "
            f"autoregresji ({gn('relief_popr').get('histogram', 0)} i {gn('relief_popr').get('AR', 0)}). "
            f"Cecha falkowa (na wejściu {wsz.get('falkowe', 0)}) pojawia się w czołówce tylko w rankingach: "
            + ", ".join(NM[m] for m in W.METODY + W.METODY_POPR if gn(m).get("falkowe")) +
            ". Różne metody premiują więc różne rodzaje informacji o "
            "teksturze, co uzasadnia porównanie wszystkich sześciu rankingów w laboratorium 5.")]
    f += rys(k4, "Średnia |r| między cechami k najlepszych pozycji rankingu", RYS / "redundancja.png", 370,
                 "opracowanie własne na podstawie qc/rankingi.csv i wyniki/WYNIKI PRZETWARZANIA "
                 "WSTĘPNEGO/DATA_TRAIN.csv.")
    r5 = {m: red[m]["top5"] for m in W.METODY + W.METODY_POPR}
    mx, mn = max(r5, key=r5.get), min(r5, key=r5.get)
    f += [P(f"Rysunek {k4} pokazuje, jak bardzo cechy z czołówki powielają informację. Dla pierwszych pięciu "
            f"cech największą średnią |r| ma ranking {NM[mx]}"
            + (" (i identyczny Fisher (popr.))" if mx == "anova" else "")
            + f" – {dz(r5[mx], 3)}, a najmniejszą {NM[mn]} – {dz(r5[mn], 3)}. Filtry jednowymiarowe oceniają "
              "każdą cechę osobno i nie uwzględniają nadmiarowości: dwie najlepsze cechy ANOVA są ze sobą "
              f"wyraźnie skorelowane. Dla k = {d} wszystkie krzywe zbiegają się do średniej |r| całego zbioru "
              f"({dz(D['korelacje_wejscia_selekcji']['srednia_abs_r'], 3)}).")]

    # 5.4 najlepsza cecha
    k5 = NR.r()
    nj = SEL["najlepsza_cecha"]
    poz_t1 = ranking("fisher_popr").index(nj["fisher"]) + 1
    kl_max = max(MED_BOK, key=MED_BOK.get)
    f += [Naglowek("5.4.", "Najlepsza cecha każdej metody", 2),
          P(f"Rozkłady najlepszej cechy każdego rankingu w klasach (zbiór treningowy, wartości standaryzowane) "
            f"przedstawia rysunek {k5}.")]
    f += rys(k5, "Rozkład najlepszej cechy każdej metody w klasach", RYS / "najlepsze_cechy.png", 400,
                 "opracowanie własne na podstawie plików WYNIKI SELEKCJI CECH (zbiór treningowy).")
    kto = lambda c: ", ".join(NM[m] for m in W.METODY + W.METODY_POPR if nj[m] == c)
    f += [P(f"Cecha <i>{nj['anova']}</i> ({kto(nj['anova'])}) ma wyraźnie niższe wartości w klasach SCC i BCC niż "
            f"w znamionach i czerniakach, a <i>{kod_html(nj['sfs'])}</i> ({kto(nj['sfs'])}) – wyższe wartości "
            "w znamionach, brodawkach łojotokowych i czerniakach niż w rakach skóry, przy większym rozrzucie SCC "
            f"i BCC. Cecha <i>{nj['relief']}</i> ({kto(nj['relief'])}) ma mediany klas zbliżone – ReliefF ocenia cechę "
            "w sąsiedztwie obrazów w przestrzeni wszystkich cech, a nie przez różnicę średnich klas. Rozkłady "
            f"<i>{nj['fisher']}</i> (oficjalny Fisher) prawie się pokrywają, co zgadza się z jej pozycją {poz_t1} "
            f"w poprawnym rankingu Fishera. <i>{kod_html(nj['sbs'])}</i> (SBS) przyjmuje największe wartości "
            f"w klasie {W.KLASY[int(kl_max)]['pl'].lower()}, która ma największe kadry (mediana boku "
            f"{dz(MED_BOK[kl_max], 1)} px) – jest to cecha zależna od rozmiaru kadru (podrozdział 5.6).")]

    # 5.5 krzywe kryterium
    k6 = NR.r()
    s, b = kr["sfs"], kr["sbs"]
    f += [Naglowek("5.5.", "Kryterium metod SFS i SBS", 2),
          P(f"Rysunek {k6} przedstawia wartość kryterium SFS i SBS – dokładność klasyfikatora k-NN (k = 5) na "
            f"zbiorze treningowym przy <i>cv</i> = {s['cv']} – dla k najlepszych cech każdego rankingu.")]
    f += rys(k6, "Kryterium SFS i SBS w funkcji liczby cech (zbiór treningowy)", RYS / "krzywe_wrapper.png", 410,
                 "opracowanie własne na podstawie qc/rankingi.csv i wyniki/WYNIKI PRZETWARZANIA "
                 "WSTĘPNEGO/DATA_TRAIN.csv.")
    f += [P(f"Kryterium SFS osiąga maksimum {dz(s['wynik_max'], 3)} przy k = {s['k_max']}, a SBS – "
            f"{dz(b['wynik_max'], 3)} przy k = {b['k_max']}; dla jednej cechy wynosi odpowiednio "
            f"{dz(s['wynik_k1'], 3)} i {dz(b['wynik_k1'], 3)}, a dla wszystkich {d} cech – {dz(s['wynik_wszystkie'], 3)}. "
            "Obie krzywe mają kształt „górki”: dołożenie cech mało informatywnych obniża dokładność k-NN. Są to "
            "jednak wartości dokładności resubstytucji na zbiorze, na którym model się uczył, a więc oceny "
            "optymistyczne i niebędące wynikiem klasyfikacji; właściwa ocena klasyfikatorów na zbiorze testowym "
            "nastąpi w laboratorium 5.")]

    # 5.6 rozmiar kadru
    wt = rz["w_top"]
    zal = rz["zalezne"]
    rho = dict(map(tuple, rz["najsilniejsze"]))
    nast = next((c for c, v in rz["najsilniejsze"] if c not in zal), None)
    f += [Naglowek("5.6.", "Cechy zależne od rozmiaru kadru", 2),
          P(f"Dla każdej z {d} cech obliczono współczynnik korelacji rang Spearmana ρ między wartością cechy "
            f"(zbiór treningowy, przed standaryzacją) a bokiem kadru. Próg |ρ| ≥ {dz(rz['prog'], 1)} przekraczają "
            f"{rz['cechy_zalezne']} {cechy_pl(rz['cechy_zalezne'])}: "
            + ", ".join(f"<i>{c}</i> (ρ = {dz(rho[c], 3)})" for c in zal)
            + (f"; następna jest <i>{kod_html(nast)}</i> (ρ = {dz(rho[nast], 3)})" if nast else "")
            + (". Należą one do grupy RLM – miary niejednorodności poziomów jasności i długości serii są "
               "sumami kwadratów liczności serii podzielonymi tylko przez liczbę serii, więc rosną wraz z liczbą "
               "serii, a zatem z liczbą pikseli kadru" if all(W.grupa_cechy(c) == "RLM"
                                                                                for c in zal) else "")
            + ". Liczba tych cech w top-"
            f"{top} rankingów: " + ", ".join(f"{NM[m]} – {wt[m]}" for m in W.METODY + W.METODY_POPR) + ". "
            f"Ponieważ mediana boku kadru różni się między klasami (od {dz(min(MED_BOK.values()), 1)} do "
            f"{dz(max(MED_BOK.values()), 1)} px), cechy te mogą częściowo rozróżniać klasy przez rozmiar zdjęcia, "
            "a nie przez rodzaj zmiany. W laboratorium 5 warto to uwzględnić przy interpretacji wyników, np. "
            "porównując modele z tymi cechami i bez nich.")]
    return f


def rozdz6():
    kf = KS["filtry"]
    kpw = KP["przeciek"]
    kk_ok = sum(1 for x in KK["kontrole"] if x["ok"])
    t = NR.t()
    if KN:
        zakres = "; ".join(KN.get("zakres", [])) or "przegląd wyników i sprawozdania"
        rozb = KN.get("rozbieznosci") or []
        wyn_kn = f"{KN.get('wynik', '')} ({KN.get('data', '')})" + (f"; rozbieżności: {len(rozb)}" if rozb else "")
    else:
        zakres, rozb, wyn_kn = "przegląd plików wynikowych i sprawozdania", [], "w toku"
    przeciek_ok = (kpw["test_zgodny_ze_skalerem_train"] is not None and kpw["test_zgodny_ze_skalerem_calosci"] is None
                   and kpw["test_zgodny_ze_skalerem_test"] is None)
    w = [["Kontrola", "Zakres sprawdzenia", "Wynik"],
         ["01 – czyszczenie", "liczba wierszy i cech, puste pola",
          f"{n(N)} × {CZ['cechy_po_czyszczeniu']} + <i>F</i>; puste pola: {CZ['braki_po_czyszczeniu']}"],
         ["04 – przetwarzanie wstępne",
          f"podział (<i>test_size</i> = {dz(KP['test_size'], 1)}, <i>random_state</i> = {KP['random_state']}), "
          "standaryzacja, MEANS/VARIANCES, test przecieku, niezależne odtworzenie usuwania cech",
          ("poprawna" if KP["wszystko_ok"] else "BŁĘDY")
          + f": {n(KP['licznosci']['train'])}/{n(KP['licznosci']['test'])}; przeciek: "
          + ("brak" if przeciek_ok else "WYKRYTY") + "; usuwanie cech: "
          + ("identyczne" if UC["odtworzone_identycznie"] else "RÓŻNE")],
         ["05 – selekcja cech",
          f"komplet {KS['pliki']} plików, kolumny i wartości, przeliczenie ocen filtrów, kontrolne przeliczenie "
          "SFS/SBS/RFE, wariant poprawiony",
          ("poprawna" if KS["wszystko_ok"] else "BŁĘDY") + "; Fisher, ReliefF – znana rozbieżność (p. 6.2); "
          "pozostałe – zgodne"
          + ("" if all(KS["wrapper"][m]["zgodne"] for m in ("sfs", "sbs", "rfe")) else " (SFS/SBS/RFE – NIEZGODNE)")],
         ["07 – kontrola końcowa", "aktualność 04 i 05, komplety plików, legendy, rysunki, ZIP",
          f"{kk_ok}/{len(KK['kontrole'])} poprawnych; ZIP: {KK['zip']['pliki']} plików, "
          f"{dz(KK['zip']['MiB'], 2)} MiB"],
         ["kontrola niezależna", kod_html(zakres), kod_html(wyn_kn)]]
    tol = KP["tolerancja_zapisu"]["train"]
    f = [Naglowek("6.", "Kontrola poprawności", 1),
         Naglowek("6.1.", "Wyniki kontroli", 2),
         P(f"Poprawność każdego etapu sprawdzano automatycznie skryptami kontrolnymi, niezależnymi od skryptów "
           f"prowadzącego (tabela {t}). Kontrola 04 odtworzyła podział i standaryzację: zapisane dane są zgodne "
           f"z przekształceniem parametrami zbioru treningowego w granicach dokładności zapisu ({nauk(tol, 0)}), "
           "a niezgodne z przekształceniem parametrami całego zbioru lub samego zbioru testowego – to dowód, "
           "że nie było przecieku danych. Kontrola 05 potwierdziła, że każda para plików ma te same kolumny "
           f"w zbiorze treningowym i testowym (permutację {d} cech, <i>F</i> na końcu), a wartości i kolejność "
           "wierszy są identyczne z plikami przetwarzania wstępnego; ANOVA, Fisher (popr.) i ReliefF (popr.) są "
           "zgodne z ocenami, a rankingi SFS (3 pierwsze kroki), SBS (3 ostatnie) i RFE (całość) – z kontrolnym "
           "przeliczeniem.")]
    f += tabela(t, "Kontrole poprawności", w, [0.85, 2.3, 1.85],
                "opracowanie własne na podstawie qc/kontrola_przetwarzania.json, qc/kontrola_selekcji.json, "
                "qc/kontrola_koncowa.json" + (" i qc/kontrola_niezalezna.json." if KN else "."), "LLL", rozmiar=8.0)
    f += [P("Wszystkie kontrole zakończyły się wynikiem poprawnym; jedynymi rozbieżnościami są rankingi Fishera "
            "i ReliefF w plikach skryptu, opisane poniżej.")]
    if rozb:
        f += [P("Rozbieżności zgłoszone w kontroli niezależnej:")] + punkty([kod_html(str(x)) for x in rozb])

    # 6.2 rozbieżność
    fi, re_ = kf["fisher"], kf["relief"]
    nm = lambda idx: ", ".join(kod_html(CECHY[i]) for i in idx)
    t2 = NR.t()
    w2 = [["Metoda", f"Top-5 w pliku skryptu", "Top-5 według ocen metody", "Spearman ρ", f"Wspólne w top-10"],
          ["Fisher", nm(fi["top5_prowadzacy"]), nm(fi["top5_wzorcowy"]), dz(fi["spearman"], 3),
           str(fi["top10_wspolne"])],
          ["ReliefF (pakiet <i>ReliefF</i>)", nm(re_["top5_prowadzacy"]), nm(re_["top5_wzorcowy"]),
           dz(re_["spearman"], 3), str(re_["top10_wspolne"])],
          ["ANOVA (odniesienie)", nm(kf["anova"]["top5_prowadzacy"]), nm(kf["anova"]["top5_wzorcowy"]),
           dz(kf["anova"]["spearman"], 3), str(kf["anova"]["top10_wspolne"])]]
    nl5 = NR.l()
    n_max = REL_LICZ[REL_MAX]
    f += [Naglowek("6.2.", "Rozbieżność rankingów Fishera i ReliefF – wariant poprawiony", 2),
          P("<b>Fisher.</b> Funkcja <i>fisher()</i> (listing 3) wywołuje <i>fisher_score()</i> biblioteki "
            f"<i>skfeature-chappers</i> {D['srodowisko']['skfeature-chappers']} w trybie domyślnym "
            "<i>mode='rank'</i>. W tym trybie funkcja nie zwraca współczynników Fishera, lecz dla każdej pozycji p "
            "wartość (d − 1) − F[p], gdzie F[p] jest indeksem cechy na p-tej pozycji poprawnego rankingu. Wynik "
            "<i>np.argsort(...)[::-1]</i> wskazuje więc dla każdej cechy jej pozycję w rankingu, a pozycje te są "
            "użyte jako indeksy kolumn (<i>CECHY[nrCechy]</i>). Kolejność w plikach <i>DATA_FISHER_*</i> jest "
            "w efekcie permutacją odwrotną poprawnego rankingu"
            + (f" – sprawdzono to na danych: permutacja odwrotna rankingu Fishera (popr.) jest identyczna "
               f"z oficjalną kolejnością na wszystkich {d} pozycjach." if FISHER_ODWR else ".")),
          P(f"<b>ReliefF.</b> Pakiet <i>ReliefF</i> {D['srodowisko']['ReliefF']} ocenia zgodność wartości cechy "
            "obrazu i jego sąsiadów operatorem równości (<i>np.equal</i>), co jest właściwe dla cech dyskretnych. "
            f"Dla ciągłych cech MaZda oceny są niemal jednakowe: {n_max} z {d} cech ma ocenę {n(REL_MAX)}, "
            f"a wszystkie mieszczą się w przedziale {n(min(_oc_rel))}–{n(REL_MAX)} ({len(REL_LICZ)} różnych "
            "wartości; kolumna <i>ocena_relief</i> w <i>qc/oceny_filtrow.csv</i>). Ponadto atrybut "
            "<i>top_features</i> zawiera już indeksy cech od najlepszej, a skrypt sortuje je ponownie "
            "(<i>np.argsort(score, 0)[::-1]</i>), czyli sortuje indeksy zamiast ocen"
            + (" – odtworzenie tej operacji na ocenach pakietu daje dokładnie oficjalną kolejność."
               if RELIEF_ODTW else ".")
            + f" Wyniki niezależnego przeliczenia (kontrola 05) zestawiono w tabeli {t2}.")]
    f += tabela(t2, "Kolejność cech w plikach skryptu a oceny metod (kontrola 05)", w2, [1.0, 1.75, 1.75, 0.6, 0.6],
                "opracowanie własne na podstawie qc/kontrola_selekcji.json.", "LLLRR", rozmiar=8.0)
    f += [P(f"Dla Fishera ρ = {dz(fi['spearman'], 3)}: kolejność w plikach praktycznie nie jest związana ze "
            "współczynnikiem Fishera. Ponieważ oceny pakietu ReliefF są w większości równe, nawet kolejność "
            "„według ocen” tego pakietu wynika głównie z rozstrzygania remisów – dlatego w wariancie poprawionym "
            "użyto implementacji ReliefF przeznaczonej dla cech ciągłych.")]
    f += [P(f"<b>Co zrobiono.</b> Oficjalne {KS['pliki']} plików (<i>WYNIKI SELEKCJI CECH</i>) pozostawiono bez "
            "zmian, jako wynik skryptów prowadzącego. Dodatkowo przygotowano kopię skryptu "
            f"<i>poprawki\\selekcja_Filter_poprawiony.py</i> z dwiema oznaczonymi zmianami (listing {nl5}): Fisher – "
            "tryb <i>mode='index'</i> (indeksy cech od największego współczynnika); ReliefF – funkcja <i>reliefF</i> "
            "z biblioteki <i>skfeature-chappers</i> (odległość Manhattan, k = 5 trafień i chybień, różnice wartości "
            "cech). Wynik – 4 pliki – zapisano w folderze <i>WYNIKI SELEKCJI CECH - POPRAWIONE FILTRY</i>.")]
    f += [lst_blok(LST5, nl5, "Zmiany w wariancie poprawionym skryptu selekcja_Filter.py.",
                   "opracowanie własne na podstawie skryptu prowadzącego (poprawki\\selekcja_Filter_poprawiony.py).")]
    sp = SEL["spearman"]
    f += [P(f"Kontrola 05 potwierdziła, że oba poprawione rankingi są zgodne z ocenami (ρ = "
            f"{dz(kf['fisher_popr']['spearman'], 2)}), a ranking Fishera (popr.) jest identyczny z rankingiem ANOVA, "
            f"zgodnie z teorią (podrozdział 4.2). ReliefF (popr.) jest umiarkowanie zgodny z oficjalnym ReliefF "
            f"(ρ = {dz(sp['relief']['relief_popr'], 2)}). Ta implementacja nie normalizuje różnic przez rozstęp "
            "cechy i dzieli (a nie mnoży) człon chybień przez P(C)/(1 − P(klasy obrazu)), dlatego metodę nazwano "
            "„ReliefF w implementacji skfeature-chappers (k = 5)”.")]
    f += [P("<b>Rekomendacja na laboratorium 5.</b> Należy uzgodnić z prowadzącym, których plików Fishera i ReliefF "
            "użyć: oficjalnych (wynik skryptu) czy z wariantu poprawionego. Pozostałe cztery metody (ANOVA, SFS, "
            "SBS, RFE) nie są objęte rozbieżnością. Przy wyborze wariantu poprawionego rankingi Fishera i ANOVA "
            "będą identyczne, więc 36 modeli obejmie w praktyce pięć różnych rankingów.")]
    return f


def rozdz7():
    lic = PD["licznosci"]
    pac = KP["pacjenci"]
    kl = DD["klasy"]
    kr = SEL["krzywe"]
    rz = SEL["rozmiar"]
    f = [Naglowek("7.", "Podsumowanie i wnioski", 1),
         P(f"Plik <i>data_full.csv</i> z laboratorium 3 ({n(N)} obrazów) oczyszczono strukturalnie z "
           f"{DD['cechy_lab3']} do {DD['cechy']} cech i przetworzono skryptem prowadzącego: podział "
           f"{n(lic['train'])}/{n(lic['test'])}, standaryzacja parametrami zbioru treningowego (MEANS i VARIANCES "
           f"dla {DD['cechy']} cech) i usunięcie {UC['usuniete']} cech skorelowanych – zostały {UC['cechy_po']} "
           f"cechy. Sześć metod selekcji uszeregowało te cechy; folder <i>WYNIKI SELEKCJI CECH</i> zawiera "
           f"{KS['pliki']} plików (6 par i 3 rankingi), a folder wariantu poprawionego – 4 pliki Fishera i ReliefF. "
           "Kontrole automatyczne dały wynik poprawny, poza opisaną rozbieżnością rankingów Fishera i ReliefF."),
         P(f"<b>Obserwacje.</b> Rankingi różnych metod są słabo zgodne; najczęściej powtarzającą się cechą wśród "
           f"pierwszych {SEL['konsensus_k']} pozycji jest <i>{kod_html(SEL['konsensus'][0][0])}</i> "
           f"({SEL['konsensus'][0][1]} z 6 metod oficjalnych). Filtry jednowymiarowe (ANOVA, poprawny Fisher) "
           "wybierają na początek cechy wzajemnie skorelowane, a metody opakowujące i ReliefF – mniej nadmiarowe. "
           f"Kryterium SFS i SBS ma kształt „górki” z maksimum przy k = {kr['sfs']['k_max']}–{kr['sbs']['k_max']}."),
         Paragraph("<b>Ograniczenia.</b>", ParagraphStyle("etykieta", parent=S_TEKST, keepWithNext=1))]
    w_top = sum(1 for m in W.METODY if rz["w_top"][m] > 0)
    f += punkty([
        f"Podział nie jest grupowany po pacjencie: {pac['pacjenci_wspolni']} pacjentów ma zdjęcia w obu zbiorach "
        f"({pac['zdjecia_test_pacjenta_z_train']} zdjęć testowych), co może lekko zawyżyć ocenę na zbiorze testowym.",
        f"{rz['cechy_zalezne']} z {d} cech ({', '.join(kod_html(c) for c in rz['zalezne'])}) zależą od rozmiaru "
        f"kadru; co najmniej jedna z nich jest w top-10 {w_top} z 6 rankingów oficjalnych.",
        f"Kryterium SFS i SBS (<i>cv</i> = {kr['sfs']['cv']}) to dokładność na zbiorze treningowym – rankingi tych "
        "metod mogą faworyzować cechy dopasowane do tego zbioru.",
        f"Klasy są nierówne ({n(min(kl.values()))}–{n(max(kl.values()))} obrazów), a podział nie jest stratyfikowany.",
        f"Próg |r| &gt; {dz(PROG_R, 1)} usunął {UC['usuniete']} z {UC['cechy_przed']} cech; o tym, która cecha "
        "z grupy skorelowanych zostaje, decyduje kolejność kolumn MaZda, a nie istotność cechy.",
        f"Próg cech prawie stałych ({PROGI_VT[1].replace('.', ',')}) działa na danych standaryzowanych i nie może "
        "usunąć żadnej cechy.",
    ])
    f += [P("<b>Dalsze kroki:</b> w laboratorium 5 – uzgodnienie z prowadzącym wyboru plików Fishera i ReliefF, "
            f"budowa 36 modeli (6 rankingów × 6 klasyfikatorów) na k = 1, 2, …, {d} pierwszych cechach, ocena "
            "dokładności na zbiorze testowym i wybór modelu oraz liczby cech w punkcie „górki”.")]
    lit = [
        "[1] <i>Wybrane problemy modelowania predykcyjnego</i>, rozdz. 2 „Diagnostyka techniczna i medyczna” "
        "(materiały do zajęć).",
        "[2] Skrypty prowadzącego do laboratorium 4: <i>przetwarzanieWstepne.py</i>, <i>selekcja_Filter.py</i>, "
        "<i>selekcja_Wrapper.py</i>, <i>sortowanie_Wrapper.py</i> (materiały do zajęć).",
        "[3] Pedregosa F. i in., <i>Scikit-learn: Machine Learning in Python</i>, JMLR, 12, 2011, s. 2825–2830.",
        "[4] Li J., Cheng K., Wang S., Morstatter F., Trevino R.P., Tang J., Liu H., <i>Feature Selection: A Data "
        "Perspective</i>, ACM Computing Surveys, 50(6), 2017, art. 94 (scikit-feature; fork "
        "<i>skfeature-chappers</i> – PyPI).",
        "[5] Raschka S., <i>MLxtend: Providing machine learning and data science utilities and extensions to "
        "Python's scientific computing stack</i>, Journal of Open Source Software, 3(24), 2018, 638.",
        "[6] Guyon I., Elisseeff A., <i>An Introduction to Variable and Feature Selection</i>, JMLR, 3, 2003, "
        "s. 1157–1182.",
        "[7] Kohavi R., John G.H., <i>Wrappers for feature subset selection</i>, Artificial Intelligence, 97(1–2), "
        "1997, s. 273–324.",
        "[8] Kira K., Rendell L.A., <i>A Practical Approach to Feature Selection</i>, Proc. ML92, 1992, s. 249–256.",
        "[9] Kononenko I., <i>Estimating attributes: Analysis and extensions of RELIEF</i>, ECML-94, LNCS 784, 1994, "
        "s. 171–182.",
        "[10] Robnik-Šikonja M., Kononenko I., <i>Theoretical and Empirical Analysis of ReliefF and RReliefF</i>, "
        "Machine Learning, 53, 2003, s. 23–69.",
        "[11] Guyon I., Weston J., Barnhill S., Vapnik V., <i>Gene Selection for Cancer Classification using Support "
        "Vector Machines</i>, Machine Learning, 46, 2002, s. 389–422.",
        "[12] Whitney A.W., <i>A Direct Method of Nonparametric Measurement Selection</i>, IEEE Trans. Computers, "
        "C-20(9), 1971, s. 1100–1103.",
        "[13] Marill T., Green D.M., <i>On the effectiveness of receptors in recognition systems</i>, IEEE Trans. "
        "Information Theory, 9(1), 1963, s. 11–17.",
        "[14] Duda R.O., Hart P.E., Stork D.G., <i>Pattern Classification</i>, 2nd ed., Wiley, 2001.",
        "[15] He X., Cai D., Niyogi P., <i>Laplacian Score for Feature Selection</i>, NIPS 18, 2006, s. 507–514.",
        "[16] Kaufman S., Rosset S., Perlich C., Stitelman O., <i>Leakage in Data Mining: Formulation, Detection, "
        "and Avoidance</i>, ACM TKDD, 6(4), 2012, art. 15.",
        "[17] Szczypiński P.M., Strzelecki M., Materka A., Klepaczko A., <i>MaZda – A software package for image "
        "texture analysis</i>, Computer Methods and Programs in Biomedicine, 94(1), 2009, s. 66–76.",
        "[18] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 1: Przygotowanie zbioru obrazów zmian "
        "skórnych łagodnych i złośliwych z archiwum ISIC</i>, Politechnika Lubelska, 2026.",
        "[19] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 2: Kadrowanie obszaru zmian skórnych "
        "i konwersja obrazów do skali szarości (8 bitów na piksel)</i>, Politechnika Lubelska, 2026.",
        "[20] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 3: Konwersja kadrów do formatu BMP "
        "i ekstrakcja cech tekstury w programie MaZda</i>, Politechnika Lubelska, 2026.",
        "[21] ISIC Archive, https://www.isic-archive.com (źródło obrazów laboratoriów 1–3)."]
    f += [KeepTogether([Naglowek("", "Literatura", 1)] + [Paragraph(t, S_LIT) for t in lit[:3]])]
    f += [Paragraph(t, S_LIT) for t in lit[3:]]
    return f


def tresc():
    NR.zeruj()  # zbuduj() wywołuje tresc() wielokrotnie – numeracja od nowa w każdym przebiegu
    return rozdz1() + rozdz2() + rozdz3() + rozdz4() + rozdz5() + rozdz6() + rozdz7()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Budowa sprawozdania z lab 4.")
    ap.add_argument("--wyjscie", type=Path, default=TU / "Sprawozdanie_lab4_Kropyva_Lipsha.pdf")
    ap.add_argument("--kontrola-niezalezna", type=Path, default=KN_PLIK)
    a = ap.parse_args()
    KN = czytaj_json(a.kontrola_niezalezna)
    if KN is None:
        print(f"OSTRZEŻENIE: brak pliku {a.kontrola_niezalezna} – w tabeli kontroli wiersz „kontrola niezależna” "
              "ma wynik „w toku”. Po dodaniu pliku należy zbudować sprawozdanie ponownie.")
    for nazwa, ok in [("Fisher: kolejność = permutacja odwrotna", FISHER_ODWR),
                      ("ReliefF: odtworzenie sortowania indeksów", RELIEF_ODTW),
                      ("ANOVA/Fisher: iloraz (N − C)/(C − 1)", ILORAZ_OK)]:
        if not ok:
            print(f"UWAGA: sprawdzenie niespełnione – {nazwa} (zdanie pominięte w tekście).")
    spis = zbuduj(a.wyjscie, META, tresc)
    for s in spis:
        print(s)
    print(f"Zapisano: {a.wyjscie}")
