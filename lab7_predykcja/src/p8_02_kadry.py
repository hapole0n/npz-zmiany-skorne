"""p8_02_kadry.py – etap 8: kadry nowych obrazów (metoda lab 2) → predykcja/NPZ_lab2/zbiory/P8_nowe_obrazy_crop/.

  wejscie [--rezerwa 1,4] – dane/wejscie.csv kopii lab 2 (format 01_inwentaryzacja, wariant P8) dla kandydatów doboru
                        (qc/p8_dobor_kandydaci.csv, stan „wybrany”; z --rezerwa także „do weryfikacji wizualnej” podanych klas –
                        do zbioru wchodzą tylko po akceptacji rubryką lab 1: qc/p8_weryfikacja_lab1.csv);
                        dalej w kopii lab 2: 02_segmentacja.py → 03_arkusze.py → weryfikacja → 04_weryfikacja.py decyzja;
  zbuduj [--tylko-baza] – zbiór końcowy (--tylko-baza: bez doboru, wcześniejszy start lab 3) (kolejność w klasie: baza B1 wg isic_id, potem dobór wg rankingu, do 100 w klasie):
                        kadry B1 z lab 2 – kopia PNG (SHA-256 = legenda lab 2);
                        kadry B1 odtworzone – wytnij_szary z polem z weryfikacji lab 2;
                        dobór – kadry przyjęte w weryfikacji kopii lab 2 (ostatnia decyzja; pole z decyzji albo automatyczne).
                        Kontrola metody: każdy kadr B1 z lab 2 odtworzony z oryginału = PNG z lab 2 piksel w piksel.
Uruchomienie: venv kopii lab 2 (rozszerzenie/NPZ_lab2/.venv: cv2, PIL), np.
  ../rozszerzenie/NPZ_lab2/.venv/Scripts/python.exe src/p8_02_kadry.py zbuduj
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

P = Path(__file__).resolve().parent.parent            # predykcja
NPZ = P.parent
L2 = P / "NPZ_lab2"                                    # kopia lab 2 etapu 8
sys.path.insert(0, str(L2 / "src"))
import kadrowanie as K  # noqa: E402
import wspolne as W2  # noqa: E402

LAB1 = NPZ / "rozszerzenie" / "NPZ_lab1" / "NPZ_lab1"
B_CROP = NPZ.parent / "NPZ_lab2" / "zbiory" / "B_dermatoskop_vs_klinika_crop"   # oryginał – tylko odczyt
WYJ = L2 / "zbiory" / W2.WARIANTY["P8"]["wyj"]
CEL = 100
REZERWA = "wybrany – do weryfikacji wizualnej (lab 1)"
POLA = ["isic_id", "lesion_id", "patient_id", "age_approx", "sex", "anatom_site_1", "anatom_site_2",
        "image_type", "dermoscopic_type", "diagnosis_1", "diagnosis_2", "diagnosis_3", "diagnosis_4",
        "diagnosis_confirm_type", "attribution", "copyright_license"]


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def plik_surowy(nazwa: str) -> Path:
    s = LAB1 / "dane_surowe"
    return s / ("obrazy_crop" if "_crop" in nazwa else "obrazy") / nazwa


def wejscie() -> None:
    k = pd.read_csv(P / "qc" / "p8_dobor_kandydaci.csv")
    kl = [int(x) for x in sys.argv[sys.argv.index("--rezerwa") + 1].split(",")] if "--rezerwa" in sys.argv else []
    k = k[(k.stan == "wybrany") | ((k.stan == REZERWA) & k.klasa.isin(kl))].reset_index(drop=True)
    a = pd.read_csv(LAB1 / "qc" / "metryki_A.csv", low_memory=False).drop_duplicates("plik_zrodlowy").set_index("plik_zrodlowy")
    b = pd.read_csv(LAB1 / "qc" / "metryki_B1.csv", low_memory=False).drop_duplicates("isic_id").set_index("isic_id")
    w = []
    for r in k.itertuples():
        m = a.loc[r.plik_zrodlowy] if r.zrodlo == "pula A" else b.loc[r.isic_id]
        sc = plik_surowy(r.plik_zrodlowy)
        d = dict(id_obrazu=f"P8:{Path(r.plik_zrodlowy).stem}", wariant="P8", klasa_id=int(r.klasa),
                 plik_lab1=str(sc.relative_to(LAB1)).replace("\\", "/"), sciezka=str(sc), kliniczny=0,
                 przyciecie_lab1=int("_crop" in r.plik_zrodlowy), zrodlo=r.zrodlo, ranga=r.Index + 1, stan_lab1=r.stan)
        d.update({p: m.get(p) for p in POLA})
        d["isic_id"] = r.isic_id
        d["podzial_proponowany"] = ""
        d["istnieje"] = sc.exists()
        d["sha256"] = sha(sc) if sc.exists() else ""
        d["sha256_zgodne"] = (d["sha256"] == m.get("sha256")) if isinstance(m.get("sha256"), str) else pd.NA
        w.append(d)
    df = pd.DataFrame(w)
    assert df.istnieje.all(), df[~df.istnieje].sciezka.tolist()
    assert df.id_obrazu.is_unique
    W2.zapisz_csv(df, W2.DANE / "wejscie.csv")
    print(df.groupby(["klasa_id", "zrodlo"]).size().to_string())
    print("SHA-256 zgodne z metrykami lab 1:", df.sha256_zgodne.value_counts(dropna=False).to_dict())
    print("razem:", len(df), "→", W2.DANE / "wejscie.csv")


def zapisz(im: Image.Image, cel: Path) -> str:
    cel.parent.mkdir(parents=True, exist_ok=True)
    im.save(cel, format="PNG", optimize=True)
    return sha(cel)


def zbuduj() -> None:
    baza = pd.read_csv(P / "qc" / "p8_baza_B1.csv")
    baza = baza[baza.stan != "odrzucony_lab2"].sort_values(["klasa", "isic_id"])
    # metadane i SHA-256 wyboru B1 (w kopii lab 1 zbiory/B/metadane.csv ma tylko nagłówek – wyczyszczone przed R2)
    meta_b = pd.read_csv(LAB1 / "qc" / "wybor_B1.csv", low_memory=False).set_index("isic_id")
    if WYJ.exists():
        shutil.rmtree(WYJ)
    wiersze, metoda_ok = [], 0
    for r in baza.itertuples():
        # kopia lab 1 ma w zbiory/B tylko metadane – ten sam plik (SHA-256 z metadanych zbioru B) bierzemy z dane_surowe
        jpg = plik_surowy(f"{r.isic_id}.jpg")
        assert sha(jpg) == meta_b.loc[r.isic_id, "sha256"], f"{jpg}: SHA-256 ≠ metadane lab 1"
        box = K.box_z_str(r.box)
        im = K.wytnij_szary(jpg, box, W2.MAKS_BOK)
        if r.stan == "kadr_lab2":
            png = B_CROP / r.plik_kadr_lab2
            assert sha(png) == r.sha256_png_lab2, f"{png}: SHA-256 ≠ legenda lab 2"
            with Image.open(png) as wz:
                assert np.array_equal(np.asarray(im), np.asarray(wz)), f"{r.isic_id}: odtworzenie ≠ kadr lab 2"
            metoda_ok += 1
            im = Image.open(png)
            im.load()
        m = meta_b.loc[r.isic_id]
        wiersze.append(dict(klasa_id=int(r.klasa), isic_id=r.isic_id, zrodlo=f"B1 – {r.stan.replace('_', ' ')}",
                            plik_lab1=str(jpg.relative_to(LAB1)).replace("\\", "/"), box=r.box, tryb_kadru=r.tryb, weryfikacja=r.weryfikacja_lab2,
                            obraz=im, **{p: m.get(p) for p in POLA if p != "isic_id"}))
    # dobór: przyjęte w weryfikacji kopii lab 2, wg rankingu
    tylko_baza = "--tylko-baza" in sys.argv     # wcześniejszy start lab 3 dla bazy (dobór dopisywany na końcu klas)
    wej = W2.czytaj_csv(W2.DANE / "wejscie.csv") if (W2.DANE / "wejscie.csv").exists() and not tylko_baza \
        else pd.DataFrame()
    dob = {}
    if len(wej):
        auto = W2.czytaj_csv(W2.QC / "kadry_auto.csv").set_index("id_obrazu")
        wer = W2.czytaj_decyzje(W2.QC / "weryfikacja_kadrow.csv")
        ost = wer.drop_duplicates("id_obrazu", keep="last").set_index("id_obrazu") if wer is not None else pd.DataFrame()
        lab1 = P / "qc" / "p8_weryfikacja_lab1.csv"   # rezerwa: weryfikacja wizualna rubryką lab 1 (ZADANIE_2_N450 p. 5)
        akc1 = set(pd.read_csv(lab1).query("decyzja == 'akceptuj'").plik_zrodlowy) if lab1.exists() else set()
        brak_dec = [i for i in wej.id_obrazu if i not in ost.index]
        assert not brak_dec, f"brak decyzji weryfikacji dla {len(brak_dec)} obrazów doboru: {brak_dec[:5]}"
        for r in wej.sort_values("ranga").itertuples():
            d = ost.loc[r.id_obrazu]
            st = dob.setdefault(int(r.klasa_id), dict(przyjete=0, odrzucone=0, wziete=0, odrzucone_lab1=0))
            if r.stan_lab1 == REZERWA and Path(r.plik_lab1).name not in akc1:
                st["odrzucone_lab1"] += 1
                continue
            if d.decyzja != "akceptuj":
                st["odrzucone"] += 1
                continue
            st["przyjete"] += 1
            if sum(w["klasa_id"] == r.klasa_id for w in wiersze) >= CEL:
                continue
            box_s = d.box if d.box else auto.loc[r.id_obrazu, "box"]
            im = K.wytnij_szary(r.sciezka, K.box_z_str(box_s), W2.MAKS_BOK)
            st["wziete"] += 1
            wiersze.append(dict(klasa_id=int(r.klasa_id), isic_id=r.isic_id, zrodlo=f"dobór – {r.zrodlo}",
                                plik_lab1=r.plik_lab1, box=box_s, tryb_kadru=d.tryb or auto.loc[r.id_obrazu, "tryb"],
                                weryfikacja=f"{d.arkusz}:{int(d.poz)}", obraz=im,
                                **{p: getattr(r, p) for p in POLA if p != "isic_id"}))
    leg = []
    for k in range(5):
        for nr, w in enumerate([w for w in wiersze if w["klasa_id"] == k], 1):
            kl = W2.KLASA[k]
            nazwa = f"{k}_{nr:04d}_crop.png"
            plik = f"{kl['folder']}/{nazwa}"
            im = w.pop("obraz")
            assert im.mode == "L" and im.size[0] == im.size[1]
            box = K.box_z_str(w["box"])
            leg.append(dict(indeks=len(leg) + 1, wariant="P8", plik=plik, nazwa_pliku=nazwa, nr_w_klasie=nr,
                            klasa_pl=kl["pl"], klasa_en=kl["en"], typ=kl["typ"], etykieta_binarna=kl["binarna"],
                            x0=box[0], y0=box[1], x1=box[2], y1=box[3], bok_zrodlowy_px=box[2] - box[0],
                            bok_px=im.size[0], skala=round(im.size[0] / (box[2] - box[0]), 4),
                            sha256_png=zapisz(im, WYJ / plik), podzial_proponowany="", **w))
    leg = pd.DataFrame(leg)
    W2.zapisz_csv(leg, WYJ / "legenda.csv")
    pods = dict(tylko_baza=tylko_baza, kadry=len(leg), na_klase=leg.groupby("klasa_id").size().reindex(range(5), fill_value=0).tolist(),
                zrodla={f"{k}": v for k, v in leg.groupby(["zrodlo"]).size().items()},
                zrodla_na_klase={f"{k}|{z}": int(v) for (k, z), v in leg.groupby(["klasa_id", "zrodlo"]).size().items()},
                kontrola_metody_B1=f"{metoda_ok}/{metoda_ok} kadrów lab 2 odtworzonych piksel w piksel",
                dobor_weryfikacja=dob, bok_px_min_mediana_max=[int(leg.bok_px.min()), float(leg.bok_px.median()),
                                                               int(leg.bok_px.max())])
    (P / "qc" / "p8_kadry.json").write_text(json.dumps(pods, ensure_ascii=False, indent=1, default=int), encoding="utf-8")
    print(json.dumps(pods, ensure_ascii=False, indent=1, default=int))


if __name__ == "__main__":
    {"wejscie": wejscie, "zbuduj": zbuduj}[sys.argv[1]]()
