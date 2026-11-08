"""makra.py – lista zadań MaZda (obraz BMP → raport .par) i generowanie makr (*.txt) dla MaZda 4.x.

Polecenia makr MaZda (Script Instructions for MaZda 4.5 / MaZda User's Manual p. 2.6):
  LoadOptions plik.ini – wczytanie opcji analizy;   LoadImage plik.bmp – wczytanie obrazu (ROI = cały obraz);
  RunAnalysis – obliczenie cech;   SaveReport plik.par – zapis raportu z bieżącej zakładki okna Report;
  CloseReport – zamknięcie tej zakładki;   Exit – bezwarunkowe zakończenie programu;   // lub ; – komentarz.
"""
from __future__ import annotations

from pathlib import Path

import wspolne as W


def zadania(kod: str) -> list[dict]:
    """Wszystkie pary obraz BMP → raport .par zbioru (wg legendy z 01_bmp.py)."""
    leg_p = W.plik_legendy(kod)
    if not leg_p.exists():
        raise SystemExit(f"Brak {leg_p} – najpierw uruchom 01_bmp.py --zbior {kod}")
    leg = W.czytaj_csv(leg_p)
    baza = W.katalog_zbioru(kod)
    return [dict(klasa=int(r.klasa), nr=int(r.nr), bmp=baza / r.plik_bmp, par=baza / r.plik_par)
            for r in leg.itertuples()]


def par_poprawny(p: Path, wzorcowe: list[str] | None) -> tuple[bool, str]:
    """Czy raport .par istnieje i ma pełną listę cech (jak w teście)."""
    p = Path(p)
    if not p.exists():
        return False, "brak"
    if p.stat().st_size == 0:
        return False, "pusty"
    try:
        r = W.czytaj_par(p)
    except Exception as e:  # pragma: no cover
        return False, f"błąd odczytu: {e}"
    if not r["cechy"]:
        return False, "brak cech"
    if wzorcowe is not None and not W.lista_cech_zgodna(list(r["cechy"]), wzorcowe):
        return False, f"lista cech różna od wzorcowej ({len(r['cechy'])} vs {len(wzorcowe)})"
    return True, "ok"


def brakujace(kod: str, sprawdz_tresc: bool = True) -> tuple[list[dict], dict]:
    """Zadania bez poprawnego .par. Niepoprawne pliki są zgłaszane (nie usuwane)."""
    wz = W.cechy_wzorcowe() if sprawdz_tresc else None
    brak, niepoprawne = [], {}
    for z in zadania(kod):
        if not z["par"].exists():
            brak.append(z)
            continue
        if sprawdz_tresc:
            ok, powod = par_poprawny(z["par"], wz)
            if not ok:
                niepoprawne[str(z["par"])] = powod
                brak.append(z)
    return brak, niepoprawne


def _ascii(t: str) -> str:
    """Komentarze w makrze tylko w ASCII (program ANSI z 2008 r.)."""
    import unicodedata
    t = t.replace("–", "-").replace("—", "-").replace("→", "->").replace("ł", "l").replace("Ł", "L")
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")


def bok_bmp(p: Path) -> int:
    """Szerokość obrazu z nagłówka BMP (BITMAPINFOHEADER, bajty 18–21)."""
    with open(p, "rb") as f:
        return int.from_bytes(f.read(26)[18:22], "little", signed=True)


