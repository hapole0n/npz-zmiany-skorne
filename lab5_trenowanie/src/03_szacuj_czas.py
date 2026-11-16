r"""03_szacuj_czas.py – prognoza czasu 36 serii uczenia na tym komputerze (przed uruchomieniem kolejki).

  python 03_szacuj_czas.py [--metoda ANOVA] [--cechy 5] [--limit-min 20] [--tylko SVM MLP]

Dla każdego klasyfikatora K: kopia uczenieModeli_<K>.py (bez zmian w logice) w praca\pomiar\<K>\ + plik
DATA_<M>_TRAIN.csv przycięty do pierwszych --cechy cech (+ F), więc skrypt prowadzącego sam wykona tylko
k = 2…--cechy. Czas każdego k = różnica czasów zapisu kolejnych modeli .sav. Model czasu jednego k: t(k) = a + b·k
(GridSearchCV: Σ kombinacji × cv dopasowań, koszt rośnie z liczbą cech) → suma dla k = 2…d → seria; × 6 metod.
Pomiar przerywany po --limit-min minutach (wtedy prognoza z tego, co zdążyło się policzyć).
Wynik: qc\szacunek_czasu.json (seria_h dla każdego K, łącznie_h, kolejność kolejki: od najszybszych).
Pliki z pomiaru zostają w praca\pomiar\ (to nie są wyniki).
"""
from __future__ import annotations

import argparse
import importlib
import shutil

import wspolne as W

Q = importlib.import_module("04_kolejka")


def pomiar(konf: dict, kl: str, m: str, cechy: int, limit_min: float) -> dict:
    kat = W.PRACA_POM / kl
    if kat.exists():
        stare = [p for p in kat.rglob("*") if p.is_file()]
        if stare:
            W.archiwizuj(stare, f"pomiar_{kl}")
        shutil.rmtree(kat, ignore_errors=True)
    skrypt = Q.przygotuj_katalog(konf, m, kl, kat, d_obciete=cechy)
    r = W.uruchom_skrypt(skrypt, kat, f"pomiar_{kl}", odpowiedzi=konf["odpowiedzi_uczenie"][m],
                         limit_h=limit_min / 60, wycisz_ostrzezenia=bool(konf.get("wycisz_ostrzezenia", True)),
                         echo=False)
    modele, _ = Q.pliki_serii(konf, m, kl, kat)
    t0 = r["start"].timestamp()
    czasy = sorted((k, p.stat().st_mtime) for k, p in modele.items())
    kroki = []
    poprz = None
    for k, t in czasy:
        kroki.append(dict(k=k, s=round(t - (poprz if poprz is not None else t0), 2), z_uruchomieniem=poprz is None))
        poprz = t
    return dict(klasyfikator=kl, metoda=m, cechy=cechy, kod=r["kod"], przerwany=r["przerwany"],
                czas_s=round(r["czas_s"], 1), kroki=kroki, dziennik=W.wzgl(r["log"]))


