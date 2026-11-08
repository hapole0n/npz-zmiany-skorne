"""05_dane.py – kontrolny zbiór cech z raportów .par i weryfikacja data_full.csv (wynik skryptu prowadzącego).

  python 05_dane.py kontrolny [--zbior A]
      → qc/data_full_kontrolny_<kod>.csv: wiersz = obraz (klasa, nr, plik, isic_id + wszystkie cechy z .par),
        niezależnie od skryptu prowadzącego; qc/cechy_<kod>.csv: lista cech z grupami.
  python 05_dane.py porownaj [--zbior A] [--plik zbiory/A_mazda/data_full.csv]
      → porównanie data_full.csv z plikiem kontrolnym: wykrycie separatora i przecinka dziesiętnego, układu
        (wiersze = obrazy albo wiersze = cechy), dopasowanie kolumn (po nazwach albo po rozkładach wartości)
        i wierszy (po wartościach cech – kolejność wierszy w data_full.csv może być dowolna, np. 1, 10, 100, 2…).
        Wartości uznaje się za zgodne, jeśli różnią się najwyżej o pół jednostki ostatniej cyfry zapisu
        w data_full.csv (skrypt może zaokrąglać). Wynik: qc/porownanie_<kod>.json
        + <zbiór>/legenda_wierszy.csv (wiersz data_full.csv → obraz klasaK/N.bmp, ISIC).
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd

import wspolne as W

_NUM = re.compile(r"^\s*[+-]?(\d+([.,]\d*)?|[.,]\d+)([eE][+-]?\d+)?\s*$")
_ULP = re.compile(r"^[+-]?(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$")
KOLUMNY_OPISU = ("klasa", "nr", "plik_bmp", "isic_id")


# ----------------------------------------------------------------------------------------------- kontrolny
def tryb_kontrolny(kod: str) -> pd.DataFrame:
    leg = W.czytaj_csv(W.plik_legendy(kod))
    baza = W.katalog_zbioru(kod)
    wz = W.cechy_wzorcowe()
    rekordy, braki = [], []
    for r in leg.itertuples():
        p = baza / r.plik_par
        if not p.exists():
            braki.append(r.plik_par)
            continue
        c = W.czytaj_par(p)["cechy"]
        if wz is None:
            wz = list(c)
        rek = dict(klasa=int(r.klasa), nr=int(r.nr), plik_bmp=r.plik_bmp, isic_id=r.isic_id)
        rek.update({n: c.get(n, np.nan) for n in wz})
        rekordy.append(rek)
    df = pd.DataFrame(rekordy)
    W.zapisz_csv(df, W.QC / f"data_full_kontrolny_{kod}.csv")
    cechy = pd.DataFrame(dict(nr=range(1, len(wz) + 1), cecha=wz, grupa=[W.grupa_cechy(n) for n in wz]))
    W.zapisz_csv(cechy, W.QC / f"cechy_{kod}.csv")
    print(f"Plik kontrolny: {len(df)} obrazów × {len(wz)} cech → qc/data_full_kontrolny_{kod}.csv")
    print("Cechy wg grup:", cechy["grupa"].value_counts().to_dict())
    if braki:
        print(f"UWAGA: brak {len(braki)} raportów .par (np. {braki[:3]}) – najpierw 03_mazda.py uruchom")
    return df


# ----------------------------------------------------------------------------------------------- odczyt CSV
def _czysc(t: str, dziesietny: str) -> str:
    t = str(t).strip().strip('"').strip()
    return t.replace(",", ".") if dziesietny == "," else t


def _na_liczbe(t: str, dziesietny: str) -> float:
    t = _czysc(t, dziesietny)
    if t == "":
        return np.nan
    try:
        return float(t)
    except ValueError:
        v = W.liczba(t)
        return np.nan if v is None else v


def _ulp(t: str, dziesietny: str) -> float:
    """Jednostka ostatniej cyfry zapisu liczby, np. '12.345' → 0.001, '1.5e-05' → 1e-06."""
    m = _ULP.match(_czysc(t, dziesietny))
    if not m:
        return np.nan
    return 10.0 ** (int(m.group(3) or 0) - len(m.group(2) or ""))


def wczytaj_dowolny_csv(p: Path) -> dict:
    surowy = Path(p).read_bytes()
    tekst, kodowanie = None, None
    for kodowanie in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            tekst = surowy.decode(kodowanie)
            break
        except UnicodeDecodeError:
            continue
    linie = [l for l in tekst.splitlines() if l.strip()]
    probka = linie[:60]
    najlepszy = None
    for sep in [";", "\t", ","]:
        dl = [len(w) for w in csv.reader(probka, delimiter=sep)]
        if not dl or max(dl) < 2:
            continue
        moda = max(set(dl), key=dl.count)
        ocena = (dl.count(moda) / len(dl), moda)
        if najlepszy is None or ocena > najlepszy[0]:
            najlepszy = (ocena, sep)
    if najlepszy is None:
        raise SystemExit(f"Nie rozpoznano separatora w {p}")
    sep = najlepszy[1]
    wiersze = list(csv.reader(linie, delimiter=sep))
    tok = [t for w in wiersze[1:40] for t in w]
    dziesietny = "," if sep != "," and sum(bool(re.match(r"^\s*-?\d+,\d+", t)) for t in tok) > len(tok) * 0.2 else "."
    naglowek = None
    if sum(bool(_NUM.match(t)) for t in wiersze[0]) < len(wiersze[0]) / 2:
        naglowek = [t.strip().strip('"') for t in wiersze[0]]
        wiersze = wiersze[1:]
    return dict(sep=sep, dziesietny=dziesietny, naglowek=naglowek, wiersze=wiersze, kodowanie=kodowanie)


def do_tabeli(d: dict) -> tuple[pd.DataFrame, list]:
    """Ramka tekstowa (kolumny wg nagłówka lub numerów) + lista kolumn liczbowych."""
    n = max(len(w) for w in d["wiersze"])
    kol = [f"kol_{i + 1}" for i in range(n)]
    if d["naglowek"] and len(d["naglowek"]) == n:
        kol = d["naglowek"]
    elif d["naglowek"] and len(d["naglowek"]) == n - 1:     # nagłówek bez nazwy kolumny indeksu
        kol = ["indeks"] + d["naglowek"]
    kol = [c if c not in kol[:i] else f"{c}__{i}" for i, c in enumerate(kol)]   # unikalne nazwy
    rows = [w + [""] * (n - len(w)) for w in d["wiersze"]]
    tab = pd.DataFrame(rows, columns=kol)
    liczbowe = []
    for c in tab.columns:
        v = tab[c].astype(str).str.strip().str.strip('"')
        niepuste = v[v != ""]
        if len(niepuste) and niepuste.map(lambda t: bool(_NUM.match(t)) or W.liczba(t) is not None).mean() >= 0.95:
            liczbowe.append(c)
    return tab, liczbowe


# ----------------------------------------------------------------------------------------------- porównanie
def tryb_porownaj(kod: str, plik: Path | None) -> None:
    plik = Path(plik) if plik else W.katalog_zbioru(kod) / W.NAZWA_DATA_FULL
    if not plik.exists():
        raise SystemExit(f"Brak pliku {plik} – najpierw uruchom skrypt prowadzącego (ZADANIE p. 8).")
    kp = W.QC / f"data_full_kontrolny_{kod}.csv"
    kontr = W.czytaj_csv(kp) if kp.exists() else tryb_kontrolny(kod)
    cechy = [c for c in kontr.columns if c not in KOLUMNY_OPISU]
    K = kontr[cechy].to_numpy(dtype=float)

    d = wczytaj_dowolny_csv(plik)
    tab, liczbowe = do_tabeli(d)
    uklad = "wiersze = obrazy"
    pierwsza = tab.iloc[:, 0].astype(str).str.strip().str.strip('"')
    if pierwsza.isin(cechy).mean() > 0.3:                       # wiersze = cechy → transpozycja
        uklad = "wiersze = cechy (transpozycja przy porównaniu)"
        t2 = tab.iloc[:, 1:].T.reset_index(drop=True)
        t2.columns = [c if c not in pierwsza.tolist()[:i] else f"{c}__{i}" for i, c in enumerate(pierwsza)]
        tab = t2
        liczbowe = [c for c in tab.columns
                    if tab[c].astype(str).map(lambda t: _NUM.match(t) is not None or t.strip() == "").all()]
    n_t = len(tab)
    dz = d["dziesietny"]
    Tnum = np.column_stack([tab[c].map(lambda t: _na_liczbe(t, dz)).to_numpy(dtype=float) for c in liczbowe])
    U = np.column_stack([tab[c].map(lambda t: _ulp(t, dz)).to_numpy(dtype=float) for c in liczbowe])

    # --- mapowanie kolumn: po nazwach, a gdy nagłówek ich nie zawiera – po rozkładach wartości
    mapa: dict[str, int] = {}
    tryb_mapy = "po nazwach cech"
    for j, c in enumerate(liczbowe):
        nazwa = str(c).split("__")[0].strip()
        if nazwa in cechy and nazwa not in mapa:
            mapa[nazwa] = j
    if len(mapa) < 0.5 * len(cechy) and n_t == len(kontr):
        # bez nazw w nagłówku: porównanie rozkładów (posortowanych wartości) kolumn – niezależne od kolejności wierszy
        mapa = {}
        Ks = np.sort(K, axis=0)
        Ts = np.sort(Tnum, axis=0)
        u = np.nan_to_num(np.nanmax(U, axis=0), nan=0.0)
        m = len(cechy)
        skon = np.isfinite(Ks).all(axis=0)
        naj_o, naj_f, naj_b = None, 0.0, None
        for o in range(0, Ts.shape[1] - m + 1):        # (a) te same cechy w tej samej kolejności, przesunięte o o
            b = np.nanmax(np.abs(Ts[:, o:o + m] - Ks), axis=0) / (0.51 * u[o:o + m] +
                                                                  1e-9 * np.nanmax(np.abs(Ks), axis=0) + 1e-12)
            f = float(np.mean(b[skon] <= 1.0)) if skon.any() else 0.0
            if f > naj_f:
                naj_o, naj_f, naj_b = o, f, b
        if naj_o is not None and naj_f >= 0.95:
            tryb_mapy = f"po pozycji kolumn (bez nazw w nagłówku; przesunięcie {naj_o}, zgodność rozkładów {naj_f:.0%})"
            mapa = {n: naj_o + i for i, n in enumerate(cechy) if skon[i] and naj_b[i] <= 1.0}
        else:                                           # (b) dowolna kolejność: przydział wg rozkładów
            tryb_mapy = "po rozkładach wartości (bez nazw w nagłówku, inna kolejność kolumn)"
            wolne = list(range(Ts.shape[1]))
            for i, nazwa in enumerate(cechy):
                if not skon[i]:
                    continue
                b = np.nanmax(np.abs(Ts[:, wolne] - Ks[:, [i]]), axis=0) / (
                    0.51 * u[wolne] + 1e-9 * np.nanmax(np.abs(Ks[:, i])) + 1e-12)
                j = int(np.nanargmin(b)) if np.isfinite(b).any() else None
                if j is not None and b[j] <= 1.0:
                    mapa[nazwa] = wolne.pop(j)
    zmap = list(mapa)
    if not zmap:
        raise SystemExit("Nie udało się dopasować kolumn data_full.csv do cech MaZda – sprawdź plik ręcznie "
                         "(np. skrypt przekształca wartości – opisz to w DECYZJE.md).")
    Kx = K[:, [cechy.index(n) for n in zmap]]
    Tx = Tnum[:, [mapa[n] for n in zmap]]
    Ux = U[:, [mapa[n] for n in zmap]]
    dop_x = 0.51 * np.nan_to_num(Ux, nan=0.0) + 1e-9 * np.abs(np.nan_to_num(Tx)) + 1e-12   # dopuszczalna różnica

    # --- dopasowanie wierszy: (1) 8 kandydatów wg 40 najbardziej zmiennych cech obecnych we WSZYSTKICH raportach
    #     (odległość względna), (2) wybór kandydata wg WSZYSTKICH zmapowanych cech: max(|różnica| / dopuszczalna) ≤ 1.
    #     Brak wartości (puste pole w data_full.csv i brak cechy w raporcie – np. skale falkowe niepoliczone dla małych
    #     kadrów) po obu stronach = zgodność; brak tylko po jednej stronie = niezgodność.
    skala = np.nanmax(np.abs(Kx), axis=0) + 1e-12
    pelne = np.isfinite(Kx).all(axis=0)
    zm = np.where(pelne, np.nan_to_num(np.nanstd(Kx / skala, axis=0)), -1.0)
    wyb = np.argsort(-zm)[:40]
    wyb = wyb[pelne[wyb]] if pelne[wyb].any() else wyb
    A = np.nan_to_num(Kx[:, wyb] / skala[wyb], nan=1e30)
    B = np.nan_to_num(Tx[:, wyb] / skala[wyb], nan=-1e30)
    Kn, Tn = np.isnan(Kx), np.isnan(Tx)
    K0, T0 = np.nan_to_num(Kx), np.nan_to_num(Tx)

    def odleglosc(w: int, ks: np.ndarray) -> np.ndarray:
        d = np.abs(T0[w][None, :] - K0[ks]) / dop_x[w][None, :]
        d = np.where(Tn[w][None, :] & Kn[ks], 0.0, d)
        d = np.where(Tn[w][None, :] ^ Kn[ks], np.inf, d)
        return d.max(axis=1)

    n_kand = min(8, len(kontr))
    najb = np.empty(n_t, dtype=int)
    d1 = np.full(n_t, np.inf)
    d2 = np.full(n_t, np.inf)
    for s in range(0, n_t, 64):
        D = np.max(np.abs(B[s:s + 64, None, :] - A[None, :, :]), axis=2)
        kand = np.argsort(D, axis=1)[:, :n_kand]
        for i, ks in enumerate(kand):
            w = s + i
            Df = odleglosc(w, ks)
            o = np.argsort(Df)
            najb[w], d1[w] = ks[o[0]], Df[o[0]]
            if len(o) > 1:
                d2[w] = Df[o[1]]
    dopasowane = d1 <= 1.0
    niejedn = dopasowane & (d2 <= 1.0)
    uzyte = pd.Series(najb[dopasowane]).value_counts()
    powtorzone = int((uzyte > 1).sum())
    bez_wiersza = sorted(set(range(len(kontr))) - set(najb[dopasowane].tolist()))

    # --- pełna weryfikacja wszystkich zmapowanych cech dla dopasowanych wierszy (brak po jednej stronie = błąd)
    puste_obie = 0
    if dopasowane.any():
        Td, Kd = Tx[dopasowane], Kx[najb[dopasowane]]
        R = np.abs(Td - Kd) / dop_x[dopasowane]
        jednostronne = np.isnan(Td) ^ np.isnan(Kd)
        przekroczenia = int(np.nansum(R > 1.0) + jednostronne.sum())
        puste_obie = int((np.isnan(Td) & np.isnan(Kd)).sum())
        max_wzgl = float(np.nanmax(np.abs(Td - Kd) / skala))
    else:
        przekroczenia, max_wzgl = -1, np.nan

    # --- kolumny etykiety klasy / numeru obrazu (spośród niezmapowanych)
    zmapowane_kol = {liczbowe[mapa[n]] for n in zmap}
    etykieta, numer = None, None
    if dopasowane.any():
        prawda_k = kontr["klasa"].to_numpy()[najb[dopasowane]]
        prawda_n = kontr["nr"].to_numpy()[najb[dopasowane]]
        for c in tab.columns:
            if c in zmapowane_kol:
                continue
            cyfry = tab[c].astype(str)[dopasowane].str.extract(r"(-?\d+)")[0]
            if cyfry.notna().all() and len(cyfry):
                liczby = cyfry.astype(int).to_numpy()
                if etykieta is None and (liczby == prawda_k).all():
                    etykieta = str(c)
                elif numer is None and (liczby == prawda_n).all():
                    numer = str(c)

    ok = bool(dopasowane.all() and powtorzone == 0 and not bez_wiersza and not niejedn.any()
              and przekroczenia == 0)
    wynik = dict(plik=str(plik), separator=d["sep"], dziesietny=dz, kodowanie=d["kodowanie"], uklad=uklad,
                 wiersze_data_full=n_t, obrazy_kontrolne=len(kontr), kolumny_data_full=len(tab.columns),
                 kolumny_liczbowe=len(liczbowe), cechy_kontrolne=len(cechy), mapowanie_kolumn=tryb_mapy,
                 cechy_zmapowane=len(zmap), cechy_bez_kolumny_w_data_full=[c for c in cechy if c not in mapa],
                 kolumny_data_full_bez_cechy=[str(c) for c in tab.columns if c not in zmapowane_kol],
                 wiersze_dopasowane=int(dopasowane.sum()), wiersze_niedopasowane=int((~dopasowane).sum()),
                 wiersze_niejednoznaczne=int(niejedn.sum()), obrazy_powtorzone=powtorzone,
                 obrazy_bez_wiersza=len(bez_wiersza),
                 przyklady_bez_wiersza=[f"klasa{int(kontr.klasa[i])}/{int(kontr.nr[i])}" for i in bez_wiersza[:10]],
                 wartosci_poza_zaokragleniem=przekroczenia, max_roznica_wzgl_do_zakresu=max_wzgl,
                 pola_puste_zgodnie=puste_obie,
                 kolumna_etykiety_klasy=etykieta, kolumna_numeru_obrazu=numer,
                 kolejnosc_wierszy=_opis_kolejnosci(kontr, najb, dopasowane), zgodne=ok)
    W.zapisz_json(W.QC / f"porownanie_{kod}.json", wynik)

    leg = W.czytaj_csv(W.plik_legendy(kod)).set_index(["klasa", "nr"])
    rek = []
    for i in range(n_t):
        if dopasowane[i]:
            j = najb[i]
            k, n = int(kontr["klasa"].iloc[j]), int(kontr["nr"].iloc[j])
            rek.append(dict(wiersz_data_full=i + 1, klasa=k, nr=n, plik_bmp=kontr["plik_bmp"].iloc[j],
                            plik_par=leg.loc[(k, n), "plik_par"], isic_id=kontr["isic_id"].iloc[j]))
        else:
            rek.append(dict(wiersz_data_full=i + 1, klasa="", nr="", plik_bmp="", plik_par="", isic_id=""))
    W.zapisz_csv(pd.DataFrame(rek), W.katalog_zbioru(kod) / "legenda_wierszy.csv")
    for k, v in wynik.items():
        if isinstance(v, list) and len(v) > 8:
            v = v[:8] + [f"… (+{len(v) - 8})"]
        print(f"  {k}: {v}")
    print("ZGODNE: data_full.csv = raporty .par" if ok else "NIEZGODNOŚCI – patrz qc/porownanie_*.json")
    if not ok:
        raise SystemExit(1)


def _opis_kolejnosci(kontr: pd.DataFrame, najb: np.ndarray, dop: np.ndarray) -> str:
    if not dop.all():
        return "nieustalona (nie wszystkie wiersze dopasowane)"
    k = kontr["klasa"].to_numpy()[najb]
    n = kontr["nr"].to_numpy()[najb]
    if not (np.diff(k) >= 0).all():
        return "klasy przemieszane"
    if all((np.diff(n[k == kk]) > 0).all() for kk in np.unique(k)):
        return "klasami, w klasie rosnąco wg numeru (1, 2, 3, …)"
    if all(list(n[k == kk]) == sorted(n[k == kk], key=str) for kk in np.unique(k)):
        return "klasami, w klasie leksykograficznie (1, 10, 100, …, 2, 20, …)"
    return "klasami, w klasie kolejność inna"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tryb", choices=["kontrolny", "porownaj"])
    ap.add_argument("--zbior", default="A", choices=sorted(W.ZBIORY_LAB2))
    ap.add_argument("--plik", default=None)
    a = ap.parse_args()
    if a.tryb == "kontrolny":
        tryb_kontrolny(a.zbior)
    else:
        tryb_porownaj(a.zbior, a.plik)


if __name__ == "__main__":
    main()