def tresc_makra(zad: list[dict], opcje: Path | None = None, koniec_exit: bool = True, opis: str = "") -> str:
    """Treść makra: dla każdego obrazu LoadImage → RunAnalysis → SaveReport → CloseReport.

    Obrazy w makrze są ułożone od największego do najmniejszego: MaZda nie resetuje ROI przy LoadImage,
    tylko przycina ROI poprzedniego obrazu do nowego (test fazy 4, DECYZJE.md). Pierwszy obraz po starcie
    programu dostaje ROI = cały obraz, a przy malejących rozmiarach przycięty ROI nadal pokrywa cały kadr."""
    zad = sorted(zad, key=lambda z: -bok_bmp(z["bmp"]))
    w = ["// NPZ lab 3 - makro MaZda wygenerowane automatycznie (makra.py). Nie edytuj recznie.",
         f"// {_ascii(opis)}" if opis else "//",
         "// Dla kazdego obrazu: wczytanie (ROI = caly obraz), analiza, zapis raportu .par, zamkniecie zakladki.",
         "// Kolejnosc: od najwiekszego obrazu (MaZda przycina ROI poprzedniego obrazu do nowego)."]
    if opcje is not None:
        w.append(f"LoadOptions {W.sciezka_w_makrze(opcje)}")
    for z in zad:
        w += [f"LoadImage {W.sciezka_w_makrze(z['bmp'])}",
              "RunAnalysis",
              f"SaveReport {W.sciezka_w_makrze(z['par'])}",
              "CloseReport"]
    if koniec_exit:
        w.append("Exit")
    return "\n".join(w) + "\n"


def zapisz_makro(p: Path, tresc: str) -> Path:
    """Makro w ASCII z końcami wierszy CRLF (program dla Windows)."""
    if not tresc.isascii():
        raise SystemExit("Makro zawiera znaki spoza ASCII – sprawdź ścieżki.")
    W.zapisz_txt(p, tresc, kodowanie="ascii", crlf=True)
    return p


def opcje_do_makra() -> Path | None:
    return W.PLIK_OPCJI if W.PLIK_OPCJI.exists() else None


KATALOG_TESTU = W.QC / "test_par"


def zadania_testowe(kod: str) -> list[dict]:
    """Obrazy do testu MaZda: z każdej klasy kadr o medianowym rozmiarze + najmniejszy i największy kadr zbioru
    (czas analizy zależy od rozmiaru). Wyniki trafiają do qc/test_par/klasaK-par/klasaK-N.par, a kopie obrazów do
    qc/test_par/klasaK/N.bmp – qc/test_par to miniatura docelowej struktury (próba skryptu prowadzącego)."""
    leg = W.czytaj_csv(W.plik_legendy(kod)).sort_values(["szer_px", "klasa", "nr"]).reset_index(drop=True)
    wybrane = []
    for _, g in leg.groupby("klasa"):
        wybrane.append(g.iloc[len(g) // 2])
    wybrane += [leg.iloc[0], leg.iloc[-1]]
    baza = W.katalog_zbioru(kod)
    out, byly = [], set()
    for r in wybrane:
        k, nr = int(r.klasa), int(r.nr)
        if (k, nr) in byly:
            continue
        byly.add((k, nr))
        out.append(dict(klasa=k, nr=nr, bmp=baza / r.plik_bmp, bok=int(r.szer_px),
                        bmp_kopia=KATALOG_TESTU / W.WZOR_KAT_BMP.format(k=k) / W.WZOR_BMP.format(n=nr),
                        par=KATALOG_TESTU / W.WZOR_KAT_PAR.format(k=k) / W.WZOR_PAR.format(k=k, n=nr)))
    return sorted(out, key=lambda z: (z["klasa"], z["nr"]))


def przygotuj_test(kod: str) -> list[dict]:
    """Czyści qc/test_par, kopiuje obrazy testowe (miniatura struktury klasaK/ + klasaK-par/)."""
    import shutil
    if KATALOG_TESTU.exists():
        shutil.rmtree(KATALOG_TESTU)
    zad = zadania_testowe(kod)
    for z in zad:
        z["par"].parent.mkdir(parents=True, exist_ok=True)
        z["bmp_kopia"].parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(z["bmp"], z["bmp_kopia"])
        z["bmp"] = z["bmp_kopia"]            # makro testowe czyta kopię (nagłówek raportu wskaże qc/test_par/…)
    return zad
