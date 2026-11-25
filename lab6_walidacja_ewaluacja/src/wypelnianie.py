r"""wypelnianie.py – analiza AST skryptów prowadzącego i wypełnianie danych w ich kopiach roboczych.

Na zajęciach prowadzący pokazał, że w skryptach wpisuje się własne dane:
  • wykresyWalidacji.py – listy: symbole modeli (models), dokładności walidacji w % (ACC), etykiety nad słupkami
    (ACC_LABEL), pozycje etykiet (LABEL_POSITION); zakres osi Y (plt.ylim) dobrany do jego danych (77–82);
  • ewaluacjaModeli.py – słownik models (MODEL_NAME: pliki modeli, COLUMN_RANGE: liczba cech, TEST_FILE: zbiory
    testowe – listy w tej samej kolejności) i skróty nazw klas (classes w confusionMatrix – u niego 4 klasy).
Kopia robocza = oryginał bajt w bajt, w którym podmienione są WYŁĄCZNIE wartości tych przypisań (węzły AST
z literałami) i liczby w wywołaniu zakresu osi. Reszta pliku (logika, wygląd, komentarze) zostaje bez zmian;
zgodność sprawdza porownaj_struktury() (drzewa AST oryginału i kopii identyczne po zamaskowaniu podstawień).
Które zmienne podmieniać i w jakim formacie – konfiguracja.json (propozycja: 01_przygotuj.py, sprawdza dyrektor).
"""
from __future__ import annotations

import ast
import difflib
import re
from pathlib import Path

import wspolne as W

RE_SYMBOL = re.compile(r"^(MODEL_)?\d+_?[A-Za-z]+(_[A-Za-z]+)*(\.(sav|pkl|joblib))?$", re.I)
RE_LICZBA_TXT = re.compile(r"^\s*\d+(?:[.,]\d+)?\s*%?\s*$")
RE_METODA = re.compile(r"(FISHER|ANOVA|RELIEF|SFS|SBS|RFE)", re.I)
RE_ZAKRES = re.compile(r"(^|\.)(set_)?ylim$")
ROLE_WALIDACJI = ("symbole", "acc", "etykiety")
ROLE_KLUCZY = ("nazwy_modeli", "liczby_cech", "pliki_testowe")
KLUCZE_ZAKRESU = {"bottom": 0, "ymin": 0, "top": 1, "ymax": 1}


# ----------------------------------------------------------------------------------------------- źródło
def czytaj_zrodlo(p: Path) -> tuple[str, str, bool]:
    b = Path(p).read_bytes()
    bom = b.startswith(b"\xef\xbb\xbf")
    for kod in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            return b.decode(kod), kod, bom
        except UnicodeDecodeError:
            continue
    raise ValueError(p)


def zapisz_zrodlo(p: Path, tekst: str, kodowanie: str, bom: bool) -> None:
    kod = "utf-8" if kodowanie.startswith("utf-8") else kodowanie
    dane = tekst.encode(kod)
    if bom and kod == "utf-8":
        dane = b"\xef\xbb\xbf" + dane
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_bytes(dane)


# ----------------------------------------------------------------------------------------------- opis węzłów
def _typ(e: ast.AST) -> str:
    if isinstance(e, ast.Constant):
        return type(e.value).__name__
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, (ast.USub, ast.UAdd)) and isinstance(e.operand, ast.Constant):
        return type(e.operand.value).__name__
    if isinstance(e, ast.Name):
        return "zmienna"
    if isinstance(e, (ast.List, ast.Tuple)):
        return "lista"
    return type(e).__name__


def _wartosc(n: ast.AST):
    try:
        return ast.literal_eval(n)
    except Exception:
        return None


def _pozycja(n: ast.AST) -> list[int]:
    return [n.lineno, n.col_offset, n.end_lineno, n.end_col_offset]


def _nazwa_wywolania(f: ast.AST) -> str | None:
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        baza = _nazwa_wywolania(f.value)
        return (baza + "." if baza else "") + f.attr
    return None


def _slownik(n: ast.AST):
    """Dict literal albo dict(klucz=…) → [(klucz, węzeł wartości)] (klucze tekstowe) lub None."""
    if isinstance(n, ast.Dict):
        if not n.keys or any(k is None or not (isinstance(k, ast.Constant) and isinstance(k.value, str))
                             for k in n.keys):
            return None
        return [(k.value, v) for k, v in zip(n.keys, n.values)]
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "dict" and not n.args \
            and n.keywords and all(k.arg for k in n.keywords):
        return [(k.arg, k.value) for k in n.keywords]
    return None


