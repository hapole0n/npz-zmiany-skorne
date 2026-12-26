"""Energy of the subbands of the Haar wavelet transform."""

from __future__ import annotations

import numpy as np


def haar_step(a: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """One level of the transform: LL (mean of 2 x 2 pixels), LH (difference of rows), HL (of columns), HH."""
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w]
    p, q, r, s = a[::2, ::2], a[::2, 1::2], a[1::2, ::2], a[1::2, 1::2]
    return (p + q + r + s) / 4, (p + q - r - s) / 4, (p - q + r - s) / 4, (p - q - r + s) / 4


def haar_energy(gray: np.ndarray, scales: int = 3) -> dict[str, float]:
    """Mean squared coefficient of every subband.

    With this scaling the four energies of one scale add up to the energy of the image they were computed from.
    The last odd row or column is left out.
    """
    a = np.asarray(gray, dtype=float)
    out: dict[str, float] = {}
    for s in range(1, scales + 1):
        if min(a.shape) < 2:
            break
        ll, lh, hl, hh = haar_step(a)
        for name, band in (("LL", ll), ("LH", lh), ("HL", hl), ("HH", hh)):
            out[f"WavEn{name}_s-{s}"] = float((band**2).mean())
        a = ll
    return out
