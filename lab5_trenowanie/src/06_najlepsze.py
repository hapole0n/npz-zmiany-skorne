r"""06_najlepsze.py – wybór najlepszych modeli wg reguły prowadzącego → NAJLEPSZE MODELE, tabele, qc\najlepsze.json.

  python 06_najlepsze.py

Reguła (zapis zajęć): w każdej serii (metoda selekcji × klasyfikator) najlepszy jest model o największej dokładności
walidacji krzyżowej ACC (wartość z pliku UCZENIE); przy równej dokładności – model z mniejszą liczbą cech (prostszy).
Dla każdej metody selekcji z 6 najlepszych modeli serii (6 wierszy tabeli) wybierany jest najlepszy w ten sam sposób;
gdy kilka modeli ma tę samą ACC i tę samą (najmniejszą) liczbę cech – wyróżnione są wszystkie.
• wyniki\NAJLEPSZE MODELE\ – kopie najlepszych modeli (oryginały zostają w WYNIKI UCZENIA MODELI); domyślnie
  ("najlepsze_modele_zakres": "serie") najlepszy model każdej z 36 serii = wiersze 6 tabel – tak jak w przykładowym
  folderze prowadzącego (dla Relief: po jednym modelu na klasyfikator); "metody" – tylko najlepsze modele metod (≥ 6);
  poprzednia zawartość, jeśli inna – do qc\archiwum_<czas>\;
• wyniki\najlepsze_modele.csv – 36 wierszy (najlepszy model każdej serii) z oznaczeniem najlepszych metody i ogółem;
• qc\tabele\<METODA>.csv – tabela na stronę wyników metody (jak w przykładowym dokumencie prowadzącego);
• qc\najlepsze.json – wszystko powyżej + przebiegi ACC(N) do rysunków.
"""
from __future__ import annotations

import importlib
import shutil

import pandas as pd

import wspolne as W

Q = importlib.import_module("04_kolejka")


def wybierz(wiersze: list[dict]) -> list[dict]:
    mx = max(w["ACC"] for w in wiersze)
    kand = [w for w in wiersze if mx - w["ACC"] <= W.TOL_ACC]
    nmin = min(w["N"] for w in kand)
    return [w for w in kand if w["N"] == nmin]