def opis_wartosci(n: ast.AST) -> dict:
    if isinstance(n, (ast.List, ast.Tuple)):
        return dict(rodzaj="lista" if isinstance(n, ast.List) else "krotka", dlugosc=len(n.elts),
                    typy=[_typ(e) for e in n.elts], wartosc=_wartosc(n))
    s = _slownik(n)
    if s is not None:
        return dict(rodzaj="slownik", klucze=[k for k, _ in s],
                    wartosci={k: dict(rodzaj=("zmienna:" + v.id) if isinstance(v, ast.Name) else
                                      opis_wartosci(v)["rodzaj"], wartosc=_wartosc(v),
                                      dlugosc=len(v.elts) if isinstance(v, (ast.List, ast.Tuple)) else None,
                                      typy=[_typ(e) for e in v.elts] if isinstance(v, (ast.List, ast.Tuple))
                                      else [_typ(v)]) for k, v in s})
    if isinstance(n, ast.Constant) or _typ(n) in ("int", "float"):
        return dict(rodzaj="stala", typy=[_typ(n)], wartosc=_wartosc(n))
    return dict(rodzaj="wyrazenie", typy=[type(n).__name__], wartosc=None)


# ----------------------------------------------------------------------------------------------- analiza
class _Zbieracz(ast.NodeVisitor):
    def __init__(self):
        self.funkcja = None
        self.przypisania, self.funkcje, self.inputy, self.wywolania, self.stale = [], [], [], [], []
        self.wywolania_liczbowe = []
        self.petle_for = 0
        self.klucze_odczytywane = set()

    def visit_FunctionDef(self, n):
        self.funkcje.append(dict(nazwa=n.name, argumenty=[a.arg for a in n.args.args], wiersz=n.lineno))
        stara, self.funkcja = self.funkcja, n.name
        self.generic_visit(n)
        self.funkcja = stara

    visit_AsyncFunctionDef = visit_FunctionDef

    def _przypisanie(self, cel, wartosc, n):
        if isinstance(cel, ast.Name) and wartosc is not None:
            o = opis_wartosci(wartosc)
            o.update(nazwa=cel.id, wiersz=n.lineno, pozycja=_pozycja(wartosc), zasieg=self.funkcja or "moduł")
            self.przypisania.append(o)

    def visit_Assign(self, n):
        if len(n.targets) == 1:
            self._przypisanie(n.targets[0], n.value, n)
        self.generic_visit(n)

    def visit_AnnAssign(self, n):
        self._przypisanie(n.target, n.value, n)
        self.generic_visit(n)

    def visit_For(self, n):
        self.petle_for += 1
        self.generic_visit(n)

    def visit_Subscript(self, n):
        if isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
            self.klucze_odczytywane.add(n.slice.value)
        self.generic_visit(n)

    def visit_Call(self, n):
        nazwa = _nazwa_wywolania(n.func)
        if nazwa == "input":
            self.inputy.append(dict(wiersz=n.lineno, pytanie=_wartosc(n.args[0]) if n.args else ""))
        if nazwa and re.search(r"(^|\.)(load|open|read_csv|savefig|show|classification_report|confusion_matrix|"
                               r"ConfusionMatrixDisplay|from_predictions|from_estimator|predict|bar|barh|bar_label|"
                               r"text|imshow|heatmap|print|dump|to_csv|figure|subplots|ylim|set_ylim|xticks|"
                               r"DataFrame)$", nazwa):
            arg = [_wartosc(a) for a in n.args[:3]]
            self.wywolania.append(dict(funkcja=nazwa, wiersz=n.lineno, zasieg=self.funkcja or "moduł",
                                       argumenty_stale=[a for a in arg if isinstance(a, (str, int, float))]))
        if nazwa and RE_ZAKRES.search(nazwa):
            arg = [(i, a) for i, a in enumerate(n.args)]
            arg += [(KLUCZE_ZAKRESU[k.arg], k.value) for k in n.keywords if k.arg in KLUCZE_ZAKRESU]
            if arg and all(_typ(a) in ("int", "float") for _, a in arg):
                self.wywolania_liczbowe.append(dict(funkcja=nazwa, wiersz=n.lineno, zasieg=self.funkcja or "moduł",
                                                    wartosci=[_wartosc(a) for _, a in sorted(arg, key=lambda t: t[0])],
                                                    typy=[_typ(a) for _, a in sorted(arg, key=lambda t: t[0])]))
        self.generic_visit(n)

    def visit_Constant(self, n):
        if isinstance(n.value, str) and "\n" not in n.value and len(n.value) < 200 and \
                re.search(r"\.(pkl|sav|joblib|csv|png|jpg|txt)\b|[\\/]$", n.value):
            self.stale.append(dict(wiersz=n.lineno, tekst=n.value))


