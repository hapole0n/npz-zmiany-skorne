"""Układ sprawozdania odwzorowujący szablon (ReportLab): strona tytułowa, nagłówki/stopki,
spis treści w formie tabeli, style akapitów, tabel, rysunków i listingów.

Przeniesiony bez zmian z laboratorium 1 (sprawozdanie/uklad.py); jedyna zmiana – wyszukiwanie czcionek
Times New Roman / Courier New także w C:\\Windows\\Fonts (wcześniej tylko ścieżka macOS)."""
import os
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)

# Czcionki: Windows (C:\Windows\Fonts), macOS (Supplemental), awaryjnie Linux (Liberation – tylko do testów)
_PLIKI = {
    "TNR": ["times.ttf", "Times New Roman.ttf", "LiberationSerif-Regular.ttf"],
    "TNR-B": ["timesbd.ttf", "Times New Roman Bold.ttf", "LiberationSerif-Bold.ttf"],
    "TNR-I": ["timesi.ttf", "Times New Roman Italic.ttf", "LiberationSerif-Italic.ttf"],
    "TNR-BI": ["timesbi.ttf", "Times New Roman Bold Italic.ttf", "LiberationSerif-BoldItalic.ttf"],
    "CN": ["cour.ttf", "Courier New.ttf", "LiberationMono-Regular.ttf"],
}
_KATALOGI = [Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
             Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts",
             Path("/System/Library/Fonts/Supplemental"), Path("/Library/Fonts"), Path.home() / "Library" / "Fonts",
             Path("/usr/share/fonts/truetype/msttcorefonts"), Path("/usr/share/fonts/truetype/liberation")]


def _znajdz(nazwy):
    for k in _KATALOGI:
        for n in nazwy:
            if (k / n).exists():
                return str(k / n)
    raise FileNotFoundError(f"Brak czcionki: {nazwy} (szukano w {[str(k) for k in _KATALOGI]})")


CZCIONKI = {k: _znajdz(v) for k, v in _PLIKI.items()}
for _k, _p in CZCIONKI.items():
    pdfmetrics.registerFont(TTFont(_k, _p))
pdfmetrics.registerFontFamily("TNR", normal="TNR", bold="TNR-B", italic="TNR-I", boldItalic="TNR-BI")

W, H = A4
LEWY, PRAWY = 55.6, 539.7
SZER = PRAWY - LEWY
TAB_SZER = 453.5
GORA, DOL = 66.0, 780.0


def asc(rozmiar):
    return 0.766 * rozmiar  # odległość górnej krawędzi bbox (PyMuPDF) od linii bazowej


S_TEKST = ParagraphStyle("tekst", fontName="TNR", fontSize=11, leading=13.4, alignment=TA_JUSTIFY, spaceAfter=4)
S_TEKST_L = ParagraphStyle("tekst_l", parent=S_TEKST, alignment=TA_LEFT)
S_PUNKT = ParagraphStyle("punkt", parent=S_TEKST, leftIndent=14, bulletIndent=4, spaceAfter=1.5, bulletFontName="TNR")
S_H1 = ParagraphStyle("h1", fontName="TNR-B", fontSize=14.2, leading=17, spaceBefore=10, spaceAfter=4, keepWithNext=1)
S_H2 = ParagraphStyle("h2", fontName="TNR-B", fontSize=12.5, leading=15, spaceBefore=6, spaceAfter=3.5, keepWithNext=1)
S_PODPIS = ParagraphStyle("podpis", fontName="TNR-B", fontSize=10.2, leading=12.2, spaceBefore=5, spaceAfter=2, keepWithNext=1)
S_ZRODLO = ParagraphStyle("zrodlo", fontName="TNR-I", fontSize=9.2, leading=11, spaceBefore=1.5, spaceAfter=5)
S_LISTING = ParagraphStyle("listing", fontName="TNR", fontSize=13.5, leading=16, alignment=TA_CENTER, spaceBefore=4, spaceAfter=5)
S_KOM = ParagraphStyle("kom", fontName="TNR", fontSize=8.3, leading=9.6)
S_KOM_N = ParagraphStyle("kom_n", fontName="TNR-B", fontSize=8.3, leading=9.6, alignment=TA_CENTER)
S_LIT = ParagraphStyle("lit", parent=S_TEKST, alignment=TA_LEFT, leftIndent=18, firstLineIndent=-18, spaceAfter=3)


class Naglowek(Paragraph):
    """Nagłówek rozdziału rejestrowany w spisie treści."""

    def __init__(self, numer, tytul, poziom):
        self.numer, self.tytul, self.poziom = numer, tytul, poziom
        tekst = f"{numer} {tytul}" if numer else tytul
        super().__init__(tekst, S_H1 if poziom == 1 else S_H2)


