"""Ways of splitting the images. Every step of the recipe is fitted again inside every fold."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
from joblib import Parallel, delayed
from sklearn.base import BaseEstimator, clone
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold, StratifiedShuffleSplit, train_test_split

Fold = tuple[np.ndarray, np.ndarray]


def random_folds(y: np.ndarray, n_folds: int = 10, repeats: int = 1) -> list[Fold]:
    """Stratified folds that ignore patients."""
    folds: list[Fold] = []
    for r in range(repeats):
        folds += list(StratifiedKFold(n_folds, shuffle=True, random_state=r).split(y, y))
    return folds


def patient_folds(y: np.ndarray, groups: np.ndarray, n_folds: int = 10, repeats: int = 1) -> list[Fold]:
    """Stratified folds that never put one known patient or lesion on both sides."""
    folds: list[Fold] = []
    for r in range(repeats):
        folds += list(StratifiedGroupKFold(n_folds, shuffle=True, random_state=r).split(y, y, groups))
    return folds


def source_folds(y: np.ndarray, source: np.ndarray, min_images: int = 60) -> dict[str, Fold]:
    """Every large source that has all the classes becomes the test set once, the rest is for training."""
    folds = {}
    n_classes = len(np.unique(y))
    for s in np.unique(source):
        inside = source == s
        if inside.sum() >= min_images and len(np.unique(y[inside])) == n_classes:
            folds[str(s)] = (np.flatnonzero(~inside), np.flatnonzero(inside))
    return folds


def random_splits(n: int, repeats: int, first_seed: int = 1000) -> list[Fold]:
    """Repeated 70/30 splits made like the published one, with other seeds."""
    return [tuple(train_test_split(np.arange(n), test_size=0.3, random_state=first_seed + r)) for r in range(repeats)]


def subsamples(y: np.ndarray, share: float, repeats: int) -> list[np.ndarray]:
    """Stratified random parts of the rows."""
    if share >= 1:
        return [np.arange(len(y))]
    cut = StratifiedShuffleSplit(n_splits=repeats, train_size=share, random_state=0)
    return [train for train, _ in cut.split(y, y)]


def fold_accuracy(
    model: BaseEstimator, x: np.ndarray, y: np.ndarray, folds: Iterable[Fold], n_jobs: int = 1
) -> np.ndarray:
    """Accuracy in every fold."""

    def one(train: np.ndarray, test: np.ndarray) -> float:
        return float(clone(model).fit(x[train], y[train]).score(x[test], y[test]))

    return np.array(Parallel(n_jobs=n_jobs)(delayed(one)(tr, te) for tr, te in folds))