def analizuj(p: Path) -> dict:
    tekst, kod, bom = czytaj_zrodlo(p)
    drzewo = ast.parse(tekst)
    z = _Zbieracz()
    z.visit(drzewo)
    importy = sorted({(a.name.split(".")[0]) for n in ast.walk(drzewo) if isinstance(n, ast.Import)
                      for a in n.names} | {n.module.split(".")[0] for n in ast.walk(drzewo)
                                           if isinstance(n, ast.ImportFrom) and n.module})
    return dict(plik=str(p), sha256=W.sha256(p), kodowanie=kod, bom=bom, wierszy=tekst.count("\n") + 1,
                importy=importy, funkcje=z.funkcje, przypisania=z.przypisania, inputy=z.inputy,
                wywolania=z.wywolania, wywolania_liczbowe=z.wywolania_liczbowe, stale_plikowe=z.stale,
                petle_for=z.petle_for, klucze_odczytywane=sorted(z.klucze_odczytywane))


# ----------------------------------------------------------------------------------------------- propozycje
def _wszystkie(a: dict, typy: set) -> bool:
    return bool(a.get("typy")) and all(t in typy for t in a["typy"])


def _ocena_nazwy(nazwa: str, wzorzec: str) -> int:
    return 3 if re.search(wzorzec, nazwa, re.I) else 0


def _czy_pozycje(a: dict) -> bool:
    w = a.get("wartosc")
    return isinstance(w, (list, tuple)) and len(w) >= 2 and list(w) == list(range(len(w)))


def _format_liczby_tekstu(przyklad: str) -> dict:
    m = re.match(r"^(?P<przed>\D*?)(?P<liczba>\d+(?:[.,]\d+)?)(?P<po>.*)$", przyklad)
    if not m:
        return dict(format_etykiety="{acc}", miejsca_etykiety=0, separator_etykiety=".")
    liczba = m["liczba"]
    sep = "," if "," in liczba else "."
    miejsca = len(re.split(r"[.,]", liczba)[1]) if re.search(r"[.,]", liczba) else 0
    return dict(format_etykiety=m["przed"] + "{acc}" + m["po"], miejsca_etykiety=miejsca, separator_etykiety=sep)


