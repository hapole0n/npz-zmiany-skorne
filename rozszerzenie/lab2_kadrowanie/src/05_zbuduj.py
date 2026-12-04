"""Etap 5: budowa zbiorów kadrów (PNG, skala szarości 8 bit) + legenda, opisy, licencje, ZIP.

Wejście: dane/wejscie.csv, qc/kadry_auto.csv, qc/weryfikacja_kadrow.csv (ostatnia decyzja dla obrazu).
Wyjście (zbiory/):
  A_wariant_glowny_crop/<klasa>/<k>_<NNNN>_crop.png      (k = id klasy 0–4, NNNN = numer w klasie)
  A_uzupelnienie_lentigo_crop/5_plama_soczewicowata_lentigo/5_<NNNN>_crop.png
  B_dermatoskop_vs_klinika_crop/{B1_z_dermatoskopem,B2_bez_dermatoskopu}/<klasa>/<k>_<NNNN>_crop.png
      (ta sama nazwa pliku w B1 i B2 = ta sama zmiana; para trafia do zbioru tylko, gdy oba kadry przyjęto)
  w każdym wariancie: legenda.csv, legenda_klas.csv, odrzucone.csv, atrybucje_licencje.csv, README.md,
  OPIS.txt w katalogu każdej klasy; obok katalogu – archiwum ZIP.

  python 05_zbuduj.py                # wymaga decyzji dla 100% obrazów
  python 05_zbuduj.py --tymczasowo   # test: obrazy bez decyzji traktowane wg kadru automatycznego
"""
import hashlib
import json
import shutil
import statistics
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import pandas as pd

import kadrowanie as K
# rozszerzenie (kopia): nowe kadry wariantu A numerowane dalej od ostatniego numeru i indeksu starej legendy lab 2
STARA_LEGENDA = Path(__file__).resolve().parent.parent / "stare" / "legenda_lab2.csv"
_stara = pd.read_csv(STARA_LEGENDA, dtype=str)
PRZES_A = _stara.astype({"klasa_id": int, "nr_w_klasie": int}).groupby("klasa_id").nr_w_klasie.max().to_dict()
INDEKS_A = len(_stara)
from wspolne import (DANE, KLASA, MAKS_BOK, MARGINES, OPIS_KANDYDATOW, QC, SEED, WARIANTY, ZBIORY, czytaj_csv,
                     czytaj_decyzje,
                     liczba_procesow, zapisz_csv, zapisz_txt, znajdz_lab1)

TYMCZ = "--tymczasowo" in sys.argv


def zapisz_kadr(arg):
    sciezka, box, cel = arg
    im = K.wytnij_szary(sciezka, box, MAKS_BOK)
    Path(cel).parent.mkdir(parents=True, exist_ok=True)
    im.save(cel, format="PNG", optimize=True)
    return im.size[0], hashlib.sha256(Path(cel).read_bytes()).hexdigest()


def decyzje_koncowe(wej, auto):
    wer = czytaj_decyzje(QC / "weryfikacja_kadrow.csv")
    if wer is None:
        wer = pd.DataFrame(columns=["id_obrazu", "decyzja"])
    ost = wer.drop_duplicates("id_obrazu", keep="last").set_index("id_obrazu")
    out = []
    for r in wej.itertuples():
        a = auto.get(r.id_obrazu)
        if r.id_obrazu in ost.index and ost.loc[r.id_obrazu, "decyzja"] in ("akceptuj", "odrzuć"):
            d = ost.loc[r.id_obrazu]
            out.append(dict(id_obrazu=r.id_obrazu, decyzja=d.decyzja, kandydat=str(d.kandydat or ""),
                            tryb=str(d.tryb or ""), box=str(d.box or ""), kody=str(d.kody or ""),
                            powod=str(d.powod or ""), weryfikacja=f"{d.arkusz}:{int(d.poz)}"))
        elif TYMCZ and a is not None and a.get("box"):
            out.append(dict(id_obrazu=r.id_obrazu, decyzja="akceptuj", kandydat=a["wybor"], tryb=a["tryb"],
                            box=a["box"], kody="", powod="", weryfikacja="(brak – tryb tymczasowy)"))
        elif TYMCZ:
            out.append(dict(id_obrazu=r.id_obrazu, decyzja="odrzuć", kandydat="", tryb="", box="", kody="",
                            powod="brak kadru automatycznego", weryfikacja="(brak – tryb tymczasowy)"))
        else:
            out.append(dict(id_obrazu=r.id_obrazu, decyzja="BRAK"))
    d = pd.DataFrame(out)
    brak = d[d.decyzja == "BRAK"]
    if len(brak):
        zapisz_csv(brak, QC / "bez_decyzji.csv")
        sys.exit(f"{len(brak)} obrazów bez decyzji końcowej (qc/bez_decyzji.csv) – dokończ weryfikację "
                 f"(04_weryfikacja.py stan) albo uruchom z --tymczasowo tylko do testu")
    return d.set_index("id_obrazu")


