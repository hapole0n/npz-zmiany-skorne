"""Scores with their uncertainty."""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support, roc_auc_score

from .classes import CLASSES, MALIGNANT, N_CLASSES


def wilson(hits: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """95% confidence interval of a proportion (Wilson score)."""
    if n <= 0 or not 0 <= hits <= n:
        raise ValueError("need 0 <= hits <= n and n > 0")
    p = hits / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def report(y: np.ndarray, predicted: np.ndarray) -> dict:
    """Accuracy with its interval, macro averages, scores of every class and the confusion matrix (rows: truth)."""
    y, predicted = np.asarray(y), np.asarray(predicted)
    labels = list(range(N_CLASSES))
    hits = int((y == predicted).sum())
    p, r, f, n = precision_recall_fscore_support(y, predicted, labels=labels, average=None, zero_division=0)
    present = n > 0
    return {
        "n": len(y),
        "hits": hits,
        "accuracy": hits / len(y),
        "ci95": list(wilson(hits, len(y))),
        "macro_precision": float(p[present].mean()),
        "macro_recall": float(r[present].mean()),
        "macro_f1": float(f[present].mean()),
        "largest_class": float(n.max() / n.sum()),
        "classes": {
            c.symbol: {
                "n": int(n[c.code]),
                "precision": float(p[c.code]),
                "recall": float(r[c.code]),
                "f1": float(f[c.code]),
            }
            for c in CLASSES
        },
        "confusion": confusion_matrix(y, predicted, labels=labels).tolist(),
    }


def malignant_or_benign(y: np.ndarray, proba: np.ndarray) -> dict:
    """The five probabilities added up to two groups: melanoma, SCC, BCC against nevus and keratosis."""
    truth = np.isin(y, MALIGNANT)
    score = proba[:, list(MALIGNANT)].sum(axis=1)
    positive = score >= 0.5
    tp, tn = int((positive & truth).sum()), int((~positive & ~truth).sum())
    sick, healthy = int(truth.sum()), int((~truth).sum())
    return {
        "auc": float(roc_auc_score(truth, score)),
        "sensitivity": tp / sick,
        "sensitivity_ci95": list(wilson(tp, sick)),
        "specificity": tn / healthy,
        "specificity_ci95": list(wilson(tn, healthy)),
        "malignant": sick,
        "benign": healthy,
    }


def calibration_error(y: np.ndarray, proba: np.ndarray, bins: int = 10) -> float:
    """Mean gap between the confidence of the winning class and the share of right answers, over equal bins."""
    confidence, hit = proba.max(axis=1), proba.argmax(axis=1) == y
    which = np.minimum((confidence * bins).astype(int), bins - 1)
    gaps = [abs(confidence[which == b].mean() - hit[which == b].mean()) * (which == b).mean() for b in np.unique(which)]
    return float(sum(gaps))


def mcnemar(y: np.ndarray, first: np.ndarray, second: np.ndarray) -> dict:
    """Exact test of two classifiers on the same images: are they right on equally many of the disputed ones?"""
    a, b = np.asarray(first) == y, np.asarray(second) == y
    only_first, only_second = int((a & ~b).sum()), int((~a & b).sum())
    n = only_first + only_second
    p = float(binomtest(only_first, n, 0.5).pvalue) if n else 1.0
    return {"only_first": only_first, "only_second": only_second, "p": p}


def mean_std(values) -> dict:
    """Mean, standard deviation and range of a list of scores."""
    v = np.asarray(values, dtype=float)
    return {"mean": float(v.mean()), "std": float(v.std()), "min": float(v.min()), "max": float(v.max()), "n": len(v)}