def prognoza(p: dict, konf: dict, d: int, limit_min: float) -> dict:
    import numpy as np
    ks = W.zakres_k(konf, d)
    kroki = p["kroki"]
    bez_startu = [x for x in kroki if not x["z_uruchomieniem"]]
    start_s = 0.0
    if kroki:
        k0 = kroki[0]
        if bez_startu:
            sredni = float(np.median([x["s"] for x in bez_startu]))
            start_s = max(0.0, k0["s"] - sredni)
    if len(bez_startu) >= 2:
        x = np.array([b["k"] for b in bez_startu], float)
        y = np.array([b["s"] for b in bez_startu], float)
        b, a = np.polyfit(x, y, 1)
        if b < 0:                                            # szum – bez trendu
            a, b = float(y.mean()), 0.0
        model = "a + b·k (dopasowanie do k = %s)" % ", ".join(str(int(v)) for v in x)
    elif kroki:
        ref = bez_startu[0] if bez_startu else kroki[0]
        s_ref = ref["s"] if bez_startu else max(1.0, ref["s"] - start_s)
        a, b = 0.0, s_ref / ref["k"]
        model = f"proporcjonalnie do k (tylko k = {ref['k']})"
    else:                                                   # nie zdążył ani jeden model
        a, b = limit_min * 60.0 / ks[0], 0.0
        model = f"ponad {limit_min:.0f} min na k = {ks[0]} – dolne oszacowanie"
    seria_s = start_s + sum(max(a + b * k, 0.05) for k in ks)
    return dict(seria_h=round(seria_s / 3600, 3), seria_h_gorna=round(1.5 * seria_s / 3600, 3), a_s=round(a, 3),
                b_s_na_ceche=round(b, 4), start_s=round(start_s, 1), model=model,
                dolne_oszacowanie=not kroki)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--metoda", default="ANOVA", choices=W.METODY)
    ap.add_argument("--cechy", type=int, default=5)
    ap.add_argument("--limit-min", type=float, default=20.0)
    ap.add_argument("--tylko", nargs="+", choices=W.KLASYFIKATORY)
    a = ap.parse_args()
    konf = W.wczytaj_konfiguracje()
    d = W.liczba_cech(a.metoda)
    stary = W.czytaj_json(W.QC / "szacunek_czasu.json", {}) or {}
    wyniki = dict(stary.get("klasyfikatory", {}))
    W.nie_usypiaj(True)
    try:
        for kl in a.tylko or W.KLASYFIKATORY:
            print(f"pomiar {kl} (metoda {a.metoda}, k = 2…{a.cechy}, limit {a.limit_min:.0f} min) …", flush=True)
            p = pomiar(konf, kl, a.metoda, a.cechy, a.limit_min)
            p["prognoza"] = prognoza(p, konf, d, a.limit_min)
            wyniki[kl] = p
            pr = p["prognoza"]
            print(f"  {kl}: {len(p['kroki'])} modeli w {p['czas_s']:.0f} s → seria (k = 2…{d}) ≈ "
                  f"{pr['seria_h'] * 60:.1f} min ({pr['model']})", flush=True)
    finally:
        W.nie_usypiaj(False)
    seria_h = {k: v["prognoza"]["seria_h"] for k, v in wyniki.items()}
    lacznie = 6 * sum(seria_h.values())
    kolejnosc = sorted(seria_h, key=seria_h.get) + [k for k in W.KLASYFIKATORY if k not in seria_h]
    wynik = dict(metoda_pomiaru=a.metoda, cechy_w_pomiarze=a.cechy, d=d, klasyfikatory=wyniki, seria_h=seria_h,
                 metoda_h={k: round(6 * v, 3) for k, v in seria_h.items()}, lacznie_h=round(lacznie, 2),
                 lacznie_h_gorna=round(1.5 * lacznie, 2), kolejnosc=kolejnosc,
                 kompletny=all(k in wyniki for k in W.KLASYFIKATORY))
    W.zapisz_json(W.QC / "szacunek_czasu.json", wynik)
    print("\n| Klasyfikator | seria (k = 2…%d) | 6 metod selekcji |" % d)
    print("|---|---|---|")
    for k in kolejnosc:
        if k in seria_h:
            print(f"| {k} | {seria_h[k] * 60:.1f} min | {6 * seria_h[k]:.2f} h |")
    print(f"\nPROGNOZA ŁĄCZNIE (36 serii): ~{lacznie:.1f} h (górna ~{1.5 * lacznie:.1f} h); kolejność kolejki: "
          f"{', '.join(kolejnosc)} → qc/szacunek_czasu.json")
    if lacznie > 16:
        print("UWAGA: > 16 h – STOP-pytanie do użytkownika (ZADANIE_LAB5.md p. 7.3)")


if __name__ == "__main__":
    main()
