"""All features of one grey image, under the names used in the MaZda reports."""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from .autoregressive import autoregressive
from .cooccurrence import cooccurrence, cooccurrence_matrix
from .firstorder import first_order
from .gradient import gradient
from .runlength import DIRECTIONS, run_length, run_length_matrix
from .wavelet import haar_energy


@dataclass(frozen=True)
class Bits:
    """Bits per pixel used by every group of features."""

    cooccurrence: int = 6
    run_length: int = 6
    gradient: int = 4


MAZDA_BITS = Bits()  # the default options of MaZda 4.6, also the ones used in this project
DISTANCES = (1, 2, 3, 4, 5)

_GROUPS = (
    ("co-occurrence", re.compile(r"^S\(\d,-?\d\)")),
    ("run length", re.compile(r"^(Horzl|Vertl|45dgr|135dr)_")),
    ("gradient", re.compile(r"^Gr")),
    ("autoregressive", re.compile(r"^(Teta\d|Sigma)$")),
    ("wavelet", re.compile(r"^WavEn")),
    ("histogram", re.compile(r"^(Mean|Variance|Skewness|Kurtosis|Perc\.)")),
)


def group_of(name: str) -> str:
    """Group of a feature, for example ``co-occurrence`` for ``S(1,0)Contrast``."""
    for group, pattern in _GROUPS:
        if pattern.search(name):
            return group
    raise ValueError(f"not a texture feature: {name!r}")


def quantise(gray: np.ndarray, bits: int) -> np.ndarray:
    """Keep the highest ``bits`` bits of an 8-bit image."""
    if gray.dtype != np.uint8:
        raise TypeError("expected an 8-bit image (uint8)")
    return (gray >> (8 - bits)).astype(np.int64)


def extract(gray: np.ndarray, bits: Bits = MAZDA_BITS, distances: tuple[int, ...] = DISTANCES) -> dict[str, float]:
    """Histogram, co-occurrence, run length, gradient, autoregressive and wavelet features of a grey 8-bit image."""
    if gray.ndim != 2 or min(gray.shape) < 16:
        raise ValueError("expected a grey image of at least 16 x 16 pixels")
    out = first_order(gray)
    levels = quantise(gray, bits.cooccurrence)
    n = 1 << bits.cooccurrence
    for d in distances:
        for dx, dy in ((d, 0), (0, d), (d, d), (d, -d)):
            features = cooccurrence(cooccurrence_matrix(levels, dx, dy, n))
            out |= {f"S({dx},{dy}){k}": v for k, v in features.items()}
    levels = quantise(gray, bits.run_length)
    for direction in DIRECTIONS:
        features = run_length(run_length_matrix(levels, direction, 1 << bits.run_length))
        out |= {f"{direction}_{k}": v for k, v in features.items()}
    out |= gradient(quantise(gray, bits.gradient))
    out |= autoregressive(gray)
    out |= haar_energy(gray)
    return out


def feature_names(distances: tuple[int, ...] = DISTANCES) -> list[str]:
    """Names returned by :func:`extract`, in order."""
    rng = np.random.default_rng(0)
    return list(extract(rng.integers(0, 256, (32, 32), dtype=np.uint8), distances=distances))
