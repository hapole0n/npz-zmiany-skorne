r"""06_dokument_wynikow.py – dwa dokumenty wyników w układzie dokumentów prowadzącego (materiały Lab07):

  python 06_dokument_wynikow.py

1. wyniki\WYNIKI WALIDACJI\Wyniki walidacji – Kropyva, Lipsha.docx – jak „Wyniki walidacji.docx”: wykres skryptu
   wykresyWalidacji.py (wyśrodkowany, szerokość 9,82 cm) i podpis „Rys. 1. Wyniki walidacji modeli” (Times New
   Roman 12, pod rysunkiem); dodatkowo jedno zdanie o wyborze najlepszego modelu (reguła).
2. wyniki\WYNIKI EWALUACJI\Wyniki ewaluacji – Kropyva, Lipsha.docx – jak „Wyniki ewaluacji.docx”: „Tabela 1. Wyniki
   ewaluacji (agregacja makro|ważona)”, tabela Model | Dokładność | Precyzja | Czułość | F1 (przecinek dziesiętny,
   2 miejsca; nagłówek szary D9D9D9, ramka zewnętrzna 1,5 pt, wiersz wybranego modelu – zielony E2EFD9), macierze
   pomyłek ze skryptu ewaluacjaModeli.py (przy kilku modelach a), b) … obok siebie) i podpis „Rys. 1. Macierz(e)
   pomyłek zbudowana(e) na podstawie ewaluacji modelu/modeli …”.
Szablon: jeśli w materiałach są dokumenty prowadzącego, style i ustawienia strony brane są z nich (treść budowana od
nowa); inaczej domyślny szablon z tymi samymi ustawieniami (A4, marginesy 2,5 cm, Calibri 11, język polski).
Wymaga: 03, 04.
"""
from __future__ import annotations

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

import wspolne as W

PLIK_WAL = W.WYNIKI_WAL / "Wyniki walidacji – Kropyva, Lipsha.docx"
PLIK_EW = W.WYNIKI_EW / "Wyniki ewaluacji – Kropyva, Lipsha.docx"
SZER_KOL = [1643, 1364, 1135, 902, 1049]                       # szerokości kolumn tabeli prowadzącego (twipy)
SZARY, ZIELONY = "D9D9D9", "E2EFD9"


def szablon(nazwa: str):
    """Dokument prowadzącego jako szablon (style, strona) – treść usunięta; brak → domyślny z ustawieniami."""
    wz = sorted(p for p in W.MATERIALY.rglob(f"{nazwa}.docx") if not p.name.startswith("~$"))
    doc = docx.Document(str(wz[0])) if wz else docx.Document()
    body = doc.element.body
    for el in list(body):
        if el.tag != qn("w:sectPr"):
            body.remove(el)
    for rid, rel in list(doc.part.rels.items()):
        if "image" in rel.reltype:
            del doc.part.rels[rid]
    sek = doc.sections[0]
    sek.page_width, sek.page_height = Cm(21.0), Cm(29.7)
    for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sek, m, Cm(2.5))
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    rpr = st.element.get_or_add_rPr()
    rpr.rFonts.set(qn("w:eastAsia"), "Calibri")
    jez = rpr.find(qn("w:lang"))
    if jez is None:
        jez = OxmlElement("w:lang")
        rpr.append(jez)
    jez.set(qn("w:val"), "pl-PL")
    st.paragraph_format.space_after = Pt(8)
    st.paragraph_format.line_spacing = 1.08
    nagl = sek.header.paragraphs[0] if sek.header.paragraphs else sek.header.add_paragraph()
    nagl.text = ""
    nagl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = nagl.add_run("Naukowy projekt zespołowy – Oleh Kropyva, Illia Lipsha (IZIwE IP 2.3)")
    r.font.size = Pt(8)
    r.italic = True
    return doc, bool(wz)


def bez_odstepu(p, przed: float = 0, po: float = 0) -> None:
    pf = p.paragraph_format
    pf.space_before = Pt(przed)
    pf.space_after = Pt(po)
    pf.line_spacing = 1.0


