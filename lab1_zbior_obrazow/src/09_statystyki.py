"""Etap 9: statystyki i rysunki do sprawozdania (sprawozdanie/rysunki/, sprawozdanie/dane.json).

Wszystkie liczby w sprawozdaniu pochodzą z tego skryptu (dane.json) lub z plików metadane.csv.
"""
import json

import cv2
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from wspolne import CACHE, KLASA_PO_ID, KLASY_A, QC, ROOT, SEED, SUROWE, ZBIORY

matplotlib.use("Agg")
plt.rcParams.update({
    "font.family": "Times New Roman", "font.size": 10, "axes.titleweight": "bold", "axes.titlesize": 11,
    "axes.edgecolor": "black", "axes.linewidth": 0.6, "figure.facecolor": "white", "savefig.dpi": 300,
    "axes.spines.top": True, "axes.spines.right": True,
})
TOL = ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"]
RYS = ROOT / "sprawozdanie" / "rysunki"
KOLEJNOSC = [0, 1, 3, 4, 5, 2]  # id robocze w kolejności prezentacji (lentigo na końcu)
KROTKO = {0: "Znamię", 1: "Brodawka łoj.", 2: "Lentigo", 3: "Czerniak", 4: "SCC", 5: "BCC"}


def zapisz(fig, nazwa):
    fig.savefig(RYS / nazwa, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def zrodlo_akceptacji(r):
    """Krok rundy 2, któremu zawdzięczamy akceptację pliku (ZADANIE_2 p. 4)."""
    if r.r1_akc_A == 1:
        return "runda1"
    if r.przyciecie == 1:
        return "przyciecie"
    if r.r1_dec == "odrzuć" and r.r1_powod in ("zmiana słabo widoczna", "owłosienie"):
        return "rewizja"
    if r.qc_ok_r1 == 0 and r.qc_ok_r2 == 1:
        return "progi"
    return "doszukanie"


def lejek(dane):
    lm = pd.read_csv(QC / "lejek_metadane.csv")
    mA = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    mA["r1_powod"] = mA.r1_powod.fillna("")
    oryg = mA[mA.przyciecie == 0]
    wyb = pd.read_csv(QC / "wybor_A.csv", low_memory=False)
    v1 = pd.read_csv(ROOT / "archiwum_v1_N220" / "qc" / "wybor_A.csv", low_memory=False)
    wiersze, przyrost = [], []
    for k in KOLEJNOSC:
        l = lm[(lm.wariant == "A") & (lm.klasa_id == k)].set_index("etap").zmiany
        dk = mA[(mA.klasa_id == k) & (mA.w_B == 0)]
        ok1 = oryg[(oryg.klasa_id == k) & (oryg.qc_ok_r1 == 1) & (oryg.w_B == 0)]
        ok2 = oryg[(oryg.klasa_id == k) & (oryg.qc_ok_r2 == 1) & (oryg.w_B == 0)]
        ocen = dk[dk.dec_runda == 2]
        akc = dk[dk.r2_akc == 1]
        final = int((wyb.klasa_id == k).sum())
        wiersze.append(dict(
            klasa_id=k, klasa=KLASA_PO_ID[k]["pl"],
            isic=int(l["wszystkie (ISIC)"]), metadane=int(l["min(pixels_x, pixels_y) ≥ 450"]),
            limit_pacjenta=int(l[l.index.str.startswith("≤")].iloc[0]),
            pobrane=int(oryg[oryg.klasa_id == k].zmiana.nunique()),
            auto_qc=int(ok1.zmiana.nunique()), auto_qc_r2=int(ok2.zmiana.nunique()),
            ocenione=int(ocen.zmiana.nunique()), zaakceptowane=int(akc.zmiana.nunique()),
            odrzucone_wiz=int(ocen.zmiana.nunique() - akc.zmiana.nunique()), finalnie=final))
        # przyrost akceptacji wg kroków (jedna zmiana liczona raz – najlepszy zaakceptowany plik, oryginał przed przycięciem)
        a = akc.sort_values(["przyciecie", "score"], ascending=[True, False]).drop_duplicates("zmiana")
        zr = a.apply(zrodlo_akceptacji, axis=1).value_counts()
        r1_akc = dk[(dk.r1_akc_A == 1) & (dk.dec_runda == 2)]
        przyrost.append(dict(
            klasa_id=k, klasa=KLASA_PO_ID[k]["pl"], runda1_N=int((v1.klasa_id == k).sum()),
            runda1_akc=int(r1_akc.zmiana.nunique()),
            audyt_minus=int(r1_akc[r1_akc.r2_odrz == 1].zmiana.nunique()),
            **{c: int(zr.get(c, 0)) for c in ("runda1", "doszukanie", "rewizja", "progi", "przyciecie")},
            akceptacje=int(len(a)), N=final, przyciecia_final=int(wyb[wyb.klasa_id == k].przyciecie.sum())))
    t = pd.DataFrame(wiersze)
    dane["lejek_A"] = t.to_dict("records")
    dane["przyrost_A"] = przyrost
    # przyczyny automatycznego odrzucenia przy progach rundy 2 (najlepszy oryginał każdej pobranej zmiany)
    kol = [c for c in mA.columns if c.startswith("qc_") and c not in
           ("qc_ok", "qc_odrzucenie", "qc_ok_r1", "qc_ok_r2", "qc_odrzucenie_r2")]
    naj = oryg.sort_values("score", ascending=False).drop_duplicates("zmiana")
    naj = naj[naj.qc_ok_r2 == 0]
    dane["auto_qc_odrzucone_zmiany"] = {KROTKO[k]: int((naj.klasa_id == k).sum()) for k in KOLEJNOSC}

    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    etapy = [("metadane", "po filtrach metadanych"), ("pobrane", "pobrane (próbka)"),
             ("auto_qc_r2", "po automatycznej QC (runda 2)"), ("ocenione", "ocenione wizualnie"),
             ("zaakceptowane", "zaakceptowane wizualnie"), ("finalnie", "w zbiorze końcowym")]
    x = np.arange(len(t))
    sz = 0.13
    for i, (c, et) in enumerate(etapy):
        ax.bar(x + (i - 2.5) * sz, t[c], sz, label=et, color=TOL[i], edgecolor="black", linewidth=0.3)
    ax.set_yscale("log")
    ax.set_xticks(x, [KROTKO[k] for k in t.klasa_id])
    ax.set_ylabel("liczba zmian (skala log.)")
    ax.set_title("Lejek selekcji – wariant A")
    ax.legend(fontsize=7.5, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False)
    ax.grid(axis="y", lw=0.3, alpha=0.5)
    zapisz(fig, "lejek_A.png")


def odrzucenia_wizualne(dane):
    """A: ostatnie decyzje rundy 2 (wspólna rubryka); B: decyzje rundy 1 (wariant zamrożony)."""
    wer = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    wer["powod1"] = wer.powod.fillna("").str.split(";").str[0].str.strip()
    wer.loc[wer.powod.fillna("").str.startswith("rewizja"), "powod1"] = ""
    ost = wer.drop_duplicates(["plik", "wariant"], keep="last")
    zb = {"A": ost[(ost.wariant == "A") & (ost.runda == 2)], "B1": ost[ost.wariant == "B1"], "B2": ost[ost.wariant == "B2"]}
    dane["wizualna"] = {w: dict(ocenione=len(d), odrzucone=int((d.decyzja == "odrzuć").sum()),
                                przyczyny=d[d.decyzja == "odrzuć"].powod1.value_counts().to_dict())
                        for w, d in zb.items()}
    dane["wizualna_rewizja_B2"] = int(wer.powod.fillna("").str.startswith("rewizja").sum())
    dane["wizualna_A_r2_decyzje"] = int(((wer.wariant == "A") & (wer.runda == 2)).sum())


def ramka(dane):
    """Udział czarnej ramki wśród wszystkich pobranych kandydatów (dermoskopia) wg klasy i źródła."""
    m = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    m = m[m.przyciecie != 1]
    b2 = pd.read_csv(QC / "metryki_B2.csv", low_memory=False)
    pk = m.groupby("klasa_id").ramka.mean()
    dane["ramka_klasa"] = {KROTKO[k]: round(float(pk[k]), 3) for k in KOLEJNOSC}
    dane["ramka_klinika"] = round(float(b2.ramka.mean()), 3)
    dane["ramka_n"] = int(len(m))
    m["zrodlo"] = m.attribution.replace({"Department of Dermatology, Hospital Clínic de Barcelona": "Hospital Clínic de Barcelona"})
    top = m.zrodlo.value_counts().head(6).index
    ps = m[m.zrodlo.isin(top)].groupby("zrodlo").ramka.agg(["mean", "size"]).sort_values("mean")
    dane["ramka_zrodlo"] = {z: dict(udzial=round(float(r["mean"]), 3), n=int(r["size"])) for z, r in ps.iterrows()}
    zl = m.klasa_id.isin([3, 4, 5])
    dane["ramka_lagodne_zlosliwe"] = dict(lagodne=round(float(m[~zl].ramka.mean()), 3), zlosliwe=round(float(m[zl].ramka.mean()), 3))

    fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.8), gridspec_kw=dict(width_ratios=[1, 1.25]))
    kol = [TOL[2] if k in (0, 1, 2) else TOL[1] for k in KOLEJNOSC]
    axs[0].bar([KROTKO[k] for k in KOLEJNOSC], [pk[k] * 100 for k in KOLEJNOSC], color=kol, edgecolor="black", lw=0.3)
    axs[0].axhline(dane["ramka_klinika"] * 100, color="black", lw=0.6, ls="--")
    axs[0].set_ylabel("obrazy z ramką [%]")
    axs[0].set_title("Wg klasy (dermoskopia)")
    axs[0].tick_params(axis="x", rotation=30, labelsize=8)
    nazwy = [z if len(z) < 28 else z[:26] + "…" for z in ps.index]
    axs[1].barh(nazwy, ps["mean"] * 100, color=TOL[0], edgecolor="black", lw=0.3)
    axs[1].set_xlabel("obrazy z ramką [%]")
    axs[1].set_title("Wg źródła (6 największych)")
    axs[1].tick_params(axis="y", labelsize=7.5)
    for a in axs:
        a.grid(axis="both", lw=0.3, alpha=0.4)
    fig.tight_layout()
    zapisz(fig, "ramka.png")


