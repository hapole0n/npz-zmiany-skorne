"""Etap 4: zapis decyzji weryfikacji wizualnej kadrów → qc/weryfikacja_kadrow.csv.

  python 04_weryfikacja.py decyzja <arkusz> [poz:KODY ...] [poz=KANDYDAT ...] [poz:? ...] [--nadpisz]
      Domyślnie każdy kafel arkusza = „akceptuj” z kadrem automatycznym.
      poz:KODY     – odrzucenie (jeden lub kilka kodów, np. 7:G, 12:LM);
      poz=K        – akceptacja z innym kandydatem K ∈ {1, 2, 3, 4, T, C};
      poz:?        – odesłanie do ponownej oceny (arkusz R, 03_arkusze.py ponownie);
      poz = numer kafla na arkuszu (1…35 dla P, 1…20 dla D/R).
  python 04_weryfikacja.py stan              – postęp i liczności
  python 04_weryfikacja.py kody              – lista kodów przyczyn

Kody: G granica niejednoznaczna, L linijka, M marker, X tekst/data/naklejka, N żaden kandydat nie jest
poprawny, W włosy, F ciemna ramka/winieta, R rozmycie, S zmiana zbyt mała/słabo widoczna, I inna struktura,
E odblask, P pęcherzyki, K krew/strup. Obowiązuje ostatnia decyzja dla danego obrazu.
"""
import sys
from datetime import datetime

import pandas as pd

import kadrowanie as K
from wspolne import ARKUSZE, KANDYDACI, KODY, QC, czytaj_csv, czytaj_decyzje, zapisz_csv

WER = QC / "weryfikacja_kadrow.csv"
IDX = ARKUSZE / "indeks.csv"
KOL = ["arkusz", "poz", "id_obrazu", "wariant", "klasa_id", "decyzja", "kandydat", "tryb", "box", "kody", "powod",
       "czas"]


def auto():
    a = czytaj_csv(QC / "kadry_auto.csv")
    a["wybor"] = a.wybor.apply(lambda v: "" if pd.isna(v) else str(int(float(v))))
    return a.set_index("id_obrazu")