def run_fmt(r, czcionka: str | None, rozmiar: float) -> None:
    if czcionka:
        r.font.name = czcionka
        r._element.get_or_add_rPr().rFonts.set(qn("w:cs"), czcionka)
    r.font.size = Pt(rozmiar)
    r.italic = False
    r.bold = False
    r.font.color.rgb = RGBColor(0, 0, 0)


def podpis(doc, tekst_po_numerze: str, czcionka: str | None, rozmiar: float, srodek: bool) -> None:
    """Podpis jak u prowadzącego: styl „Legenda/Caption”, „Rys. ” + pole SEQ (1) + tekst; bez kursywy, czarny."""
    p = doc.add_paragraph(style="Caption")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if srodek else WD_ALIGN_PARAGRAPH.LEFT
    bez_odstepu(p, przed=6, po=0)
    run_fmt(p.add_run("Rys. "), czcionka, rozmiar)
    for typ, tekst in (("begin", None), (None, " SEQ Rys. \\* ARABIC "), ("separate", None), ("wynik", "1"),
                       ("end", None)):
        r = p.add_run()
        run_fmt(r, czcionka, rozmiar)
        if typ == "wynik":
            r.text = tekst
        elif typ:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), typ)
            r._element.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = tekst
            r._element.append(it)
    linie = tekst_po_numerze.split("\n")
    for i, linia in enumerate(linie):
        r = p.add_run(linia)
        run_fmt(r, czcionka, rozmiar)
        if i < len(linie) - 1:
            r.add_break()


def ramka(kom, **krawedzie) -> None:
    tcPr = kom._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for nazwa, sz in krawedzie.items():
        e = OxmlElement(f"w:{nazwa}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), "auto")
        b.append(e)
    tcPr.append(b)


def tlo(kom, kolor: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), kolor)
    kom._tc.get_or_add_tcPr().append(shd)


