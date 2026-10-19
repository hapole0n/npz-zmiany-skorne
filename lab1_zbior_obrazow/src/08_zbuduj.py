"""Etap 8: budowa zbiorów (kopie oryginałów ISIC), metadane, OPIS.txt, README, atrybucje, ZIP, kontrola końcowa.

Wejście: qc/wybor_A.csv, qc/wybor_B1.csv, qc/wybor_B2.csv, qc/weryfikacja_wizualna.csv.
Wyjście: zbiory/A_wariant_glowny, zbiory/A_uzupelnienie_lentigo, zbiory/B_dermatoskop_vs_klinika,
         A_wariant_glowny.zip, B_dermatoskop_vs_klinika.zip, qc/kontrola_koncowa.json
"""
import hashlib
import json
import shutil
import zipfile
from datetime import date

import imagehash
import numpy as np
import pandas as pd
from PIL import Image

from wspolne import CACHE, KLASA_PO_ID, KLASY_A, QC, ROOT, SEED, SUROWE, ZBIORY

OPISY = {
    0: dict(
        opis="Łagodny rozrost melanocytów (komórek barwnikowych) skóry – jedna z najczęstszych zmian skórnych. "
             "W zbiorze znajdują się wyłącznie znamiona wycięte chirurgicznie i potwierdzone histopatologicznie, "
             "a więc zmiany, które klinicznie budziły podejrzenie – w tym znamiona atypowe (dysplastyczne). "
             "Stanowią one główną klasę porównawczą dla czerniaka we wczesnym stadium.",
        cechy=["symetria kształtu oraz rozkładu barw i struktur",
               "regularna siatka barwnikowa, cieniejąca ku obwodowi",
               "regularnie rozłożone kropki i globule",
               "jednolity wzór (siateczkowy, globularny lub homogenny)",
               "1–2 barwy (odcienie brązu), ostra, regularna granica"]),
    1: dict(
        opis="Łagodny, bardzo częsty nowotwór naskórka (keratynocytów), typowy dla osób starszych. "
             "Zmiana jest zwykle wyniosła, o „przyklejonym” wyglądzie i powierzchni brodawkowatej. "
             "Silnie pigmentowane brodawki łojotokowe mogą klinicznie przypominać czerniaka.",
        cechy=["pseudotorbiele rogowe (struktury przypominające prosaki, ang. milia-like cysts)",
               "pseudoujścia mieszków włosowych (ang. comedo-like openings)",
               "wzór mózgopodobny – bruzdy i grzbiety (ang. fissures and ridges)",
               "naczynia w kształcie spinki do włosów",
               "ostra, wyraźna granica zmiany"]),
    2: dict(
        opis="Płaska, łagodna, barwnikowa zmiana naskórka związana ze zwiększoną liczbą melanocytów "
             "lub zawartością melaniny; najczęściej plama soczewicowata słoneczna na skórze przewlekle "
             "eksponowanej na słońce. Klinicznie może być mylona z wczesnym czerniakiem typu lentigo maligna.",
        cechy=["jednolita, jasnobrązowa pigmentacja bez wyraźnych struktur",
               "delikatna pseudosiatka lub wzór „odcisku palca”",
               "ostro odgraniczone, „wyżarte” brzegi (ang. moth-eaten border)",
               "brak cech atypii (niebiesko-białych struktur, nieregularnych globul)"]),
    3: dict(
        opis="Złośliwy nowotwór wywodzący się z melanocytów, odpowiedzialny za większość zgonów z powodu "
             "nowotworów skóry. Wczesne rozpoznanie (w tym czerniaka in situ, ograniczonego do naskórka) "
             "decyduje o rokowaniu. Klasa obejmuje czerniaki in situ, inwazyjne oraz bez określonego podtypu.",
        cechy=["asymetria kształtu oraz rozkładu barw i struktur",
               "nietypowa (nieregularna) siatka barwnikowa",
               "nieregularne kropki/globule oraz smugi (pseudonóżki) na obwodzie",
               "niebiesko-biały welon i struktury regresji",
               "wiele barw (≥ 3: jasno- i ciemnobrązowa, czarna, niebieska, szara, czerwona, biała)"]),
    4: dict(
        opis="Złośliwy nowotwór wywodzący się z keratynocytów naskórka, rozwijający się zwykle na skórze "
             "przewlekle uszkodzonej przez promieniowanie UV (często z rogowacenia słonecznego). "
             "Klasa obejmuje raka in situ (choroba Bowena) i raka inwazyjnego.",
        cechy=["białe obszary bezstrukturalne i białe okręgi wokół ujść mieszków",
               "masy rogowe (keratyna) na powierzchni, strupy, owrzodzenie",
               "naczynia kłębuszkowate (typowe dla raka in situ) lub naczynia szpilkowate",
               "zwykle brak pigmentu lub pigmentacja skąpa"]),
    5: dict(
        opis="Najczęstszy nowotwór złośliwy skóry, wywodzący się z komórek warstwy podstawnej naskórka. "
             "Rośnie powoli i bardzo rzadko daje przerzuty, ale nieleczony niszczy miejscowo tkanki. "
             "Występuje głównie na skórze eksponowanej na słońce (głowa, szyja).",
        cechy=["drzewkowate (rozgałęzione), ostre naczynia krwionośne",
               "duże niebieskoszare owalne gniazda i liczne niebieskoszare globule",
               "struktury liściopodobne i szprychowe",
               "owrzodzenie, białe błyszczące struktury",
               "brak siatki barwnikowej"]),
}