def proponuj_walidacja(an: dict) -> tuple[dict, dict, dict, list[str]]:
    """→ (podstawienia {zmienna: rola}, wywołania {funkcja: rola}, formaty, uwagi) – „wykresy walidacji”."""
    uwagi = []
    listy = [a for a in an["przypisania"] if a["rodzaj"] in ("lista", "krotka") and a["dlugosc"] >= 2]
    oceny = {r: [] for r in ROLE_WALIDACJI + ("pozycje",)}
    for a in listy:
        w = a["wartosc"] if isinstance(a["wartosc"], (list, tuple)) else None
        if not w:
            continue
        if _wszystkie(a, {"str"}):
            sym = sum(bool(RE_SYMBOL.match(x)) for x in w) / len(w)
            liczb = sum(bool(RE_LICZBA_TXT.match(x)) for x in w) / len(w)
            if liczb >= 0.99:
                oceny["etykiety"].append((5 + _ocena_nazwy(a["nazwa"], r"etyk|label|napis|opis|tekst|text"), a))
            elif sym >= 0.6:
                oceny["symbole"].append((5 * sym + _ocena_nazwy(a["nazwa"], r"model|symbol|nazw"), a))
        elif _wszystkie(a, {"int"}) and _czy_pozycje(a):
            oceny["pozycje"].append((4 + _ocena_nazwy(a["nazwa"], r"pos|poz|x"), a))
        elif _wszystkie(a, {"int", "float"}):
            oceny["acc"].append((4 + _ocena_nazwy(a["nazwa"], r"acc|dok|wynik|score|walid|val|proc"), a))
    podst, uzyte = {}, set()
    for rola in ROLE_WALIDACJI + ("pozycje",):
        for _, a in sorted(oceny[rola], key=lambda t: -t[0]):
            if a["nazwa"] not in uzyte:
                podst[a["nazwa"]] = rola
                uzyte.add(a["nazwa"])
                break
        else:
            if rola != "pozycje":
                uwagi.append(f"nie rozpoznano listy roli „{rola}” – uzupełnij podstawienia_walidacja ręcznie")
    dl = {a["nazwa"]: a["dlugosc"] for a in listy if a["nazwa"] in podst}
    if len(set(dl.values())) > 1:
        uwagi.append(f"listy mają różne długości w przykładzie prowadzącego: {dl}")
    formaty, acc_przyklad = {}, None
    for a in listy:
        rola = podst.get(a["nazwa"])
        w = a["wartosc"]
        if not w:
            continue
        if rola == "symbole":
            s = str(w[0])
            if s.upper().startswith("MODEL_"):
                formaty["format_symbolu"] = s[:6] + "{N}_{M}_{K}"
            else:
                formaty["format_symbolu"] = "{N}_{M}_{K}"
                if not re.match(r"^\d+_[A-Za-z]+_[A-Za-z]+$", s):
                    uwagi.append(f"symbol w przykładzie „{s}” ma inny układ niż N_METODA_KLASYFIKATOR – przyjęto "
                                 f"„{{N}}_{{M}}_{{K}}”")
            if len(w) >= 3:
                ns = [int(re.match(r"^(?:MODEL_)?(\d+)", str(x), re.I).group(1)) for x in w
                      if re.match(r"^(?:MODEL_)?(\d+)", str(x), re.I)]
                if len(ns) == len(w):
                    formaty["kolejnosc_wykresu"] = "liczba_cech" if ns == sorted(ns) else "metody"
        elif rola == "acc":
            acc_przyklad = list(w)
            if all(isinstance(x, float) and x <= 1.5 for x in w):
                formaty["format_acc"] = "ulamek"
            elif all(isinstance(x, int) for x in w):
                formaty["format_acc"] = "int"
            else:
                formaty["format_acc"] = "float"
        elif rola == "etykiety":
            formaty.update(_format_liczby_tekstu(str(w[0])))
            liczby = [float(re.sub(r"[^\d.,]", "", str(x)).replace(",", ".") or 0) for x in w]
            formaty["skala_etykiety"] = "ulamek" if max(liczby) <= 1.5 else "procent"
    wywolania = {}
    for c in an.get("wywolania_liczbowe", []):
        if len(c["wartosci"]) == 2:
            wywolania[c["funkcja"]] = "zakres_y"
            formaty["zakres_y_min_szerokosc"] = c["wartosci"][1] - c["wartosci"][0]
            if acc_przyklad:
                formaty["zakres_y_marginesy"] = [min(acc_przyklad) - c["wartosci"][0], c["wartosci"][1] - max(acc_przyklad)]
            uwagi.append(f"zakres osi Y ustawiony na sztywno: {c['funkcja']}{tuple(c['wartosci'])} (w. {c['wiersz']}) – "
                         f"dobrany do danych prowadzącego; podstawiamy zakres dla naszych dokładności "
                         f"(ten sam margines: min − {formaty.get('zakres_y_marginesy', [1, 1])[0]}, "
                         f"max + {formaty.get('zakres_y_marginesy', [1, 1])[1]}, nie węższy niż "
                         f"{c['wartosci'][1] - c['wartosci'][0]:g} – jak u prowadzącego)")
    return podst, wywolania, formaty, uwagi


def _rola_klucza(klucz: str, opis: dict) -> str | None:
    typy = set(opis.get("typy") or [])
    w = opis.get("wartosc")
    teksty = [x for x in (w if isinstance(w, (list, tuple)) else [w]) if isinstance(x, str)]
    if typy and typy <= {"int"}:
        return "liczby_cech"
    if teksty and all(x.lower().endswith(".csv") for x in teksty):
        return "pliki_testowe"
    if re.search(r"file|plik|csv|data|dane|test|zbi", klucz, re.I):
        return "pliki_testowe"
    if re.search(r"feat|cech|liczb|num|ile|^n$|^k$|n_f|column|kolumn|range|zakres", klucz, re.I):
        return "liczby_cech"
    if teksty or re.search(r"name|nazw|model|symbol", klucz, re.I):
        return "nazwy_modeli"
    return None


def _wzorzec_nazwy_modelu(przyklad: str) -> tuple[str | None, str, str]:
    s = str(przyklad).replace("\\", "/")
    katalog, _, nazwa = s.rpartition("/")
    roz = ""
    for e in (".sav", ".pkl", ".joblib"):
        if nazwa.lower().endswith(e):
            roz, nazwa = nazwa[-len(e):], nazwa[: -len(e)]
    if re.match(r"^MODEL_\d+_[A-Za-z]+_[A-Za-z]+$", nazwa, re.I):
        return nazwa[:6] + "{N}_{M}_{K}" + roz, katalog, roz
    if re.match(r"^\d+_[A-Za-z]+_[A-Za-z]+$", nazwa):
        return "{N}_{M}_{K}" + roz, katalog, roz
    return None, katalog, roz


