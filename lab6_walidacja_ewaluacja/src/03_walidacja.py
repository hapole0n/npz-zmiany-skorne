r"""03_walidacja.py – wyniki walidacji: zestawienie najlepszych modeli metod selekcji (lab 5), wykres zbiorczy
skryptem prowadzącego „wykresy walidacji” i wybór najlepszego modelu ogółem (= modele do ewaluacji).

  python 03_walidacja.py [--bez-skryptu]

1. dane\najlepsze_modele_lab5.csv → najlepszy model każdej z 6 metod selekcji (wiersze „najlepszy_dla_metody”; remis
   w metodzie → wszystkie), kolejność FISHER, ANOVA, RELIEF, SFS, SBS, RFE.
2. Najlepszy ogółem – reguła z konfiguracja.json: "acc_n" (domyślnie, jak w lab 5 i na zajęciach): największa ACC
   (wartość z pliku UCZENIE – 2 miejsca); remis → mniej cech („bo jest prostszy”); remis ACC i liczby cech →
   wszystkie (jak u prowadzącego: dwa modele 81 %, oba 23 cechy → ewaluacja obu). Sprawdzenie zgodności
   z kolumną „najlepszy_ogolnie” z lab 5.
3. Wartości do skryptu prowadzącego (kolejność słupków jak w jego przykładzie: rosnąco liczba cech, potem symbol):
   models – symbole (12_SBS_RF), ACC – dokładności [%], ACC_LABEL – etykiety nad słupkami, LABEL_POSITION – pozycje
   0…n−1, plt.ylim – zakres osi Y (u prowadzącego 77–82 dla jego 78–81 %: min − 1 … max + 1).
4. Kopia praca\walidacja\<skrypt>: oryginał bajt w bajt z podstawionymi danymi (diff i kontrola struktury →
   qc\kopia_skryptu_walidacji.md), uruchomienie; rysunek (zapisany przy plt.show() albo na końcu skryptu – Spyder
   pokazuje go sam) → wyniki\WYNIKI WALIDACJI\WYKRES_WALIDACJI.png.
5. Jak u prowadzącego: najlepszy model (modele) wg walidacji → wyniki\WYNIKI WALIDACJI\<MODEL>.sav (kopia z lab 5);
   wyniki\WYNIKI WALIDACJI\najlepsze_modele_metod.csv, qc\walidacja.json.
--bez-skryptu: tylko punkty 1–3 i 5 (np. gdy skryptu prowadzącego jeszcze nie ma).
"""
from __future__ import annotations

import argparse
import shutil

import wspolne as W
import wypelnianie as P


def wiersze_metod(df) -> list[dict]:
    wynik = []
    for m in W.METODY:
        for _, w in df[(df["metoda_selekcji"] == m) & df["najlepszy_dla_metody"]].sort_values("klasyfikator").iterrows():
            wynik.append(dict(metoda_selekcji=m, model=w["model"], symbol=W.symbol(w["model"]),
                              klasyfikator=w["klasyfikator"], ACC=float(w["ACC"]), N=int(w["N"]),
                              hiperparametry=str(w.get("hiperparametry", "")),
                              hiperparametry_czytelnie=str(w.get("hiperparametry_czytelnie", "")),
                              najlepszy_ogolnie_lab5=bool(w["najlepszy_ogolnie"])))
    return wynik


def _liczba(x: float, miejsca: int, sep: str) -> str:
    return f"{x:.{miejsca}f}".replace(".", sep)


def kolejnosc_wykresu(wiersze: list[dict], konf: dict) -> list[dict]:
    if konf.get("kolejnosc_wykresu", "liczba_cech") == "liczba_cech":
        return sorted(wiersze, key=lambda w: (w["N"], w["symbol"]))
    return list(wiersze)


