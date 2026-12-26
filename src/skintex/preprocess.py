"""Preprocessing of the feature table as scikit-learn steps, so that it can run inside the folds."""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator
from sklearn.feature_selection import SelectorMixin
from sklearn.utils.validation import check_is_fitted, validate_data


class CorrelationFilter(SelectorMixin, BaseEstimator):
    """Drops constant columns and columns that repeat an earlier one.

    A column goes when its absolute Pearson correlation with an earlier column is above ``threshold``.

    compare_with
        ``"all"``: with every earlier column, also with one that was itself dropped. This is what the script of the
        course does and what gives 22 features. ``"kept"``: only with earlier columns that stay.
    """

    def __init__(self, threshold: float = 0.9, compare_with: str = "all", min_variance: float = 0.0):
        self.threshold = threshold
        self.compare_with = compare_with
        self.min_variance = min_variance

    def fit(self, X, y=None) -> CorrelationFilter:
        """Learn which columns stay."""
        if self.compare_with not in ("all", "kept"):
            raise ValueError("compare_with must be 'all' or 'kept'")
        X = validate_data(self, X, dtype=float)
        varies = X.var(axis=0) > self.min_variance
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.abs(np.corrcoef(X, rowvar=False))
        r = np.nan_to_num(np.atleast_2d(r))
        keep = np.zeros(X.shape[1], dtype=bool)
        for i in np.flatnonzero(varies):
            earlier = (keep if self.compare_with == "kept" else varies)[:i]
            keep[i] = not (r[i, :i][earlier] > self.threshold).any()
        self.support_ = keep
        return self

    def _get_support_mask(self) -> np.ndarray:
        check_is_fitted(self, "support_")
        return self.support_
