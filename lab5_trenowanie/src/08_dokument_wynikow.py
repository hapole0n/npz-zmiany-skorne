r"""08_dokument_wynikow.py – dokument wyników uczenia w układzie „Przykładowe wyniki uczenia modeli.doc” prowadzącego.

  python 08_dokument_wynikow.py

→ wyniki\Wyniki uczenia modeli – Kropyva, Lipsha.docx. Układ przykładu prowadzącego (Arial 10, A4): dla każdej z 6 metod
selekcji osobna strona –
  „Wyniki uczenia i walidacji dla metody <METODA>:” + wykres skryptu wykresUczenia.py (WYKRES_<METODA>.png),
  „Wyniki optymalizacji hiperparametrycznej za pomocą metody przeszukiwania siatki:” + tabela 6 wierszy
  (Symbol modelu | Metoda klasyfikacji | Dokładność walidacji | Optymalna liczba cech | Optymalne parametry modelu),
  wiersze alfabetycznie wg klasyfikatora (DT, KNN, LDA, MLP, RF, SVM), najlepszy model metody – szare tło D9D9D9
  (przy remisie ACC i liczby cech – wszystkie); symbol modelu = nazwa pliku bez „MODEL_”, dokładność i parametry
  jak w pliku UCZENIE (2 miejsca po kropce; słownik parametrów bez nawiasów klamrowych).
Na końcu (dodatkowo) zestawienie najlepszych modeli metod i zawartość NAJLEPSZE MODELE.
Wymaga: 06_najlepsze.py, 07_wykresy.py.
"""
from __future__ import annotations

import ast

import docx
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import wspolne as W

NAGLOWKI = ["Symbol modelu", "Metoda klasyfikacji", "Dokładność walidacji", "Optymalna liczba cech",
            "Optymalne parametry modelu"]
SZER_CM = [3.6, 2.4, 2.5, 2.3, 7.2]                           # razem 18 cm (A4, marginesy jak w przykładzie)
TLO_NAJLEPSZY = "D9D9D9"                                      # jak w przykładzie prowadzącego
CZCIONKA = "Arial"
PLIK = W.WYNIKI / "Wyniki uczenia modeli – Kropyva, Lipsha.docx"


def symbol(w: dict) -> str:
    s = w["model"]
    return s[len("MODEL_"):] if s.upper().startswith("MODEL_") else s


def acc_tekst(w: dict) -> str:
    """Dokładność jak w pliku UCZENIE prowadzącego: 2 miejsca po kropce."""
    return f"{w['ACC']:.2f}"


def parametry(w: dict) -> str:
    t = str(w.get("hiperparametry") or "").strip()
    d = W.parsuj_parametry(t)
    if d and not W.parametry_bez_nazw(d):
        return ", ".join(f"{k!r}: {v!r}" for k, v in d.items())
    if w.get("hiperparametry_zrodlo", "").startswith("model"):          # nazwy odczytane z modelu (06)
        return w.get("hiperparametry_czytelnie", t)
    return t[1:-1] if t.startswith("{") and t.endswith("}") else t


def tlo(kom, kolor: str) -> None:
    tcPr = kom._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), kolor)
    tcPr.append(shd)


def akapit(doc, tekst: str, rozmiar: float = 10, bold: bool = False, italic: bool = False,
           wyr=WD_ALIGN_PARAGRAPH.LEFT, odstep: float = 6):
    p = doc.add_paragraph()
    p.alignment = wyr
    p.paragraph_format.space_after = Pt(odstep)
    r = p.add_run(tekst)
    r.font.size = Pt(rozmiar)
    r.bold = bold
    r.italic = italic
    return p


