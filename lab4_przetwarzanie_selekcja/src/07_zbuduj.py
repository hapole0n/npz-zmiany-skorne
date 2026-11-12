"""07_zbuduj.py – kontrola końcowa lab 4, README wyników i archiwum ZIP.

Sprawdza: dane/data_full.csv (01, bez braków); kontrole 04 i 05 („wszystko_ok” i aktualne – nowsze od plików
wynikowych); komplet 15 plików w „wyniki/WYNIKI SELEKCJI CECH”; pliki przetwarzania wstępnego; legendy wierszy
train/test; oryginały skryptów prowadzącego w materialy/; sprawozdanie/dane.json i rysunki (06).
Zapisuje: wyniki/README.md (opis plików i sposób użycia w lab 5), qc/kontrola_koncowa.json, wyniki_lab4.zip
(wyniki/, dane/, qc/*.json, qc/*.csv, qc/*.md, qc/logi/czasy.csv). Na końcu „WSZYSTKO OK”.
Użycie: python 07_zbuduj.py [--bez-zip]
"""
from __future__ import annotations

import argparse
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd

import wspolne as W

RYSUNKI = ["schemat.png", "podzial.png", "standaryzacja.png", "usuwanie_cech.png", "korelacje.png", "oceny_filtrow.png",
           "zgodnosc_rankingow.png", "grupy_top.png", "redundancja.png", "najlepsze_cechy.png", "krzywe_wrapper.png"]
WZORCE_SKRYPTOW = {"przetwarzanie wstępne": ("przetw", "wstep", "preproc", "skal"), "selekcja – filtry": ("filtr", "filter"),
                   "selekcja – metody opakowujące": ("wrapper", "opak"), "sortowanie": ("sort",)}


def opis_pliku(p: Path) -> dict:
    df, f = W.czytaj_tabele(p)
    return dict(plik=p.name, wiersze=len(df), kolumny=df.shape[1], kB=round(p.stat().st_size / 1024, 1), format=f)


