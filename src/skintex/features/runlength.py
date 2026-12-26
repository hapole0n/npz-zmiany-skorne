"""Grey level run length matrix and its five features (Galloway 1975, names as in MaZda)."""

from __future__ import annotations

import numpy as np

DIRECTIONS = ("Horzl", "Vertl", "45dgr", "135dr")


def _skew(a: np.ndarray, fill: int) -> np.ndarray:
    """Shift row r by r columns, so that every falling diagonal of a becomes a column. Empty cells hold ``fill``."""
    h, w = a.shape
    out = np.full((h, w + h - 1), fill, dtype=np.int64)
    rows = np.repeat(np.arange(h), w)
    cols = np.tile(np.arange(w), h) + (h - 1 - rows)
    out[rows, cols] = a.ravel()
    return out


def _lines(levels: np.ndarray, direction: str) -> np.ndarray:
    """Array whose rows are the scan lines of the given direction. Cells outside the image hold -1."""
    if direction == "Horzl":
        return levels
    if direction == "Vertl":
        return levels.T
    if direction == "135dr":  # falling diagonals, from the left upper to the right lower corner
        return _skew(levels, -1).T
    if direction == "45dgr":  # rising diagonals
        return _skew(levels[::-1], -1).T
    raise ValueError(f"unknown direction {direction!r}, use one of {DIRECTIONS}")


def runs(levels: np.ndarray, direction: str, mask: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Grey level and length of every run. Pixels outside the mask end a run and are not counted."""
    a = np.asarray(levels, dtype=np.int64)
    if mask is not None:
        a = np.where(mask, a, -1)
    lines = _lines(a, direction)
    flat = np.concatenate([lines, np.full((len(lines), 1), -2, dtype=np.int64)], axis=1).ravel()
    starts = np.r_[0, np.flatnonzero(np.diff(flat)) + 1]
    lengths = np.diff(np.r_[starts, len(flat)])
    values = flat[starts]
    keep = values >= 0
    return values[keep], lengths[keep]


def run_length_matrix(levels: np.ndarray, direction: str, n_levels: int, mask: np.ndarray | None = None) -> np.ndarray:
    """Counts of runs: rows are grey levels, columns are lengths 1, 2, 3 ..."""
    values, lengths = runs(levels, direction, mask)
    longest = int(lengths.max())
    return np.bincount(values * longest + lengths - 1, minlength=n_levels * longest).reshape(n_levels, longest)


def run_length(matrix: np.ndarray) -> dict[str, float]:
    """Run length and grey level non-uniformity, long and short run emphasis, fraction of the image in runs."""
    m = np.asarray(matrix, dtype=float)
    n_runs = m.sum()
    length = np.arange(1, m.shape[1] + 1)
    by_length, by_level = m.sum(axis=0), m.sum(axis=1)
    return {
        "RLNonUni": float((by_length**2).sum() / n_runs),
        "GLevNonU": float((by_level**2).sum() / n_runs),
        "LngREmph": float((by_length * length**2).sum() / n_runs),
        "ShrtREmp": float((by_length / length**2).sum() / n_runs),
        "Fraction": float(n_runs / (by_length * length).sum()),
    }
