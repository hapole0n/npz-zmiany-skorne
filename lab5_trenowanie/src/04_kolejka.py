r"""04_kolejka.py – kolejka 36 serii uczenia (6 metod selekcji × 6 klasyfikatorów), po jednej serii naraz.

  python 04_kolejka.py --plan                     # plan i stan serii (nic nie uruchamia)
  python 04_kolejka.py --seria RELIEF LDA         # jedna seria na pierwszym planie (przebieg próbny, faza 2)
  python 04_kolejka.py --start [--tylko LDA KNN] [--metody FISHER ANOVA]   # cała kolejka W TLE (osobny proces)
  python 04_kolejka.py --status                   # krótki stan: gotowe serie, bieżąca seria, k, czas, prognoza
  python 04_kolejka.py --stop                     # kolejka dokończy bieżącą serię i się zatrzyma
  python 04_kolejka.py --przerwij                 # natychmiast przerywa kolejkę i bieżącą serię (seria od nowa)

Seria (M, K) = kopia praca\uczenie\uczenieModeli_<K>.py (w main() aktywny tylko klasyfikator K; odtwarzana z oryginału
przed każdą serią) + dane\DATA_<M>_TRAIN.csv obok skryptu + odpowiedzi menu z konfiguracja.json → skrypt prowadzącego
buduje modele dla k = 2…d → kontrola kompletności (plik UCZENIE z N = 2…d, model .sav dla każdego N) → przeniesienie
wyników do wyniki\WYNIKI UCZENIA MODELI\<NN Metoda>\<K>\. Seria gotowa jest pomijana (wznowienie po przerwie);
niedokończona – zaczyna się od nowa (jej częściowe pliki trafiają do qc\archiwum_<czas>\). Błąd serii → wpis
w qc\kolejka.csv i następna seria; na końcu jedna powtórka serii z błędem.
Stan: qc\kolejka_stan.json (odświeżany co 30 s), dziennik kolejki qc\logi\kolejka.txt, dziennik serii
qc\logi\uczenie_<M>_<K>.txt. Komputer i ekran nie zasną, dopóki działa kolejka.
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import wspolne as W

P = importlib.import_module("01_przygotuj")
LOG_KOLEJKI = W.LOGI / "kolejka.txt"


def loguj(t: str) -> None:
    W.LOGI.mkdir(parents=True, exist_ok=True)
    w = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {t}"
    print(w, flush=True)
    with open(LOG_KOLEJKI, "a", encoding="utf-8") as f:
        f.write(w + "\n")


# ----------------------------------------------------------------------------------------------- stan serii
def pliki_serii(konf: dict, m: str, kl: str, katalog: Path) -> tuple[dict, Path | None]:
    """{k: ścieżka modelu} i ścieżka pliku UCZENIE serii (M, K) w katalogu (rekurencyjnie)."""
    rx = W.wzorzec_regex(konf["wzorzec_modelu"], M=W.kod_m(konf, m), K=W.kod_k(konf, kl))
    uczenie = W.nazwa_uczenia(konf, m, kl).lower()
    modele, ucz = {}, None
    if not Path(katalog).exists():
        return modele, ucz
    for p in Path(katalog).rglob("*"):
        if not p.is_file():
            continue
        mm = rx.match(p.name)
        if mm:
            modele[int(mm.group("k"))] = p
        elif p.name.lower() == uczenie:
            ucz = p
    return modele, ucz


def ocen_serie(konf: dict, m: str, kl: str, katalog: Path, d: int) -> dict:
    modele, ucz = pliki_serii(konf, m, kl, katalog)
    oczek = W.zakres_k(konf, d)
    wynik = dict(modeli=len(modele), uczenie=W.wzgl(ucz) if ucz else None, brak_k=[k for k in oczek
                                                                                 if k not in modele])
    problemy = []
    if ucz is None:
        problemy.append("brak pliku UCZENIE")
    else:
        try:
            df, opis = W.czytaj_uczenie(ucz)
            n = list(df["N"])
            if sorted(n) != oczek:
                problemy.append(f"N w pliku UCZENIE: {n[:3]}…{n[-3:]} (oczekiwano {oczek[0]}…{oczek[-1]})")
            if df["ACC"].isna().any() or (df["ACC"] < 0).any() or (df["ACC"] > 1).any():
                problemy.append("ACC poza [0, 1]")
            wynik["acc_max"] = float(df["ACC"].max())
        except Exception as e:
            problemy.append(f"nieczytelny plik UCZENIE: {e}")
    if wynik["brak_k"]:
        problemy.append(f"brak modeli dla k = {wynik['brak_k'][:5]}{'…' if len(wynik['brak_k']) > 5 else ''}")
    wynik["problemy"] = problemy
    wynik["gotowa"] = not problemy
    return wynik


def plan(konf: dict, tylko=None, metody=None) -> list[tuple[str, str]]:
    kol = list(konf.get("kolejnosc_klasyfikatorow") or W.KOLEJNOSC_DOMYSLNA)
    szac = W.czytaj_json(W.QC / "szacunek_czasu.json")
    if szac and szac.get("kolejnosc"):
        kol = szac["kolejnosc"]
    kol = [k for k in kol if k in W.KLASYFIKATORY] + [k for k in W.KLASYFIKATORY if k not in kol]
    return [(m, k) for k in kol if not tylko or k in tylko for m in W.METODY if not metody or m in metody]


# ----------------------------------------------------------------------------------------------- jedna seria
def przygotuj_katalog(konf: dict, m: str, kl: str, katalog: Path, d_obciete: int | None = None) -> Path:
    """Kopia skryptu K (z oryginału) + plik danych M obok; resztki poprzedniej przerwanej serii → archiwum."""
    katalog.mkdir(parents=True, exist_ok=True)
    skrypt = katalog / W.skrypt_kopii(kl).name
    tekst = P.tekst_kopii(konf, kl)
    _, kod = P.czytaj_zrodlo(W.MATERIALY / konf["skrypt_uczenia"])
    with open(skrypt, "w", encoding=kod, newline="") as f:
        f.write(tekst)
    resztki = [p for p in katalog.rglob("*") if p.is_file() and "__pycache__" not in p.parts
               and not p.name.startswith("uczenieModeli_") and not p.name.upper().startswith("DATA_")]
    if resztki:
        cel = W.archiwizuj(resztki, f"niedokonczone_{katalog.name}")
        loguj(f"  resztki poprzedniego przebiegu ({len(resztki)} plików) → {W.wzgl(cel)}")
    for p in list(katalog.rglob("DATA_*")):
        if p.is_file():
            p.unlink()                                       # kopie wejścia (oryginał w dane\)
    metody_danych = W.METODY if konf.get("kopiuj_wszystkie_dane") else [m]   # gdy skrypt wczytuje wszystkie
    for md in metody_danych:
        for rola, wz, uzyj in (("TRAIN", konf["plik_danych"], True), ("TEST", konf["plik_danych_test"],
                                                                        konf.get("kopiuj_test"))):
            if not uzyj:
                continue
            cel = katalog / wz.format(M=W.kod_m(konf, md))
            cel.parent.mkdir(parents=True, exist_ok=True)
            src = W.DANE / f"DATA_{md}_{rola}.csv"
            if d_obciete is None:
                shutil.copy2(src, cel)
            else:                                            # pomiar czasu: pierwsze d_obciete cech + F
                with open(src, encoding="utf-8-sig", newline="") as f, \
                        open(cel, "w", encoding="utf-8", newline="") as g:
                    for w in csv.reader(f, delimiter=";"):
                        if w:
                            g.write(";".join(w[:d_obciete] + [w[-1]]) + "\n")
    return skrypt


def wykonaj_serie(konf: dict, m: str, kl: str, d: int, stan: dict) -> dict:
    kat = W.PRACA_UCZ
    skrypt = przygotuj_katalog(konf, m, kl, kat)
    stan.update(aktualna=dict(metoda=m, klasyfikator=kl, start=datetime.now().isoformat(timespec="seconds"),
                              k_lacznie=len(W.zakres_k(konf, d))))
    zapisz_stan(stan)
    loguj(f"seria {m} × {kl}: start ({skrypt.name}, odpowiedzi {konf['odpowiedzi_uczenie'][m]})")
    r = W.uruchom_skrypt(skrypt, kat, f"uczenie_{m}_{kl}", odpowiedzi=konf["odpowiedzi_uczenie"][m],
                         limit_h=float(konf.get("limit_serii_h", 12)),
                         wycisz_ostrzezenia=bool(konf.get("wycisz_ostrzezenia", True)), echo=False)
    oc = ocen_serie(konf, m, kl, kat, d)
    wynik = dict(metoda=m, klasyfikator=kl, start=r["start"].isoformat(timespec="seconds"),
                 koniec=datetime.now().isoformat(timespec="seconds"), minuty=round(r["czas_s"] / 60, 2),
                 kod=r["kod"], modeli=oc["modeli"], przerwany=r["przerwany"])
    modele, ucz = pliki_serii(konf, m, kl, kat)
    if oc["gotowa"] and r["kod"] in (0, W.KOD_BRAK_ODPOWIEDZI):
        cel = W.folder_serii(konf, m, kl)
        cel.mkdir(parents=True, exist_ok=True)
        stare = [p for p in cel.iterdir() if p.is_file()]
        if stare:
            W.archiwizuj(stare, f"poprzednie_{m}_{kl}")
        inne = [kat / n for n in r["nowe"] if (kat / n).is_file() and (kat / n) not in modele.values()
                and (kat / n) != ucz and not Path(n).name.upper().startswith("DATA_")
                and not Path(n).name.startswith("uczenieModeli_")]
        for p in list(modele.values()) + [ucz] + inne:
            shutil.move(str(p), str(cel / p.name))
        wynik.update(status="OK", acc_max=oc.get("acc_max"), folder=W.wzgl(cel), inne_pliki=[p.name for p in inne])
        loguj(f"seria {m} × {kl}: OK – {oc['modeli']} modeli, max ACC {oc.get('acc_max'):.4f}, "
              f"{wynik['minuty']:.1f} min → {W.wzgl(cel)}")
    else:
        powod = "; ".join(oc["problemy"]) or f"kod wyjścia {r['kod']}"
        if r["przerwany"]:
            powod = f"przekroczony limit {konf.get('limit_serii_h')} h; " + powod
        czesc = list(modele.values()) + ([ucz] if ucz else [])
        arch = W.archiwizuj(czesc, f"bledna_seria_{m}_{kl}") if czesc else None
        wynik.update(status="BŁĄD", powod=powod, archiwum=W.wzgl(arch) if arch else None)
        loguj(f"seria {m} × {kl}: BŁĄD – {powod} (kod {r['kod']}; dziennik {W.wzgl(r['log'])})")
        for l in W.ogon_dziennika(r["log"], 6):
            loguj("    | " + l)
    zapisz_wiersz(wynik)
    return wynik


def zapisz_wiersz(w: dict) -> None:
    nowy = not W.KOLEJKA_CSV.exists()
    pola = ["metoda", "klasyfikator", "start", "koniec", "minuty", "kod", "modeli", "status", "acc_max", "powod"]
    with open(W.KOLEJKA_CSV, "a", encoding="utf-8", newline="") as f:
        z = csv.DictWriter(f, fieldnames=pola, extrasaction="ignore")
        if nowy:
            z.writeheader()
        z.writerow(w)


# ----------------------------------------------------------------------------------------------- stan kolejki
_blok_stanu = threading.Lock()


def zapisz_stan(stan: dict) -> None:
    with _blok_stanu:
        stan["odswiezono"] = datetime.now().isoformat(timespec="seconds")
        akt = stan.get("aktualna")
        if akt and stan.get("konf"):
            modele, _ = pliki_serii(stan["konf"], akt["metoda"], akt["klasyfikator"], W.PRACA_UCZ)
            akt["k_gotowe"] = len(modele)
        W.zapisz_json(W.STAN_KOLEJKI, {k: v for k, v in stan.items() if k != "konf"})


def puls(stan: dict, koniec: threading.Event) -> None:
    while not koniec.wait(30):
        try:
            zapisz_stan(stan)
        except Exception:
            pass


def wykonaj_kolejke(a, konf: dict) -> None:
    d = W.liczba_cech(W.METODY[0])
    oryg = W.MATERIALY / konf["skrypt_uczenia"]
    if konf.get("sha256_skryptu_uczenia") and W.sha256(oryg) != konf["sha256_skryptu_uczenia"]:
        raise SystemExit("STOP: uczenieModeli.py różni się od wersji z konfiguracji (sha256) – 01_przygotuj.py "
                         "--nadpisz-konfiguracje i ponowna faza 2.")
    serie = plan(konf, a.tylko, a.metody)
    if W.STOP_KOLEJKI.exists():
        W.STOP_KOLEJKI.unlink()
    stan = dict(pid=os.getpid(), start=datetime.now().isoformat(timespec="seconds"), stan="działa",
                serie=len(serie), gotowe=0, bledy=[], aktualna=None, konf=konf)
    koniec = threading.Event()
    threading.Thread(target=puls, args=(stan, koniec), daemon=True).start()
    W.nie_usypiaj(True)
    loguj(f"KOLEJKA start: {len(serie)} serii, d = {d} cech, PID {os.getpid()}")
    wyniki = []
    try:
        for przebieg in (1, 2):
            do_zrobienia = [(m, k) for m, k in serie if not ocen_serie(konf, m, k, W.folder_serii(konf, m, k),
                                                                        d)["gotowa"]]
            stan["gotowe"] = len(serie) - len(do_zrobienia)
            if przebieg == 2:
                if not do_zrobienia or a.bez_powtorzen:
                    break
                loguj(f"powtórka serii z błędem: {do_zrobienia}")
            for m, k in do_zrobienia:
                if W.STOP_KOLEJKI.exists():
                    loguj("STOP – zatrzymanie na żądanie (plik qc/STOP_KOLEJKI)")
                    stan["stan"] = "zatrzymana"
                    return
                w = wykonaj_serie(konf, m, k, d, stan)
                wyniki.append(w)
                if w["status"] == "OK":
                    stan["gotowe"] += 1
                else:
                    stan["bledy"].append(f"{m}×{k}: {w.get('powod', '')[:150]}")
                stan["aktualna"] = None
                zapisz_stan(stan)
        brak = [(m, k) for m, k in serie if not ocen_serie(konf, m, k, W.folder_serii(konf, m, k), d)["gotowa"]]
        stan["stan"] = "zakończona" if not brak else "zakończona z błędami"
        loguj(f"KOLEJKA koniec: gotowe {len(serie) - len(brak)}/{len(serie)}"
              + (f"; bez wyniku: {brak}" if brak else ""))
    finally:
        koniec.set()
        stan["aktualna"] = None
        stan["koniec"] = datetime.now().isoformat(timespec="seconds")
        if stan["stan"] == "działa":
            stan["stan"] = "przerwana"
        zapisz_stan(stan)
        W.nie_usypiaj(False)


# ----------------------------------------------------------------------------------------------- start / status / stop
def start_w_tle(a) -> None:
    st = W.czytaj_json(W.STAN_KOLEJKI, {})
    if st.get("stan") == "działa" and W.proces_zyje(st.get("pid")):
        raise SystemExit(f"Kolejka już działa (PID {st['pid']}) – python 04_kolejka.py --status")
    W.wczytaj_konfiguracje(wymagaj_zatwierdzenia=True)
    cmd = [sys.executable, "-u", str(W.SRC / "04_kolejka.py"), "--wykonaj"]
    if a.tylko:
        cmd += ["--tylko", *a.tylko]
    if a.metody:
        cmd += ["--metody", *a.metody]
    if a.bez_powtorzen:
        cmd.append("--bez-powtorzen")
    W.LOGI.mkdir(parents=True, exist_ok=True)
    konsola = open(W.LOGI / "kolejka_konsola.txt", "a", encoding="utf-8")
    kw = dict(cwd=str(W.SRC), stdin=subprocess.DEVNULL, stdout=konsola, stderr=subprocess.STDOUT, close_fds=True)
    sposob = None
    if os.name == "nt":
        # CREATE_NO_WINDOW (ukryta własna konsola – brak okna, które można przypadkiem zamknąć; procesy potomne
        # dziedziczą ją) | CREATE_NEW_PROCESS_GROUP | próba CREATE_BREAKAWAY_FROM_JOB (wyjście z obiektu zadania)
        for flagi, opis in ((0x08000000 | 0x00000200 | 0x01000000, "NO_WINDOW + BREAKAWAY_FROM_JOB"),
                            (0x08000000 | 0x00000200, "NO_WINDOW")):
            try:
                p = subprocess.Popen(cmd, creationflags=flagi, **kw)
                sposob = opis
                break
            except OSError:
                continue
        if sposob is None:
            raise SystemExit("Nie udało się uruchomić procesu w tle – użyj polecenia z ZADANIE_LAB5.md p. 7.4.")
    else:
        p = subprocess.Popen(cmd, start_new_session=True, **kw)
        sposob = "nowa sesja (setsid)"
    print(f"Kolejka uruchomiona w tle: PID {p.pid} ({sposob}); dziennik {W.wzgl(LOG_KOLEJKI)}")
    for _ in range(20):
        time.sleep(1)
        st = W.czytaj_json(W.STAN_KOLEJKI, {})
        if st.get("pid") and st.get("stan") == "działa":
            break
        if p.poll() is not None:
            break
    if p.poll() is not None and p.returncode != 0:
        print("".join(W.ogon_dziennika(W.LOGI / "kolejka_konsola.txt", 20)))
        raise SystemExit(f"Proces kolejki zakończył się od razu (kod {p.returncode}) – patrz qc/logi/kolejka_konsola.txt")
    status()


def status() -> None:
    konf = W.wczytaj_konfiguracje()
    st = W.czytaj_json(W.STAN_KOLEJKI, {})
    d = W.liczba_cech(W.METODY[0])
    serie = plan(konf)
    gotowe = [(m, k) for m, k in serie if ocen_serie(konf, m, k, W.folder_serii(konf, m, k), d)["gotowa"]]
    zyje = W.proces_zyje(st.get("pid"))
    wiek = None
    if st.get("odswiezono"):
        wiek = (datetime.now() - datetime.fromisoformat(st["odswiezono"])).total_seconds()
    opis = st.get("stan", "nie uruchamiano")
    if opis == "działa" and not zyje:
        opis = "PROCES NIE ŻYJE (uśpienie/restart?) – uruchom ponownie: python 04_kolejka.py --start"
    print(f"kolejka: {opis}; PID {st.get('pid')} {'żyje' if zyje else '–'}; puls {wiek:.0f} s temu"
          if wiek is not None else f"kolejka: {opis}")
    print(f"gotowe serie: {len(gotowe)}/36" + (f"; błędy: {st.get('bledy')}" if st.get("bledy") else ""))
    akt = st.get("aktualna")
    if akt and zyje:
        t = (datetime.now() - datetime.fromisoformat(akt["start"])).total_seconds() / 60
        print(f"bieżąca: {akt['metoda']} × {akt['klasyfikator']} – k gotowe {akt.get('k_gotowe', '?')}/"
              f"{akt.get('k_lacznie')}, {t:.0f} min")
    szac = W.czytaj_json(W.QC / "szacunek_czasu.json")
    if szac and szac.get("seria_h"):
        reszta = [(m, k) for m, k in serie if (m, k) not in gotowe]
        prog = sum(szac["seria_h"].get(k, 0) for _, k in reszta)
        wsp = 1.0
        if W.KOLEJKA_CSV.exists():
            import pandas as pd
            kc = pd.read_csv(W.KOLEJKA_CSV)
            kc = kc[kc["status"] == "OK"]
            if len(kc):
                fakt = kc["minuty"].sum() / 60
                plan_h = sum(szac["seria_h"].get(k, 0) for k in kc["klasyfikator"])
                if plan_h > 0.05:
                    wsp = fakt / plan_h
        print(f"pozostało wg prognozy: ~{prog * wsp:.1f} h (prognoza × {wsp:.2f} wg dotychczasowych serii)")
    if LOG_KOLEJKI.exists():
        print("ostatnie wpisy:")
        for l in W.ogon_dziennika(LOG_KOLEJKI, 3):
            print("  " + l[:200])


def pokaz_plan(a) -> None:
    konf = W.wczytaj_konfiguracje()
    d = W.liczba_cech(W.METODY[0])
    szac = (W.czytaj_json(W.QC / "szacunek_czasu.json") or {}).get("seria_h", {})
    suma = 0.0
    for i, (m, k) in enumerate(plan(konf, a.tylko, a.metody), 1):
        oc = ocen_serie(konf, m, k, W.folder_serii(konf, m, k), d)
        h = szac.get(k)
        if not oc["gotowa"] and h:
            suma += h
        print(f"{i:2d}. {m:7s} × {k:4s} {'GOTOWA' if oc['gotowa'] else 'do zrobienia'}"
              + (f" (prognoza {h:.2f} h)" if h and not oc["gotowa"] else "")
              + (f"  [{'; '.join(oc['problemy'])}]" if oc["modeli"] and not oc["gotowa"] else ""))
    if szac:
        print(f"łącznie do zrobienia wg prognozy: ~{suma:.1f} h")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", action="store_true")
    g.add_argument("--seria", nargs=2, metavar=("METODA", "KLASYFIKATOR"))
    g.add_argument("--start", action="store_true")
    g.add_argument("--wykonaj", action="store_true", help="(wewnętrzne) kolejka na pierwszym planie")
    g.add_argument("--status", action="store_true")
    g.add_argument("--stop", action="store_true")
    g.add_argument("--przerwij", action="store_true")
    ap.add_argument("--tylko", nargs="+", choices=W.KLASYFIKATORY)
    ap.add_argument("--metody", nargs="+", choices=W.METODY)
    ap.add_argument("--bez-powtorzen", action="store_true")
    ap.add_argument("--wymus", action="store_true", help="--seria: także gdy seria jest gotowa (stare → archiwum)")
    a = ap.parse_args()
    if a.plan:
        return pokaz_plan(a)
    if a.status:
        return status()
    if a.stop:
        W.STOP_KOLEJKI.parent.mkdir(parents=True, exist_ok=True)
        W.STOP_KOLEJKI.write_text(datetime.now().isoformat(), encoding="utf-8")
        print("Zapisano qc/STOP_KOLEJKI – kolejka zatrzyma się po bieżącej serii.")
        return
    if a.przerwij:
        st = W.czytaj_json(W.STAN_KOLEJKI, {})
        pid = st.get("pid")
        if not W.proces_zyje(pid):
            print("Kolejka nie działa.")
            return
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        st.update(stan="przerwana", aktualna=None)
        W.zapisz_json(W.STAN_KOLEJKI, st)
        loguj(f"PRZERWANO kolejkę (PID {pid}) – bieżąca seria zacznie się od nowa przy następnym --start")
        return
    if a.start:
        return start_w_tle(a)
    if a.seria:
        st = W.czytaj_json(W.STAN_KOLEJKI, {})
        if st.get("stan") == "działa" and W.proces_zyje(st.get("pid")):
            raise SystemExit(f"Kolejka działa w tle (PID {st['pid']}) – nie uruchamiaj równolegle serii "
                             f"(--stop albo poczekaj na koniec).")
        m, k = a.seria[0].upper(), a.seria[1].upper()
        if m not in W.METODY or k not in W.KLASYFIKATORY:
            raise SystemExit(f"Nieznana seria {m} × {k}")
        konf = W.wczytaj_konfiguracje()
        d = W.liczba_cech(m)
        oc = ocen_serie(konf, m, k, W.folder_serii(konf, m, k), d)
        if oc["gotowa"] and not a.wymus:
            print(f"Seria {m} × {k} już gotowa ({W.wzgl(W.folder_serii(konf, m, k))}) – --wymus, aby powtórzyć.")
            return
        stan = dict(pid=os.getpid(), stan="seria pojedyncza", konf=konf)
        W.nie_usypiaj(True)
        try:
            w = wykonaj_serie(konf, m, k, d, stan)
        finally:
            W.nie_usypiaj(False)
        print(json.dumps({x: y for x, y in w.items() if x != "inne_pliki"}, ensure_ascii=False))
        if w["status"] != "OK":
            raise SystemExit(1)
        return
    if a.wykonaj:
        konf = W.wczytaj_konfiguracje(wymagaj_zatwierdzenia=True)
        return wykonaj_kolejke(a, konf)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:                                    # np. „| Select-Object -First 3” – wyjście ucięte
        pass
