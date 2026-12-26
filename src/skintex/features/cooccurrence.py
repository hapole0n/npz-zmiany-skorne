"""Grey level co-occurrence matrix and its eleven features (Haralick 1973, names as in MaZda)."""

from __future__ import annotations

import numpy as np


def cooccurrence_matrix(
    levels: np.ndarray, dx: int, dy: int, n_levels: int, mask: np.ndarray | None = None
) -> np.ndarray:
    """Symmetric matrix of pair counts for the offset of dx columns to the right and dy rows UP.

    MaZda draws the y axis upwards. Its matrix (1,1) therefore pairs a pixel with the right upper neighbour and (1,-1)
    with the right lower one. Reading it the other way swaps the two diagonals.
    """
    h, w = levels.shape
    if dx < 0 or abs(dy) >= h or dx >= w:
        raise ValueError(f"offset ({dx},{dy}) does not fit an image of {w} x {h} pixels")
    if dy >= 0:  # neighbour lies dy rows above
        first, second = (slice(dy, h), slice(0, w - dx)), (slice(0, h - dy), slice(dx, w))
    else:
        first, second = (slice(0, h + dy), slice(0, w - dx)), (slice(-dy, h), slice(dx, w))
    a, b = levels[first].astype(np.int64), levels[second].astype(np.int64)
    if mask is not None:
        keep = mask[first] & mask[second]
        a, b = a[keep], b[keep]
    counts = np.bincount((a * n_levels + b).ravel(), minlength=n_levels**2).reshape(n_levels, n_levels)
    return counts + counts.T


def entropy10(p: np.ndarray) -> float:
    """Entropy with the decimal logarithm, the convention found in the MaZda tables."""
    q = p[p > 0]
    return float(-(q * np.log10(q)).sum())


def cooccurrence(matrix: np.ndarray) -> dict[str, float]:
    """The eleven features of a co-occurrence matrix. Grey levels are numbered from 1."""
    total = matrix.sum()
    if total == 0:
        raise ValueError("empty co-occurrence matrix")
    p = matrix / total
    n = len(p)
    i = np.arange(1, n + 1)
    row, col = np.meshgrid(i, i, indexing="ij")
    margin = p.sum(axis=1)
    mean = float((i * margin).sum())
    var = float(((i - mean) ** 2 * margin).sum())
    p_sum = np.bincount((row + col).ravel(), p.ravel())
    p_diff = np.bincount(np.abs(row - col).ravel(), p.ravel())
    k_sum, k_diff = np.arange(len(p_sum)), np.arange(len(p_diff))
    sum_avg, diff_avg = float((k_sum * p_sum).sum()), float((k_diff * p_diff).sum())
    return {
        "AngScMom": float((p**2).sum()),
        "Contrast": float((k_diff**2 * p_diff).sum()),
        "Correlat": float(((row - mean) * (col - mean) * p).sum() / var) if var > 0 else 1.0,
        "SumOfSqs": var,
        "InvDfMom": float((p / (1.0 + (row - col) ** 2)).sum()),
        "SumAverg": sum_avg,
        "SumVarnc": float(((k_sum - sum_avg) ** 2 * p_sum).sum()),
        "SumEntrp": entropy10(p_sum),
        "Entropy": entropy10(p),
        "DifVarnc": float(((k_diff - diff_avg) ** 2 * p_diff).sum()),
        "DifEntrp": entropy10(p_diff),
    }
