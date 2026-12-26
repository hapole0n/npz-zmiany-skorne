"""First order autoregressive model of the image."""

from __future__ import annotations

import numpy as np


def autoregressive(gray: np.ndarray) -> dict[str, float]:
    """Least squares weights of the left, left upper, upper and right upper neighbour, and the noise deviation.

    The image is first brought to zero mean and unit variance:
    ``f(x, y) = Teta1 f(x-1, y) + Teta2 f(x-1, y-1) + Teta3 f(x, y-1) + Teta4 f(x+1, y-1) + noise``.
    """
    f = np.asarray(gray, dtype=float)
    std = f.std()
    if std == 0:
        return {"Teta1": 0.0, "Teta2": 0.0, "Teta3": 0.0, "Teta4": 0.0, "Sigma": 0.0}
    f = (f - f.mean()) / std
    target = f[1:, 1:-1].ravel()
    design = np.stack([f[1:, :-2].ravel(), f[:-1, :-2].ravel(), f[:-1, 1:-1].ravel(), f[:-1, 2:].ravel()], axis=1)
    theta = np.linalg.lstsq(design.T @ design, design.T @ target, rcond=None)[0]
    noise = target - design @ theta
    return {
        "Teta1": float(theta[0]),
        "Teta2": float(theta[1]),
        "Teta3": float(theta[2]),
        "Teta4": float(theta[3]),
        "Sigma": float(np.sqrt((noise**2).mean())),
    }