def cechy_pl(n) -> str:
    """Polska forma liczebnika: 1 cecha, 2–4 (22–24 …) cechy, 5–21 (25 …) cech."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "cech"
    if n == 1:
        return "cecha"
    return "cechy" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "cech"


def opis_filtrow(f: dict) -> str:
    """Wynik kontroli rankingów filtrów (05) – osobno metody zgodne i znane rozbieżności (DECYZJE p. 15–16)."""
    zgodne = [W.NAZWY_METOD[m] for m in ("fisher", "anova", "relief", "fisher_popr", "relief_popr")
              if isinstance(f.get(m), dict) and f[m].get("zgodny_z_ocenami")]
    znane = [f"{W.NAZWY_METOD[m]} (Spearman {f[m]['spearman']:.3f})".replace(".", ",")
             for m in ("fisher", "anova", "relief") if isinstance(f.get(m), dict)
             and not f[m].get("zgodny_z_ocenami") and f[m].get("znana_rozbieznosc")]
    s = "rankingi zgodne z niezależnie policzonymi ocenami: " + (", ".join(zgodne) or "–")
    if znane:
        s += ("; znana rozbieżność oficjalnych plików (opis wyżej, wariant poprawiony): " + ", ".join(znane))
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-zip", action="store_true")
    a = ap.parse_args()
    problemy, uwagi, kontrole = [], [], []

    def sprawdz(nazwa, ok, szczegoly=""):
        kontrole.append(dict(kontrola=nazwa, ok=bool(ok), szczegoly=szczegoly))
        if not ok:
            problemy.append(f"{nazwa}: {szczegoly}")

    cz = W.czytaj_json(W.QC / "czyszczenie.json") or {}
    sprawdz("01: dane/data_full.csv", (W.DANE / "data_full.csv").exists() and cz.get("braki_po_czyszczeniu") == 0,
            f"{cz.get('wiersze')} wierszy × {cz.get('cechy_po_czyszczeniu')} cech + F")
    kp = W.czytaj_json(W.QC / "kontrola_przetwarzania.json") or {}
    ks = W.czytaj_json(W.QC / "kontrola_selekcji.json") or {}
    sprawdz("04: kontrola przetwarzania wstępnego", kp.get("wszystko_ok"), "; ".join(kp.get("problemy", [])) or
            kp.get("mapowanie", "brak qc/kontrola_przetwarzania.json"))
    sprawdz("05: kontrola selekcji cech", ks.get("wszystko_ok"), "; ".join(ks.get("problemy", [])) or
            f"{ks.get('pliki')} plików, {ks.get('cechy')} cech")

    def najnowszy(kat):
        pl = [p for p in Path(kat).glob("*") if p.is_file()]
        return max((p.stat().st_mtime for p in pl), default=0)

    if kp:
        ok = (W.QC / "kontrola_przetwarzania.json").stat().st_mtime >= najnowszy(W.WYNIKI_PW)
        sprawdz("04 aktualna (po ostatniej zmianie wyników przetwarzania)", ok,
                "tak" if ok else "uruchom ponownie 04_kontrola_przetwarzania.py")
    if ks:
        ok = (W.QC / "kontrola_selekcji.json").stat().st_mtime >= najnowszy(W.WYNIKI_SC)
        sprawdz("05 aktualna (po ostatniej zmianie wyników selekcji)", ok,
                "tak" if ok else "uruchom ponownie 05_kontrola_selekcji.py")
    pl_sc = sorted(p for p in W.WYNIKI_SC.glob("*") if p.is_file())
    sprawdz("WYNIKI SELEKCJI CECH: 15 plików", len(pl_sc) == W.LICZBA_PLIKOW_SC, f"{len(pl_sc)} plików")
    pl_pw = sorted(p for p in W.WYNIKI_PW.glob("*") if p.is_file())
    sprawdz("WYNIKI PRZETWARZANIA WSTĘPNEGO: train, test, parametry", len(pl_pw) >= 3, f"{[p.name for p in pl_pw]}")
    for n in ("train", "test"):
        p = W.WYNIKI / f"legenda_{n}.csv"
        ok = p.exists() and kp and len(pd.read_csv(p)) == kp["licznosci"][n]
        sprawdz(f"legenda_{n}.csv", ok, "wiersz pliku → obraz (klasa, N.bmp, ISIC, pacjent)")
    oryg = [p.name.lower() for p in W.MATERIALY.rglob("*") if p.is_file()]
    for opis, wz in WZORCE_SKRYPTOW.items():
        if not any(any(w in n for w in wz) for n in oryg):
            uwagi.append(f"materialy/: nie widać oryginału skryptu „{opis}” (sprawdź nazwy plików)")
    dj = W.SPRAW / "dane.json"
    ok = bool(dj.exists() and ks and dj.stat().st_mtime >= (W.QC / "kontrola_selekcji.json").stat().st_mtime)
    sprawdz("06: sprawozdanie/dane.json (aktualne)", ok, "tak" if ok else "uruchom 06_statystyki.py po 05")
    brak_rys = [r for r in RYSUNKI if not (W.RYSUNKI / r).exists()]
    sprawdz("06: rysunki", not brak_rys, f"brak: {brak_rys}" if brak_rys else f"{len(RYSUNKI)} rysunków")
    if W.WYNIKI_POPR.exists():
        pl_p = sorted(p for p in W.WYNIKI_POPR.glob("*") if p.is_file())
        sprawdz("wariant poprawiony filtrów: 4 pliki (Fisher, ReliefF)", len(pl_p) == 4, f"{[p.name for p in pl_p]}")

    # ------------------------------------------------------------------ README wyników
    D = W.czytaj_json(dj) or {}
    red = W.czytaj_json(W.QC / "redukcja.json")
    opisy_pw = [opis_pliku(p) for p in pl_pw if p.suffix.lower() in (".csv", ".txt", ".tsv")]
    sep = opisy_pw[0]["format"]["sep"] if opisy_pw else ";"
    met = {m: {r: next((p.name for p in pl_sc if W.metoda_z_nazwy(p.name) == m and W.rola_z_nazwy(p.name) == r), "–")
               for r in ("train", "test", "ranking")} for m in W.METODY}
    top = (D.get("selekcja") or {}).get("top10", {})
    przyklad = met["anova"]["train"]
    L = [f"# Wyniki laboratorium 4 – przetwarzanie wstępne danych i selekcja cech",
         "",
         "Naukowy projekt zespołowy (dr hab. inż. Zbigniew Omiotek), zespół: Oleh Kropyva, Illia Lipsha, "
         "IZIwE IP 2.3.",
         f"Wygenerowano: {datetime.now():%Y-%m-%d %H:%M} (`src/07_zbuduj.py`).",
         "",
         "## Pochodzenie danych",
         f"- `data_full.csv` z laboratorium 3 (cechy tekstury MaZda; {cz.get('wiersze')} obrazów, {cz.get('cechy_lab3')} "
         f"kolumn cech + etykieta `F`), po czyszczeniu strukturalnym (`../dane/data_full.csv`): usunięto "
         f"{cz.get('usuniete')} kolumn ({', '.join(f'{k}: {v}' for k, v in (cz.get('usuniete_wg_powodu') or {}).items())}), "
         f"zostało **{cz.get('cechy_po_czyszczeniu')} {cechy_pl(cz.get('cechy_po_czyszczeniu'))}**.",
         f"- Przetwarzanie wstępne i selekcja – skrypty prowadzącego (oryginały w `../materialy/`), uruchomione "
         f"**bez zmian** w kopiach roboczych `../praca/` (kopie identyczne z oryginałami – `../DECYZJE.md`).",
         "",
         f"## `{W.WYNIKI_PW.name}/`",
         f"Podział `train_test_split(test_size=0.3, random_state=100)` (70/30), następnie standaryzacja "
         f"`StandardScaler` dopasowana **tylko** do zbioru treningowego (test przekształcony parametrami treningowymi – "
         f"bez przecieku danych).",
         "",
         "| Plik | Wiersze | Kolumny | Rozmiar [kB] |",
         "|---|---|---|---|"]
    L += [f"| `{o['plik']}` | {o['wiersze']} | {o['kolumny']} | {str(o['kB']).replace('.', ',')} |" for o in opisy_pw]
    us = kp.get("usuwanie_cech") or {}
    if us:
        L += ["", f"Skrypt prowadzącego po standaryzacji usuwa cechy: stałe ({len(us.get('stale', []))}), prawie stałe "
                  f"({len(us.get('prawie_stale', []))}), zduplikowane ({len(us.get('duplikaty', []))}) i skorelowane "
                  f"|r| > 0,9 ({us.get('skorelowane_liczba')}) – z {us.get('cechy_przed')} zostaje "
                  f"**{us.get('cechy_po')} {cechy_pl(us.get('cechy_po'))}**: "
                  + ", ".join(f"`{c}`" for c in us.get("pozostale", [])) + "."]
    L += ["", "Pliki średnich i wariancji (jedna kolumna, bez nagłówka; kolejność cech jak w `../dane/data_full.csv`, "
              "wszystkie cechy przed usuwaniem) służą do standaryzacji **nowych** obrazów przed predykcją: "
              "`z = (x − średnia) / √wariancja`, następnie wybór kolumn w kolejności z `DATA_TRAIN.csv`.", ""]
    L += [f"## `{W.WYNIKI_SC.name}/` (15 plików)",
          "Kolumny każdej pary train/test uporządkowane od najważniejszej cechy (wg danej metody) do najmniej ważnej; "
          "ostatnia kolumna `F` – etykieta klasy. Wartości i kolejność wierszy – jak w plikach wejściowych selekcji.",
          ""]
    if red:
        L += [f"**Uwaga:** przed selekcją usunięto cechy nadmiarowe (|r| ≥ {str(red['prog']).replace('.', ',')} "
              f"na zbiorze treningowym): "
              f"{red['cechy_przed']} → {red['cechy_po']} cech, identycznie dla wszystkich 6 metod "
              f"(powód i lista – `../qc/redukcja.json`, `../qc/redukcja_usuniete.csv`, `../DECYZJE.md`).", ""]
    L += ["| Metoda | Rodzina | Train | Test | Ranking | 5 najważniejszych cech |", "|---|---|---|---|---|---|"]
    for m in W.METODY:
        L.append(f"| {W.NAZWY_METOD[m]} | {'filtr' if m in W.METODY_FILTR else 'opakowująca'} | `{met[m]['train']}` | "
                 f"`{met[m]['test']}` | {('`' + met[m]['ranking'] + '`') if m in W.METODY_WRAPPER else '–'} | "
                 f"{', '.join(top.get(m, [])[:5])} |")
    if W.WYNIKI_POPR.exists():
        topp = (D.get("selekcja") or {}).get("top10", {})
        L += ["", f"## `{W.WYNIKI_POPR.name}/` (wariant dodatkowy)",
              "Kontrola `05` wykazała, że kolejność cech Fishera i ReliefF w plikach skryptu prowadzącego nie odpowiada "
              "ocenom tych metod (skfeature-chappers `fisher_score` w trybie domyślnym `mode='rank'` + `np.argsort`; "
              "pakiet `ReliefF` porównujący wartości cech równością + `np.argsort(top_features)`). Oficjalne pliki "
              "w `WYNIKI SELEKCJI CECH/` pozostały **bez zmian**; tu – te same pary po minimalnej poprawce "
              "(`../poprawki/selekcja_Filter_poprawiony.py`, opis w `../DECYZJE.md`):", "",
              "| Metoda | Train | Test | 5 najważniejszych cech |", "|---|---|---|---|"]
        for m, nazwa in (("fisher_popr", "Fisher (popr.)"), ("relief_popr", "ReliefF (popr.)")):
            b = m.split("_")[0].upper()
            L.append(f"| {nazwa} | `DATA_{b}_TRAIN.csv` | `DATA_{b}_TEST.csv` | {', '.join(topp.get(m, [])[:5])} |")
    L += ["", "## Legendy wierszy",
          "- `legenda_train.csv`, `legenda_test.csv` – wiersz pliku train/test → wiersz `data_full.csv` → obraz "
          "(`klasaK/N.bmp` z lab 3, ISIC ID, pacjent). Pliki wyników mają ten sam porządek wierszy.",
          "", "## Użycie w lab 5 (k najlepszych cech)", "```python", "import pandas as pd",
          f"tr = pd.read_csv('WYNIKI SELEKCJI CECH/{przyklad}', sep='{sep}')",
          f"te = pd.read_csv('WYNIKI SELEKCJI CECH/{met['anova']['test']}', sep='{sep}')",
          "k = 10                                   # 2, 3, 4, … – rosnąca liczba cech",
          "X_tr, y_tr = tr.iloc[:, :k], tr['F']",
          "X_te, y_te = te.iloc[:, :k], te['F']", "```", "",
          "## Kontrola", f"- przetwarzanie wstępne (`04`): {'OK' if kp.get('wszystko_ok') else 'PROBLEMY'} – "
          f"{kp.get('mapowanie', '')}",
          f"- selekcja (`05`): {'OK' if ks.get('wszystko_ok') else 'PROBLEMY'} – komplet plików, wartości bez zmian, "
          + opis_filtrow(ks.get("filtry") or {})
          + ("; przeliczenie kontrolne SFS/SBS/RFE – zgodne" if ks.get("wrapper") else ""), ""]
    (W.WYNIKI / "README.md").write_text("\n".join(L), encoding="utf-8")

    # ------------------------------------------------------------------ ZIP
    zip_info = None
    if not a.bez_zip and not problemy:
        cel = W.ROOT / "wyniki_lab4.zip"
        pliki = [p for p in W.WYNIKI.rglob("*") if p.is_file()] + [p for p in W.DANE.rglob("*") if p.is_file()]
        pliki += [p for p in W.QC.glob("*") if p.is_file() and p.suffix in (".json", ".csv", ".md")]
        if (W.LOGI / "czasy.csv").exists():
            pliki.append(W.LOGI / "czasy.csv")
        with zipfile.ZipFile(cel, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in sorted(set(pliki)):
                z.write(p, p.relative_to(W.ROOT).as_posix())
        with zipfile.ZipFile(cel) as z:
            zle = z.testzip()
            n = len(z.namelist())
        sprawdz("ZIP", zle is None and n == len(set(pliki)), f"{cel.name}: {n} plików, {cel.stat().st_size / 2**20:.1f} MiB")
        zip_info = dict(plik=cel.name, pliki=n, MiB=round(cel.stat().st_size / 2 ** 20, 2))

    wynik = dict(kontrole=kontrole, problemy=problemy, uwagi=uwagi, zip=zip_info, wszystko_ok=not problemy,
                 data=f"{datetime.now():%Y-%m-%d %H:%M:%S}")
    W.zapisz_json(W.QC / "kontrola_koncowa.json", wynik)
    if zip_info:   # aktualny wynik tej kontroli zamiast wersji z poprzedniego przebiegu (DECYZJE p. 26)
        tmp = cel.with_suffix(".tmp")
        with zipfile.ZipFile(cel) as zr, zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED,
                                                         compresslevel=6) as zw:
            for nazwa in zr.namelist():
                if nazwa != "qc/kontrola_koncowa.json":
                    zw.writestr(zr.getinfo(nazwa), zr.read(nazwa))
            zw.write(W.QC / "kontrola_koncowa.json", "qc/kontrola_koncowa.json")
        tmp.replace(cel)
    for k in kontrole:
        print(f"  [{'OK' if k['ok'] else '!!'}] {k['kontrola']} – {k['szczegoly']}")
    for u in uwagi:
        print("  UWAGA:", u)
    if problemy:
        raise SystemExit("PROBLEMY:\n  " + "\n  ".join(problemy))
    print("WSZYSTKO OK")


if __name__ == "__main__":
    main()