def _wzorzec_pliku(przyklad: str) -> tuple[str | None, str]:
    s = str(przyklad).replace("\\", "/")
    katalog, _, nazwa = s.rpartition("/")
    m = RE_METODA.search(nazwa)
    if not m:
        return None, katalog
    return nazwa[: m.start()] + "{M}" + nazwa[m.end():], katalog


def mapuj_symbole_klas(przyklad: list) -> tuple[list[str] | None, str]:
    """Skróty klas z przykładu prowadzącego → nasze klasy 0…4 (synonimy). Wynik w NASZEJ kolejności klas; klasy,
    których prowadzący nie ma (u niego 4 klasy: N, SK, MM, SCC – brak BCC), dostają skrót domyślny."""
    if not przyklad or len(przyklad) > len(W.KLASY):
        return None, "liczba skrótów w przykładzie > liczba naszych klas"
    przypisanie = {}
    for s in przyklad:
        klucz = re.sub(r"[^A-Z]", "", W.bez_ogonkow(str(s)).upper())
        trafione = [k for k, syn in W.SYNONIMY_KLAS.items() if klucz in syn]
        if len(trafione) != 1 or trafione[0] in przypisanie:
            return None, f"skrótu „{s}” nie da się jednoznacznie przypisać klasie"
        przypisanie[trafione[0]] = str(s)
    wynik = [przypisanie.get(k, W.SYMBOLE_KLAS[k]) for k in sorted(W.KLASY)]
    dopisane = [f"{k}: {W.SYMBOLE_KLAS[k]}" for k in sorted(W.KLASY) if k not in przypisanie]
    zmiana = [przypisanie[k] for k in sorted(przypisanie)] != [str(s) for s in przyklad]
    return wynik, ("skróty prowadzącego przypisane naszym klasom 0…4"
                   + (f"; dopisano brakujące: {', '.join(dopisane)}" if dopisane else "")
                   + ("; inna kolejność klas niż w przykładzie – przestawiono" if zmiana else ""))


