"""Statistics of the absolute gradient."""

from __future__ import annotations

import numpy as np

from .firstorder import moments


def gradient_magnitude(levels: np.ndarray) -> np.ndarray:
    """Length of the vector (right minus left, lower minus upper) for every pixel that has all four neighbours."""
    a = np.asarray(levels, dtype=float)
    return np.hypot(a[1:-1, 2:] - a[1:-1, :-2], a[2:, 1:-1] - a[:-2, 1:-1])


def gradient(levels: np.ndarray) -> dict[str, float]:
    """Mean, variance, skewness, kurtosis of the gradient and the share of pixels where it is not zero."""
    g = gradient_magnitude(levels).ravel()
    mean, var, skew, kurt = moments(g)
    return {
        "GrMean": mean,
        "GrVariance": var,
        "GrSkewness": skew,
        "GrKurtosis": kurt,
        "GrNonZeros": float((g > 0).mean()),
    }