class Listing(Flowable):
    """Blok kodu: tło #F0F5FC, ramka #99ADCC 0.85 pt, Courier New 8.3/10, x 68.0–527.2."""
    X0, X1 = 68.0, 527.2

    def __init__(self, kod):
        super().__init__()
        self.linie = kod.rstrip("\n").split("\n")
        self.wys = 17.3 - asc(8.3) + 10 * len(self.linie) + 8.7 - (10 - 8.3) + 2

    def wrap(self, aw, ah):
        return aw, self.wys

    def draw(self):
        c = self.canv
        x0 = self.X0 - LEWY
        c.setFillColor(colors.HexColor("#F0F5FC"))
        c.setStrokeColor(colors.HexColor("#99ADCC"))
        c.setLineWidth(0.85)
        c.rect(x0, 0, self.X1 - self.X0, self.wys, stroke=1, fill=1)
        c.setFillColor(colors.black)
        c.setFont("CN", 8.3)
        y = self.wys - 17.3
        for l in self.linie:
            c.drawString(x0 + 9, y, l)
            y -= 10


def listing(kod, nr, opis):
    return KeepTogether([Spacer(1, 3), Listing(kod), Paragraph(f"Listing {nr}. {opis}", S_LISTING)])


def tabela(nr, tytul, dane, kolumny, zrodlo, wyrownanie=None, rozmiar=8.3):
    """dane: lista wierszy (pierwszy = nagłówek). kolumny: szerokości względne."""
    s = sum(kolumny)
    szer = [TAB_SZER * k / s for k in kolumny]
    sk = ParagraphStyle("k", parent=S_KOM, fontSize=rozmiar, leading=rozmiar * 1.16)
    skn = ParagraphStyle("kn", parent=S_KOM_N, fontSize=rozmiar, leading=rozmiar * 1.16)
    wiersze = [[Paragraph(str(x), skn) for x in dane[0]]]
    for w in dane[1:]:
        wiersz = []
        for j, x in enumerate(w):
            st = sk
            if wyrownanie and wyrownanie[j] == "R":
                st = ParagraphStyle("kr", parent=sk, alignment=2)
            elif wyrownanie and wyrownanie[j] == "C":
                st = ParagraphStyle("kc", parent=sk, alignment=1)
            wiersz.append(Paragraph(str(x), st))
        wiersze.append(wiersz)
    t = Table(wiersze, colWidths=szer, hAlign="LEFT", repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.45, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.2),
    ]))
    return [KeepTogether([Paragraph(f"Tabela {nr}. {tytul}", S_PODPIS), t, Paragraph(f"Źródło: {zrodlo}", S_ZRODLO)])]


def rysunek(nr, tytul, sciezka, szer, zrodlo):
    from PIL import Image as PI
    with PI.open(sciezka) as im:
        w, h = im.size
    img = Image(str(sciezka), width=szer, height=szer * h / w)
    img.hAlign = "CENTER"
    return [KeepTogether([Paragraph(f"Rysunek {nr}. {tytul}", S_PODPIS), img,
                          Paragraph(f"Źródło: {zrodlo}", S_ZRODLO)])]