def proponuj_ewaluacja(an: dict) -> tuple[dict, dict, dict, list[str]]:
    """→ (podstawienia {zmienna: rola}, klucze słownika {klucz: rola}, formaty, uwagi) – „ewaluacja modeli”."""
    uwagi, podst, klucze, formaty = [], {}, {}, {}
    slowniki = []
    for a in an["przypisania"]:
        if a["rodzaj"] != "slownik" or len(a["klucze"]) < 2:
            continue
        role = {k: (_rola_klucza(k, o) if not o["rodzaj"].startswith("zmienna:") else
                    _rola_klucza(k, next((b for b in an["przypisania"] if b["nazwa"] == o["rodzaj"][8:]), {})))
                for k, o in a["wartosci"].items()}
        trafione = {r for r in role.values() if r}
        slowniki.append((len(trafione) + _ocena_nazwy(a["nazwa"], r"model"), a, role))
    if slowniki:
        _, a, role = max(slowniki, key=lambda t: t[0])
        podst[a["nazwa"]] = "slownik_modeli"
        for k, r in role.items():
            if r is None:
                uwagi.append(f"klucz „{k}” słownika {a['nazwa']} – rola nieznana (wartość zostaje bez zmian)")
                continue
            o = a["wartosci"][k]
            if o["rodzaj"].startswith("zmienna:"):
                podst[o["rodzaj"][8:]] = r
            else:
                klucze[k] = r
        if len(set(r for r in role.values() if r)) < 3:
            uwagi.append(f"w słowniku {a['nazwa']} rozpoznano role: {role} – sprawdź (oczekiwane: nazwa modelu, "
                         f"liczba cech, plik testowy)")
        if sum(1 for b in an["przypisania"] if b["nazwa"] == a["nazwa"]) > 1:
            uwagi.append(f"zmienna {a['nazwa']} przypisana ponownie (np. {a['nazwa']} = pd.DataFrame({a['nazwa']})) – "
                         f"podstawiamy tylko literał słownika")
        literalne = [o for o in a["wartosci"].values() if not o["rodzaj"].startswith("zmienna:")]
        if literalne:
            formaty["ksztalt_wartosci"] = "lista" if any(o["rodzaj"] in ("lista", "krotka") for o in literalne) \
                else "skalar"
        for k, o in a["wartosci"].items():
            r = role.get(k)
            w = o.get("wartosc")
            if o["rodzaj"].startswith("zmienna:"):
                w = next((b.get("wartosc") for b in an["przypisania"] if b["nazwa"] == o["rodzaj"][8:]), None)
            prz = w[0] if isinstance(w, (list, tuple)) and w else w
            if r == "nazwy_modeli" and isinstance(prz, str):
                f, kat, roz = _wzorzec_nazwy_modelu(prz)
                if f:
                    formaty["format_nazwy_modelu"] = f
                else:
                    uwagi.append(f"nazwa modelu w przykładzie „{prz}” – nietypowy układ; przyjęto MODEL_{{N}}_{{M}}_{{K}}")
                if roz:
                    formaty["rozszerzenia_modeli"] = [roz.lower()]
                if kat:
                    formaty["podkatalog_modeli"] = kat
                    formaty["podkatalog_modeli_w_nazwie"] = kat
            if r == "pliki_testowe" and isinstance(prz, str):
                f, kat = _wzorzec_pliku(prz)
                if f:
                    formaty["format_pliku_testowego"] = f
                if kat:
                    formaty["podkatalog_danych"] = kat
                    formaty["podkatalog_danych_w_nazwie"] = kat
    else:
        uwagi.append("nie znaleziono słownika modeli (dict: nazwa modelu / liczba cech / plik testowy) – szukam list")
        for a in an["przypisania"]:
            if a["rodzaj"] not in ("lista", "krotka"):
                continue
            r = _rola_klucza(a["nazwa"], a)
            if r and r not in podst.values() and not (r == "liczby_cech" and _czy_pozycje(a)):
                podst[a["nazwa"]] = r
    listy = [a for a in an["przypisania"] if a["rodzaj"] in ("lista", "krotka") and a["dlugosc"] >= 2]
    klasy = [a for a in listy if _wszystkie(a, {"int"}) and _czy_pozycje(a) and a["nazwa"] not in podst]
    if klasy:
        a = max(klasy, key=lambda b: _ocena_nazwy(b["nazwa"], r"class|klas|label|etyk"))
        podst[a["nazwa"]] = "klasy"
        if a["dlugosc"] != len(W.KLASY):
            uwagi.append(f"lista etykiet klas w przykładzie ma {a['dlugosc']} pozycji, u nas {len(W.KLASY)} – "
                         f"podstawiamy {sorted(W.KLASY)}")
    kand = []
    for b in listy:
        if not _wszystkie(b, {"str"}) or b["nazwa"] in podst:
            continue
        mapa, opis = mapuj_symbole_klas(b["wartosc"])
        if mapa:
            kand.append((_ocena_nazwy(b["nazwa"], r"class|klas|name|nazw|symbol|label|etyk|target"), b, mapa, opis))
    if kand:
        _, b, mapa, opis = max(kand, key=lambda t: t[0])
        podst[b["nazwa"]] = "symbole_klas"
        formaty["symbole_klas"] = mapa
        formaty["symbole_klas_prowadzacego"] = b["wartosc"]
        uwagi.append(f"skróty klas ({b['nazwa']} w {b['zasieg']}): {b['wartosc']} → {mapa} ({opis})")
    else:
        uwagi.append("nie znaleziono listy skrótów nazw klas (np. ['N', 'SK', 'MM', 'SCC']) – sprawdź skrypt")
    for s in an["stale_plikowe"]:
        t = s["tekst"]
        if re.search(r"[\\/]$", t) and re.search(r"model", t, re.I) and "podkatalog_modeli" not in formaty:
            formaty["podkatalog_modeli"] = t.rstrip("\\/")
            uwagi.append(f"skrypt dokleja katalog „{t}” do nazwy modelu – modele trafią do tego podfolderu")
        if re.search(r"[\\/]$", t) and re.search(r"dane|data|test|selek|zbior", t, re.I) and \
                "podkatalog_danych" not in formaty:
            formaty["podkatalog_danych"] = t.rstrip("\\/")
            uwagi.append(f"skrypt dokleja katalog „{t}” do nazwy pliku – zbiory testowe trafią do tego podfolderu")
    rozsz = sorted({"." + m.group(1).lower() for s in an["stale_plikowe"]
                    for m in [re.search(r"\.(pkl|sav|joblib)\b", s["tekst"], re.I)] if m})
    if rozsz:
        formaty["rozszerzenia_modeli"] = sorted(set(formaty.get("rozszerzenia_modeli", [])) | set(rozsz))
    return podst, klucze, formaty, uwagi


# ----------------------------------------------------------------------------------------------- literały
def _cudzyslow(tekst: str, pozycja: list[int]) -> str:
    linie = tekst.split("\n")
    frag = linie[pozycja[0] - 1].encode("utf-8")[pozycja[1]:].decode("utf-8", errors="ignore")
    m = re.search(r"['\"]", frag)
    return m.group(0) if m else "'"