KOL_META = ["isic_id", "plik", "wariant", "klasa_id", "klasa_pl", "typ", "diagnosis_1", "diagnosis_2",
            "diagnosis_3", "diagnosis_4", "diagnosis_confirm_type", "lesion_id", "patient_id", "age_approx",
            "sex", "anatom_site_1", "anatom_site_2", "image_type", "dermoscopic_type", "pixels_x", "pixels_y",
            "attribution", "copyright_license", "ostrosc", "jasnosc_L", "przeswietlenie", "niedoswietlenie",
            "rogi_min", "wlosy_kadr", "wlosy_zmiana", "znaczniki_fiolet", "znaczniki_naklejka", "wielkosc",
            "przesuniecie", "udzial_brzegu", "kontrast_seg", "seg_niepewna", "znaczniki_flaga", "score",
            "ramka", "ramka_przycieta", "przyciecie", "przyciecie_powod", "crop_box", "runda_weryfikacji",
            "phash", "sha256", "podzial_proponowany"]


def podzial(df, seed=SEED, udzialy=(0.70, 0.15, 0.15)):
    """Proponowany podział train/val/test: stratyfikacja po klasie, grupowanie po pacjencie
    (wszystkie zmiany pacjenta – także z różnych klas – w tym samym podzbiorze)."""
    rng = np.random.default_rng(seed)
    nazwy = ["train", "val", "test"]
    przyp = {}
    wynik = pd.Series(index=df.index, dtype=object)
    for k, d in df.groupby("klasa_id"):
        cel = np.array(udzialy) * len(d)
        licz = np.zeros(3)
        grupy = d.groupby("pacjent").size()
        kolejnosc = grupy.index[rng.permutation(len(grupy))]
        for p in kolejnosc:
            if p not in przyp:
                przyp[p] = int(np.argmax(cel - licz))
            licz[przyp[p]] += grupy[p]
        wynik[d.index] = d.pacjent.map(lambda p: nazwy[przyp[p]])
    return wynik


def zrodlo(r):
    p = r.get("plik_zrodlowy")
    if isinstance(p, str) and "_crop" in p:  # _crop (ramka), _crop2 / _crop2b (artefakty)
        return SUROWE / "obrazy_crop" / p, p
    return CACHE / f"{r['isic_id']}.jpg", f"{r['isic_id']}.jpg"


