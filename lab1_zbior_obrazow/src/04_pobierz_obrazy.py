"""Etap 4: pobranie obrazów kandydatów do cache (dane_surowe/obrazy/ISIC_xxx.jpg).

- duże klasy: losowa próba zmian (SEED) ok. 3×N z limitem pacjenta stosowanym już przy losowaniu,
  lentigo i pozostałe małe pule: wszyscy kandydaci; B: wszystkie pary (BCC – próba 3×M);
- ≤ 8 równoległych pobrań, ponawianie z backoffem, pomijanie już pobranych,
  weryfikacja (plik się otwiera), suma sha256 → dane_surowe/pobrane.csv.
"""
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm

from wspolne import CACHE, LIMIT_LENTIGO, LIMIT_NA_PACJENTA, M_DOCELOWE, N_DOCELOWE, SEED, SUROWE, sesja

MNOZNIK = 3


def probka_zmian(pula, n, rng, limit=LIMIT_NA_PACJENTA):
    """Losowa kolejność zmian z limitem pacjenta; zwraca n pierwszych."""
    zm = pula.drop_duplicates("zmiana")[["zmiana", "pacjent"]]
    zm = zm.iloc[rng.permutation(len(zm))]
    zm = zm[zm.groupby("pacjent").cumcount() < limit]
    return set(zm.zmiana.iloc[:n])


def pobierz(isic_id, url):
    plik = CACHE / f"{isic_id}.jpg"
    for i in range(6):
        try:
            if not plik.exists():
                r = sesja().get(url, timeout=120)
                r.raise_for_status()
                tmp = plik.with_suffix(".part")
                tmp.write_bytes(r.content)
                tmp.rename(plik)
            dane = plik.read_bytes()
            with Image.open(plik) as im:
                im.load()
                wym = im.size
            return dict(isic_id=isic_id, sha256=hashlib.sha256(dane).hexdigest(),
                        w=wym[0], h=wym[1], bajty=len(dane), ok=True)
        except Exception as e:  # uszkodzony plik lub błąd sieci → usuń i ponów
            plik.unlink(missing_ok=True)
            time.sleep(min(60, 2 ** i * 2))
            blad = str(e)
    return dict(isic_id=isic_id, ok=False, blad=blad)


def main():
    rng = np.random.default_rng(SEED)
    CACHE.mkdir(parents=True, exist_ok=True)
    a = pd.read_csv(SUROWE / "pula_A.csv", low_memory=False)
    b1 = pd.read_csv(SUROWE / "pula_B1.csv", low_memory=False)
    b2 = pd.read_csv(SUROWE / "pula_B2.csv", low_memory=False)

    wybrane = []
    for k, d in a.groupby("klasa_id"):
        zm = probka_zmian(d, MNOZNIK * N_DOCELOWE, rng, LIMIT_LENTIGO if k == 2 else LIMIT_NA_PACJENTA)
        wybrane.append(d[d.zmiana.isin(zm)].assign(wariant_pobrania="A"))
        print(f"A klasa {k}: {len(zm)} zmian, {d.zmiana.isin(zm).sum()} obrazów")
    for k, d in b1.groupby("klasa_id"):
        zm = probka_zmian(d, MNOZNIK * M_DOCELOWE, rng)
        wybrane.append(d[d.zmiana.isin(zm)].assign(wariant_pobrania="B1"))
        d2 = b2[(b2.klasa_id == k) & b2.zmiana.isin(zm)]
        wybrane.append(d2.assign(wariant_pobrania="B2"))
        print(f"B klasa {k}: {len(zm)} zmian, {d.zmiana.isin(zm).sum()} + {len(d2)} obrazów")
    lista = pd.concat(wybrane, ignore_index=True)
    lista.to_csv(SUROWE / "do_pobrania.csv", index=False)
    unik = lista.drop_duplicates("isic_id")
    print("do pobrania (unikalne):", len(unik))

    wyniki = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        fut = [ex.submit(pobierz, r.isic_id, r.url_full) for r in unik.itertuples()]
        for f in tqdm(as_completed(fut), total=len(fut), mininterval=10):
            wyniki.append(f.result())
    w = pd.DataFrame(wyniki)
    w.to_csv(SUROWE / "pobrane.csv", index=False)
    print("ok:", int(w.ok.sum()), "błędy:", int((~w.ok).sum()), "MB:", round(w.bajty.sum() / 1e6))


if __name__ == "__main__":
    main()