def kadr_na_zmiane(sciezka, bok=300):
    """Kwadratowy kadr wycentrowany na zmianie (tylko do rysunku)."""
    import importlib
    m = importlib.import_module("05_metryki")
    with Image.open(sciezka) as im:
        im = im.convert("RGB")
    rgb = np.asarray(im)
    s = 512 / max(im.size)
    mal = cv2.resize(rgb, (round(im.size[0] * s), round(im.size[1] * s)), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(mal, cv2.COLOR_RGB2GRAY)
    maska, _ = m.segmentuj(mal, np.ones_like(g, bool))
    if maska.sum() > 50:
        ys, xs = np.nonzero(maska)
        cx, cy = xs.mean() / s, ys.mean() / s
        r = max(np.ptp(xs), np.ptp(ys)) / s * 0.75
    else:
        cx, cy, r = im.size[0] / 2, im.size[1] / 2, min(im.size) / 2
    r = int(np.clip(r, min(im.size) * 0.3, min(im.size) / 2))
    cx = int(np.clip(cx, r, im.size[0] - r))
    cy = int(np.clip(cy, r, im.size[1] - r))
    return im.crop((cx - r, cy - r, cx + r, cy + r)).resize((bok, bok), Image.LANCZOS)


def siatka_klas(dane):
    """Rysunek w układzie zdjęcia prowadzącego: nazwa klasy po lewej, 5 przykładów po prawej."""
    meta = pd.read_csv(ZBIORY / "A_wariant_glowny" / "metadane.csv")
    ml = pd.read_csv(ZBIORY / "A_uzupelnienie_lentigo" / "metadane.csv")
    wiersze = [(kid, meta[meta.klasa_pl == KLASA_PO_ID[kid]["pl"]], "A_wariant_glowny") for kid in KLASY_A]
    wiersze.append((2, ml, "A_uzupelnienie_lentigo"))
    rng = np.random.default_rng(SEED)
    fig = plt.figure(figsize=(7.4, 1.32 * len(wiersze)))
    gs = fig.add_gridspec(len(wiersze), 6, width_ratios=[1.45, 1, 1, 1, 1, 1], wspace=0.04, hspace=0.08)
    for i, (kid, d, kat) in enumerate(wiersze):
        k = KLASA_PO_ID[kid]
        ax = fig.add_subplot(gs[i, 0])
        ax.axis("off")
        kol = "#1B7F2A" if k["typ"] == "łagodna" else "#C62828"
        etyk = f"Klasa {k['id_k']}" if k["id_k"] is not None else "Uzupełnienie"
        nazwa = k["pl"] if len(k["pl"]) < 20 else k["pl"].replace(" ", "\n", 1)
        en = k["en"].split(" (")[0]
        ax.text(0.0, 0.70, nazwa, color=kol, fontsize=9, fontweight="bold", va="center", linespacing=1.0)
        ax.text(0.0, 0.40, f"({en})", color=kol, fontsize=7.8, style="italic", va="center")
        ax.text(0.0, 0.17, etyk, color="#1F4E9A", fontsize=9, fontweight="bold", va="center")
        przyk = d.iloc[rng.choice(len(d), 5, replace=False)]
        for j, r in enumerate(przyk.itertuples()):
            a = fig.add_subplot(gs[i, j + 1])
            a.imshow(kadr_na_zmiane(ZBIORY / kat / r.plik))
            a.set_xticks([])
            a.set_yticks([])
            for sp in a.spines.values():
                sp.set_linewidth(0.4)
        dane.setdefault("przyklady_siatka", {})[k["pl"]] = list(przyk.isic_id)
    zapisz(fig, "przyklady_klas.png")


def artefakty(dane):
    """Przykłady: pełna klatka / czarna ramka / zdjęcie kliniczne / owłosienie / znaczniki."""
    wer = pd.read_csv(QC / "weryfikacja_wizualna.csv")
    m = pd.read_csv(QC / "metryki_A.csv", low_memory=False)
    meta = pd.read_csv(ZBIORY / "A_wariant_glowny" / "metadane.csv")
    b2 = pd.read_csv(ZBIORY / "B_dermatoskop_vs_klinika" / "metadane.csv")
    wybor = [
        ("pełna klatka\n(wariant A)", meta[meta.klasa_pl == "Czerniak złośliwy"].sort_values("score").isic_id.iloc[-1]),
        ("czarna ramka\npola widzenia", m[(m.ramka == 1) & (m.klasa_id == 3)].sort_values("ostrosc").isic_id.iloc[-1]),
        ("zdjęcie kliniczne\n(bez dermatoskopu)", b2[b2.wariant == "B2"].sort_values("score").isic_id.iloc[-1]),
        ("owłosienie\nzasłaniające zmianę", wer[(wer.wariant == "A") & (wer.powod == "owłosienie")].isic_id.iloc[3]),
        ("znaczniki\nchirurgiczne", wer[(wer.wariant == "A") & (wer.powod == "znaczniki/marker")].isic_id.iloc[5]),
        ("linijka /\npodziałka", wer[(wer.wariant == "A") & (wer.powod == "linijka")].isic_id.iloc[2]),
    ]
    fig, axs = plt.subplots(1, 6, figsize=(7.6, 1.75))
    for a, (opis, i) in zip(axs, wybor):
        with Image.open(CACHE / f"{i}.jpg") as im:
            im = im.convert("RGB")
            s = min(im.size)
            l, g = (im.size[0] - s) // 2, (im.size[1] - s) // 2
            a.imshow(im.crop((l, g, l + s, g + s)).resize((300, 300)))
        a.set_title(opis, fontsize=7.5, fontweight="normal")
        a.set_xlabel(i, fontsize=6.5)
        a.set_xticks([])
        a.set_yticks([])
    fig.tight_layout(w_pad=0.4)
    dane["artefakty_przyklady"] = [i for _, i in wybor]
    zapisz(fig, "artefakty.png")


def pary_b(dane):
    pary = pd.read_csv(ZBIORY / "B_dermatoskop_vs_klinika" / "pary.csv")
    rng = np.random.default_rng(SEED + 1)
    fig, axs = plt.subplots(2, 5, figsize=(7.4, 3.2))
    for j, kid in enumerate(KLASY_A):
        k = KLASA_PO_ID[kid]
        r = pary[pary.klasa_pl == k["pl"]].iloc[int(rng.integers(0, 100))]
        for i, (kat, col) in enumerate((("B1_z_dermatoskopem", "isic_id_B1"), ("B2_bez_dermatoskopu", "isic_id_B2"))):
            im = kadr_na_zmiane(ZBIORY / "B_dermatoskop_vs_klinika" / kat / k["folder"] / f"{r[col]}.jpg")
            axs[i, j].imshow(im)
            axs[i, j].set_xticks([])
            axs[i, j].set_yticks([])
        axs[0, j].set_title(KROTKO[kid], fontsize=9)
        dane.setdefault("pary_przyklady", []).append(r.lesion_id)
    axs[0, 0].set_ylabel("B1: dermatoskop", fontsize=8.5)
    axs[1, 0].set_ylabel("B2: bez dermatoskopu", fontsize=8.5)
    fig.tight_layout(h_pad=0.3, w_pad=0.3)
    zapisz(fig, "pary_B.png")


def statystyki_klas(dane):
    meta = pd.read_csv(ZBIORY / "A_wariant_glowny" / "metadane.csv")
    ml = pd.read_csv(ZBIORY / "A_uzupelnienie_lentigo" / "metadane.csv")
    mb = pd.read_csv(ZBIORY / "B_dermatoskop_vs_klinika" / "metadane.csv")
    wsz = pd.concat([meta, ml])
    st = []
    for kpl, d in wsz.groupby("klasa_pl", sort=False):
        st.append(dict(
            klasa=kpl, n=len(d), histo=round(float((d.diagnosis_confirm_type == "histopathology").mean()), 3),
            zrodla=int(d.attribution.nunique()), top_zrodlo=d.attribution.value_counts().index[0],
            top_udzial=round(float(d.attribution.value_counts(normalize=True).iloc[0]), 3),
            wiek_med=float(d.age_approx.median()), wiek_q1=float(d.age_approx.quantile(.25)), wiek_q3=float(d.age_approx.quantile(.75)),
            kobiety=round(float((d.sex == "female").mean()), 3), mezczyzni=round(float((d.sex == "male").mean()), 3),
            rozdz_med=f"{int(d.pixels_x.median())}×{int(d.pixels_y.median())}",
            min_bok_med=int(d[["pixels_x", "pixels_y"]].min(axis=1).median()),
            in_situ=round(float(d.diagnosis_3.str.contains("in situ").mean()), 3),
            cc_by_nc=round(float((d.copyright_license == "CC-BY-NC").mean()), 3)))
    dane["statystyki_A"] = st
    dane["czerniak_podtypy"] = meta[meta.klasa_pl == "Czerniak złośliwy"].diagnosis_3.value_counts().to_dict()
    dane["scc_podtypy"] = meta[meta.klasa_pl == "Rak kolczystokomórkowy"].diagnosis_3.value_counts().to_dict()
    dane["nevus_podtypy"] = meta[meta.klasa_pl == "Znamię barwnikowe"].diagnosis_4.fillna("brak").value_counts().to_dict()
    dane["sk_potwierdzenie"] = meta[meta.klasa_pl == "Brodawka łojotokowa"].diagnosis_confirm_type.value_counts().to_dict()
    dane["lentigo_podtypy"] = ml.diagnosis_3.value_counts().to_dict()
    dane["lentigo_potwierdzenie"] = ml.diagnosis_confirm_type.value_counts().to_dict()
    dane["A_zrodla"] = meta.attribution.value_counts().head(8).to_dict()
    dane["A_licencje"] = meta.copyright_license.value_counts().to_dict()
    dane["B_licencje"] = mb.copyright_license.value_counts().to_dict()
    dane["B_zrodla"] = mb.attribution.value_counts().to_dict()
    dane["B2_rozdz_med"] = f"{int(mb[mb.wariant == 'B2'].pixels_x.median())}×{int(mb[mb.wariant == 'B2'].pixels_y.median())}"
    dane["B1_rozdz_med"] = f"{int(mb[mb.wariant == 'B1'].pixels_x.median())}×{int(mb[mb.wariant == 'B1'].pixels_y.median())}"
    dane["B_wiek_med"] = float(mb[mb.wariant == "B1"].age_approx.median())
    dane["A_rozmiar_MB"] = round(sum(p.stat().st_size for p in (ZBIORY / "A_wariant_glowny").rglob("*.jpg")) / 1e6, 1)
    dane["B_rozmiar_MB"] = round(sum(p.stat().st_size for p in (ZBIORY / "B_dermatoskop_vs_klinika").rglob("*.jpg")) / 1e6, 1)

    # wykresy: wiek wg klasy (boxplot) + lokalizacja anatomiczna
    kol_klas = [KROTKO[k] for k in [0, 1, 3, 4, 5]]
    fig, axs = plt.subplots(1, 2, figsize=(7.4, 2.9), gridspec_kw=dict(width_ratios=[1, 1.3]))
    wiek = [meta[meta.klasa_pl == KLASA_PO_ID[k]["pl"]].age_approx.dropna() for k in [0, 1, 3, 4, 5]]
    bp = axs[0].boxplot(wiek, patch_artist=True, widths=0.55, medianprops=dict(color="black"))
    for p, c in zip(bp["boxes"], [TOL[2], TOL[2], TOL[1], TOL[1], TOL[1]]):
        p.set_facecolor(c)
        p.set_alpha(0.85)
    axs[0].set_xticks(range(1, 6), kol_klas, rotation=25, fontsize=8)
    axs[0].set_ylabel("wiek (przybliżony) [lata]")
    axs[0].set_title("Wiek pacjentów")
    lok = meta.assign(lok=meta.anatom_site_1.fillna("brak danych"))
    tab = pd.crosstab(lok.klasa_pl, lok.lok, normalize="index")
    tab = tab.loc[[KLASA_PO_ID[k]["pl"] for k in [0, 1, 3, 4, 5]]]
    PL = {"Head and neck": "głowa i szyja", "Trunk": "tułów", "Upper extremity": "kończyna górna",
          "Lower extremity": "kończyna dolna", "brak danych": "brak danych"}
    kols = [c for c in ["Head and neck", "Trunk", "Upper extremity", "Lower extremity", "brak danych"] if c in tab.columns]
    reszta = [c for c in tab.columns if c not in kols]
    if reszta:
        tab["inne"] = tab[reszta].sum(axis=1)
        kols.append("inne")
    dol = np.zeros(len(tab))
    for i, c in enumerate(kols):
        axs[1].barh(kol_klas, tab[c] * 100, left=dol, color=TOL[[0, 3, 4, 5, 6, 2][i]], edgecolor="black", lw=0.3, label=PL.get(c, c))
        dol += tab[c].values * 100
    axs[1].invert_yaxis()
    axs[1].set_xlabel("udział [%]")
    axs[1].set_title("Lokalizacja anatomiczna")
    axs[1].legend(fontsize=7, loc="upper center", bbox_to_anchor=(0.45, -0.27), ncol=3, frameon=False)
    fig.tight_layout()
    zapisz(fig, "rozklady.png")
    dane["lokalizacja"] = {k: {PL.get(c, c): round(float(v), 3) for c, v in r.items() if c in kols} for k, r in tab.iterrows()}


def main():
    RYS.mkdir(parents=True, exist_ok=True)
    dane = dict(dostepnosc=pd.read_csv(QC / "dostepnosc.csv").to_dict("records"),
                kontrola=json.loads((QC / "kontrola_koncowa.json").read_text()),
                selekcja={k: v for k, v in json.loads((QC / "selekcja_podsumowanie.json").read_text()).items()
                          if k != "duplikaty_pHash"},
                duplikaty_pHash_w_selekcji=len(json.loads((QC / "selekcja_podsumowanie.json").read_text())["duplikaty_pHash"]),
                pobrane=int(len(pd.read_csv(SUROWE / "pobrane.csv"))),
                metadane_rekordy=int(len(pd.read_csv(SUROWE / "metadane_isic.csv", usecols=["isic_id"]))))
    lejek(dane)
    odrzucenia_wizualne(dane)
    ramka(dane)
    statystyki_klas(dane)
    siatka_klas(dane)
    artefakty(dane)
    pary_b(dane)
    (ROOT / "sprawozdanie" / "dane.json").write_text(json.dumps(dane, indent=1, ensure_ascii=False, default=str))
    print(json.dumps({k: v for k, v in dane.items() if k not in ("dostepnosc",)}, indent=1, ensure_ascii=False, default=str)[:6000])


if __name__ == "__main__":
    main()