def literal(v, q: str = "'") -> str:
    if isinstance(v, str):
        r = repr(v)
        if q == '"' and "'" not in v and '"' not in v:
            r = '"' + r[1:-1] + '"'
        return r
    if isinstance(v, bool) or v is None:
        return repr(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, (list, tuple)):
        s = ", ".join(literal(x, q) for x in v)
        return f"[{s}]" if isinstance(v, list) else f"({s}{',' if len(v) == 1 else ''})"
    raise TypeError(type(v))


def _ksztalt(wartosci: list, oryginal: dict, ksztalt: str):
    if oryginal.get("rodzaj") == "krotka":
        return tuple(wartosci)
    if (ksztalt == "skalar" or oryginal.get("rodzaj") == "stala") and len(wartosci) == 1:
        return wartosci[0]
    return list(wartosci)


# ----------------------------------------------------------------------------------------------- plan i wypełnienie
def _wezly_slownika(tekst: str, wiersz: int):
    for n in ast.walk(ast.parse(tekst)):
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.lineno == wiersz:
            s = _slownik(n.value)
            if s:
                return s
    return []


def plan_podstawien(an: dict, podstawienia: dict, klucze: dict, wartosci: dict, ksztalt: str = "lista",
                    tekst: str = "", wywolania: dict | None = None) -> tuple[list[dict], list[str]]:
    """Lista zmian {pozycja (węzeł), nowy (kod), opis}. wartosci: rola → lista wartości."""
    plan, uwagi = [], []
    for nazwa, rola in podstawienia.items():
        przyp = [a for a in an["przypisania"] if a["nazwa"] == nazwa]
        lit = [a for a in przyp if a["rodzaj"] != "wyrazenie"]
        if not lit:
            uwagi.append(f"zmienna „{nazwa}” (rola {rola}) nie występuje w skrypcie jako przypisanie literału")
            continue
        if len(lit) > 1:
            uwagi.append(f"zmienna „{nazwa}” przypisana literałem {len(lit)} razy – podmieniono wszystkie")
        for a in lit:
            if rola == "slownik_modeli":
                if a["rodzaj"] != "slownik":
                    continue
                for k, wezel in _wezly_slownika(tekst, a["wiersz"]):
                    r = klucze.get(k)
                    if r is None or r not in wartosci or isinstance(wezel, ast.Name):
                        continue
                    nowy = literal(_ksztalt(wartosci[r], a["wartosci"][k], ksztalt), _cudzyslow(tekst, _pozycja(wezel)))
                    plan.append(dict(pozycja=_pozycja(wezel), nowy=nowy, opis=f"{nazwa}['{k}'] ({r})",
                                     wiersz=wezel.lineno))
                continue
            if rola not in wartosci:
                uwagi.append(f"brak wartości dla roli „{rola}” (zmienna {nazwa})")
                continue
            nowy = literal(_ksztalt(wartosci[rola], a, ksztalt if rola in ROLE_KLUCZY else "lista"),
                           _cudzyslow(tekst, a["pozycja"]))
            plan.append(dict(pozycja=a["pozycja"], nowy=nowy, opis=f"{nazwa} ({rola})", wiersz=a["wiersz"]))
    for funkcja, rola in (wywolania or {}).items():
        if rola not in wartosci:
            uwagi.append(f"brak wartości dla roli „{rola}” (wywołanie {funkcja})")
            continue
        znalezione = 0
        for n in ast.walk(ast.parse(tekst)):
            if not (isinstance(n, ast.Call) and _nazwa_wywolania(n.func) == funkcja):
                continue
            arg = [(i, a) for i, a in enumerate(n.args)] + [(KLUCZE_ZAKRESU[k.arg], k.value) for k in n.keywords
                                                            if k.arg in KLUCZE_ZAKRESU]
            if not arg or not all(_typ(a) in ("int", "float") for _, a in arg):
                continue
            znalezione += 1
            for i, a in arg:
                if i < len(wartosci[rola]):
                    plan.append(dict(pozycja=_pozycja(a), nowy=literal(wartosci[rola][i]),
                                     opis=f"{funkcja}(…) argument {i + 1} ({rola})", wiersz=a.lineno))
        if not znalezione:
            uwagi.append(f"nie znaleziono wywołania {funkcja}(liczby) – zakres osi bez zmian")
    return plan, uwagi


