"""Local maps of texture: the value of a feature in a small window around every pixel."""

from __future__ import annotations

import cv2
import numpy as np

from .features.extract import quantise


def _mean(a: np.ndarray, window: int) -> np.ndarray:
    return cv2.boxFilter(a.astype(np.float64), -1, (window, window), borderType=cv2.BORDER_REFLECT)


def contrast_map(gray: np.ndarray, window: int = 9) -> np.ndarray:
    """Local contrast: mean squared difference of neighbours (6-bit levels) to the right and below.

    Averaged over the picture it equals the mean of the features S(1,0)Contrast and S(0,1)Contrast.
    """
    a = quantise(gray, 6).astype(float)
    right, below = np.zeros_like(a), np.zeros_like(a)
    right[:, :-1] = np.diff(a, axis=1) ** 2
    below[:-1] = np.diff(a, axis=0) ** 2
    return (_mean(right, window) + _mean(below, window)) / 2


def variance_map(gray: np.ndarray, window: int = 9) -> np.ndarray:
    """Local variance of the grey levels."""
    a = gray.astype(float)
    return np.maximum(_mean(a**2, window) - _mean(a, window) ** 2, 0.0)