def wartosci_skryptu(wiersze: list[dict], konf: dict) -> dict:
    wiersze = kolejnosc_wykresu(wiersze, konf)
    symbole = [konf["format_symbolu"].format(N=w["N"], M=w["metoda_selekcji"], K=w["klasyfikator"]) for w in wiersze]
    proc = [round(100.0 * w["ACC"], 6) for w in wiersze]
    fa = konf.get("format_acc", "int")
    if fa == "ulamek":
        acc = [round(w["ACC"], 4) for w in wiersze]
    elif fa == "float":
        acc = [float(round(x, 2)) for x in proc]
    else:
        acc = [int(round(x)) if abs(x - round(x)) < 1e-6 else round(x, 2) for x in proc]
    skala = konf.get("skala_etykiety", "procent")
    mies = int(konf.get("miejsca_etykiety", 0))
    sep = konf.get("separator_etykiety", ".")
    etyk = [konf.get("format_etykiety", "{acc}").replace(
        "{acc}", _liczba(w["ACC"] if skala == "ulamek" else 100.0 * w["ACC"], mies if skala != "ulamek" else
                         max(mies, 2), sep)) for w in wiersze]
    m_dol, m_gora = (konf.get("zakres_y_marginesy") or [1, 1])[:2]
    lo, hi = min(acc) - m_dol, max(acc) + m_gora
    if fa != "ulamek":                       # u prowadzącego 77–82 (szerokość 5 → podziałka co 1); przy równych ACC
        szer = float(konf.get("zakres_y_min_szerokosc", 5))   # min − 1 … max + 1 dałoby 44–46 i podziałkę 0,25
        k = 0
        while hi - lo < szer - 1e-9:
            if k % 2 == 0:
                lo -= 1
            else:
                hi += 1
            k += 1
    zakres = [int(z) if float(z).is_integer() and fa != "ulamek" else round(z, 4) for z in (lo, hi)]
    return dict(modele=[w["model"] for w in wiersze], symbole=symbole, acc=acc, etykiety=etyk,
                pozycje=list(range(len(wiersze))), zakres_y=zakres)