def main() -> None:
    konf = W.wczytaj_konfiguracje()
    d = W.liczba_cech(W.METODY[0])
    info_klas = (W.czytaj_json(W.QC / "analiza_automatyczna.json") or {}).get("klasyfikatory", {})
    serie, przebiegi, braki = [], {}, []
    for m in W.METODY:
        for kl in W.KLASYFIKATORY:
            kat = W.folder_serii(konf, m, kl)
            oc = Q.ocen_serie(konf, m, kl, kat, d)
            if not oc["gotowa"]:
                braki.append(f"{m} × {kl}: {'; '.join(oc['problemy'])}")
                continue
            modele, ucz = Q.pliki_serii(konf, m, kl, kat)
            df, opis = W.czytaj_uczenie(ucz, konf)
            b = W.najlepszy_wiersz(df)
            n = int(b["N"])
            remis_n = sorted(int(x) for x in df.loc[(df["ACC"].max() - df["ACC"]).abs() <= W.TOL_ACC, "N"])
            hp = W.parsuj_parametry(b["PARAMS"])
            hp_zrodlo = "plik UCZENIE"
            if hp is None or W.parametry_bez_nazw(hp):            # brak nazw w pliku – odczyt z modelu .sav
                klucze = (info_klas.get(kl) or {}).get("klucze_siatki")
                hp_m = W.parametry_z_modelu(W.wczytaj_model(modele[n]), klucze)
                if hp_m:
                    hp, hp_zrodlo = hp_m, "model .sav (plik UCZENIE bez nazw parametrów)"
            hp_txt = W.slownik_czytelnie(hp) if hp and not W.parametry_bez_nazw(hp) else str(b["PARAMS"])
            serie.append(dict(metoda_selekcji=m, klasyfikator=kl, model=modele[n].stem, plik=modele[n].name,
                              sciezka=W.wzgl(modele[n]), ACC=float(b["ACC"]), ACC_tekst=str(b["ACC_TEKST"]), N=n,
                              hiperparametry=str(b["PARAMS"]), hiperparametry_czytelnie=hp_txt,
                              hiperparametry_zrodlo=hp_zrodlo,
                              N_z_ta_sama_ACC=remis_n, ACC_min=float(df["ACC"].min()),
                              ACC_dla_d=float(df.loc[df["N"] == df["N"].max(), "ACC"].iloc[0])))
            przebiegi[f"{m}_{kl}"] = dict(N=[int(x) for x in df["N"]], ACC=[float(x) for x in df["ACC"]])
    if braki:
        raise SystemExit("Niekompletne serie – najpierw kolejka (04) i kontrola (05):\n  - " + "\n  - ".join(braki))
    for w in serie:
        w["najlepszy_dla_metody"] = False
        w["najlepszy_ogolnie"] = False
    najlepsze_metod = {}
    for m in W.METODY:
        wyb = wybierz([w for w in serie if w["metoda_selekcji"] == m])
        for w in wyb:
            w["najlepszy_dla_metody"] = True
        najlepsze_metod[m] = [w["model"] for w in wyb]
    ogol = wybierz([w for w in serie if w["najlepszy_dla_metody"]])
    for w in ogol:
        w["najlepszy_ogolnie"] = True
    # NAJLEPSZE MODELE – dokładnie zbiór najlepszych modeli metod selekcji
    W.NAJLEPSZE.mkdir(parents=True, exist_ok=True)
    zakres = konf.get("najlepsze_modele_zakres", "serie")
    docelowe = {w["plik"]: w for w in serie if zakres == "serie" or w["najlepszy_dla_metody"]}
    stare = [p for p in W.NAJLEPSZE.iterdir() if p.is_file() and p.name not in docelowe]
    if stare:
        W.archiwizuj(stare, "najlepsze_modele_poprzednie")
    for plik, w in docelowe.items():
        src = W.ROOT / w["sciezka"]
        dst = W.NAJLEPSZE / plik
        if not dst.exists() or W.sha256(dst) != W.sha256(src):
            shutil.copy2(src, dst)
    # tabele
    tab = pd.DataFrame(serie)
    kol = ["metoda_selekcji", "klasyfikator", "model", "ACC", "N", "hiperparametry", "hiperparametry_czytelnie",
           "najlepszy_dla_metody", "najlepszy_ogolnie", "sciezka"]
    W.zapisz_csv(tab[kol], W.TABELA_NAJLEPSZYCH, sep=";")
    (W.QC / "tabele").mkdir(parents=True, exist_ok=True)
    for m in W.METODY:
        t = tab[tab["metoda_selekcji"] == m]
        t = pd.DataFrame({"Nazwa modelu": t["model"], "Metoda klasyfikacji": t["klasyfikator"],
                          "Dokładność": t["ACC"], "Optymalna liczba cech": t["N"],
                          "Optymalne hiperparametry": t["hiperparametry_czytelnie"],
                          "Najlepszy": t["najlepszy_dla_metody"]})
        W.zapisz_csv(t, W.QC / "tabele" / f"{m}.csv", sep=";")
    wynik = dict(czas=W.znacznik_czasu(), d=d, regula="max ACC; remis → mniejsza liczba cech; remis ACC i N → "
                 "wszystkie", tolerancja_remisu=W.TOL_ACC, serie=serie, najlepsze_metod=najlepsze_metod,
                 najlepsze_ogolnie=[w["model"] for w in ogol], najlepsze_modele_folder=sorted(docelowe),
                 najlepsze_modele_zakres=zakres,
                 liczba_najlepszych=len(docelowe), przebiegi=przebiegi)
    W.zapisz_json(W.QC / "najlepsze.json", wynik)
    print("| Metoda selekcji | Najlepszy model | Klasyfikator | ACC | N | Hiperparametry |")
    print("|---|---|---|---|---|---|")
    for m in W.METODY:
        for w in serie:
            if w["metoda_selekcji"] == m and w["najlepszy_dla_metody"]:
                print(f"| {W.NAZWY_METOD[m]} | {w['model']} | {w['klasyfikator']} | {w['ACC']:.4f} | {w['N']} | "
                      f"{w['hiperparametry_czytelnie']} |")
    print(f"\nNajlepszy ogółem (walidacja): {', '.join(w['model'] for w in ogol)} – ACC {ogol[0]['ACC']:.4f}, "
          f"N = {ogol[0]['N']}")
    print(f"NAJLEPSZE MODELE: {len(docelowe)} plików → {W.wzgl(W.NAJLEPSZE)}; tabela 36 serii → "
          f"{W.wzgl(W.TABELA_NAJLEPSZYCH)}")


if __name__ == "__main__":
    main()