def decyzja(nazwa, polecenia, nadpisz=False):
    idx = czytaj_csv(IDX)
    ark = idx[idx.arkusz == nazwa].sort_values("poz")
    if ark.empty:
        sys.exit(f"brak arkusza {nazwa} w {IDX}")
    wer = czytaj_decyzje(WER) if WER.exists() else pd.DataFrame(columns=KOL)
    if not nadpisz and nazwa in set(wer.arkusz):
        sys.exit(f"{nazwa}: decyzje już zapisane (użyj --nadpisz, aby dopisać nowe – obowiązuje ostatnia)")
    A = auto()
    odrz, wybor, ponow = {}, {}, set()
    for p in polecenia:
        if "=" in p:
            poz, k = p.split("=")
            k = k.upper()
            if k not in KANDYDACI:
                sys.exit(f"nieznany kandydat {k} (dozwolone: {KANDYDACI})")
            wybor[int(poz)] = k
        elif ":" in p:
            poz, kody = p.split(":")
            if kody == "?":
                ponow.add(int(poz))
            else:
                zle = [c for c in kody.upper() if c not in KODY]
                if zle:
                    sys.exit(f"nieznane kody {zle} (python 04_weryfikacja.py kody)")
                odrz[int(poz)] = kody.upper()
        else:
            sys.exit(f"niezrozumiałe polecenie: {p}")
    poz_ark = set(ark.poz)
    for poz in list(odrz) + list(wybor) + list(ponow):
        if poz not in poz_ark:
            sys.exit(f"{nazwa}: brak pozycji {poz} (1…{max(poz_ark)})")
    if set(odrz) & set(wybor) or set(odrz) & ponow or set(wybor) & ponow:
        sys.exit("ta sama pozycja ma kilka sprzecznych decyzji")
    nowe, bledy = [], []
    teraz = datetime.now().isoformat(timespec="seconds")
    for r in ark.itertuples():
        a = A.loc[r.id_obrazu]
        baza = dict(arkusz=nazwa, poz=r.poz, id_obrazu=r.id_obrazu, wariant=r.wariant, klasa_id=r.klasa_id,
                    czas=teraz)
        if r.poz in odrz:
            nowe.append(dict(baza, decyzja="odrzuć", kandydat="", tryb="", box="", kody=odrz[r.poz],
                             powod="; ".join(KODY[c] for c in odrz[r.poz])))
            continue
        if r.poz in ponow:
            nowe.append(dict(baza, decyzja="?", kandydat="", tryb="", box="", kody="", powod="ponowna ocena"))
            continue
        k = wybor.get(r.poz, a.wybor)
        boxy = K.boxy_kandydatow(a.to_dict())
        if not k or k not in boxy:
            bledy.append(r.poz)
            continue
        tryb = "T" if k in ("T", "C") else K.tryb_kandydata(a.to_dict(), k)
        nowe.append(dict(baza, decyzja="akceptuj", kandydat=k, tryb=tryb, box=",".join(map(str, boxy[k])),
                         kody="", powod=""))
    if bledy:
        sys.exit(f"{nazwa}: pozycje {bledy} nie mają kadru automatycznego / wybrany kandydat nie istnieje – "
                 f"podaj poz=K albo poz:KOD")
    wer = pd.concat([wer, pd.DataFrame(nowe)], ignore_index=True)
    zapisz_csv(wer, WER)
    n_o = sum(1 for x in nowe if x["decyzja"] == "odrzuć")
    n_z = sum(1 for x in nowe if x["decyzja"] == "akceptuj" and x["kandydat"] != A.loc[x["id_obrazu"]].wybor)
    print(f"{nazwa}: zapisano {len(nowe)} decyzji – odrzucone {n_o}, zmiana kandydata {n_z}, ponowna ocena {len(ponow)}")


def stan():
    idx = czytaj_csv(IDX)
    wer = czytaj_decyzje(WER) if WER.exists() else pd.DataFrame(columns=KOL)
    zrobione = set(wer.arkusz)
    ark = idx.drop_duplicates("arkusz")
    brak = sorted(set(ark.arkusz) - zrobione)
    print(f"arkusze: {len(ark)}, z decyzjami: {len(set(ark.arkusz) & zrobione)}, bez decyzji: {len(brak)}")
    if brak:
        print("następne:", ", ".join(brak[:12]), "…" if len(brak) > 12 else "")
    if len(wer):
        ost = wer.drop_duplicates("id_obrazu", keep="last")
        t = ost.pivot_table(index=["wariant", "klasa_id"], columns="decyzja", values="id_obrazu", aggfunc="count",
                            fill_value=0)
        wszystkie = idx.drop_duplicates("id_obrazu").groupby(["wariant", "klasa_id"]).size().rename("obrazy")
        print(pd.concat([wszystkie, t], axis=1).fillna(0).astype(int).to_string())
        zm = ost[(ost.decyzja == "akceptuj")]
        print("akceptacje wg kandydata:", zm.kandydat.value_counts().to_dict(),
              " wg trybu:", zm.tryb.value_counts().to_dict())
        od = ost[ost.decyzja == "odrzuć"]
        if len(od):
            print("odrzucenia wg kodu:", od.kody.str.split("").explode().replace("", pd.NA).dropna()
                  .value_counts().to_dict())


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "decyzja":
        decyzja(sys.argv[2], [a for a in sys.argv[3:] if a != "--nadpisz"], "--nadpisz" in sys.argv)
    elif len(sys.argv) >= 2 and sys.argv[1] == "stan":
        stan()
    elif len(sys.argv) >= 2 and sys.argv[1] == "kody":
        for k, v in KODY.items():
            print(f"{k}  {v}")
    else:
        print(__doc__)
