"""Etap 1: pobranie metadanych z API ISIC (dermoscopic + clinical: close-up).

Zapisuje surowe odpowiedzi (JSON) i spłaszczoną tabelę (CSV) do dane_surowe/.
Ponowne uruchomienie korzysta z zapisanych plików JSON (bez ponownego pobierania).
"""
import json

import pandas as pd

from wspolne import API, KLASY, SUROWE, get_json

TYPY = {"dermoscopic": "dermoscopic", "clinical_closeup": "clinical: close-up"}
# klasy rozważane i odrzucone (do tabeli dostępności w sprawozdaniu)
DODATKOWE = {
    "dermatofibroma": 'diagnosis_3:"Dermatofibroma"',
    "pbk": 'diagnosis_3:"Pigmented benign keratosis"',
    "naczyniowe": 'diagnosis_2:"Benign soft tissue proliferations - Vascular"',
}


def pobierz(nazwa, query):
    plik = SUROWE / "json" / f"{nazwa}.json"
    if plik.exists():
        return json.loads(plik.read_text())
    plik.parent.mkdir(parents=True, exist_ok=True)
    r = get_json(API + "search/", {"query": query, "limit": 1000})
    wiersze = r["results"]
    while r.get("next"):
        r = get_json(r["next"])
        wiersze += r["results"]
        print(f"  {nazwa}: {len(wiersze)}/{r['count']}")
    plik.write_text(json.dumps(wiersze))
    return wiersze


def splaszcz(rec):
    m = rec.get("metadata", {})
    w = {"isic_id": rec["isic_id"], "attribution": rec.get("attribution"),
         "copyright_license": rec.get("copyright_license"),
         "url_full": rec["files"]["full"]["url"], "size_full": rec["files"]["full"].get("size"),
         "url_thumb": rec["files"]["thumbnail_256"]["url"]}
    for sekcja in ("acquisition", "clinical"):
        w.update(m.get(sekcja, {}))
    return w


def main():
    zapytania = {}
    for k in KLASY:
        d3 = " OR ".join(f'diagnosis_3:"{d}"' for d in k["d3"])
        for skrot, typ in TYPY.items():
            zapytania[f"k{k['id']}_{skrot}"] = f'image_type:"{typ}" AND ({d3})'
    for nazwa, q in DODATKOWE.items():
        zapytania[f"x_{nazwa}_dermoscopic"] = f'image_type:"dermoscopic" AND {q}'

    ramki = []
    for nazwa, q in zapytania.items():
        print(nazwa, "←", q)
        wiersze = pobierz(nazwa, q)
        df = pd.DataFrame([splaszcz(r) for r in wiersze])
        df["zapytanie"] = nazwa
        ramki.append(df)
        print(f"  {nazwa}: {len(df)} obrazów")
    wszystko = pd.concat(ramki, ignore_index=True)
    wszystko.to_csv(SUROWE / "metadane_isic.csv", index=False)
    print("zapisano", len(wszystko), "wierszy")


if __name__ == "__main__":
    main()