def kopia_i_uruchomienie(konf: dict, wart: dict) -> dict:
    org = W.sciezka_skryptu(konf, "walidacji")
    if org is None or not org.exists():
        raise SystemExit("Brak skryptu „wykresy walidacji” (konfiguracja.json: skrypt_walidacji) – faza 0 (01) albo "
                         "--bez-skryptu.")
    if konf.get("sha256_skryptu_walidacji") and W.sha256(org) != konf["sha256_skryptu_walidacji"]:
        raise SystemExit(f"STOP: oryginał {W.wzgl(org)} zmienił się od analizy (sha256) – 01 --nadpisz-konfiguracje")
    stare = [p for p in W.PRACA_WAL.iterdir()] if W.PRACA_WAL.exists() else []
    W.archiwizuj(stare, "praca_walidacja")
    W.PRACA_WAL.mkdir(parents=True, exist_ok=True)
    cel = W.PRACA_WAL / org.name
    if konf.get("kopia_reczna_walidacji"):
        src = W.ROOT / konf["kopia_reczna_walidacji"]
        shutil.copy2(src, cel)
        t1, _, _ = P.czytaj_zrodlo(org)
        t2, _, _ = P.czytaj_zrodlo(cel)
        k = dict(oryginal=W.wzgl(org), kopia=W.wzgl(cel), zmiany=[], struktura_zgodna=None,
                 uwagi=[f"kopia ręczna: {konf['kopia_reczna_walidacji']}"], diff=P.diff(t1, t2, org.name),
                 sha256_oryginalu=W.sha256(org), sha256_kopii=W.sha256(cel))
    else:
        podst = konf.get("podstawienia_walidacja") or {}
        if not podst:
            raise SystemExit("konfiguracja.json: puste podstawienia_walidacja – uzupełnij (faza 1)")
        k = P.utworz_kopie(org, cel, podst, {}, wart, wywolania=konf.get("podstawienia_wywolan_walidacja") or {})
    md = ["# Kopia robocza skryptu „wykresy walidacji”", "",
          f"Oryginał: `{k['oryginal']}` (sha256 `{k['sha256_oryginalu']}`); kopia: `{k['kopia']}`.", "",
          "Podstawione wyłącznie wartości przypisań (reszta pliku bajt w bajt):", ""]
    md += [f"- w. {z['wiersz']}: {z['opis']} = `{z['nowy']}`" for z in k["zmiany"]] or ["- (kopia ręczna)"]
    md += ["", f"Kontrola struktury (AST oryginału = AST kopii po zamaskowaniu podstawień): "
               f"{'ZGODNA' if k['struktura_zgodna'] else ('—' if k['struktura_zgodna'] is None else 'NIEZGODNA')}",
           "", "Uwagi: " + ("; ".join(k["uwagi"]) if k["uwagi"] else "brak"), "", "```diff", k["diff"].rstrip(), "```", ""]
    (W.QC / "kopia_skryptu_walidacji.md").write_text("\n".join(md), encoding="utf-8")
    if k["struktura_zgodna"] is False:
        raise SystemExit("STOP: kopia skryptu walidacji różni się od oryginału nie tylko danymi – qc/kopia_skryptu_walidacji.md")
    r = W.uruchom_skrypt(cel, W.PRACA_WAL, "walidacja", odpowiedzi=konf.get("odpowiedzi_walidacja") or [],
                         wykresy=True, wycisz_ostrzezenia=bool(konf.get("wycisz_ostrzezenia", True)),
                         surowy=W.LOGI / "walidacja_wydruk.txt", dpi=int(konf.get("rysunki_dpi", 144)),
                         rozmiar=konf.get("rysunki_rozmiar"))
    for stary in W.WYNIKI_WAL.glob("WYKRES_WALIDACJI*.png"):
        W.archiwizuj([stary], "wykres_walidacji")
    W.WYNIKI_WAL.mkdir(parents=True, exist_ok=True)
    rys = []
    for i, p in enumerate(r["rysunki"], 1):
        d = W.WYNIKI_WAL / ("WYKRES_WALIDACJI.png" if i == 1 else f"WYKRES_WALIDACJI_{i}.png")
        shutil.copy2(p, d)
        rys.append(W.wzgl(d))
    for n in r["nowe"]:                                        # rysunki zapisane przez sam skrypt (savefig)
        if n.lower().endswith((".png", ".jpg", ".jpeg", ".pdf", ".svg")):
            d = W.WYNIKI_WAL / f"WYKRES_WALIDACJI_skrypt_{W.Path(n).name}"
            shutil.copy2(W.PRACA_WAL / n, d)
            rys.append(W.wzgl(d))
    stan = "OK" if r["kod"] in (0, W.KOD_BRAK_ODPOWIEDZI) and rys else "BŁĄD"
    return dict(kopia={x: v for x, v in k.items() if x != "diff"}, kod=r["kod"], czas_s=round(r["czas_s"], 1),
                dziennik=W.wzgl(r["log"]), rysunki=rys, stan=stan, ogon=W.ogon_dziennika(r["log"], 15))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bez-skryptu", action="store_true")
    a = ap.parse_args()
    konf = W.wczytaj_konfiguracje()
    df = W.czytaj_najlepsze_lab5()
    wiersze = wiersze_metod(df)
    regula = konf.get("regula_walidacji", "acc_n")
    najl = W.najlepsze_walidacja(wiersze, regula)
    do_ew = [w["model"] for w in najl]
    for w in wiersze:
        w["najlepszy_ogolnie"] = w["model"] in do_ew
        w["ACC_proc"] = round(100 * w["ACC"], 4)
    lab5_og = sorted(w["model"] for w in wiersze if w["najlepszy_ogolnie_lab5"])
    zgodne_lab5 = lab5_og == sorted(do_ew)
    mx = max(w["ACC"] for w in wiersze)
    remis_acc = [w["model"] for w in wiersze if abs(w["ACC"] - mx) <= W.TOL_ACC]
    wart = wartosci_skryptu(wiersze, konf)
    import pandas as pd
    W.WYNIKI_WAL.mkdir(parents=True, exist_ok=True)
    for stary in W.WYNIKI_WAL.glob("*.sav"):                 # jak u prowadzącego: najlepszy model (modele) walidacji
        if stary.stem not in do_ew:
            W.archiwizuj([stary], "wyniki_walidacji_modele")
    for m in do_ew:
        shutil.copy2(W.MODELE / f"{m}.sav", W.WYNIKI_WAL / f"{m}.sav")
    pd.DataFrame([{k: w[k] for k in ("metoda_selekcji", "model", "symbol", "klasyfikator", "ACC", "ACC_proc", "N",
                                     "hiperparametry_czytelnie", "najlepszy_ogolnie")} for w in wiersze]).to_csv(
        W.WYNIKI_WAL / "najlepsze_modele_metod.csv", sep=";", index=False, encoding="utf-8")
    wynik = dict(czas=W.znacznik_czasu(), regula=regula,
                 opis_reguly=("max ACC (wartość z pliku UCZENIE, 2 miejsca); remis → mniejsza liczba cech; remis ACC "
                              "i N → wszystkie" if regula == "acc_n" else "max ACC; remis → wszystkie"),
                 najlepsze_metod=wiersze, max_acc=mx, remis_acc=remis_acc, do_ewaluacji=do_ew,
                 najlepszy_ogolnie_lab5=lab5_og, zgodne_z_lab5=zgodne_lab5, wartosci_skryptu=wart)
    if not a.bez_skryptu:
        wynik["skrypt"] = kopia_i_uruchomienie(konf, wart)
    W.zapisz_json(W.QC / "walidacja.json", wynik)
    print("Najlepsze modele metod selekcji (walidacja krzyżowa, lab 5):")
    print(f"  {'metoda':8s} {'model':24s} {'ACC':>5s} {'N':>3s}  hiperparametry")
    for w in wiersze:
        print(f"  {w['metoda_selekcji']:8s} {w['model']:24s} {w['ACC']:5.2f} {w['N']:3d}  {w['hiperparametry_czytelnie']}"
              + ("   ← NAJLEPSZY OGÓŁEM" if w["najlepszy_ogolnie"] else ""))
    print(f"max ACC = {mx:.2f}: {len(remis_acc)} model(e) z tą ACC; reguła „{regula}” → do ewaluacji: {do_ew}")
    print(f"zgodność z lab 5 (najlepszy_ogolnie): {'TAK' if zgodne_lab5 else 'NIE – sprawdź! lab 5: ' + str(lab5_og)}")
    print(f"dane do skryptu: symbole {wart['symbole']}; acc {wart['acc']}; etykiety {wart['etykiety']}; "
          f"pozycje {wart['pozycje']}; zakres osi Y {wart['zakres_y']}")
    print(f"najlepszy model (modele) wg walidacji → wyniki/WYNIKI WALIDACJI/: {', '.join(m + '.sav' for m in do_ew)}")
    if "skrypt" in wynik:
        s = wynik["skrypt"]
        print(f"skrypt prowadzącego: {s['stan']} (kod {s['kod']}, {s['czas_s']} s); rysunki: {s['rysunki']}; "
              f"struktura kopii: {s['kopia']['struktura_zgodna']}")
        if s["stan"] != "OK":
            print("\n".join("  | " + x for x in s["ogon"]))
            raise SystemExit("BŁĄD uruchomienia skryptu walidacji – dziennik: " + s["dziennik"])
    print("→ qc/walidacja.json, wyniki/WYNIKI WALIDACJI/")


if __name__ == "__main__":
    main()
