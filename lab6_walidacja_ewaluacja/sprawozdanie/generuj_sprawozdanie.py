"""Generator sprawozdania z lab 6 (ReportLab) – forma zgodna z lab 1–5 (uklad.py bez zmian, wzór: wzor_lab5).

Wszystkie liczby są czytane w czasie budowy z plików projektu: sprawozdanie/dane.json (05_rysunki.py),
qc/walidacja.json (03), qc/ewaluacja.json (04), qc/odtworzenie_prowadzacego.json (01),
wyniki/WYNIKI EWALUACJI/Evaluation_results.txt i metryki_ewaluacji.csv (04),
wyniki/WYNIKI WALIDACJI/najlepsze_modele_metod.csv (03) oraz wyniki/model_docelowy.json (04).
Listingi są wycinane w czasie budowy z kopii roboczych skryptów prowadzącego (praca/…), z oryginału
(materialy/…/PROGRAMY/ewaluacjaModeli.py) i z opisów kopii qc/kopia_skryptu_*.md.
Wiersze „07 – kontrola końcowa” i „kontrola niezależna” tabeli kontroli pochodzą z qc/kontrola_koncowa.json
i qc/kontrola_niezalezna.json; gdy pliku brak, wiersz ma opis neutralny (kontrola wykonywana po zbudowaniu
sprawozdania), a na konsoli pojawia się ostrzeżenie.

Użycie: python generuj_sprawozdanie.py [--wyjscie PLIK.pdf] [--bez-kontroli-pdf]
"""
import argparse
import csv
import json
import re
import sys
import textwrap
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

from uklad import (S_KOM, S_KOM_N, S_LISTING, S_LIT, S_PODPIS, S_PUNKT, S_TEKST, S_ZRODLO,  # noqa: E402
                   TAB_SZER, Listing, Naglowek, zbuduj)

try:  # moduł projektu (tylko odczyt: ścieżki, klasy, reguła wyboru, parser raportu)
    import wspolne as W  # noqa: E402
except Exception as _e:  # pragma: no cover
    raise SystemExit(f"Nie można zaimportować src/wspolne.py: {_e}")

RYS = TU / "rysunki"
QC = ROOT / "qc"
PLIK_PDF = TU / "Sprawozdanie_lab6_Kropyva_Lipsha.pdf"
KN_PLIK = QC / "kontrola_niezalezna.json"
KK_PLIK = QC / "kontrola_koncowa.json"
SZARY = colors.HexColor("#D9D9D9")  # tło wybranego modelu
MAKS_NAGLOWKOW = 27

