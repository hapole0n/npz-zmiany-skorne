"""Six rankings of features: three filters (Fisher, ANOVA, ReliefF) and three wrappers (SFS, SBS, RFE)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from sklearn.base import BaseEstimator, clone
from sklearn.feature_selection import RFE, SelectorMixin, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import pairwise_distances
from sklearn.model_selection import cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.utils.validation import check_is_fitted, validate_data

Scorer = Callable[[np.ndarray, np.ndarray], float]


def fisher_score(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Scatter of the class means divided by the scatter inside the classes, for every column."""
    mean = x.mean(axis=0)
    between, within = np.zeros(x.shape[1]), np.zeros(x.shape[1])
    for c in np.unique(y):
        part = x[y == c]
        between += len(part) * (part.mean(axis=0) - mean) ** 2
        within += len(part) * part.var(axis=0)
    return np.divide(between, within, out=np.zeros_like(between), where=within > 0)


def anova_f(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """F statistic of the one-way analysis of variance."""
    return np.nan_to_num(f_classif(x, y)[0])


def relieff(x: np.ndarray, y: np.ndarray, k: int = 5, divide_by_prior: bool = False) -> np.ndarray:
    """ReliefF weights (Kononenko 1994): a good feature differs between near images of other classes.

    For every image: the k nearest images of its own class lower the weight of the features in which they differ, the
    k nearest images of every other class raise it, in proportion to the frequency of that class.

    ``divide_by_prior`` repeats a mistake of the package skfeature-chappers 1.2.1, which divides by that frequency. It
    is here only to reproduce the ranking published in November.
    """
    codes = np.asarray(y)
    classes, counts = np.unique(codes, return_counts=True)
    prior = counts / len(codes)
    distance = pairwise_distances(x, metric="manhattan")
    np.fill_diagonal(distance, np.inf)
    weights = np.zeros(x.shape[1])
    for c, p in zip(classes, prior, strict=True):
        rows = np.flatnonzero(codes == c)
        for other, q in zip(classes, prior, strict=True):
            columns = np.flatnonzero(codes == other)
            near = columns[np.argpartition(distance[np.ix_(rows, columns)], k, axis=1)[:, :k]]
            difference = np.abs(x[rows][:, None, :] - x[near]).sum(axis=(0, 1)) / k
            share = q / (1 - p)
            if other == c:
                weights -= difference
            else:
                weights += difference / share if divide_by_prior else difference * share
    return weights / len(codes)


def resubstitution_score(estimator=None) -> Scorer:
    """Accuracy on the same rows the classifier was fitted on. Optimistic: every image is its own nearest neighbour.

    This is the setting ``cv=0`` of the script used in the course. It is kept only to repeat the published ranking.
    """
    base = estimator or KNeighborsClassifier(n_neighbors=5)
    return lambda x, y: float(clone(base).fit(x, y).score(x, y))


def cross_validated_score(estimator=None, cv=5) -> Scorer:
    """Mean accuracy in cross-validation, the honest version of the score above."""
    base = estimator or KNeighborsClassifier(n_neighbors=5)
    return lambda x, y: float(cross_val_score(clone(base), x, y, cv=cv).mean())


def forward_ranking(x: np.ndarray, y: np.ndarray, score: Scorer) -> tuple[list[int], list[float]]:
    """SFS: start from nothing and add the feature that helps most. Returns the order and the score after each step."""
    chosen: list[int] = []
    scores: list[float] = []
    while len(chosen) < x.shape[1]:
        rest = [j for j in range(x.shape[1]) if j not in chosen]
        values = [score(x[:, sorted([*chosen, j])], y) for j in rest]
        best = int(np.argmax(values))
        chosen.append(rest[best])
        scores.append(values[best])
    return chosen, scores


def backward_ranking(x: np.ndarray, y: np.ndarray, score: Scorer) -> tuple[list[int], list[float]]:
    """SBS: start from all features and remove the one that is missed least. The last one left is the first in order."""
    left = list(range(x.shape[1]))
    removed: list[int] = []
    scores = [score(x[:, left], y)]
    while len(left) > 1:
        values = [score(x[:, [i for i in left if i != j]], y) for j in reversed(left)]
        best = int(np.argmax(values))
        worst = list(reversed(left))[best]
        left.remove(worst)
        removed.append(worst)
        scores.append(values[best])
    return left + removed[::-1], scores[::-1]


def rfe_ranking(x: np.ndarray, y: np.ndarray, estimator=None) -> list[int]:
    """RFE: refit a linear model and drop the feature with the smallest weights, again and again."""
    fitted = RFE(estimator or LogisticRegression(max_iter=1000), n_features_to_select=1).fit(x, y)
    return list(np.argsort(fitted.ranking_, kind="stable"))


def rank(method: str, x: np.ndarray, y: np.ndarray, honest: bool = False) -> list[int]:
    """Column numbers from the most to the least important one. ``honest`` scores SFS and SBS by cross-validation."""
    method = method.lower()
    if method in ("fisher", "anova", "relief"):
        score = {"fisher": fisher_score, "anova": anova_f, "relief": relieff}[method](x, y)
        return list(np.argsort(-score, kind="stable"))
    if method in ("sfs", "sbs"):
        scorer = cross_validated_score() if honest else resubstitution_score()
        return (forward_ranking if method == "sfs" else backward_ranking)(x, y, scorer)[0]
    if method == "rfe":
        return rfe_ranking(x, y)
    raise ValueError(f"unknown method {method!r}")


class RankingSelector(SelectorMixin, BaseEstimator):
    """Keeps the first ``k`` features of a ranking. As a step of a Pipeline it is computed inside every fold."""

    def __init__(self, method: str = "sbs", k: int = 17, honest: bool = False):
        self.method = method
        self.k = k
        self.honest = honest

    def fit(self, X, y) -> RankingSelector:
        """Compute the ranking on the given rows."""
        X, y = validate_data(self, X, y, dtype=float)
        self.ranking_ = rank(self.method, X, y, self.honest)
        self.support_ = np.zeros(X.shape[1], dtype=bool)
        self.support_[self.ranking_[: self.k]] = True
        return self

    def _get_support_mask(self) -> np.ndarray:
        check_is_fitted(self, "support_")
        return self.support_