def kopiuj(df, katalog_wariantu, wariant):
    wiersze = []
    for _, r in df.iterrows():
        k = KLASA_PO_ID[int(r.klasa_id)]
        src, nazwa = zrodlo(r)
        cel = katalog_wariantu / k["folder"] / nazwa
        cel.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, cel)
        r = r.copy()
        r["plik"] = f"{k['folder']}/{nazwa}"
        r["wariant"] = wariant
        r["klasa_id_robocze"] = r.klasa_id
        r["klasa_id"] = k["id_k"] if k["id_k"] is not None else ""
        r["klasa_pl"] = k["pl"]
        r["typ"] = k["typ"]
        r["sha256"] = hashlib.sha256(cel.read_bytes()).hexdigest()
        r["przyciecie"] = int(r.get("przyciecie", 0) == 1)
        r["ramka_przycieta"] = int(r.przyciecie == 1 and r.get("przyciecie_powod") == "ramka")
        r["przyciecie_powod"] = r.get("przyciecie_powod") if r.przyciecie else ""
        r["crop_box"] = r.get("crop_box") if r.przyciecie else ""
        r["runda_weryfikacji"] = 2
        wiersze.append(r)
    return pd.DataFrame(wiersze)


def opis_txt(k, d, wariant_opis):
    potw = d.diagnosis_confirm_type.value_counts()
    attr = d.attribution.value_counts()
    lic = d.copyright_license.value_counts()
    d3 = d.diagnosis_3.value_counts()
    d4 = d.diagnosis_4.fillna("(brak podtypu)").value_counts()
    o = OPISY[k["id"]]
    linie = [
        f"{k['pl'].upper()}",
        f"Nazwa angielska: {k['en']}",
        f"Nazwa łacińska: {k['lac']}",
        f"Charakter zmiany: {k['typ']}" + (f" (etykieta binarna: {'1 – złośliwa' if k['typ'] == 'złośliwa' else '0 – łagodna'})"),
        f"Zbiór: {wariant_opis}",
        "",
        "OPIS KLINICZNY",
        o["opis"],
        "",
        "CHARAKTERYSTYCZNE CECHY DERMATOSKOPOWE (ogólnie przyjęte)",
        *[f"- {c}" for c in o["cechy"]],
        "",
        "ETYKIETY ISIC, KTÓRE WESZŁY DO KLASY (diagnosis_3)",
        *[f"- {n}: {c}" for n, c in d3.items()],
        "Podtypy (diagnosis_4):",
        *[f"- {n}: {c}" for n, c in d4.items()],
        "",
        f"LICZBA OBRAZÓW: {len(d)} (1 obraz = 1 zmiana skórna; maks. {d.groupby('pacjent').size().max()} zmiany jednego pacjenta)",
        "",
        "SPOSÓB POTWIERDZENIA ROZPOZNANIA (diagnosis_confirm_type)",
        *[f"- {n}: {c} ({c / len(d):.0%})" for n, c in potw.items()],
        "",
        "ŹRÓDŁA OBRAZÓW (pole attribution w ISIC Archive)",
        *[f"- {n}: {c}" for n, c in attr.items()],
        "",
        "LICENCJE",
        *[f"- {n}: {c}" for n, c in lic.items()],
        "CC-0 – domena publiczna; CC-BY – wymagane uznanie autorstwa; CC-BY-NC – uznanie autorstwa, wyłącznie",
        "użytek niekomercyjny. Pełna lista: atrybucje_licencje.csv.",
        "",
        "Pliki są oryginałami z ISIC Archive (https://www.isic-archive.com), nazwa = isic_id."
        + (f" {int(d.przyciecie.sum())} plików to przycięcia (kopie oryginału, kwadratowy kadr): _crop – kwadrat wpisany"
           " w pole widzenia dermatoskopu (usunięta czarna ramka), _crop2/_crop2b – kwadrat wycentrowany na zmianie"
           " (usunięta linijka, tekst lub znacznik z obrzeża kadru); położenie kadru: crop_box w metadane.csv."
           if d.przyciecie.sum() else " Wszystkie pliki są niezmienionymi oryginałami (bez przycięć)."),
        f"Data pobrania: {date.today().isoformat()}.",
    ]
    return "\n".join(linie) + "\n"