def tabela(doc, wiersze: list[list[str]], wyroznione: list[bool], szer=SZER_CM, naglowki=NAGLOWKI) -> None:
    t = doc.add_table(rows=1, cols=len(naglowki))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    uklad = OxmlElement("w:tblLayout")
    uklad.set(qn("w:type"), "fixed")
    t._tbl.tblPr.append(uklad)
    for i, h in enumerate(naglowki):
        k = t.rows[0].cells[i]
        k.text = ""
        r = k.paragraphs[0].add_run(h)
        r.font.size = Pt(10)
        k.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for w, wyr in zip(wiersze, wyroznione):
        kom = t.add_row().cells
        for i, v in enumerate(w):
            kom[i].text = ""
            r = kom[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(10)
            kom[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if i in (0, len(w) - 1) else \
                WD_ALIGN_PARAGRAPH.CENTER
            if wyr:
                tlo(kom[i], TLO_NAJLEPSZY)
    for i, kol in enumerate(t.columns):
        kol.width = Cm(szer[i])
    for wiersz in t.rows:
        for i, c in enumerate(wiersz.cells):
            c.width = Cm(szer[i])


def main() -> None:
    W.wczytaj_konfiguracje()
    dane = W.czytaj_json(W.SPRAW / "dane.json")
    nj = W.czytaj_json(W.QC / "najlepsze.json")
    if not dane or not nj:
        raise SystemExit("Brak sprawozdanie/dane.json lub qc/najlepsze.json – najpierw 06 i 07.")
    doc = docx.Document()
    st = doc.styles["Normal"]
    st.font.name = CZCIONKA
    st.element.rPr.rFonts.set(qn("w:eastAsia"), CZCIONKA)
    st.font.size = Pt(10)
    sek = doc.sections[0]
    sek.orientation = WD_ORIENT.PORTRAIT
    sek.page_width, sek.page_height = Cm(21.0), Cm(29.7)
    sek.left_margin = sek.right_margin = Cm(1.5)
    sek.top_margin = sek.bottom_margin = Cm(2.0)
    nagl = sek.header.paragraphs[0]
    nagl.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = nagl.add_run("Naukowy projekt zespołowy – Oleh Kropyva, Illia Lipsha (IZIwE IP 2.3) – wyniki uczenia modeli")
    r.font.size = Pt(8)
    r.italic = True
    for i, m in enumerate(W.METODY):
        if i:
            doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        akapit(doc, f"Wyniki uczenia i walidacji dla metody {m}:")
        rys = W.WYKRESY / f"WYKRES_{m}.png"
        if not rys.exists():
            rys = W.RYSUNKI / f"krzywe_{m}.png"
        if rys.exists():
            doc.add_picture(str(rys), width=Cm(15.5))
            doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        akapit(doc, "Wyniki optymalizacji hiperparametrycznej za pomocą metody przeszukiwania siatki:")
        serie = sorted((w for w in nj["serie"] if w["metoda_selekcji"] == m), key=lambda w: w["klasyfikator"])
        tabela(doc, [[symbol(w), w["klasyfikator"], acc_tekst(w), w["N"], parametry(w)] for w in serie],
               [w["najlepszy_dla_metody"] for w in serie])
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    akapit(doc, "Zestawienie najlepszych modeli metod selekcji (walidacja):")
    najl = [w for m in W.METODY for w in nj["serie"] if w["metoda_selekcji"] == m and w["najlepszy_dla_metody"]]
    tabela(doc, [[m_w["metoda_selekcji"], symbol(m_w), m_w["klasyfikator"], acc_tekst(m_w), m_w["N"], parametry(m_w)]
                 for m_w in najl], [w["najlepszy_ogolnie"] for w in najl], szer=[2.0, 3.6, 2.4, 2.5, 2.3, 5.2],
           naglowki=["Metoda selekcji"] + NAGLOWKI)
    og = [w for w in najl if w["najlepszy_ogolnie"]]
    akapit(doc, "")
    akapit(doc, ("Najwyższa dokładność walidacji: " + ", ".join(f"{symbol(w)} ({acc_tekst(w)}, {w['N']} cech)"
                                                                for w in og)
                 + ". Wybór ostateczny – po ewaluacji na zbiorze testowym (następne zajęcia)."))
    akapit(doc, f"Folder NAJLEPSZE MODELE ({len(nj['najlepsze_modele_folder'])} plików): "
                + ", ".join(nj["najlepsze_modele_folder"]) + ".", 9)
    W.WYNIKI.mkdir(parents=True, exist_ok=True)
    doc.save(str(PLIK))
    print(f"dokument wyników → {W.wzgl(PLIK)} ({len(W.METODY)} stron metod + zestawienie)")


if __name__ == "__main__":
    main()