def main():
    lab1 = znajdz_lab1()
    wej = czytaj_csv(DANE / "wejscie.csv")
    wej = wej[wej.istnieje == True].copy()  # noqa: E712
    auto_df = czytaj_csv(QC / "kadry_auto.csv")
    auto_df["wybor"] = auto_df.wybor.apply(lambda v: "" if pd.isna(v) else str(int(float(v))))
    for c in ["box", "tryb", "powody"]:
        auto_df[c] = auto_df[c].fillna("").astype(str)
    auto = {r["id_obrazu"]: r for r in auto_df.to_dict("records")}
    dec = decyzje_koncowe(wej, auto)
    wej = wej.join(dec, on="id_obrazu")
    wej["isic_sort"] = wej.isic_id.astype(str)

    # ---------------------------------------------------------------- przydział numerów
    pozycje = []           # (wariant, id_obrazu, klasa, nr, ścieżka docelowa)
    odrzucone = []
    for kod in ["A", "L"]:
        w = wej[wej.wariant == kod]
        for r in w[w.decyzja == "odrzuć"].itertuples():
            odrzucone.append(dict(wariant=kod, id_obrazu=r.id_obrazu, isic_id=r.isic_id, klasa_id=r.klasa_id,
                                  plik_lab1=r.plik_lab1, etap="weryfikacja wizualna kadru", kody=r.kody,
                                  powod=r.powod, weryfikacja=r.weryfikacja))
        for k, g in w[w.decyzja == "akceptuj"].groupby("klasa_id"):
            start = 1 + (PRZES_A.get(int(k), 0) if kod == "A" else 0)
            for nr, r in enumerate(g.sort_values(["isic_sort", "id_obrazu"]).itertuples(), start):
                pozycje.append((kod, r.id_obrazu, int(k), nr, None))
    pary_lab1 = czytaj_csv(lab1 / "zbiory" / "B_dermatoskop_vs_klinika" / "pary.csv")
    wb = wej[wej.wariant.isin(["B1", "B2"])].set_index(["wariant", "isic_id"])
    pary_ok = []
    for p in pary_lab1.itertuples():
        k1, k2 = ("B1", p.isic_id_B1), ("B2", p.isic_id_B2)
        if k1 not in wb.index or k2 not in wb.index:
            continue  # (tylko w teście na próbce) brak pliku
        r1, r2 = wb.loc[k1], wb.loc[k2]
        if r1.decyzja == "akceptuj" and r2.decyzja == "akceptuj":
            pary_ok.append(p)
        else:
            for kodw, r, inny in [("B1", r1, r2), ("B2", r2, r1)]:
                if r.decyzja == "odrzuć":
                    et, kd, pw = "weryfikacja wizualna kadru", r.kody, r.powod
                else:
                    et, kd, pw = "para niekompletna", "", f"odrzucono obraz pary ({'B2' if kodw == 'B1' else 'B1'})"
                odrzucone.append(dict(wariant=kodw, id_obrazu=r.id_obrazu, isic_id=r.name[1] if hasattr(r, "name")
                                      else "", klasa_id=int(p.klasa), plik_lab1=r.plik_lab1, etap=et, kody=kd,
                                      powod=pw, weryfikacja=r.weryfikacja, lesion_id=p.lesion_id))
    pary_df = pd.DataFrame([p._asdict() for p in pary_ok])
    pary_wyj = []
    if len(pary_df):
        for k, g in pary_df.groupby("klasa"):
            for nr, p in enumerate(g.sort_values("lesion_id").itertuples(), 1):
                for kodw, isic in [("B1", p.isic_id_B1), ("B2", p.isic_id_B2)]:
                    pozycje.append((kodw, wb.loc[(kodw, isic)].id_obrazu, int(k), nr, None))
                pary_wyj.append(dict(nr=nr, klasa_id=int(k), lesion_id=p.lesion_id, isic_id_B1=p.isic_id_B1,
                                     isic_id_B2=p.isic_id_B2, podzial_proponowany=p.podzial_proponowany))

    # ---------------------------------------------------------------- katalogi docelowe
    for kod in ["A", "L", "B1"]:
        d = ZBIORY / WARIANTY[kod]["wyj"]
        if d.exists():
            shutil.rmtree(d)
        z = d.with_suffix(".zip")
        if z.exists():
            z.unlink()
    wi = wej.set_index("id_obrazu")
    zadania, meta = [], []
    for kod, idb, k, nr, _ in pozycje:
        r = wi.loc[idb]
        war = WARIANTY[kod]
        nazwa = f"{k}_{nr:04d}_crop.png"
        rel = (f"{war['podkat']}/" if "podkat" in war else "") + f"{KLASA[k]['folder']}/{nazwa}"
        cel = ZBIORY / war["wyj"] / rel
        box = K.box_z_str(r.box)
        zadania.append((r.sciezka, box, str(cel)))
        a = auto.get(idb, {})
        meta.append(dict(wariant=kod, plik=rel, nazwa_pliku=nazwa, klasa_id=k, nr_w_klasie=nr,
                         klasa_pl=KLASA[k]["pl"], klasa_en=KLASA[k]["en"], typ=KLASA[k]["typ"],
                         etykieta_binarna=KLASA[k]["binarna"], isic_id=r.isic_id, id_obrazu=idb,
                         plik_lab1=r.plik_lab1, lesion_id=r.lesion_id, patient_id=r.patient_id,
                         tryb_kadru=r.tryb, kandydat=r.kandydat, metoda=OPIS_KANDYDATOW.get(r.kandydat, ""),
                         wybor_auto=a.get("wybor", ""), zmiana_kandydata=int(r.kandydat != a.get("wybor", "")),
                         x0=box[0], y0=box[1], x1=box[2], y1=box[3], bok_zrodlowy_px=box[2] - box[0],
                         szer_oryg=a.get("W"), wys_oryg=a.get("H"),
                         margines_rzecz=a.get("margines_rzecz") if r.kandydat == a.get("wybor") else None,
                         zgodnosc_metod=a.get("zgodnosc"), kontrast_granicy=a.get("kontrast"),
                         pewny_auto=a.get("pewny"), powody_auto=a.get("powody", ""), weryfikacja=r.weryfikacja,
                         podzial_proponowany=r.podzial_proponowany, age_approx=r.age_approx, sex=r.sex,
                         anatom_site_1=r.anatom_site_1, image_type=r.image_type, diagnosis_3=r.diagnosis_3,
                         diagnosis_4=r.diagnosis_4, diagnosis_confirm_type=r.diagnosis_confirm_type,
                         attribution=r.attribution, copyright_license=r.copyright_license))
    print(f"zapis kadrów: {len(zadania)} …", flush=True)
    with ProcessPoolExecutor(min(61, liczba_procesow())) as ex:
        wyn = list(ex.map(zapisz_kadr, zadania, chunksize=8))
    for m, (bok, h) in zip(meta, wyn):
        m["bok_px"] = bok
        m["skala"] = round(bok / m["bok_zrodlowy_px"], 4)
        m["sha256_png"] = h
    meta = pd.DataFrame(meta)
    odrz = pd.DataFrame(odrzucone)

    # ---------------------------------------------------------------- pliki opisowe
    podsum = {}
    for kod in ["A", "L", "B"]:
        warianty = ["B1", "B2"] if kod == "B" else [kod]
        wyj = WARIANTY[warianty[0]]["wyj"]
        kat = ZBIORY / wyj
        m = meta[meta.wariant.isin(warianty)].copy()
        if m.empty:
            continue
        m = m.sort_values(["wariant", "klasa_id", "nr_w_klasie"])
        m.insert(0, "indeks", range(1 + (INDEKS_A if kod == "A" else 0), len(m) + 1 + (INDEKS_A if kod == "A" else 0)))
        if kod == "A":  # propozycja podzbioru zbilansowanego: N_min losowych kadrów z każdej klasy (SEED)
            n_min = int(m.groupby("klasa_id").size().min())
            wyb = m.groupby("klasa_id", group_keys=False).apply(lambda g: g.sample(n_min, random_state=SEED))
            m["podzbior_zbilansowany"] = m.index.isin(wyb.index).astype(int)
        kol = [c for c in m.columns if kod == "B" or c != "wariant"]
        zapisz_csv(m[kol], kat / "legenda.csv")
        zapisz_csv(m[["plik", "isic_id", "attribution", "copyright_license"]], kat / "atrybucje_licencje.csv")
        o = odrz[odrz.wariant.isin(warianty)] if len(odrz) else pd.DataFrame()
        zapisz_csv(o, kat / "odrzucone.csv")
        wejw = wej[wej.wariant.isin(warianty)]
        lk = []
        for k in sorted(m.klasa_id.unique()):
            mk = m[m.klasa_id == k]
            lk.append(dict(klasa_id=k, folder=KLASA[k]["folder"], nazwa_pl=KLASA[k]["pl"], nazwa_en=KLASA[k]["en"],
                           typ=KLASA[k]["typ"], etykieta_binarna=KLASA[k]["binarna"],
                           liczba=len(mk) if kod != "B" else len(mk) // 2,
                           tryb_Z=int((mk.tryb_kadru == "Z").sum()), tryb_T=int((mk.tryb_kadru == "T").sum()),
                           wejscie=int((wejw.klasa_id == k).sum()) if kod != "B" else int((wejw.klasa_id == k).sum()) // 2))
        zapisz_csv(pd.DataFrame(lk), kat / "legenda_klas.csv")
        if kod == "B":
            pw = pd.DataFrame(pary_wyj)
            pw["plik"] = [f"{KLASA[k]['folder']}/{k}_{n:04d}_crop.png" for k, n in zip(pw.klasa_id, pw.nr)]
            pw["klasa_pl"] = pw.klasa_id.map(lambda k: KLASA[k]["pl"])
            zapisz_csv(pw[["nr", "plik", "klasa_id", "klasa_pl", "lesion_id", "isic_id_B1", "isic_id_B2",
                           "podzial_proponowany"]], kat / "pary.csv")
        for k in sorted(m.klasa_id.unique()):
            for w in warianty:
                mk = m[(m.klasa_id == k) & (m.wariant == w)]
                ok = o[(o.klasa_id == k) & (o.wariant == w)] if len(o) else pd.DataFrame()
                folder = kat / ((WARIANTY[w].get("podkat", "") + "/") if "podkat" in WARIANTY[w] else "") / KLASA[k]["folder"]
                zapisz_txt(folder / "OPIS.txt", opis_klasy(k, w, mk, ok, int((wejw[wejw.wariant == w].klasa_id == k).sum())))
        zapisz_txt(kat / "README.md", readme(kod, wyj, m, o, wejw))
        podsum[wyj] = dict(kadry=int(len(m)), wejscie=int(len(wejw)), odrzucone=int(len(o)),
                           wg_klas={KLASA[k]["pl"]: int((m.klasa_id == k).sum()) for k in sorted(m.klasa_id.unique())})
        # ZIP (PNG bez ponownej kompresji)
        z = kat.with_suffix(".zip")
        with zipfile.ZipFile(z, "w") as zf:
            for p in sorted(kat.rglob("*")):
                if p.is_file():
                    zf.write(p, p.relative_to(kat.parent),
                             compress_type=zipfile.ZIP_STORED if p.suffix == ".png" else zipfile.ZIP_DEFLATED)
        podsum[wyj]["zip_MB"] = round(z.stat().st_size / 1e6, 1)
        print(f"{wyj}: {len(m)} kadrów, ZIP {podsum[wyj]['zip_MB']} MB")
    zapisz_txt(QC / "budowa_podsumowanie.json", json.dumps(podsum, ensure_ascii=False, indent=1))


def statystyki_rozmiaru(mk):
    b = list(mk.bok_px)
    return (min(b), int(statistics.median(b)), max(b)) if b else (0, 0, 0)


def opis_klasy(k, w, mk, ok, n_wej):
    kl = KLASA[k]
    bmin, bmed, bmax = statystyki_rozmiaru(mk)
    war = WARIANTY[w]
    zmn = int((mk.bok_zrodlowy_px > MAKS_BOK).sum()) if len(mk) else 0
    powody = ok.kody.fillna("").str.split("").explode().replace("", pd.NA).dropna().value_counts() if len(ok) else {}
    from wspolne import KODY
    linie_powodow = "\n".join(f"- {KODY[c]}: {n}" for c, n in dict(powody).items()) or "- brak"
    if len(ok) and "etap" in ok and (ok.etap == "para niekompletna").any():
        linie_powodow += f"\n- odrzucony drugi obraz pary: {int((ok.etap == 'para niekompletna').sum())}"
    return f"""{kl['pl'].upper()} – KADRY OBSZARU ZMIANY (laboratorium 2)
Nazwa angielska: {kl['en']}
Charakter zmiany: {kl['typ']} (etykieta binarna: {kl['binarna']})
Zbiór: {war['wyj']} – {war['opis']}; identyfikator klasy: {k}

ZAWARTOŚĆ
Pliki {k}_NNNN_crop.png to kwadratowe kadry obszaru zmiany skórnej wycięte z obrazów zbioru
z laboratorium 1 ({war['wej']}) i zapisane w skali szarości: PNG, 8 bitów na piksel (256 poziomów
jasności), luminancja wg ITU-R BT.601: L = 0,299·R + 0,587·G + 0,114·B.
NNNN – numer kadru w klasie; pełne przypisanie numer → obraz ISIC: ../legenda.csv (kolumny plik, isic_id).

Liczba kadrów: {len(mk)} (obrazy wejściowe: {n_wej}; odrzucone: {len(ok)} – lista: ../odrzucone.csv)
Tryb kadru:
- Z – cała zmiana z marginesem {int(MARGINES * 100)}% z każdej strony: {int((mk.tryb_kadru == 'Z').sum())}
- T – tekstura: kwadrat w całości wewnątrz zmiany (zmiana wypełnia kadr / ucięta krawędzią zdjęcia): {int((mk.tryb_kadru == 'T').sum())}
Rozmiar kadrów: od {bmin}×{bmin} do {bmax}×{bmax} px (mediana {bmed}×{bmed} px); kadry, których bok
w oryginale przekraczał {MAKS_BOK} px, zmniejszono do {MAKS_BOK}×{MAKS_BOK} px ({zmn} plików).

PRZYCZYNY ODRZUCENIA
{linie_powodow}

Każdy kadr przeszedł automatyczną ocenę pewności segmentacji; kadry niepewne zweryfikowano wizualnie,
kadry pewne przyjęto automatycznie (kolumny legendy: tryb_kadru, kandydat, pewny_auto, weryfikacja). Źródło obrazów: ISIC Archive (https://www.isic-archive.com);
licencje: ../atrybucje_licencje.csv. Data utworzenia: {date.today().isoformat()}.
"""


def readme(kod, wyj, m, o, wejw):
    tab = "\n".join(
        f"| {k} | `{KLASA[k]['folder']}` | {KLASA[k]['pl']} | {KLASA[k]['en']} | {KLASA[k]['typ']} | "
        f"{(m.klasa_id == k).sum() // (2 if kod == 'B' else 1)} | {int(((m.klasa_id == k) & (m.tryb_kadru == 'Z')).sum())} / "
        f"{int(((m.klasa_id == k) & (m.tryb_kadru == 'T')).sum())} |"
        for k in sorted(m.klasa_id.unique()))
    bmin, bmed, bmax = statystyki_rozmiaru(m)
    para = ("\nW wariancie B ta sama nazwa pliku w `B1_z_dermatoskopem/` i `B2_bez_dermatoskopu/` oznacza tę samą "
            "zmianę (`pary.csv`); para trafia do zbioru tylko wtedy, gdy oba kadry zostały przyjęte.\n" if kod == "B" else "")
    return f"""# {wyj} – kadry obszaru zmian skórnych (skala szarości, 8 bit)

Naukowy projekt zespołowy, laboratorium 2 – Politechnika Lubelska, IZIwE IP 2.3 (Oleh Kropyva, Illia Lipsha).
Źródło: zbiór z laboratorium 1 (`{WARIANTY['B1' if kod == 'B' else kod]['wej']}`), obrazy ISIC Archive.

## Zawartość
| ID | Katalog | Klasa (PL) | Klasa (EN) | Typ | {'Pary' if kod == 'B' else 'Kadry'} | Z / T |
|---|---|---|---|---|---:|---|
{tab}

Łącznie plików PNG: {len(m)}; odrzucone obrazy wejściowe: {len(o)} (`odrzucone.csv`).
Rozmiar kadrów: {bmin}–{bmax} px (mediana {bmed} px), zawsze kwadrat; bok > {MAKS_BOK} px zmniejszany do {MAKS_BOK} px.
{para}
## Nazwy plików i legenda
`<k>_<NNNN>_crop.png`: k – identyfikator klasy, NNNN – numer kadru w klasie (od 0001, kolejność wg {'lesion_id' if kod == 'B' else 'isic_id'}).
`legenda.csv` – dla każdego pliku: indeks, ścieżka, klasa, isic_id i ścieżka obrazu źródłowego z lab 1,
kadr w pikselach oryginału (x0, y0, x1, y1), bok przed i po skalowaniu, tryb kadru, metoda segmentacji
(kandydat), metryki pewności, wynik weryfikacji wizualnej (arkusz:pozycja), proponowany podział z lab 1.
`legenda_klas.csv` – identyfikatory klas, nazwy, typ (łagodna/złośliwa), liczności.
{"Kolumna `podzbior_zbilansowany` = 1 wskazuje propozycję zbioru zbilansowanego: z każdej klasy tyle losowych kadrów (SEED = 2026), ile liczy najmniejsza klasa." if kod == "A" else ""}

## Sposób przygotowania
1. Segmentacja zmiany na obrazie roboczym 512 px: usunięcie włosów (black-hat + inpainting), cztery metody
   (Otsu na ciemności, odległość barwna ΔE od skóry, GrabCut, segmentacja od środka kadru), wybór maski
   najbardziej zgodnej z pozostałymi (zdjęcia kliniczne – metoda od środka kadru).
2. Kadr kwadratowy: tryb Z – cała zmiana + {int(MARGINES * 100)}% marginesu z każdej strony; tryb T – gdy zmiana
   dotyka krawędzi zdjęcia lub jest większa niż krótszy bok, największy kwadrat wewnątrz zmiany (≥ 97% pikseli zmiany).
3. Weryfikacja wizualna kadrów niepewnych (kadry pewne przyjęto automatycznie); odrzucano obrazy z niejednoznaczną granicą zmiany, linijką, markerem itp.
4. Wycięcie kadru z oryginału, konwersja do skali szarości (ITU-R BT.601), zapis PNG 8 bit.

## Odtworzenie
```
cd src
python 01_inwentaryzacja.py && python 02_segmentacja.py && python 03_arkusze.py
python 04_weryfikacja.py stan        # decyzje: qc/weryfikacja_kadrow.csv
python 05_zbuduj.py && python 06_kontrola.py
```
Parametry: `src/wspolne.py`; decyzje i uzasadnienia: `DECYZJE.md`.
"""


if __name__ == "__main__":
    main()