def zip_katalogi(cel, katalogi):
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED) as z:
        for kat in katalogi:
            for p in sorted(kat.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(kat.parent))


def main():
    """Runda 2: przebudowa wariantu A i uzupełnienia lentigo; wariant B zamrożony (tylko odczyt do kontroli)."""
    wer = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    ost = wer[wer.wariant == "A"].drop_duplicates("plik", keep="last")
    akc_r2 = set(ost[(ost.decyzja == "akceptuj") & (ost.runda == 2)].plik)
    a = pd.read_csv(QC / "wybor_A.csv", low_memory=False)
    brak = [p for p in a.plik_zrodlowy if p not in akc_r2]
    assert not brak, f"A: pliki bez akceptacji wizualnej w rundzie 2: {brak[:5]}"

    for kat in ("A_wariant_glowny", "A_uzupelnienie_lentigo"):
        shutil.rmtree(ZBIORY / kat, ignore_errors=True)

    a_bal, a_len = a[a.klasa_id.isin(KLASY_A)], a[a.klasa_id == 2]
    A = ZBIORY / "A_wariant_glowny"
    L = ZBIORY / "A_uzupelnienie_lentigo"
    ma = kopiuj(a_bal, A, "A")
    ml = kopiuj(a_len, L, "A_uzupelnienie")
    ma["podzial_proponowany"] = podzial(ma)
    ml["podzial_proponowany"] = podzial(ml)
    ma[KOL_META].to_csv(A / "metadane.csv", index=False)
    ml[KOL_META].to_csv(L / "metadane.csv", index=False)
    for x, kat in ((ma, A), (ml, L)):
        x[["isic_id", "plik", "attribution", "copyright_license"]].to_csv(kat / "atrybucje_licencje.csv", index=False)
    N = int(ma.groupby("klasa_id").size().iloc[0])
    for kid in KLASY_A:
        k = KLASA_PO_ID[kid]
        d = ma[ma.klasa_id_robocze == kid]
        (A / k["folder"] / "OPIS.txt").write_text(opis_txt(k, d, f"wariant główny A (dermoskopia, {N} obrazów na klasę)"))
    k = KLASA_PO_ID[2]
    (L / k["folder"] / "OPIS.txt").write_text(opis_txt(
        k, ml, "uzupełnienie wariantu A – klasa dodatkowa poza zbiorem zbilansowanym (za mało obrazów spełniających kryteria jakości)"))

    # ---------- wariant B: zamrożony, odczyt z gotowych plików ----------
    B = ZBIORY / "B_dermatoskop_vs_klinika"
    mb = pd.read_csv(B / "metadane.csv", low_memory=False)
    mb["pacjent"] = mb.patient_id.fillna("brak_" + mb.lesion_id.fillna(mb.isic_id))
    m1, m2 = mb[mb.wariant == "B1"], mb[mb.wariant == "B2"]
    M = int(m1.groupby("klasa_id").size().iloc[0])

    kontrola(ma, ml, mb, m1, m2, N, M)
    readme_a(ma, ml, N)
    zip_katalogi(ROOT / "A_wariant_glowny.zip", [A, L])
    rozmiar = (ROOT / "A_wariant_glowny.zip").stat().st_size
    print(f"A_wariant_glowny.zip: {rozmiar / 1e6:.0f} MB")
    if rozmiar > 1e9:
        zip_zmniejszony(A, L)


def zip_zmniejszony(A, L):
    """Kopie o dłuższym boku 1024 px (JPEG 92) – tylko gdy oryginalny ZIP przekracza 1 GB."""
    cel = ROOT / "A_wariant_glowny_1024px.zip"
    with zipfile.ZipFile(cel, "w", zipfile.ZIP_DEFLATED) as z:
        for kat in (A, L):
            for p in sorted(kat.rglob("*")):
                if not p.is_file():
                    continue
                arc = str(p.relative_to(kat.parent))
                if p.suffix == ".jpg":
                    import io
                    with Image.open(p) as im:
                        im = im.convert("RGB")
                        im.thumbnail((1024, 1024), Image.LANCZOS)
                        buf = io.BytesIO()
                        im.save(buf, "JPEG", quality=92)
                    z.writestr(arc, buf.getvalue())
                else:
                    z.write(p, arc)
    print(f"{cel.name}: {cel.stat().st_size / 1e6:.0f} MB")