def liczba(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


def dokument_walidacji(wal: dict) -> None:
    doc, z_szablonu = szablon("Wyniki walidacji")
    rys = W.WYNIKI_WAL / "WYKRES_WALIDACJI.png"
    if not rys.exists():
        raise SystemExit("Brak wyniki/WYNIKI WALIDACJI/WYKRES_WALIDACJI.png – najpierw 03_walidacja.py")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    bez_odstepu(p)
    p.add_run().add_picture(str(rys), width=Cm(9.82))
    podpis(doc, ". Wyniki walidacji modeli", "Times New Roman", 12, True)
    doc.add_paragraph()
    do_ew = [W.symbol(m) for m in wal["do_ewaluacji"]]
    w = wal["najlepsze_metod"]
    if len(wal["remis_acc"]) > 1 and wal["regula"] == "acc_n" and len(do_ew) == 1:
        zdanie = (f"Najwyższą dokładność walidacji ({100 * wal['max_acc']:.0f}%) uzyskało {len(wal['remis_acc'])} z "
                  f"{len(w)} modeli. Zgodnie z regułą wyboru (przy równej dokładności – model o mniejszej liczbie "
                  f"cech, czyli prostszy) najlepszym modelem jest {do_ew[0]} "
                  f"({next(x['N'] for x in w if x['symbol'] == do_ew[0])} cech) – ten model poddano ewaluacji.")
    elif len(do_ew) > 1:
        zdanie = (f"Najwyższą dokładność walidacji ({100 * wal['max_acc']:.0f}%) przy tej samej liczbie cech uzyskały "
                  f"modele: {', '.join(do_ew)} – wszystkie poddano ewaluacji.")
    else:
        zdanie = (f"Najwyższą dokładność walidacji ({100 * wal['max_acc']:.0f}%) uzyskał model {do_ew[0]} – ten model "
                  f"poddano ewaluacji.")
    p = doc.add_paragraph(zdanie)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    doc.save(str(PLIK_WAL))
    print(f"dokument walidacji → {W.wzgl(PLIK_WAL)} (szablon prowadzącego: {'tak' if z_szablonu else 'nie'})")


def dokument_ewaluacji(ew: dict) -> None:
    doc, z_szablonu = szablon("Wyniki ewaluacji")
    agr = ew["agregacja"]["agregacja"]
    p = doc.add_paragraph(f"Tabela 1. Wyniki ewaluacji (agregacja {'makro' if agr == 'macro' else 'ważona'})")
    bez_odstepu(p, po=6)
    nagl = ["Model", "Dokładność", "Precyzja", "Czułość", "F1"]
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    t.autofit = False
    wiersze = ew["tabela"]
    n = len(wiersze)
    for i, h in enumerate(nagl):
        k = t.rows[0].cells[i]
        k.text = h
        k.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        tlo(k, SZARY)
        ramka(k, top=12, bottom=12, **({"left": 12} if i == 0 else {}), **({"right": 12} if i == 4 else {}))
    for j, w in enumerate(wiersze):
        kom = t.add_row().cells
        wart = [w["symbol"], liczba(w["dokladnosc"]), liczba(w["precyzja"]), liczba(w["czulosc"]), liczba(w["f1"])]
        for i, v in enumerate(wart):
            kom[i].text = v
            kom[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if i == 0 else WD_ALIGN_PARAGRAPH.CENTER
            kr = {}
            if j == 0:
                kr["top"] = 12
            if j == n - 1:
                kr["bottom"] = 12
            if i == 0:
                kr["left"] = 12
            if i == 4:
                kr["right"] = 12
            if kr:
                ramka(kom[i], **kr)
            if w["model"] in ew["model_docelowy"]:
                tlo(kom[i], ZIELONY)
    for i, kol in enumerate(t.columns):                       # siatka kolumn (gridCol) – jak u prowadzącego
        kol.width = Cm(SZER_KOL[i] / 567)
    for wiersz in t.rows:
        for i, c in enumerate(wiersz.cells):
            c.width = Cm(SZER_KOL[i] / 567)
            for pp in c.paragraphs:
                bez_odstepu(pp)
    for _ in range(2):
        bez_odstepu(doc.add_paragraph())
    modele = [e["model"] for e in ew["ewaluacja"]]
    obrazy = [W.WYNIKI_EW / f"{m}.png" for m in modele]
    brak = [o.name for o in obrazy if not o.exists()]
    if brak:
        raise SystemExit(f"Brak macierzy pomyłek ze skryptu prowadzącego: {brak} – najpierw 04_ewaluacja.py")
    litery = "abcdefgh"
    if len(modele) == 1:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.keep_with_next = True
        bez_odstepu(p)
        p.add_run().add_picture(str(obrazy[0]), width=Cm(7.0))
        podpis(doc, f". Macierz pomyłek zbudowana na podstawie ewaluacji modelu {W.symbol(modele[0])}", None, 11, True)
    else:
        for start in range(0, len(modele), 3):
            grupa = list(range(start, min(start + 3, len(modele))))
            p = doc.add_paragraph()
            bez_odstepu(p)
            for x, i in enumerate(grupa):
                p.add_run(("\t" if x else "") + f"{litery[i]})")
            p.paragraph_format.tab_stops.add_tab_stop(Cm(5.0))
            p.paragraph_format.tab_stops.add_tab_stop(Cm(10.0))
            p = doc.add_paragraph()
            bez_odstepu(p)
            p.paragraph_format.tab_stops.add_tab_stop(Cm(5.0))
            p.paragraph_format.tab_stops.add_tab_stop(Cm(10.0))
            for x, i in enumerate(grupa):
                if x:
                    p.add_run("\t")
                p.add_run().add_picture(str(obrazy[i]), width=Cm(4.74))
        opis = "; \n".join(f"{litery[i]}) {W.symbol(m)}" for i, m in enumerate(modele))
        podpis(doc, f". Macierze pomyłek zbudowane na podstawie ewaluacji modeli: {opis}", None, 11, False)
    doc.save(str(PLIK_EW))
    print(f"dokument ewaluacji → {W.wzgl(PLIK_EW)} (szablon prowadzącego: {'tak' if z_szablonu else 'nie'})")


def main() -> None:
    W.wczytaj_konfiguracje()
    wal = W.czytaj_json(W.QC / "walidacja.json")
    ew = W.czytaj_json(W.QC / "ewaluacja.json")
    if not wal or not ew:
        raise SystemExit("Brak qc/walidacja.json lub qc/ewaluacja.json – najpierw 03 i 04.")
    dokument_walidacji(wal)
    dokument_ewaluacji(ew)


if __name__ == "__main__":
    main()
