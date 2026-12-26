"""First order (histogram) features."""

from __future__ import annotations

import numpy as np

PERCENTILES = (1, 10, 50, 90, 99)


def moments(values: np.ndarray) -> tuple[float, float, float, float]:
    """Mean, variance (divided by N), skewness and excess kurtosis. A constant input gives zeros for the last two."""
    v = np.asarray(values, dtype=float).ravel()
    mean = float(v.mean())
    c = v - mean
    var = float((c**2).mean())
    if var <= 0:
        return mean, 0.0, 0.0, 0.0
    return mean, var, float((c**3).mean() / var**1.5), float((c**4).mean() / var**2 - 3.0)


def percentile(values: np.ndarray, q: float) -> float:
    """Smallest value for which at least q percent of the pixels are not larger (a value that occurs in the data)."""
    v = np.sort(np.asarray(values, dtype=float).ravel())
    k = int(np.ceil(q / 100.0 * len(v) - 1e-9))
    return float(v[max(k, 1) - 1])


def first_order(gray: np.ndarray, mask: np.ndarray | None = None) -> dict[str, float]:
    """Mean, variance, skewness, kurtosis and five percentiles.

    MaZda numbers the 256 grey levels from 1, so its mean and percentiles are larger by one than the pixel values.
    """
    v = gray[mask] if mask is not None else gray.ravel()
    v = np.asarray(v, dtype=float) + 1.0
    mean, var, skew, kurt = moments(v)
    out = {"Mean": mean, "Variance": var, "Skewness": skew, "Kurtosis": kurt}
    v = np.sort(v)
    for q in PERCENTILES:
        k = int(np.ceil(q / 100.0 * len(v) - 1e-9))
        out[f"Perc.{q:02d}%"] = float(v[max(k, 1) - 1])
    return out