class Dokument(BaseDocTemplate):
    def __init__(self, sciezka, meta, **kw):
        super().__init__(str(sciezka), pagesize=A4, leftMargin=LEWY, rightMargin=W - PRAWY,
                         topMargin=GORA - 3.0, bottomMargin=H - DOL, title=meta["TYTUL"],
                         author=meta["ZESPOL"], subject=meta["TYP_DOKUMENTU"], creator="ReportLab", initialFontName="TNR", initialFontSize=11, **kw)
        self.meta = meta
        self.spis = []
        rama = Frame(LEWY, H - DOL, SZER, DOL - GORA + 3.0, leftPadding=0, rightPadding=0,
                     topPadding=0, bottomPadding=0, id="tekst")
        self.addPageTemplates([PageTemplate("tytul", [rama], onPage=self.strona_tytulowa),
                               PageTemplate("zwykla", [rama], onPage=self.kolontytuly)])

    def afterFlowable(self, f):
        if isinstance(f, Naglowek):
            self.spis.append((f.numer, f.tytul, f.poziom, self.page))

    def strona_tytulowa(self, c, doc):
        m = self.meta
        c.saveState()
        tyt = podziel(m["TYTUL"], "TNR", 13, 484)
        dy = 16 * (len(tyt) - 1)
        wiersze = [(120, "Politechnika Lubelska", "TNR", 13), (141, f"Kierunek: {m['KIERUNEK']}", "TNR", 13),
                   (162, m["STUDIA"], "TNR", 13), (201, f"Przedmiot: {m['PRZEDMIOT']}", "TNR", 13),
                   (244, m["TYP_DOKUMENTU"], "TNR-B", 21)]
        wiersze += [(276 + 16 * i, t, "TNR", 13) for i, t in enumerate(tyt)]
        wiersze += [(321 + dy, f"Zespół: {m['ZESPOL']}", "TNR", 13), (342 + dy, f"Grupa: {m['GRUPA']}", "TNR", 13),
                    (363 + dy, f"Prowadzący: {m['PROWADZACY']}", "TNR", 13),
                    (404 + dy, f"Rok akademicki {m['ROK_AKADEMICKI']}", "TNR", 13), (425 + dy, m["MIEJSCE_ROK"], "TNR", 13)]
        for y, t, f, r in wiersze:
            c.setFont(f, r)
            c.drawCentredString(W / 2, H - y - asc(r), t)
        c.restoreState()

    def kolontytuly(self, c, doc):
        m = self.meta
        c.saveState()
        c.setFont("TNR", 10.5)
        yg = H - 25.4 - asc(10.5)
        c.drawString(35.4, yg, m["PRZEDMIOT"])
        c.drawCentredString(W / 2, yg, m["NAGL_GRUPA"])
        c.drawRightString(560.0, yg, m["NAZWISKA_NAGL"])
        c.setLineWidth(0.8)
        c.line(32.6, H - 41.1, 562.7, H - 41.1)
        c.line(32.6, H - 812.1, 562.7, H - 812.1)
        yd = H - 813.5 - asc(10.5)
        c.drawString(35.4, yd, m["PROWADZACY"])
        c.drawCentredString(W / 2, yd, str(doc.page))
        c.drawRightString(560.0, yd, f"Rok {m['ROK_AKADEMICKI']}")
        c.restoreState()


def podziel(tekst, font, rozmiar, maks):
    slowa, linie, akt = tekst.split(), [], ""
    for s in slowa:
        prop = (akt + " " + s).strip()
        if pdfmetrics.stringWidth(prop, font, rozmiar) <= maks:
            akt = prop
        else:
            linie.append(akt)
            akt = s
    return linie + [akt]


class SpisTresci(Flowable):
    """Spis treści jako tabela (Nr | Rozdział | Str.), x 55.6–509.1, wiersze co 24 pt."""

    def __init__(self, pozycje):
        super().__init__()
        self.poz = pozycje

    def wrap(self, aw, ah):
        return aw, 24 * (len(self.poz) + 1) + 40

    def draw(self):
        c = self.canv
        top = self.wrap(0, 0)[1]
        c.setFont("TNR-B", 21)
        g = 63.0  # górna krawędź ramki od góry strony
        c.drawCentredString(W / 2 - LEWY, top - (67.8 - g) - asc(21), "Spis treści")
        x0, x1 = 0, 509.1 - LEWY
        y = top - (111.4 - g) - asc(11.5)
        c.setFont("TNR", 11.5)
        c.drawString(57.6 - LEWY, y, "Nr")
        c.drawString(88.8 - LEWY, y, "Rozdział")
        c.drawRightString(507.1 - LEWY, y, "Str.")
        c.setLineWidth(1.05)
        c.line(x0, y - (127.7 - 111.4 - asc(11.5)), x1, y - (127.7 - 111.4 - asc(11.5)))
        for numer, tytul, poziom, strona in self.poz:
            y -= 24
            c.setFillColor(colors.black)
            if numer:
                c.drawCentredString(71.2 - LEWY, y, numer)
            c.drawString(88.8 - LEWY, y, tytul)
            c.drawRightString(507.1 - LEWY, y, str(strona))
            c.setStrokeColor(colors.HexColor("#BDBDBD"))
            c.setLineWidth(0.25)
            c.line(x0, y - (127.7 - 111.4 - asc(11.5)), x1, y - (127.7 - 111.4 - asc(11.5)))


def zbuduj(sciezka, meta, tresc_fn):
    """Wieloprzebiegowa budowa: zebranie numerów stron nagłówków, potem dokument z poprawnym spisem."""
    spis = None
    for _ in range(4):
        doc = Dokument(sciezka, meta)
        ile = sum(isinstance(f, Naglowek) for f in tresc_fn())
        pozycje = spis if spis is not None else [("", "", 1, 0)] * ile
        doc.build([NextPageTemplate("zwykla"), PageBreak(), SpisTresci(pozycje), PageBreak()] + tresc_fn())
        if spis is not None and doc.spis == spis:
            break
        spis = doc.spis
    return doc.spis
