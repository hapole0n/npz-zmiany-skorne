r"""Kody QR slajdu 14 jako obrazy PNG: pełna czerń na bieli, moduły bez szczelin
(kody rysowane w TeX-u pakietem qrcode były szare i miały jasne linie między modułami).

  ..\.venv\Scripts\python.exe narzedzia\kody_qr.py     (z katalogu prezentacja)
Adresy z prezentacja.tex (\urlRepo, \urlOleh, \urlIllia) → rysunki/qr_repo.png, qr_oleh.png, qr_illia.png:
poziom korekcji M, bez marginesu (biały margines daje pole na slajdzie), 20 px na moduł.
"""
import re
from pathlib import Path

import cv2
import numpy as np

P = Path(__file__).resolve().parents[1]
TEX = (P / "prezentacja.tex").read_text(encoding="utf-8")
par = cv2.QRCodeEncoder_Params()
par.correction_level = cv2.QRCodeEncoder_CORRECT_LEVEL_M
for nazwa in ("Repo", "Oleh", "Illia"):
    adres = re.search(r"\\(?:newcommand|def)\\url" + nazwa + r"\{([^}]+)\}", TEX).group(1)
    m = cv2.QRCodeEncoder.create(par).encode(adres)           # 1 px = 1 moduł, z marginesem
    ys, xs = np.nonzero(m == 0)
    m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    obraz = np.kron(m, np.ones((20, 20), np.uint8))            # 20 px na moduł, ostre krawędzie
    # kontrola: kod z białym marginesem 4 modułów odczytuje się jako ten sam adres
    tekst, *_ = cv2.QRCodeDetector().detectAndDecode(cv2.copyMakeBorder(obraz, 80, 80, 80, 80, cv2.BORDER_CONSTANT, value=255))
    assert tekst == adres and set(np.unique(obraz)) == {0, 255}, (nazwa, tekst)
    cv2.imwrite(str(P / "rysunki" / f"qr_{nazwa.lower()}.png"), obraz)
    print(f"qr_{nazwa.lower()}.png: {m.shape[0]} modułów, {obraz.shape[0]} px – {adres}")
