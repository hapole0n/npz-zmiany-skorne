"""Wspólne parametry, definicje klas i narzędzia dla wszystkich etapów."""
from pathlib import Path
import time

import certifi
import requests

ROOT = Path(__file__).resolve().parent.parent
SUROWE = ROOT / "dane_surowe"
QC = ROOT / "qc"
ZBIORY = ROOT / "zbiory"
CACHE = SUROWE / "obrazy"

# --- parametry (ZADANIE.md, p. 2) ---
N_DOCELOWE = 450   # ZADANIE_2: 400–450 na klasę (cel 450)
N_MIN = 400
N_ZAPAS = 473      # akceptacje do zebrania na klasę (450 + 5%)
M_DOCELOWE = 300
M_USTALONE = 100    # po STOP i złagodzeniu B2: min. liczba czystych par (SCC 106, SK 122) zaokr. w dół do 10
M_MIN = 150
LIMIT_NA_PACJENTA = 3
LIMIT_LENTIGO = 5        # dopuszczony przy niedoborze lentigo (DECYZJE.md)
SEED = 2026

API = "https://api.isic-archive.com/api/v2/images/"

NEVUS_WYKLUCZONE_D4 = {
    "Blue nevus", "Nevus, Spitz", "Nevus, Reed", "Nevus, Halo", "Nevus, Meyerson",
    "Nevus, BAP-1 deficient", "Nevus, Deep penetrating", "Nevus, Recurrent or persistent",
    "Nevus, Balloon cell", "Nevus, Combined", "Nevus, Acral", "Nevus, Of special anatomic site",
    "Nevus, Spilus", "Nevus, Agminated",
}

# id – identyfikator roboczy (etapy 1–7); id_k – identyfikator końcowy w zbiorze (decyzja po STOP:
# lentigo poza zbilansowanym zbiorem → numeracja 0–4 jak u prowadzącego + BCC; binarnie złośliwa = id_k ≥ 2)
KLASY = [
    dict(id=0, id_k=0, folder="0_znamie_barwnikowe_nevus", pl="Znamię barwnikowe",
         en="melanocytic nevus", lac="naevus pigmentosus", typ="łagodna",
         d3=["Nevus"], histo_only=True),
    dict(id=1, id_k=1, folder="1_brodawka_lojotokowa_seborrheic_keratosis", pl="Brodawka łojotokowa",
         en="seborrheic keratosis", lac="verruca seborrhoica", typ="łagodna",
         d3=["Seborrheic keratosis"], histo_only=False),
    dict(id=2, id_k=None, folder="plama_soczewicowata_lentigo", pl="Plama soczewicowata",
         en="lentigo (solar, simplex, NOS)", lac="lentigo", typ="łagodna",
         d3=["Solar lentigo", "Lentigo NOS", "Lentigo simplex", "Ink-spot lentigo"], histo_only=False),
    dict(id=3, id_k=2, folder="2_czerniak_zlosliwy_melanoma", pl="Czerniak złośliwy",
         en="malignant melanoma", lac="melanoma malignum", typ="złośliwa",
         d3=["Melanoma in situ", "Melanoma Invasive", "Melanoma, NOS"], histo_only=True),
    dict(id=4, id_k=3, folder="3_rak_kolczystokomorkowy_scc", pl="Rak kolczystokomórkowy",
         en="squamous cell carcinoma", lac="carcinoma spinocellulare", typ="złośliwa",
         d3=["Squamous cell carcinoma, NOS", "Squamous cell carcinoma in situ",
             "Squamous cell carcinoma, Invasive"], histo_only=True),
    dict(id=5, id_k=4, folder="4_rak_podstawnokomorkowy_bcc", pl="Rak podstawnokomórkowy",
         en="basal cell carcinoma", lac="carcinoma basocellulare", typ="złośliwa",
         d3=["Basal cell carcinoma"], histo_only=True),
]
KLASA_PO_ID = {k["id"]: k for k in KLASY}
KLASY_A = [0, 1, 3, 4, 5]   # klasy zbilansowanego wariantu A (id robocze)
D3_DO_KLASY = {d: k["id"] for k in KLASY for d in k["d3"]}

# kolejność preferencji potwierdzenia rozpoznania (klasy 1, 2 oraz nevus w B)
POTWIERDZENIE_RANGA = {
    "histopathology": 0,
    "confocal microscopy with consensus dermoscopy": 1,
    "single image expert consensus": 2,
    "serial imaging showing no change": 3,
}
SPECIAL_WYKLUCZONE = {"acral palms or soles", "acral NOS", "oral or genital", "fingernail", "toenail"}

_sesja = None


def sesja():
    global _sesja
    if _sesja is None:
        _sesja = requests.Session()
        _sesja.verify = certifi.where()
    return _sesja


def get_json(url, params=None, proby=8):
    """GET z ponawianiem i wykładniczym backoffem."""
    for i in range(proby):
        try:
            r = sesja().get(url, params=params, timeout=90)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raise_for_status()
        except (requests.RequestException, ValueError) as e:
            czekaj = min(120, 2 ** i * 3)
            print(f"  ! {e} – ponowienie za {czekaj}s")
            time.sleep(czekaj)
    raise RuntimeError(f"API niedostępne: {url}")