def zastosuj(tekst: str, plan: list[dict]) -> str:
    """Podmiana fragmentów źródła wg pozycji AST (kolumny = bajty UTF-8 w wierszu), od końca pliku."""
    b = tekst.encode("utf-8")
    starty = [0]
    for i, c in enumerate(b):
        if c == 10:
            starty.append(i + 1)
    for z in sorted(plan, key=lambda z: (z["pozycja"][0], z["pozycja"][1]), reverse=True):
        l1, c1, l2, c2 = z["pozycja"]
        p1, p2 = starty[l1 - 1] + c1, starty[l2 - 1] + c2
        b = b[:p1] + z["nowy"].encode("utf-8") + b[p2:]
    return b.decode("utf-8")


class _Maska(ast.NodeTransformer):
    """Zastępuje podstawione wartości stałą „<PODSTAWIONE>” (porównanie struktury oryginału i kopii)."""

    def __init__(self, podstawienia: dict, klucze: dict, wywolania: dict | None = None):
        self.podst, self.klucze, self.wyw = podstawienia, klucze, wywolania or {}

    def _maskuj(self, cel, wartosc):
        if not (isinstance(cel, ast.Name) and cel.id in self.podst and wartosc is not None):
            return wartosc
        if self.podst[cel.id] == "slownik_modeli":
            if isinstance(wartosc, ast.Dict):
                wartosc.values = [ast.Constant("<PODSTAWIONE>") if isinstance(k, ast.Constant) and k.value in
                                  self.klucze and not isinstance(v, ast.Name) else v
                                  for k, v in zip(wartosc.keys, wartosc.values)]
            elif isinstance(wartosc, ast.Call) and isinstance(wartosc.func, ast.Name) and wartosc.func.id == "dict":
                for kw in wartosc.keywords:
                    if kw.arg in self.klucze and not isinstance(kw.value, ast.Name):
                        kw.value = ast.Constant("<PODSTAWIONE>")
            return wartosc
        if opis_wartosci(wartosc)["rodzaj"] == "wyrazenie":
            return wartosc
        return ast.Constant("<PODSTAWIONE>")

    def visit_Assign(self, n):
        self.generic_visit(n)
        if len(n.targets) == 1:
            n.value = self._maskuj(n.targets[0], n.value)
        return n

    def visit_AnnAssign(self, n):
        self.generic_visit(n)
        n.value = self._maskuj(n.target, n.value)
        return n

    def visit_Call(self, n):
        self.generic_visit(n)
        if _nazwa_wywolania(n.func) in self.wyw:
            n.args = [ast.Constant("<PODSTAWIONE>") if _typ(a) in ("int", "float") else a for a in n.args]
            for k in n.keywords:
                if k.arg in KLUCZE_ZAKRESU and _typ(k.value) in ("int", "float"):
                    k.value = ast.Constant("<PODSTAWIONE>")
        return n


def porownaj_struktury(oryginal: str, kopia: str, podstawienia: dict, klucze: dict,
                       wywolania: dict | None = None) -> bool:
    a = _Maska(podstawienia, klucze, wywolania).visit(ast.parse(oryginal))
    b = _Maska(podstawienia, klucze, wywolania).visit(ast.parse(kopia))
    return ast.dump(a, include_attributes=False) == ast.dump(b, include_attributes=False)


def diff(oryginal: str, kopia: str, nazwa: str) -> str:
    return "".join(difflib.unified_diff(oryginal.splitlines(keepends=True), kopia.splitlines(keepends=True),
                                        fromfile=f"{nazwa} (oryginał)", tofile=f"{nazwa} (kopia robocza)", n=1))


def utworz_kopie(oryginal: Path, cel: Path, podstawienia: dict, klucze: dict, wartosci: dict,
                 ksztalt: str = "lista", wywolania: dict | None = None) -> dict:
    """Kopia robocza z podstawionymi danymi → słownik z planem, diff, kontrolą struktury."""
    tekst, kod, bom = czytaj_zrodlo(oryginal)
    an = analizuj(oryginal)
    plan, uwagi = plan_podstawien(an, podstawienia, klucze, wartosci, ksztalt, tekst, wywolania)
    nowy = zastosuj(tekst, plan)
    ast.parse(nowy)
    zapisz_zrodlo(cel, nowy, kod, bom)
    ok = porownaj_struktury(tekst, nowy, podstawienia, klucze, wywolania)
    return dict(oryginal=W.wzgl(oryginal), kopia=W.wzgl(cel), sha256_oryginalu=W.sha256(oryginal),
                sha256_kopii=W.sha256(cel), zmiany=[dict(opis=z["opis"], wiersz=z["wiersz"], nowy=z["nowy"])
                                                    for z in sorted(plan, key=lambda z: (z["wiersz"], z["opis"]))],
                struktura_zgodna=ok, uwagi=uwagi, diff=diff(tekst, nowy, oryginal.name))