def kontrola(ma, ml, mb, m1, m2, N, M):
    """Kontrola końcowa: pliki się otwierają, brak duplikatów pHash, 1 zmiana = 1 plik, limit pacjenta,
    rozłączność A i B po lesion_id."""
    wszystkie = pd.concat([ma.assign(kat="A_wariant_glowny"), ml.assign(kat="A_uzupelnienie_lentigo"),
                           mb.assign(kat="B_dermatoskop_vs_klinika")])
    otwarte = 0
    hs = []
    for r in wszystkie.itertuples():
        with Image.open(ZBIORY / r.kat / r.plik) as im:
            im.verify()
        otwarte += 1
        hs.append(imagehash.hex_to_hash(r.phash).hash.ravel())
    H = np.array(hs)
    duplikaty = []
    for i in range(len(H)):
        odl = (H[i + 1:] != H[i]).sum(axis=1)
        for j in np.nonzero(odl <= 6)[0]:
            a, b = wszystkie.iloc[i], wszystkie.iloc[i + 1 + j]
            # para B1–B2 to ta sama zmiana w dwóch modalnościach – nie jest duplikatem
            if not (a.lesion_id == b.lesion_id and {a.wariant, b.wariant} == {"B1", "B2"}):  # para B
                duplikaty.append((a.isic_id, b.isic_id, int(odl[j])))
    zm_a = set(ma.lesion_id.dropna()) | set(ml.lesion_id.dropna())
    zm_b = set(mb.lesion_id.dropna())
    licz_a = ma.groupby("klasa_pl").size().to_dict()
    # „pacjent” = patient_id, a przy jego braku – osobny pacjent dla każdej zmiany
    lim_a = int(ma.groupby(["klasa_id", "pacjent"]).size().max())
    lim_l = int(ml.groupby("pacjent").size().max())
    lim_b = int(m1.groupby(["klasa_id", "pacjent"]).size().max())
    wynik = dict(
        N=N, M=M, A_liczebnosci=licz_a, lentigo=len(ml),
        B1_liczebnosci=m1.groupby("klasa_pl").size().to_dict(), B2_liczebnosci=m2.groupby("klasa_pl").size().to_dict(),
        pliki_otwarte=otwarte, pliki_razem=len(wszystkie), duplikaty_pHash=duplikaty,
        A_jedna_zmiana_jeden_plik=bool(ma.lesion_id.dropna().is_unique and ml.lesion_id.dropna().is_unique),
        B_jedna_zmiana_jedna_para=bool(m1.lesion_id.is_unique),
        maks_zmian_pacjenta_A=lim_a, maks_zmian_pacjenta_lentigo=lim_l, maks_zmian_pacjenta_B=lim_b,
        przeciecie_A_B_lesion_id=len(zm_a & zm_b), A_ramka_niezerowa=int(((ma.ramka == 1) & (ma.przyciecie == 0)).sum()),
        A_przyciete=int(ma.przyciecie.sum()), lentigo_przyciete=int(ml.przyciecie.sum()),
        przyciecia_wg_klasy={k: int(v) for k, v in pd.concat([ma, ml]).groupby("klasa_pl").przyciecie.sum().items()},
        przyciecia_wg_powodu=pd.concat([ma, ml]).query("przyciecie == 1").przyciecie_powod.value_counts().to_dict(),
        czerniak_in_situ=int((ma.diagnosis_3 == "Melanoma in situ").sum()),
        runda_weryfikacji_2=bool((ma.runda_weryfikacji == 2).all() and (ml.runda_weryfikacji == 2).all()),
        podzial_A=ma.groupby("podzial_proponowany").size().to_dict(),
        podzial_B=m1.groupby("podzial_proponowany").size().to_dict(),
    )
    (QC / "kontrola_koncowa.json").write_text(json.dumps(wynik, indent=1, ensure_ascii=False))
    print(json.dumps(wynik, indent=1, ensure_ascii=False))


