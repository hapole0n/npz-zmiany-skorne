r"""Logo WEII bez białego tła na slajd 01 (okienko „LOGO WEII”).

  ..\.venv\Scripts\python.exe narzedzia\logo_bez_tla.py     (z katalogu prezentacja)
zdjecia/logo_pl.png (tylko czytane) → zdjecia/logo_weii.png (RGBA): biel → przezroczystość z zachowaniem gładkich
krawędzi (odwrócone mieszanie z bielą), przycięte do znaku.
"""
from pathlib import Path

import numpy as np
from PIL import Image

Z = Path(__file__).resolve().parents[1] / "zdjecia"
a = np.asarray(Image.open(Z / "logo_pl.png").convert("RGB"), dtype=float) / 255
alfa = (1 - a).max(axis=2, keepdims=True)                                # krycie = odległość od bieli
kolor = np.where(alfa > 0, (a - 1 + alfa) / np.maximum(alfa, 1e-9), 0)   # kolor sprzed zmieszania z bielą
ys, xs = np.nonzero(alfa[..., 0] > 0.02)                                 # słabsze piksele i tak niewidoczne
okno = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
rgba = np.round(np.dstack([kolor, alfa])[okno] * 255).astype(np.uint8)
# kontrola: wynik nałożony na biel = oryginał (± zaokrąglenie), znak kryje w pełni
k = rgba[..., 3:] / 255
assert np.abs(rgba[..., :3] * k + 255 * (1 - k) - a[okno] * 255).max() <= 1.5 and rgba[..., 3].max() == 255
Image.fromarray(rgba, "RGBA").save(Z / "logo_weii.png")
print("logo_weii.png:", rgba.shape[1], "x", rgba.shape[0])