META = dict(
    PRZEDMIOT="Naukowy projekt zespołowy",
    TYP_DOKUMENTU="Sprawozdanie z laboratorium nr 6",
    TYTUL="Ewaluacja najlepszego modelu klasyfikacyjnego na zbiorze testowym",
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
ZR_SKRYPT = "skrypt prowadzącego."
ZR_SKRYPT_DANE = "skrypt prowadzącego, dane własne."
S_WZOR = ParagraphStyle("wzor", parent=S_TEKST, alignment=TA_CENTER, spaceBefore=1, spaceAfter=5)
S_ETYKIETA = ParagraphStyle("etykieta", parent=S_TEKST, keepWithNext=1)
ZAKAZANE = ["Lisek", "Wilczyńska", "Prowadząca", "ShelfSight", "2025/2026", "[DO UZUPEŁNIENIA]", "[BRAK DANYCH]",
            "Sercem projektu"]


# ----------------------------------------------------------------------------------------------- formatowanie
def n(x):
    """Liczba całkowita z (niełamliwym) odstępem tysięcy – zapis polski."""
    return f"{int(round(x)):,}".replace(",", " ")


def dz(x, miejsca=2):
    """Liczba dziesiętna z przecinkiem i znakiem minus (U+2212)."""
    return f"{x:.{miejsca}f}".replace(".", ",").replace("-", "−")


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
    el = [str(x) for x in el]
    if len(el) <= 1:
        return "".join(el)
    return ", ".join(el[:-1]) + f" {spojnik} " + el[-1]


def odm(k, jeden, kilka, wiele):
    if k == 1:
        return jeden
    return kilka if k % 10 in (2, 3, 4) and k % 100 not in (12, 13, 14) else wiele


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
    """Tabela jak uklad.tabela() (ten sam wygląd), z szarym tłem wskazanych wierszy danych (numery od 1)."""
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


BRAKI = []


def _jest(p, skad):
    if Path(p).exists():
        return True
    BRAKI.append((str(p), skad))
    return False


def json_w(p, skad):
    return czytaj_json(p) if _jest(p, skad) else None


def csv_w(p, skad, **kw):
    return czytaj_csv(p, **kw) if _jest(p, skad) else None


def txt_w(p, skad):
    return Path(p).read_text(encoding="utf-8") if _jest(p, skad) else None


KONF = W.wczytaj_konfiguracje()
P_ER = W.WYNIKI_EW / KONF.get("nazwa_wydruku_ewaluacji", "Evaluation_results.txt")
P_WYKRES_WAL = W.WYNIKI_WAL / "WYKRES_WALIDACJI.png"
PLIK_EW_ORYG = W.MATERIALY / KONF["skrypt_ewaluacji"]
PLIK_WAL_KOPIA = W.PRACA_WAL / Path(KONF["skrypt_walidacji"]).name
PLIK_EW_KOPIA = W.PRACA_EW / Path(KONF["skrypt_ewaluacji"]).name

D = json_w(TU / "dane.json", "src\\05_rysunki.py")
WAL = json_w(QC / "walidacja.json", "src\\03_walidacja.py")
EW = json_w(QC / "ewaluacja.json", "src\\04_ewaluacja.py")
ODT = json_w(QC / "odtworzenie_prowadzacego.json", "src\\01_przygotuj.py")
MD = json_w(W.MODEL_DOCELOWY, "src\\04_ewaluacja.py")
ER = txt_w(P_ER, "src\\04_ewaluacja.py")
MET = csv_w(W.WYNIKI_EW / "metryki_ewaluacji.csv", "src\\04_ewaluacja.py", delimiter=";")
NMM = csv_w(W.WYNIKI_WAL / "najlepsze_modele_metod.csv", "src\\03_walidacja.py", delimiter=";")
for _p, _s in [(PLIK_EW_ORYG, "materiały prowadzącego"), (PLIK_WAL_KOPIA, "src\\03_walidacja.py"),
               (PLIK_EW_KOPIA, "src\\04_ewaluacja.py"), (QC / "kopia_skryptu_walidacji.md", "src\\03_walidacja.py"),
               (QC / "kopia_skryptu_ewaluacji.md", "src\\04_ewaluacja.py"), (P_WYKRES_WAL, "src\\03_walidacja.py")]:
    _jest(_p, _s)
for _r in (D or {}).get("rysunki", []):
    _jest(RYS / _r, "src\\05_rysunki.py")
if BRAKI:
    raise SystemExit("Nie można zbudować sprawozdania – brakuje plików:\n"
                     + "\n".join(f"  - {p}   ← {s}" for p, s in BRAKI))

KK = czytaj_json(KK_PLIK)          # kontrola końcowa (07) – opcjonalna w chwili budowy
KN = czytaj_json(KN_PLIK)          # agent «kontroler» – opcjonalny w chwili budowy

ZB = D["zbiory"]
N_TR, N_TE, LC = int(ZB["n_train"]), int(ZB["n_test"]), int(ZB["liczba_cech"])
KL_TR = {int(k): int(v) for k, v in ZB["licznosci_train"].items()}
KL_TE = {int(k): int(v) for k, v in ZB["licznosci_test"].items()}
KLASY = {int(k): v for k, v in D["klasy"].items()}
C_KL = len(KLASY)
SYM = D["konfiguracja"]["symbole_klas"]
DW = D["walidacja"]
NAJ = DW["najlepsze_metod"]
NAJ_WYK = sorted(NAJ, key=lambda w: (w["N"], w["symbol"]))   # kolejność wykresu prowadzącego (rosnąco N)
DO_EW = DW["do_ewaluacji"]
WS = DW["wartosci_skryptu"]
R = D["ewaluacja"]["wyniki"][0]
AGR = D["ewaluacja"]["agregacja"]
MDD = D["model_docelowy"]
L5 = D["lab5"]
WER = D["wersje"]
NM = W.NAZWY_METOD
ACC_W = float(MDD["dokladnosc_walidacji"])
ACC_T = float(R["accuracy"])
CI = R["accuracy_ci95"]
MAC, WAZ = R["macro"], R["weighted"]
KLR = {int(k): v for k, v in R["klasy"].items()}
CM = R["macierz"]
POM = D["ewaluacja"]["najwieksze_pomylki"]
SYMB = MDD["symbol"]


def nazwa(k, wielka=False):
    t = KLASY[k]["pl"]
    return t if wielka else t[0].lower() + t[1:]


# ----------------------------------------------------------------------------------------------- fragmenty kodu
MAKS = 88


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


def linie(p):
    return [l.rstrip() for l in Path(p).read_text(encoding="utf-8").splitlines()]


def wytnij(plik, nazwa_f):
    """Definicja funkcji z pliku źródłowego (od „def nazwa(” do następnego wiersza na poziomie modułu)."""
    lin = linie(plik)
    i0 = next(i for i, l in enumerate(lin) if l.startswith(f"def {nazwa_f}("))
    i1 = next((i for i in range(i0 + 1, len(lin)) if lin[i] and not lin[i][0].isspace()), len(lin))
    blok = [l for l in lin[i0:i1] if l.strip()]
    return blok


def diff_kopii(p):
    """Blok ```diff z qc/kopia_skryptu_*.md (bez wierszy pustych)."""
    lin = linie(p)
    i1 = next(i for i, l in enumerate(lin) if l.startswith("```diff"))
    i2 = next(i for i in range(i1 + 1, len(lin)) if lin[i].startswith("```"))
    return [l for l in lin[i1 + 1:i2] if l.strip()]


try:
    _w = linie(PLIK_WAL_KOPIA)
    _a = next(i for i, l in enumerate(_w) if l.startswith("COLOR_LIST"))
    LST_WAL = dopasuj([l for l in _w[_a:] if l.strip()])
    _e = linie(PLIK_EW_KOPIA)
    _s = next(i for i, l in enumerate(_e) if "SETTINGS" in l)
    _d = next(i for i, l in enumerate(_e) if re.match(r"models\s*=\s*pd\.DataFrame", l))
    _c = next(i for i, l in enumerate(_e) if re.match(r"\s+classes\s*=", l))
    LST_SET = dopasuj(_e[_s:_d + 1] + ["", _e[_c - 1], _e[_c], "    …"])
    LST_EVAL = dopasuj(wytnij(PLIK_EW_ORYG, "evaluation"))
    LST_DIFF_W = dopasuj(diff_kopii(QC / "kopia_skryptu_walidacji.md"))
    LST_DIFF_E = dopasuj(diff_kopii(QC / "kopia_skryptu_ewaluacji.md"))
    _kl = re.search(r"classes\s*=\s*(\[[^\]]*\])", PLIK_EW_ORYG.read_text(encoding="utf-8"))
    import ast as _ast
    KLASY_PROW = _ast.literal_eval(_kl[1])
except (StopIteration, TypeError):
    raise SystemExit("Nie znaleziono oczekiwanego fragmentu w skryptach lub opisach kopii – inna budowa niż "
                     "w chwili pisania generatora.")
LST_ER = []
for _l in ER.rstrip().splitlines():
    _l = _l.rstrip()
    LST_ER += textwrap.wrap(_l, MAKS, subsequent_indent="  ") if len(_l) > MAKS else [_l]


# ----------------------------------------------------------------------------------------------- spójność
def sprawdz_spojnosc():
    """Kontrole wykonywane przez generator w czasie budowy: lista (nazwa, ok, uwagi)."""
    wyn = []
    # 1. reguła wyboru przeliczona z najlepsze_modele_metod.csv
    wiersze = [dict(model=r["model"], ACC=float(r["ACC"]), N=int(r["N"])) for r in NMM]
    wyb = sorted(w["model"] for w in W.najlepsze_walidacja(wiersze, KONF.get("regula_walidacji", "acc_n")))
    zle = [] if wyb == sorted(DO_EW) == sorted(WAL["do_ewaluacji"]) else [f"{wyb} ≠ {DO_EW}"]
    wyn.append(("reguła wyboru", not zle, zle))
    # 2. wydruk skryptu (Evaluation_results.txt) = raport z kontroli 04 (2 miejsca)
    rap = W.parsuj_raporty(ER)
    ref = W.parsuj_raporty(R["raport_2"])
    zle = [] if (len(rap) == 1 and rap[0]["klasy"] == ref[0]["klasy"] and rap[0]["accuracy"] == ref[0]["accuracy"]
                 and rap[0]["macro"] == ref[0]["macro"] and rap[0]["weighted"] == ref[0]["weighted"]) \
        else ["Evaluation_results.txt ≠ raport kontroli 04"]
    wyn.append(("wydruk skryptu", not zle, zle))
    # 3. metryki_ewaluacji.csv = dane.json
    m = MET[0]
    pary = [("Dokladnosc", ACC_T), ("Precyzja", MAC["precision"]), ("Czulosc", MAC["recall"]), ("F1", MAC["f1-score"])]
    zle = [k for k, v in pary if abs(float(m[k]) - v) > 5e-5] + ([] if m["Model"] == SYMB else ["Model"])
    wyn.append(("metryki_ewaluacji.csv", not zle, zle))
    # 4. macierz: suma = n, sumy wierszy = liczności klas, przekątna / n = dokładność
    zle = []
    if sum(map(sum, CM)) != N_TE:
        zle.append("suma macierzy ≠ n")
    if [sum(r) for r in CM] != [KL_TE[k] for k in sorted(KL_TE)]:
        zle.append("sumy wierszy ≠ liczności")
    if abs(sum(CM[i][i] for i in range(C_KL)) / N_TE - ACC_T) > 1e-12:
        zle.append("przekątna ≠ dokładność")
    wyn.append(("macierz pomyłek", not zle, zle))
    # 5. model docelowy
    zle = [] if (MD["model"] == DO_EW[0] and MD["cechy"] == R["cechy"] and MD["liczba_cech"] == R["N"]) \
        else ["model_docelowy.json ≠ dane.json"]
    wyn.append(("model docelowy", not zle, zle))
    return wyn


SPOJNOSC = sprawdz_spojnosc()


# ----------------------------------------------------------------------------------------------- rozdziały
def rozdz1():
    k = NR.r()
    f = [Naglowek("1.", "Wstęp i cel pracy", 1),
         P("Laboratorium 6 zamyka etap budowy modelu klasyfikacyjnego zmian skórnych na podstawie cech tekstury "
           "obrazu. W laboratoriach 1–3 [12–14] przygotowano obrazy z archiwum ISIC i obliczono cechy tekstury "
           "w programie MaZda, w laboratorium 4 [15] dane podzielono na zbiór treningowy i testowy oraz "
           f"uszeregowano {LC} cechy sześcioma metodami selekcji, a w laboratorium 5 [16] wytrenowano "
           f"{L5['serii']} serii modeli i wybrano najlepsze modele na podstawie walidacji krzyżowej. Celem "
           "niniejszej pracy było podsumowanie wyników walidacji, wybór najlepszego modelu i jego jednokrotna "
           "ewaluacja na niezależnym zbiorze testowym."),
         Naglowek("1.1.", "Cel i zakres zadania", 2),
         P("Zgodnie z wytycznymi prowadzącego [2] zadanie obejmowało: (1) zestawienie najlepszych modeli "
           f"{len(NAJ)} metod selekcji cech na jednym wykresie słupkowym dokładności walidacji (skrypt "
           "<i>wykresyWalidacji.py</i>); (2) wybór najlepszego modelu ogółem – o największej dokładności "
           "walidacji, a przy równej dokładności o mniejszej liczbie cech; (3) ewaluację wybranego modelu na "
           "zbiorze testowym skryptem <i>ewaluacjaModeli.py</i>: raport klasyfikacji i macierz pomyłek; "
           "(4) opis modelu miarami dokładności, precyzji, czułości i F1 z odpowiednią agregacją; "
           "(5) przygotowanie dokumentów wyników w układzie przykładu prowadzącego i niniejszego sprawozdania. "
           "Prototyp aplikacji klasyfikującej nowe obrazy jest przedmiotem następnych zajęć."),
         Naglowek("1.2.", "Miejsce w schemacie automatycznej diagnostyki", 2),
         P("W materiałach do zajęć [1] ogólna budowa automatycznego systemu diagnostyki medycznej (rys. 2.6) "
           "obejmuje: akwizycję obrazów, wstępne przetwarzanie, ekstrakcję istotnych cech diagnostycznych, cechy "
           "diagnostyczne, model klasyfikacyjny i diagnozę. Laboratoria 1–5 objęły etapy od akwizycji obrazów do "
           "zbudowania modeli. Niniejsza praca dotyczy ostatniego ogniwa bloku „model klasyfikacyjny”: wybrania "
           "jednego modelu i oceny, jakiej jakości diagnozy można się po nim spodziewać. Przebieg prac "
           f"przedstawia rysunek {k}.")]
    f += rys(k, "Schemat prac w laboratorium 6", RYS / "schemat.png", 440, ZR_WL)
    f += [P(f"Górny wiersz schematu to etap walidacji, wykonywany wyłącznie na zbiorze treningowym ({n(N_TR)} "
            f"obrazów): z {L5['serii']} serii laboratorium 5 pozostaje {len(NAJ)} najlepszych modeli metod "
            f"selekcji, a z nich – jeden model, <i>{kod_html(SYMB)}</i>. Dolny wiersz to etap ewaluacji: "
            f"wybrany model jest jednokrotnie oceniany na zbiorze testowym ({n(N_TE)} obrazów), a jego opis "
            "(miary jakości i macierz pomyłek) jest wejściem prototypu aplikacji w laboratorium 7."),
          Naglowek("1.3.", "Walidacja a ewaluacja", 2),
          P("Prowadzący rozróżnia dwa etapy oceny modelu. <b>Walidacja</b> jest oceną tymczasową, wykonywaną na "
            f"zbiorze walidacyjnym – w naszym przypadku {L5['cv']}-krotną walidacją krzyżową na zbiorze "
            "treningowym – i służy do wyboru spośród wielu wersji modelu (klasyfikator, hiperparametry, liczba "
            "cech, metoda selekcji). <b>Ewaluacja</b> (testowanie) to jednokrotna ocena najlepszego modelu na "
            "niezależnym zbiorze testowym, który nie brał udziału ani w uczeniu, ani w wyborze. Jej wynik "
            "opisuje, czego można się spodziewać po modelu w praktyce, dlatego nie wolno na jego podstawie "
            "zmieniać wyboru modelu – zbiór testowy przestałby wtedy być niezależny [8, 9]."),
          P("Wynika stąd kolejność prac w niniejszym laboratorium: najpierw wybór na podstawie walidacji "
            "(rozdział 3), a dopiero potem – jeden raz – ewaluacja wybranego modelu (rozdział 4).")]
    return f


def rozdz2():
    t1, r1, t2 = NR.t(), NR.r(), NR.t()
    f = [Naglowek("2.", "Dane wejściowe", 1),
         P(f"Danymi wejściowymi są wyniki laboratorium 5 [16]: tabela najlepszych modeli {L5['serii']} serii "
           f"(6 metod selekcji × 6 klasyfikatorów, {n(L5['trenowan'])} trenowań w walidacji krzyżowej, "
           f"N = {L5['k_min']}, …, {L5['k_max']} cech), zapisane modele (pliki <i>.sav</i> – cały potok "
           f"scikit-learn {kod_html(WER['lab5']['scikit_learn'])}) i pliki danych <i>DATA_&lt;METODA&gt;_TEST.csv</i>. "
           f"Z tabeli przejęto {len(NAJ)} wierszy oznaczonych jako najlepszy model metody selekcji; modele i pliki "
           "skopiowano bez zmian (sumy kontrolne sha256), a projekt laboratorium 5 pozostał tylko do odczytu."),
         P(f"Zbiór testowy liczy {n(N_TE)} obrazów. Każdy plik testowy zawiera {LC} cech w kolejności rankingu "
           f"swojej metody selekcji i kolumnę <i>F</i> z etykietą klasy (0–{C_KL - 1}); dane przetworzono "
           "w laboratorium 4 tak samo jak zbiór treningowy. Do tej pory zbioru testowego nie używano – w tym "
           "laboratorium wczytywany jest tylko plik metody wybranego modelu. Liczności klas obu zbiorów "
           f"zestawiono w tabeli {t1} i na rysunku {r1}.")]
    w = [["Klasa", "Nazwa", "Trening", "Udział [%]", "Test", "Udział [%]"]]
    for k in sorted(KLASY):
        w.append([k, KLASY[k]["pl"], n(KL_TR[k]), dz(100 * KL_TR[k] / N_TR, 1), n(KL_TE[k]),
                  dz(100 * KL_TE[k] / N_TE, 1)])
    w.append(["", "Razem", n(sum(KL_TR.values())), dz(100, 1), n(sum(KL_TE.values())), dz(100, 1)])
    f += tabela(t1, "Liczności klas w zbiorze treningowym i testowym", w, [0.5, 2.0, 0.9, 0.9, 0.9, 0.9],
                "opracowanie własne na podstawie sprawozdanie/dane.json (klucz zbiory).", "CLRRRR")
    kmx = max(KL_TE, key=lambda x: KL_TE[x])
    kmn = min(KL_TE, key=lambda x: KL_TE[x])
    f += [P(f"W zbiorze testowym najliczniejsza jest klasa {kmx} – {nazwa(kmx)} ({n(KL_TE[kmx])} obrazów, "
            f"{dz(AGR['udzial_max_proc'], 1)}%), najmniej liczna – klasa {kmn}, {nazwa(kmn)} ({n(KL_TE[kmn])}, "
            f"{dz(AGR['udzial_min_proc'], 1)}%). Proporcje obu zbiorów są zbliżone, choć nie identyczne. "
            f"Wyznaczają one dwa poziomy odniesienia dla dokładności: losowe przypisywanie jednej z {C_KL} klas "
            f"daje ok. {dz(ZB['poziom_losowy'], 2)}, a wskazywanie zawsze najliczniejszej klasy zbioru testowego – "
            f"{dz(ZB['poziom_najliczniejszej_test'], 3)}.")]
    f += rys(r1, "Udziały i liczności klas w zbiorze treningowym i testowym", RYS / "klasy_test.png", 430, ZR_WL)
    f += [P(f"Rysunek {r1} pokazuje, że żadna klasa nie dominuje: udziały klas zbioru testowego mieszczą się "
            f"między {dz(AGR['udzial_min_proc'], 1)}% a {dz(AGR['udzial_max_proc'], 1)}%, a ich różnica "
            f"({dz(AGR['roznica_pp'], 1)} p.p.) decyduje o sposobie agregacji miar (podrozdział 4.2)."),
          P("Skrypt ewaluacji prowadzącego podpisuje wiersze i kolumny macierzy pomyłek skrótami klas. Prowadzący "
            f"ma {len(KLASY_PROW)} klasy, o tej samej kolejności co nasze klasy 0–{len(KLASY_PROW) - 1}; nasza "
            f"klasa {C_KL - 1} nie ma odpowiednika w jego danych i otrzymała skrót <i>{kod_html(SYM[-1])}</i> "
            f"(tabela {t2}).")]
    w2 = [["Etykieta", "Skrót u prowadzącego", "Skrót w kopii skryptu", "Nazwa polska", "Nazwa łacińska"]]
    for k in sorted(KLASY):
        w2.append([k, KLASY_PROW[k] if k < len(KLASY_PROW) else "–", SYM[k], KLASY[k]["pl"],
                   f"<i>{KLASY[k]['lac']}</i>"])
    f += tabela(t2, "Skróty klas w macierzy pomyłek", w2, [0.6, 1.0, 1.0, 1.6, 1.8],
                "opracowanie własne na podstawie skryptu prowadzącego (lista classes) i sprawozdanie/dane.json.",
                "CCCLL")
    return f


def rozdz3():
    t1, l1, r1, r2, t2 = NR.t(), NR.l(), NR.r(), NR.r(), NR.t()
    accs = sorted({w["ACC"] for w in NAJ})
    rowne = len(accs) == 1
    ns = [w["N"] for w in NAJ_WYK]
    f = [Naglowek("3.", "Podsumowanie walidacji", 1),
         Naglowek("3.1.", "Wyniki walidacji", 2),
         P(f"Najlepsze modele {len(NAJ)} metod selekcji (reguła laboratorium 5: największa dokładność walidacji "
           f"w serii, przy remisie mniejsza liczba cech) zestawiono w tabeli {t1}. Dokładność ACC jest wartością "
           "z pliku <i>UCZENIE</i> zapisaną przez skrypt prowadzącego z dwoma miejscami po przecinku; jest to "
           "średnia dokładność z podziałów walidacji krzyżowej na zbiorze treningowym.")]
    w = [["Symbol modelu", "Metoda selekcji", "Klasyfikator", "ACC", "N", "Hiperparametry"]]
    for x in NAJ_WYK:
        w.append([kod_html(x["symbol"]), NM.get(x["metoda_selekcji"], x["metoda_selekcji"]), x["klasyfikator"],
                  dz(x["ACC"], 2), x["N"], kod_html(x["hiperparametry_czytelnie"])])
    szare = [i + 1 for i, x in enumerate(NAJ_WYK) if x["model"] in DO_EW]
    f += tabela(t1, "Najlepsze modele metod selekcji – wyniki walidacji krzyżowej", w, [1.2, 0.8, 0.8, 0.5, 0.4, 2.8],
                "opracowanie własne na podstawie wyniki/WYNIKI WALIDACJI/najlepsze_modele_metod.csv "
                "i qc/walidacja.json.", "LLCRRL", szare=szare)
    f += [P((f"Każdy z {len(NAJ)} modeli osiągnął tę samą dokładność walidacji, {dz(accs[0], 2)}, " if rowne else
             f"Dokładność walidacji wynosi od {dz(accs[0], 2)} do {dz(accs[-1], 2)}, ")
            + f"przy liczbie cech od {min(ns)} do {max(ns)}. "
            + "Wśród najlepszych modeli przeważa las losowy (RF): "
            + f"{sum(1 for x in NAJ if x['klasyfikator'] == 'RF')} z {len(NAJ)}. Wiersz modelu wybranego "
            "w podrozdziale 3.2 wyróżniono szarym tłem."),
          P("Wykres zbiorczy przygotowano skryptem prowadzącego <i>wykresyWalidacji.py</i>. W jego kopii "
            "roboczej wpisano listy symboli modeli (w kolejności rosnącej liczby cech, jak w przykładzie "
            "prowadzącego), dokładności w procentach, etykiet nad słupkami i ich pozycji oraz zakres osi Y "
            f"(listing {l1}).")]
    zy = WS["zakres_y"]
    f += [P(f"Zakres osi Y w oryginale (77–82) dobrano do dokładności prowadzącego (78–81%); przy naszych "
            f"{n(WS['acc'][0])}% słupki znalazłyby się poza wykresem. Zakres wyznaczono według tej samej zasady – "
            f"minimum − 1 … maksimum + 1, nie węższy niż 5 punktów – co daje {zy[0]}–{zy[1]}. Zmienione są "
            "wyłącznie liczby w wywołaniu, a nie logika skryptu (podrozdział 4.1). Wynik skryptu przedstawia "
            f"rysunek {r1}.")]
    f += [lst_blok(LST_WAL, l1, "Wypełnione dane skryptu wykresyWalidacji.py (kopia robocza)", ZR_SKRYPT_DANE)]
    f += rys(r1, "Wyniki walidacji modeli", P_WYKRES_WAL, 235, ZR_SKRYPT_DANE)
    f += [P(f"Rysunek {r1} jest odpowiednikiem rysunku z dokumentu wyników prowadzącego: sześć słupków "
            "w kolorach skryptu, etykiety nad słupkami i podpisy osi X obrócone o 90°. "
            + ("Ponieważ wszystkie słupki mają tę samą wysokość, wykres nie wskazuje zwycięzcy – o wyborze "
               "decyduje druga część reguły, czyli liczba cech. " if rowne else "")
            + f"Ze względu na wąski zakres osi Y rysunek {r1} nie pokazuje odległości od poziomów odniesienia; "
            f"uzupełnia go rysunek {r2} z pełną osią, liczbą cech i poziomem losowym.")]
    f += rys(r2, "Najlepsze modele metod selekcji – dokładność walidacji i liczba cech", RYS / "walidacja_slupki.png",
             430, ZR_WL)
    f += [P(f"Na rysunku {r2} widać, że dokładność {dz(accs[-1], 2)} "
            + ("ponad dwukrotnie przewyższa" if accs[-1] > 2 * ZB["poziom_najliczniejszej_train"] else
               "wyraźnie przewyższa")
            + f" poziom losowy ({dz(ZB['poziom_losowy'], 2)}) i udział najliczniejszej klasy zbioru treningowego "
            f"({dz(ZB['poziom_najliczniejszej_train'], 3)}). Modele różnią się natomiast liczbą cech: od {min(ns)} "
            f"do {max(ns)}. Wyróżniony słupek to model wybrany regułą.")]

    # 3.2
    md = MDD
    blad = DW["blad_std_walidacji"]
    f += [Naglowek("3.2.", "Wybór najlepszego modelu", 2),
          P("Najlepszy model ogółem wybrano tą samą regułą co w laboratorium 5 i na zajęciach: (1) największa "
            "dokładność walidacji (wartość z pliku <i>UCZENIE</i>, 2 miejsca po przecinku); (2) przy równej "
            "dokładności – mniejsza liczba cech, „bo model jest prostszy”; (3) przy równej dokładności i liczbie "
            "cech – wszystkie takie modele (tak było w przykładzie prowadzącego: dwa modele po 81% i po 23 "
            "cechy)."),
          P((f"Każdy z {len(NAJ)} modeli ma dokładność {dz(DW['max_acc'], 2)}. " if rowne else
             f"Największą dokładność, {dz(DW['max_acc'], 2)}, mają modele: "
             f"{lista_i(W.symbol(x) for x in DW['remis_acc'])}. ")
            + f"Różnice między nimi są mniejsze niż krok zaokrąglenia zapisu (0,01) i mniejsze niż błąd "
            f"standardowy oszacowania dokładności przy n = {n(N_TR)}, wynoszący ok. {dz(blad, 3)}; nie są więc "
            f"rozróżnialne. Rozstrzyga liczba cech: wybrano model <b>{kod_html(md['symbol'])}</b> "
            f"({NM.get(md['metoda_selekcji'])}, {md['klasyfikator']}, {md['liczba_cech']} cech) – "
            + ("ten sam, który w laboratorium 5 wskazano jako najlepszy ogółem." if DW["zgodne_z_lab5"] else
               "inny niż wskazany w laboratorium 5.")
            + f" Jego opis zawiera tabela {t2}.")]
    c = md["cechy"]
    pol = (len(c) + 1) // 2
    w2 = [["Poz.", "Cecha", "Poz.", "Cecha"]]
    for i in range(pol):
        w2.append([i + 1, kod_html(c[i]), (i + pol + 1) if i + pol < len(c) else "",
                   kod_html(c[i + pol]) if i + pol < len(c) else ""])
    w2.append(["", f"<b>Klasyfikator:</b> {md['klasyfikator']}; <b>hiperparametry:</b> "
                   f"{kod_html(md['hiperparametry'])}", "", f"<b>Dokładność walidacji:</b> {dz(md['dokladnosc_walidacji'], 2)}"])
    f += tabela(t2, f"Model {kod_html(md['symbol'])} – cechy w kolejności rankingu SBS i hiperparametry", w2,
                [0.4, 2.0, 0.4, 2.0], "opracowanie własne na podstawie wyniki/model_docelowy.json.", "CLCL")
    f += [P(f"Model używa {md['liczba_cech']} pierwszych cech rankingu metody "
            f"{NM.get(md['metoda_selekcji'])} – w tej kolejności muszą one trafić do metody <i>predict</i>, "
            "bo model jest zapisanym potokiem scikit-learn, który oczekuje kolumn w porządku z uczenia. "
            "Las losowy składa się z drzew o ograniczonej głębokości [4].")]
    f += [P("<b>Dlaczego nie ewaluacja wszystkich sześciu modeli.</b> Rozważono wariant, w którym regułą jest "
            f"tylko największa dokładność – wtedy na zbiór testowy trafiłby każdy z {len(DW['remis_acc'])} modeli "
            "z remisu. Odrzucono go z dwóch powodów: jest sprzeczny z regułą stosowaną w laboratorium 5 (remis "
            "rozstrzyga mniejsza liczba cech), a przede wszystkim zamieniłby zbiór testowy w narzędzie wyboru "
            "modelu. Prowadzący podkreśla, że ewaluację wykonuje się jeden raz, na modelu wybranym walidacją; "
            "wybór „najlepszego na teście” spośród kilku modeli dałby ocenę zawyżoną [9].")]
    return f


def rozdz4():
    l1, l2, l3, l4 = NR.l(), NR.l(), NR.l(), NR.l()
    ok_w = WAL["skrypt"]["kopia"]["struktura_zgodna"]
    ok_e = EW["skrypt"]["kopia"]["struktura_zgodna"]
    zm_w = WAL["skrypt"]["kopia"]["zmiany"]
    zm_e = EW["skrypt"]["kopia"]["zmiany"]
    od = ODT["ewaluacja"]
    wart = EW["skrypt"]["wartosci"]
    f = [Naglowek("4.", "Ewaluacja na zbiorze testowym", 1),
         Naglowek("4.1.", "Procedura", 2),
         P("Ewaluację wykonano skryptem prowadzącego <i>ewaluacjaModeli.py</i>, tak jak na zajęciach: do "
           "katalogu roboczego skopiowano skrypt, wybrany model i jego plik testowy, a następnie wypełniono "
           "słownik <i>models</i> w sekcji <i>SETTINGS</i> – nazwa pliku modelu, liczba cech i plik testowy, "
           "w tej samej kolejności wierszy (listing "
           f"{l1}). Model <i>{kod_html(wart['nazwy_modeli'][0])}</i> korzysta z {wart['liczby_cech'][0]} pierwszych "
           f"kolumn pliku <i>{kod_html(wart['pliki_testowe'][0])}</i>, czyli z tego samego rankingu, na którym "
           "był uczony.")]
    f += [lst_blok(LST_SET, l1, "Sekcja SETTINGS i lista classes skryptu ewaluacjaModeli.py (kopia robocza)",
                   ZR_SKRYPT_DANE)]
    f += [P(f"Logika skryptu pozostała bez zmian (listing {l2}): dla każdego wiersza słownika skrypt wczytuje "
            "model (<i>pickle.load</i>), plik testowy (separator „;”), bierze zadaną liczbę pierwszych kolumn "
            "cech i ostatnią kolumnę jako klasę rzeczywistą, wywołuje <i>predict</i>, drukuje raport "
            "klasyfikacji (<i>classification_report</i>) i rysuje macierz pomyłek.")]
    f += [lst_blok(LST_EVAL, l2, "Funkcja evaluation() skryptu ewaluacjaModeli.py (oryginał)", ZR_SKRYPT)]
    f += [P("Poza listami wskazanymi przez prowadzącego dwa miejsca skryptów zależą od jego danych: zakres osi Y "
            "wykresu walidacji (77–82, pod jego 78–81%) i lista <i>classes</i> z czterema skrótami jego klas. "
            "Bez ich zmiany wykres walidacji byłby pusty, a piąty wiersz i kolumna macierzy pomyłek (BCC) nie "
            "miałyby opisu. Podstawiono liczby i napisy tego samego rodzaju, co potwierdza porównanie drzew "
            "składni (AST) oryginału i kopii po zamaskowaniu podstawień: "
            f"<i>wykresyWalidacji.py</i> – {len(zm_w)} {odm(len(zm_w), 'podstawienie', 'podstawienia', 'podstawień')}, "
            f"struktura {'ZGODNA' if ok_w else 'NIEZGODNA'}; <i>ewaluacjaModeli.py</i> – {len(zm_e)} "
            f"{odm(len(zm_e), 'podstawienie', 'podstawienia', 'podstawień')}, struktura "
            f"{'ZGODNA' if ok_e else 'NIEZGODNA'}. Różnice między oryginałami a kopiami przedstawiają listingi "
            f"{l3} i {l4}.")]
    f += [lst_blok(LST_DIFF_W, l3, "Różnice: oryginał a kopia robocza skryptu wykresyWalidacji.py", ZR_WL),
          lst_blok(LST_DIFF_E, l4, "Różnice: oryginał a kopia robocza skryptu ewaluacjaModeli.py", ZR_WL)]
    f += [P("Skrypty uruchamiano tak jak polecenie „Run file” w środowisku Spyder: w katalogu roboczym, "
            "z zapisem rysunków w chwili <i>plt.show()</i> (macierz pomyłek) i na końcu skryptu (wykres "
            "walidacji, który nie wywołuje <i>show()</i>), a wydruk konsoli zapisano do pliku "
            "<i>Evaluation_results.txt</i> bez kodów czyszczenia konsoli. <b>Ewaluację wykonano jeden raz</b>, "
            "wyłącznie dla wybranego modelu."),
          P("Przed ewaluacją sprawdzono środowisko i sposób uruchamiania na przykładzie prowadzącego: jego "
            "oryginalny skrypt, bez żadnych zmian, uruchomiono na jego modelach "
            f"({lista_i(od['modele'])}) i jego zbiorach testowych. Otrzymane raporty "
            f"({od['raportow_odtworzonych']} z {od['raportow_prowadzacego']}) są "
            f"{'identyczne' if od['stan'] == 'IDENTYCZNE' else 'RÓŻNE'} "
            "z jego plikiem <i>Evaluation_results.txt</i> (scikit-learn "
            f"{kod_html(WER['scikit_learn'])}). Potwierdza to, że te same wersje bibliotek i ten sam sposób "
            "uruchamiania dają wyniki prowadzącego.")]

    # 4.2
    f += [Naglowek("4.2.", "Miary jakości", 2),
          P("Dla klasy k oznaczono: TP<sub>k</sub> – obrazy klasy k zaklasyfikowane poprawnie, FP<sub>k</sub> – "
            "obrazy innych klas przypisane do klasy k, FN<sub>k</sub> – obrazy klasy k przypisane do innych klas, "
            f"TN<sub>k</sub> – pozostałe obrazy; n = {n(N_TE)}, K = {C_KL}. Stosowane miary [5, 6]:"),
          wzor("ACC = (Σ<sub>k</sub> TP<sub>k</sub>) / n &nbsp;&nbsp;(dokładność),"),
          wzor("P<sub>k</sub> = TP<sub>k</sub> / (TP<sub>k</sub> + FP<sub>k</sub>) &nbsp;&nbsp;(precyzja),"
               " &nbsp;&nbsp;&nbsp; R<sub>k</sub> = TP<sub>k</sub> / (TP<sub>k</sub> + FN<sub>k</sub>) "
               "&nbsp;&nbsp;(czułość),"),
          wzor("F1<sub>k</sub> = 2 · P<sub>k</sub> · R<sub>k</sub> / (P<sub>k</sub> + R<sub>k</sub>),"
               " &nbsp;&nbsp;&nbsp; S<sub>k</sub> = TN<sub>k</sub> / (TN<sub>k</sub> + FP<sub>k</sub>) "
               "&nbsp;&nbsp;(swoistość)."),
          P("Precyzja odpowiada na pytanie, jaka część obrazów przypisanych do klasy rzeczywiście do niej należy, "
            "czułość – jaka część obrazów klasy została rozpoznana, a swoistość – jaka część obrazów innych klas "
            "nie została do niej przypisana. Miary klas łączy się w jedną wartość na dwa sposoby:"),
          wzor("M<sub>macro</sub> = (1/K) · Σ<sub>k</sub> M<sub>k</sub>, &nbsp;&nbsp;&nbsp; "
               "M<sub>weighted</sub> = Σ<sub>k</sub> (n<sub>k</sub> / n) · M<sub>k</sub>,"),
          P("gdzie n<sub>k</sub> jest liczbą obrazów klasy k. Średnia makro traktuje każdą klasę jednakowo, "
            "średnia ważona – proporcjonalnie do liczności. Według wskazówki prowadzącego przy klasach "
            "zrównoważonych stosuje się agregację makro, a przy wyraźnej nierównowadze („co najmniej 10% "
            "różnicy”) – ważoną. Różnicę odczytano jako różnicę udziałów klasy najliczniejszej i najmniej licznej "
            f"w punktach procentowych: {dz(AGR['udzial_max_proc'], 1)}% − {dz(AGR['udzial_min_proc'], 1)}% = "
            f"{dz(AGR['roznica_pp'], 1)} p.p. {'&lt;' if AGR['roznica_pp'] < AGR['prog_pp'] else '≥'} "
            f"{dz(AGR['prog_pp'], 0)} p.p., zatem zastosowano agregację "
            f"<b>{'makro' if AGR['agregacja'] == 'macro' else 'ważoną'}</b>."),
          P(f"Możliwe jest też odczytanie względne: iloraz liczności klas skrajnych wynosi "
            f"{dz(AGR['iloraz_max_min'], 2)}, co wskazywałoby średnią ważoną. Na dwóch miejscach po przecinku, "
            "z jakimi drukuje je skrypt, obie średnie są jednak "
            + ("równe" if all(round(MAC[k], 2) == round(WAZ[k], 2) for k in ("precision", "recall", "f1-score"))
               else "różne")
            + f" (makro: {dz(MAC['precision'])} / {dz(MAC['recall'])} / {dz(MAC['f1-score'])}, ważona: "
            f"{dz(WAZ['precision'])} / {dz(WAZ['recall'])} / {dz(WAZ['f1-score'])} – precyzja / czułość / F1), "
            "więc wniosek nie zależy od przyjętego odczytania.")]
    return f


def rozdz4_3():
    l1, t1, r1, r2, t2, r3 = NR.l(), NR.t(), NR.r(), NR.r(), NR.t(), NR.r()
    m = MET[0]
    f = [Naglowek("4.3.", "Wyniki", 2),
         P(f"Wydruk skryptu prowadzącego zapisany w pliku <i>Evaluation_results.txt</i> przedstawia listing {l1}. "
           "Etykiety 0–4 w raporcie to numery klas z tabeli 2. Ostatni wiersz – uwagę o agregacji – dopisano "
           "po wydruku skryptu, tak jak w pliku prowadzącego.")]
    f += [lst_blok(LST_ER, l1, "Raport klasyfikacji modelu – plik Evaluation_results.txt",
                   "skrypt prowadzącego (wydruk), opracowanie własne (uwaga o agregacji).")]
    w = [["Model", "Dokładność", "Precyzja", "Czułość", "F1"],
         [kod_html(m["Model"]), dz(float(m["Dokladnosc"])), dz(float(m["Precyzja"])), dz(float(m["Czulosc"])),
          dz(float(m["F1"]))]]
    f += [P(f"Miary z raportu, w układzie tabeli z dokumentu wyników prowadzącego, zestawiono w tabeli {t1}.")]
    f += tabela(t1, f"Wyniki ewaluacji (agregacja {'makro' if AGR['agregacja'] == 'macro' else 'ważona'})", w,
                [1.4, 1, 1, 1, 1], "opracowanie własne na podstawie wyniki/WYNIKI EWALUACJI/Evaluation_results.txt "
                "i metryki_ewaluacji.csv.", "LRRRR", szare=[1])
    f += [P(f"Model poprawnie klasyfikuje {dz(100 * ACC_T, 1)}% obrazów testowych "
            f"({sum(CM[i][i] for i in range(C_KL))} z {n(N_TE)}). Dokładniej, z czterema miejscami: dokładność "
            f"{dz(ACC_T, 4)}, precyzja {dz(MAC['precision'], 4)}, czułość {dz(MAC['recall'], 4)}, F1 "
            f"{dz(MAC['f1-score'], 4)}. Precyzja, czułość i F1 są zbliżone, co oznacza, że model nie faworyzuje "
            "wyraźnie ani trafności przypisań, ani wykrywalności klas. Przy jednym modelu tabela nie służy do "
            "wyboru (kolejność: dokładność → czułość → F1), lecz do opisu modelu docelowego."),
          P(f"Macierz pomyłek narysowaną przez skrypt prowadzącego przedstawia rysunek {r1}, a rysunek {r2} – tę "
            "samą macierz z nazwami klas i udziałami w wierszach.")]
    f += rys(r1, f"Macierz pomyłek modelu {kod_html(SYMB)} (skrypt prowadzącego)",
             W.WYNIKI_EW / f"MODEL_{SYMB}.png", 215, ZR_SKRYPT_DANE)
    pr = POM[0]
    f += [P(f"Wiersze macierzy na rysunku {r1} odpowiadają klasie rzeczywistej, kolumny – przewidywanej; "
            "liczby na przekątnej to obrazy sklasyfikowane poprawnie. Element przekątnej jest największy "
            f"w swoim wierszu dla klas {wylicz([SYM[i] for i in range(C_KL) if CM[i][i] == max(CM[i])])}; "
            "w pozostałych wierszach przeważa pomyłka: "
            + "; ".join(f"{SYM[i]} → {SYM[CM[i].index(max(CM[i]))]} ({max(CM[i])} wobec {CM[i][i]} poprawnych)"
                        for i in range(C_KL) if CM[i][i] != max(CM[i])) + ".")]
    f += rys(r2, "Macierz pomyłek – liczby obrazów i udziały w wierszach", RYS / "macierz_pomylek.png", 450, ZR_WL)
    f += [P(f"Prawa część rysunku {r2} pokazuje na przekątnej czułość każdej klasy. Najlepiej rozpoznawane są "
            f"{nazwa(max(KLR, key=lambda k: KLR[k]['recall']))} "
            f"({dz(100 * max(v['recall'] for v in KLR.values()), 1)}%) i "
            f"{nazwa(sorted(KLR, key=lambda k: -KLR[k]['recall'])[1])} "
            f"({dz(100 * sorted((v['recall'] for v in KLR.values()), reverse=True)[1], 1)}%), najsłabiej – "
            f"{nazwa(min(KLR, key=lambda k: KLR[k]['recall']))} "
            f"({dz(100 * min(v['recall'] for v in KLR.values()), 1)}%). Miary dla klas zestawiono w tabeli {t2}.")]
    w2 = [["Klasa", "Skrót", "Precyzja", "Czułość", "F1", "Swoistość", "Liczność"]]
    for k in sorted(KLR):
        v = KLR[k]
        w2.append([f"{k} – {KLASY[k]['pl']}", SYM[k], dz(v["precision"]), dz(v["recall"]), dz(v["f1"]),
                   dz(v["specificity"]), n(v["support"])])
    w2.append(["Średnia makro", "", dz(MAC["precision"]), dz(MAC["recall"]), dz(MAC["f1-score"]), "", n(N_TE)])
    w2.append(["Średnia ważona", "", dz(WAZ["precision"]), dz(WAZ["recall"]), dz(WAZ["f1-score"]), "", n(N_TE)])
    f += tabela(t2, "Miary jakości dla klas na zbiorze testowym", w2, [2.0, 0.6, 0.8, 0.8, 0.8, 0.8, 0.8],
                "opracowanie własne na podstawie qc/ewaluacja.json (kontrola niezależna 04) "
                "i Evaluation_results.txt.", "LCRRRRR")
    sw = sorted(KLR, key=lambda k: KLR[k]["specificity"])
    f += [P(f"Precyzja, czułość i F1 w tabeli {t2} są równe wartościom z raportu skryptu (listing {l1}); "
            "swoistość obliczono dodatkowo z macierzy pomyłek. Swoistość wszystkich klas jest wysoka – od "
            f"{dz(KLR[sw[0]]['specificity'])} ({SYM[sw[0]]}) do {dz(KLR[sw[-1]]['specificity'])} ({SYM[sw[-1]]}) – "
            "ponieważ przy pięciu klasach większość obrazów należy do „innych” klas. "
            + (f"Najwyższa precyzja i najwyższa swoistość przypadają na tę samą klasę, {SYM[sw[-1]]}: model "
               f"rzadko ją wskazuje ({R['y_pred_licznosci'][str(sw[-1])]} wskazań przy {KL_TE[sw[-1]]} obrazach "
               "tej klasy), więc wskazania te są względnie trafne, ale wiele jej obrazów pozostaje "
               "nierozpoznanych (niska czułość). "
               if max(KLR, key=lambda k: KLR[k]["precision"]) == sw[-1] else "")
            + f"Ilustruje to rysunek {r3}.")]
    f += rys(r3, "Miary jakości dla klas – precyzja, czułość, F1 i swoistość", RYS / "metryki_klas.png", 430, ZR_WL)
    f += [P(f"Na rysunku {r3} linia przerywana oznacza dokładność ogólną ({dz(ACC_T)}). Powyżej niej znajduje się "
            f"czułość klas {wylicz([SYM[k] for k in sorted(KLR) if KLR[k]['recall'] > ACC_T])}, poniżej – "
            f"{wylicz([SYM[k] for k in sorted(KLR) if KLR[k]['recall'] <= ACC_T])}."
            + (" Dla czerniaka (MM) wszystkie trzy miary są poniżej dokładności ogólnej."
               if all(KLR[2][x] < ACC_T for x in ("precision", "recall", "f1")) else ""))]
    return f


def rozdz4_4():
    r1 = NR.r()
    nz = lambda p: f"{SYM[p['rzeczywista']]} → {SYM[p['przewidywana']]} ({p['liczba']})"  # noqa: E731
    p0, p1, p2 = POM[:3]
    mm = KLR[2]
    f = [Naglowek("4.4.", "Interpretacja", 2),
         P(f"Najczęstsze pomyłki to: {wylicz([nz(p) for p in POM[:3]])}. Pierwsza z nich jest najważniejsza "
           f"klinicznie: {p0['liczba']} z {KL_TE[p0['rzeczywista']]} czerniaków "
           f"({dz(100 * p0['liczba'] / KL_TE[p0['rzeczywista']], 1)}%) model uznał za znamię barwnikowe, czyli "
           "zmianę łagodną – są to wyniki fałszywie ujemne dla najgroźniejszej klasy. Czułość dla czerniaka "
           f"wynosi zaledwie {dz(mm['recall'])}. Pomyłki zachodzą też w drugą stronę – {nz(p2)} – co "
           "wskazuje, że cechy tekstury słabo rozdzielają te dwie klasy barwnikowe. Druga grupa pomyłek dotyczy "
           f"raków skóry: {nz(p1)} oraz BCC → SCC ({CM[4][3]}) – "
           "SCC i BCC są mylone wzajemnie częściej niż z pozostałymi klasami."),
         P(f"Dokładność na zbiorze testowym wynosi {dz(ACC_T, 4)}, a jej 95% przedział ufności Wilsona [7] – "
           f"{dz(CI[0], 3)}–{dz(CI[1], 3)} (n = {n(N_TE)}). Przedział ten leży wyraźnie powyżej poziomów "
           f"odniesienia: klasyfikacji losowej ({dz(ZB['poziom_losowy'], 2)}) i wskazywania zawsze najliczniejszej "
           f"klasy ({dz(ZB['poziom_najliczniejszej_test'], 3)}). Współczynnik kappa Cohena [10], który uwzględnia "
           f"zgodność przypadkową, wynosi {dz(R['kappa'], 2)}: jest dodatni, ale niski. Model ma więc wartość "
           "informacyjną, lecz daleko mu do zastosowania diagnostycznego."
           f" Porównanie z walidacją przedstawia rysunek {r1}.")]
    f += rys(r1, "Dokładność walidacji a dokładność na zbiorze testowym", RYS / "walidacja_vs_test.png", 410, ZR_WL)
    f += [P(f"Dokładność spadła z {dz(ACC_W, 2)} w walidacji do {dz(ACC_T, 2)} na zbiorze testowym (różnica "
            f"{dz(D['ewaluacja']['roznica_walidacja_test'], 3)}). Spadek jest oczekiwany: hiperparametry, liczbę "
            "cech i sam model wybrano na tych samych podziałach walidacji krzyżowej, na których oszacowano "
            f"dokładność, a wybór spośród {L5['serii']} serii i {len(NAJ)} metod premiuje modele, którym podziały "
            "„sprzyjały”. Walidacja jest więc oszacowaniem optymistycznym [8, 9], a zbiór testowy – nieużywany "
            "przy wyborze – daje ocenę nieobciążoną tym wyborem. "
            + (f"Przedziały ufności z rysunku {r1} częściowo się pokrywają (dolna granica dla walidacji ok. "
               f"{dz(ACC_W - 1.96 * DW['blad_std_walidacji'], 3)}, górna dla testu {dz(CI[1], 3)}), więc różnica "
               "jest porównywalna ze zmiennością losową oszacowań."
               if ACC_W - 1.96 * DW["blad_std_walidacji"] < CI[1] else
               f"Przedziały ufności z rysunku {r1} są rozłączne, więc różnica przekracza zmienność losową.")),
          P("Niska dokładność bezwzględna nie wynika z błędu w przetwarzaniu – potwierdza to kontrola niezależna "
            "(rozdział 5) – lecz z ograniczonej informacji, jaką niosą cechy tekstury obrazów w skali szarości "
            "dla pięciu klas, z których części (znamię i czerniak, SCC i BCC) bywają podobne także w ocenie "
            "wzrokowej.")]
    return f


def rozdz5():
    t = NR.t()
    od = ODT["ewaluacja"]
    kw = WAL["skrypt"]["kopia"]
    ke = EW["skrypt"]["kopia"]
    por = R["porownanie"]
    sp_ok = all(x[1] for x in SPOJNOSC)
    if KK:
        prob = KK.get("problemy") or []
        wyn_kk = "WSZYSTKO OK" if KK.get("wszystko_ok") else f"problemy: {len(prob)}"
    else:
        wyn_kk = "wykonywana po zbudowaniu sprawozdania (p. 8 zadania)"
    if KN:
        rozb = KN.get("rozbieznosci") or []
        wyn_kn = str(KN.get("wynik", "")) + (f"; rozbieżności: {len(rozb)}" if rozb else "")
    else:
        rozb, wyn_kn = [], "wykonywana po zbudowaniu sprawozdania (p. 8 zadania)"
    w = [["Kontrola", "Zakres sprawdzenia", "Wynik"],
         ["01 – odtworzenie przykładu prowadzącego",
          "oryginalny skrypt ewaluacji bez zmian na modelach i zbiorach testowych prowadzącego; porównanie "
          "raportów z jego plikiem Evaluation_results.txt; odtworzenie jego wykresu walidacji",
          f"{od['stan']} ({od['raportow_odtworzonych']}/{od['raportow_prowadzacego']} raportów); wykres: "
          f"{ODT['wykres_walidacji']['stan']}"],
         ["03 – kopia wykresyWalidacji.py",
          "AST oryginału = AST kopii po zamaskowaniu podstawień (zmienione tylko dane)",
          f"struktura {'ZGODNA' if kw['struktura_zgodna'] else 'NIEZGODNA'}; podstawień: {len(kw['zmiany'])}"],
         ["03 – reguła wyboru",
          "najlepszy model ogółem wg reguły „max ACC → mniej cech → wszystkie”; zgodność z laboratorium 5",
          f"do ewaluacji: {', '.join(W.symbol(x) for x in WAL['do_ewaluacji'])}; zgodność z lab 5: "
          f"{'TAK' if WAL['zgodne_z_lab5'] else 'NIE'}"],
         ["04 – kopia ewaluacjaModeli.py",
          "AST oryginału = AST kopii po zamaskowaniu podstawień (zmienione tylko dane)",
          f"struktura {'ZGODNA' if ke['struktura_zgodna'] else 'NIEZGODNA'}; podstawień: {len(ke['zmiany'])}"],
         ["04 – kontrola niezależna",
          "własne przeliczenie (scikit-learn): predykcja modelu na tych samych 12 kolumnach, raport, macierz; "
          f"porównanie z wydrukiem skryptu ({', '.join(por['porownano'])}; {por['miejsca']} miejsca)",
          f"{por['stan']}; różnic: {len(por['roznice'])}"],
         ["generator sprawozdania",
          "ponowne zastosowanie reguły wyboru, zgodność wydruku skryptu, metryki_ewaluacji.csv, sum macierzy "
          "i opisu modelu docelowego z plikami wynikowymi",
          ("zgodne" if sp_ok else "ROZBIEŻNOŚCI") + f" ({sum(1 for x in SPOJNOSC if x[1])}/{len(SPOJNOSC)})"],
         ["07 – kontrola końcowa",
          "zatwierdzona konfiguracja, niezmienione oryginały, dane i modele = lab 5 (sha256), ocenione tylko "
          "modele z walidacji, komplet wyników, dokumentów i sprawozdania", kod_html(wyn_kk)],
         ["kontroler (niezależny agent)",
          "własny kod: reguła wyboru, predykcja modelu i raport, sumy sha256, liczności i agregacja, liczby "
          "w sprawozdaniu", kod_html(wyn_kn)]]
    zr = ["qc/odtworzenie_prowadzacego.json", "qc/walidacja.json", "qc/ewaluacja.json"]
    zr += ["qc/kontrola_koncowa.json"] if KK else []
    zr += ["qc/kontrola_niezalezna.json"] if KN else []
    f = [Naglowek("5.", "Kontrola poprawności", 1),
         P(f"Poprawność każdego etapu sprawdzano automatycznie, kodem niezależnym od skryptów prowadzącego "
           f"(tabela {t}).")]
    f += [P("Najważniejsza jest kontrola niezależna 04: model wczytany z pliku <i>.sav</i> oceniono drugi raz "
            "własnym kodem, na tych samych kolumnach pliku testowego, a raport porównano z wydrukiem skryptu "
            "prowadzącego. Zgodność potwierdza, że słownik skryptu wypełniono poprawnie (model ↔ liczba cech ↔ "
            "zbiór testowy – „proszę się nie pomylić”) i że kolejność skrótów klas odpowiada etykietom 0–4. "
            "Odtworzenie przykładu prowadzącego potwierdza z kolei środowisko: te same wersje bibliotek "
            "i ten sam sposób uruchamiania dają jego wyniki.")]
    f += tabela(t, "Kontrole poprawności", w, [1.1, 2.6, 1.5],
                "opracowanie własne na podstawie " + ", ".join(zr) + " oraz porównań wykonanych w czasie budowy "
                "sprawozdania.", "LLL", rozmiar=7.9)
    problemy = [f"generator ({x[0]}): {kod_html(u)}" for x in SPOJNOSC for u in x[2]]
    problemy += [f"07: {kod_html(x)}" for x in ((KK or {}).get("problemy") or [])]
    problemy += [f"kontroler: {kod_html(x)}" for x in rozb]
    if problemy:
        f += [Paragraph("<b>Stwierdzone rozbieżności:</b>", S_ETYKIETA)] + punkty(problemy[:20])
    if not KK or not KN:
        f += [P("Kontrola końcowa (07) i przegląd niezależnego kontrolera są wykonywane po zbudowaniu "
                "sprawozdania, ponieważ obejmują także gotowy dokument PDF.")]
    return f


def rozdz6():
    md = MDD
    f = [Naglowek("6.", "Podsumowanie i wnioski", 1),
         P(f"Z {len(NAJ)} najlepszych modeli metod selekcji, które w walidacji krzyżowej osiągnęły "
           + (f"jednakową dokładność {dz(DW['max_acc'], 2)}" if len({x['ACC'] for x in NAJ}) == 1 else
              f"dokładność do {dz(DW['max_acc'], 2)}")
           + f", regułą prowadzącego wybrano model najprostszy: <b>{kod_html(md['symbol'])}</b> – las losowy "
           f"({kod_html(md['hiperparametry'])}) na {md['liczba_cech']} cechach rankingu "
           f"{NM.get(md['metoda_selekcji'])}. Jego jednokrotna ewaluacja na zbiorze testowym ({n(N_TE)} obrazów) "
           f"skryptem prowadzącego dała: dokładność {dz(ACC_T)} (95% CI {dz(CI[0], 3)}–{dz(CI[1], 3)}), precyzję "
           f"{dz(MAC['precision'])}, czułość {dz(MAC['recall'])} i F1 {dz(MAC['f1-score'])} (agregacja makro). "
           "Wyniki zapisano w dokumentach w układzie przykładu prowadzącego, a model wraz z listą cech – "
           "w pliku <i>model_docelowy.json</i> na potrzeby laboratorium 7."),
         Paragraph("<b>Ograniczenia.</b>", S_ETYKIETA)]
    f += punkty([
        f"Niska dokładność: {dz(ACC_T)} przy {C_KL} klasach – {dz(ACC_T / ZB['poziom_losowy'], 1)} raza więcej "
        "niż przy klasyfikacji losowej, ale "
        f"{n(N_TE - sum(CM[i][i] for i in range(C_KL)))} z {n(N_TE)} obrazów testowych zaklasyfikowano błędnie.",
        f"Niska czułość dla czerniaka ({dz(KLR[2]['recall'])}): {POM[0]['liczba']} czerniaków uznano za znamię "
        "barwnikowe; model nie nadaje się do samodzielnego wykluczania zmian złośliwych.",
        "Podział danych z laboratorium 4 nie jest grupowany po pacjencie – część pacjentów ma zdjęcia w obu "
        "zbiorach, co może zawyżać wynik testu.",
        "Model korzysta wyłącznie z cech tekstury obliczonych w programie MaZda na obrazach w skali szarości; "
        "nie wykorzystuje koloru ani kształtu zmiany.",
        f"Ocena opiera się na jednym podziale testowym ({n(N_TE)} obrazów); szerokość przedziału ufności "
        f"({dz(CI[1] - CI[0], 3)}) pokazuje niepewność wyniku.",
        "Remis dokładności walidacji rozstrzygnięto liczbą cech, a nie różnicą jakości – inne modele z remisu "
        "mogłyby na zbiorze testowym wypaść nieco lepiej lub gorzej, czego zgodnie z zasadą jednokrotnej "
        "ewaluacji nie sprawdzano.",
    ])
    f += [P("<b>Dalsze kroki:</b> w laboratorium 7 – prototyp aplikacji konsolowej klasyfikującej nowe obrazy: "
            "obraz → cechy tekstury (MaZda) → przetwarzanie jak w laboratorium 4 (te same parametry co dla zbioru "
            f"treningowego) → {md['liczba_cech']} cech rankingu {NM.get(md['metoda_selekcji'])} w kolejności z pliku "
            "<i>model_docelowy.json</i> → <i>model.predict</i> → etykieta i nazwa klasy. Model trzeba wczytywać "
            f"tą samą wersją scikit-learn ({kod_html(MD['wersje']['scikit_learn'])}).")]
    lit = [
        "[1] <i>Wybrane problemy modelowania predykcyjnego</i>, rozdz. 2 „Diagnostyka techniczna i medyczna” "
        "(materiały do zajęć).",
        "[2] Skrypty prowadzącego do laboratorium 6 (folder „Lab07 – Zmiany skórne – ewaluacja modeli”): "
        "<i>wykresyWalidacji.py</i>, <i>ewaluacjaModeli.py</i>, przykładowe dokumenty wyników walidacji "
        "i ewaluacji (materiały do zajęć).",
        "[3] Pedregosa F. i in., <i>Scikit-learn: Machine Learning in Python</i>, JMLR, 12, 2011, s. 2825–2830.",
        "[4] Breiman L., <i>Random Forests</i>, Machine Learning, 45, 2001, s. 5–32.",
        "[5] Sokolova M., Lapalme G., <i>A systematic analysis of performance measures for classification "
        "tasks</i>, Information Processing &amp; Management, 45(4), 2009, s. 427–437.",
        "[6] Powers D.M.W., <i>Evaluation: From Precision, Recall and F-Measure to ROC, Informedness, Markedness "
        "and Correlation</i>, Journal of Machine Learning Technologies, 2(1), 2011, s. 37–63.",
        "[7] Wilson E.B., <i>Probable inference, the law of succession, and statistical inference</i>, Journal "
        "of the American Statistical Association, 22(158), 1927, s. 209–212.",
        "[8] Kohavi R., <i>A study of cross-validation and bootstrap for accuracy estimation and model "
        "selection</i>, IJCAI, 1995, s. 1137–1143.",
        "[9] Cawley G.C., Talbot N.L.C., <i>On Over-fitting in Model Selection and Subsequent Selection Bias in "
        "Performance Evaluation</i>, JMLR, 11, 2010, s. 2079–2107.",
        "[10] Cohen J., <i>A coefficient of agreement for nominal scales</i>, Educational and Psychological "
        "Measurement, 20(1), 1960, s. 37–46.",
        "[11] Hastie T., Tibshirani R., Friedman J., <i>The Elements of Statistical Learning</i>, 2nd ed., "
        "Springer, 2009.",
        "[12] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 1: Przygotowanie zbioru obrazów zmian "
        "skórnych łagodnych i złośliwych z archiwum ISIC</i>, Politechnika Lubelska, 2026.",
        "[13] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 2: Kadrowanie obszaru zmian skórnych "
        "i konwersja obrazów do skali szarości (8 bitów na piksel)</i>, Politechnika Lubelska, 2026.",
        "[14] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 3: Konwersja kadrów do formatu BMP "
        "i ekstrakcja cech tekstury w programie MaZda</i>, Politechnika Lubelska, 2026.",
        "[15] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 4: Przetwarzanie wstępne danych i selekcja "
        "cech metodami filtrów i metodami opakowującymi</i>, Politechnika Lubelska, 2026.",
        "[16] Kropyva O., Lipsha I., <i>Sprawozdanie z laboratorium nr 5: Trenowanie modeli klasyfikacyjnych "
        "i wybór najlepszych modeli</i>, Politechnika Lubelska, 2026."]
    f += [KeepTogether([Naglowek("", "Literatura", 1)] + [Paragraph(x, S_LIT) for x in lit[:3]])]
    f += [Paragraph(x, S_LIT) for x in lit[3:]]
    return f


def tresc():
    NR.zeruj()  # zbuduj() wywołuje tresc() wielokrotnie – numeracja od nowa w każdym przebiegu
    f = rozdz1() + rozdz2() + rozdz3() + rozdz4() + rozdz4_3() + rozdz4_4() + rozdz5() + rozdz6()
    ile = sum(isinstance(x, Naglowek) for x in f)
    if ile > MAKS_NAGLOWKOW:
        raise SystemExit(f"Spis treści: {ile} nagłówków nie mieści się na jednej stronie (maks. {MAKS_NAGLOWKOW}).")
    return f


def ostrzezenia():
    u = []
    for x in SPOJNOSC:
        if not x[1]:
            u.append(f"kontrola spójności „{x[0]}”: " + "; ".join(x[2]))
    if EW["skrypt"]["wartosci"]["nazwy_modeli"] != [f"{m}.sav" for m in DO_EW]:
        u.append("w ewaluacji oceniono inne modele niż wybrane walidacją!")
    for nazwa_l, lin in (("walidacja", LST_WAL), ("SETTINGS", LST_SET), ("evaluation", LST_EVAL),
                         ("diff W", LST_DIFF_W), ("diff E", LST_DIFF_E), ("Evaluation_results", LST_ER)):
        if len(lin) > 22:
            u.append(f"listing „{nazwa_l}” ma {len(lin)} wierszy (zalecane ≤ 20).")
    if KK is None:
        u.append(f"brak {W.wzgl(KK_PLIK)} – wiersz „07” ma opis neutralny; po 07 zbuduj sprawozdanie ponownie.")
    if KN is None:
        u.append(f"brak {W.wzgl(KN_PLIK)} – wiersz „kontroler” ma opis neutralny.")
    return u


def kontrola_pdf(sciezka, spis):
    """Sprawdzenie gotowego PDF (PyMuPDF): A4, czcionki, numery stron spisu, frazy zakazane, wiszące nagłówki."""
    try:
        import pymupdf as fitz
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
        for numer, tytul, _, strona in spis:
            tekst = f"{numer} {tytul}".strip()
            if not 1 <= strona <= liczba or tytul not in strony[strona - 1]:
                uwagi.append(f"spis treści: „{tekst}” nie znajduje się na stronie {strona}")
                continue
            for r in doc[strona - 1].search_for(tekst):
                if r.y1 > 735:
                    uwagi.append(f"nagłówek „{tekst}” u dołu strony {strona} (y = {r.y1:.0f})")
    if czcionki - dozwolone:
        uwagi.append(f"czcionki spoza listy: {sorted(czcionki - dozwolone)}")
    calosc = " ".join(strony)
    for fraza in ZAKAZANE:
        if fraza in calosc:
            uwagi.append(f"fraza zakazana „{fraza}” (strony: {[i + 1 for i, s in enumerate(strony) if fraza in s]})")
    ile_l5 = calosc.count("laboratorium nr 5")
    ile_lit = calosc.count("Sprawozdanie z laboratorium nr 5:")
    if ile_l5 > ile_lit:
        uwagi.append(f"„laboratorium nr 5” poza pozycją literatury: {ile_l5 - ile_lit} wystąpień")
    print(f"Kontrola PDF: {liczba} stron, czcionki: {', '.join(sorted(czcionki))}; "
          + ("bez uwag." if not uwagi else "UWAGI:"))
    for x in uwagi:
        print("  -", x)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Budowa sprawozdania z lab 6.")
    ap.add_argument("--wyjscie", type=Path, default=PLIK_PDF)
    ap.add_argument("--bez-kontroli-pdf", action="store_true", help="pomiń sprawdzenie gotowego PDF (PyMuPDF)")
    a = ap.parse_args()
    for x in ostrzezenia():
        print("OSTRZEŻENIE:", x)
    spis = zbuduj(a.wyjscie, META, tresc)
    for s in spis:
        print(s)
    print(f"Zapisano: {a.wyjscie}")
    if not a.bez_kontroli_pdf:
        kontrola_pdf(a.wyjscie, spis)