def tabela_klas(m, N):
    linie = ["| ID | Katalog | Nazwa (PL) | Nazwa (EN) | Typ | Liczba |", "|---|---|---|---|---|---:|"]
    for kid in KLASY_A:
        k = KLASA_PO_ID[kid]
        linie.append(f"| {k['id_k']} | `{k['folder']}` | {k['pl']} | {k['en']} | {k['typ']} | {(m.klasa_id_robocze == kid).sum()} |")
    return "\n".join(linie)


def readme_a(ma, ml, N):
    prz = int(ma.przyciecie.sum())
    t = f"""# Wariant główny A – obrazy dermoskopowe zmian skórnych (ISIC Archive)

## Przeznaczenie
Zbilansowany, oczyszczony pod względem jakości zbiór obrazów **dermoskopowych** do uczenia i oceny klasyfikatorów
zmian skórnych (etap „akwizycja i wstępne przygotowanie obrazów diagnostycznych”). Kluczowa para klas:
znamię barwnikowe ↔ czerniak złośliwy (w tym czerniak in situ). Liczność docelowa: 400–450 obrazów na klasę.

## Klasy ({N} obrazów na klasę, łącznie {len(ma)})
{tabela_klas(ma, N)}

Etykieta binarna: złośliwa = `klasa_id ≥ 2`. Klasa dodatkowa **plama soczewicowata (lentigo)** – {len(ml)} obrazów –
znajduje się osobno w `../A_uzupelnienie_lentigo/` (poza zbiorem zbilansowanym: w archiwum ISIC jest za mało
obrazów tej klasy spełniających kryteria jakości).

## Kryteria doboru
- `image_type = dermoscopic`, `image_manipulation` ≠ altered/synthetic, `min(pixels_x, pixels_y) ≥ 450`;
- rozpoznanie potwierdzone histopatologicznie (klasy 0, 2, 3, 4); brodawka łojotokowa – hierarchia:
  histopatologia > mikroskopia konfokalna > konsensus ekspertów > obserwacja seryjna;
- bez lokalizacji akralnych, śluzówkowych i paznokci; bez rzadkich podtypów znamion (Spitz, Reed, błękitne itd.);
- 1 zmiana (`lesion_id`) = 1 obraz (najlepszy wg metryk jakości), ≤ 3 zmiany jednego pacjenta w klasie;
- bez czarnej ramki, linijki, tekstu/naklejki i znaczników chirurgicznych; bez duplikatów (pHash ≤ 6);
- automatyczna kontrola jakości (ostrość, ekspozycja, owłosienie, wielkość zmiany, ucięcie zmiany) i
  **weryfikacja wizualna 100% plików według jednej rubryki** (runda 2; kolumna `runda_weryfikacji`);
- czerniak: ≥ 30% czerniaków in situ; brak wspólnych zmian (`lesion_id`) z wariantem B.

## Pliki
- `<klasa>/ISIC_xxxxxxx.jpg` – oryginały z ISIC Archive (bez modyfikacji){'' if not prz else f'; {prz} plików `_crop*.jpg` to kwadratowe przycięcia (kolumny `przyciecie`, `przyciecie_powod`, `crop_box`)'};
- `<klasa>/OPIS.txt` – opis klasy;
- `metadane.csv` – metadane ISIC, metryki jakości, pHash, SHA-256, informacja o przycięciu i proponowany podział
  `podzial_proponowany` (train/val/test 70/15/15, stratyfikacja po klasie, grupowanie po pacjencie);
- `atrybucje_licencje.csv` – źródło i licencja każdego obrazu (CC-0, CC-BY, CC-BY-NC – tylko użytek niekomercyjny).

## Odtworzenie
```
python3 -m venv .venv && source .venv/bin/activate && pip install -r src/requirements.txt
cd src
python 01_pobierz_metadane.py && python 02_dostepnosc.py && python 03_pule.py
python 04_pobierz_obrazy.py && python 05_metryki.py
python 05c_przyciecie.py 2 4 && python 05d_przyciecie_artefakty.py 2 4
python 06_selekcja.py          # etapy klas: qc/etapy_A.json; decyzje: qc/weryfikacja_wizualna.csv
python 07_weryfikacja.py arkusze   # arkusze dla nowych kandydatów (decyzje: 07_weryfikacja.py decyzja ...)
python 08_zbuduj.py
```
Ziarno losowości: SEED = {SEED}. Szczegóły i uzasadnienia decyzji: `DECYZJE.md` w katalogu projektu.
"""
    (ZBIORY / "A_wariant_glowny" / "README.md").write_text(t)
    pl = ml.query("przyciecie == 1").przyciecie_powod.value_counts().to_dict()
    tl = f"""# Uzupełnienie wariantu A – plama soczewicowata (lentigo)

Klasa dodatkowa ({len(ml)} obrazów dermoskopowych), przygotowana według tych samych kryteriów i tej samej rubryki
weryfikacji wizualnej co wariant A (z limitem 5 zmian na pacjenta). Nie weszła do zbioru zbilansowanego: w całym
archiwum ISIC jest ok. 730 zmian lentigo spełniających filtry metadanych.
{int(ml.przyciecie.sum())} plików to kwadratowe przycięcia (`_crop` – usunięta czarna ramka; `_crop2`, `_crop2b` – usunięta
linijka lub znacznik z obrzeża kadru); powody: {', '.join(f'{k} {v}' for k, v in pl.items())}.
Pliki: `plama_soczewicowata_lentigo/`, `metadane.csv`, `atrybucje_licencje.csv`.
"""
    (ZBIORY / "A_uzupelnienie_lentigo" / "README.md").write_text(tl)


def readme_b(m1, m2, M):
    t = f"""# Wariant porównawczy B – z dermatoskopem / bez dermatoskopu

## Przeznaczenie
Zbiór **par obrazów tej samej zmiany skórnej**: `B1_z_dermatoskopem` – obraz dermoskopowy,
`B2_bez_dermatoskopu` – zdjęcie kliniczne z bliska (`clinical: close-up`, zwykły aparat).
Pozwala porównać skuteczność klasyfikacji na obu rodzajach obrazów przy identycznym zestawie zmian
oraz – ponieważ nie ma wspólnych zmian z wariantem A – służyć jako niezależny zbiór testowy.

## Klasy ({M} par na klasę, łącznie {len(m1)} par = {len(m1) + len(m2)} obrazów)
{tabela_klas(m1, M)}

Plama soczewicowata nie występuje w B (w ISIC jest tylko 65 zmian lentigo ze zdjęciem klinicznym).

## Kryteria doboru
- para = ten sam `lesion_id` i ta sama klasa; oba obrazy przechodzą kontrolę jakości i weryfikację wizualną;
- rozpoznanie potwierdzone histopatologicznie (klasy 0, 2, 3, 4) lub wg hierarchii potwierdzeń (brodawka łojotokowa);
- B2: `min(pixels_x, pixels_y) ≥ 400`; ze względu na mało dostępnych par złagodzono dla zdjęć klinicznych próg
  owłosienia i akceptowano zmiany słabo, ale jednoznacznie widoczne (szczegóły: `DECYZJE.md`);
- wszystkie obrazy pochodzą z jednego źródła (MILK study team) – brak różnic międzyośrodkowych między B1 i B2.

## Pliki
- `B1_z_dermatoskopem/<klasa>/`, `B2_bez_dermatoskopu/<klasa>/` – oryginały ISIC + `OPIS.txt`;
- `pary.csv` – `lesion_id, isic_id_B1, isic_id_B2, klasa, klasa_pl, podzial_proponowany`;
- `metadane.csv`, `atrybucje_licencje.csv` – jak w wariancie A (para zawsze w tym samym podzbiorze podziału).

## Odtworzenie
Jak w wariancie A (`src/01…08`), SEED = {SEED}.
"""
    (ZBIORY / "B_dermatoskop_vs_klinika" / "README.md").write_text(t)


if __name__ == "__main__":
    main()
