"""Classifiers of the project: six families with their search grids, the chosen network and a pickle-free copy."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import numpy as np
from sklearn.base import ClassifierMixin
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from .preprocess import CorrelationFilter
from .selection import RankingSelector

SEED = 777  # the seed of the coursework
N_CHOSEN = 17


def chosen_network(seed: int = SEED, max_iter: int = 1000) -> MLPClassifier:
    """The network chosen in the coursework: 17 inputs, 10 hidden neurons, 5 outputs."""
    return MLPClassifier(
        hidden_layer_sizes=(10,), activation="relu", solver="lbfgs", alpha=1.0, max_iter=max_iter, random_state=seed
    )


def recipe(
    clf: ClassifierMixin | None = None, method: str = "sbs", k: int = N_CHOSEN, honest: bool = False
) -> Pipeline:
    """The whole path from 271 features to a class. Used as one estimator, every step is fitted inside the fold."""
    return Pipeline(
        [
            ("scale", StandardScaler()),
            ("decorrelate", CorrelationFilter(0.9)),
            ("select", RankingSelector(method, k, honest)),
            ("clf", clf if clf is not None else chosen_network()),
        ]
    )


FAMILIES: dict[str, tuple[ClassifierMixin, dict[str, list]]] = {
    "LDA": (LinearDiscriminantAnalysis(), {"solver": ["svd", "lsqr", "eigen"]}),
    "KNN": (KNeighborsClassifier(), {"n_neighbors": list(range(1, 11))}),
    "DT": (
        DecisionTreeClassifier(random_state=SEED),
        {"criterion": ["gini", "entropy"], "max_depth": list(range(1, 11))},
    ),
    "RF": (
        RandomForestClassifier(random_state=SEED),
        {"n_estimators": [10, 20, 50, 75, 100], "max_depth": list(range(1, 11))},
    ),
    "SVM": (
        SVC(random_state=SEED),
        {
            "C": [0.001, 0.01, 0.1, 1.0, 10.0, 100.0],
            "kernel": ["linear", "poly", "rbf", "sigmoid"],
            "gamma": ["scale", "auto"],
        },
    ),
    "MLP": (
        chosen_network(),
        {"hidden_layer_sizes": [(n,) for n in range(1, 11)], "alpha": [1e-05, 0.0001, 0.001, 0.01, 0.1, 1.0]},
    ),
}


@dataclass(frozen=True)
class PlainNetwork:
    """The trained network as plain numbers: standardisation, two weight matrices, two vectors of biases.

    It needs numpy only, does not depend on the version of scikit-learn and cannot run foreign code when loaded.
    """

    features: tuple[str, ...]
    mean: np.ndarray
    std: np.ndarray
    weights: tuple[np.ndarray, np.ndarray]
    biases: tuple[np.ndarray, np.ndarray]
    info: dict

    @property
    def n_parameters(self) -> int:
        """Number of trained weights and biases."""
        return sum(a.size for a in (*self.weights, *self.biases))

    def standardise(self, features: dict[str, float] | np.ndarray) -> np.ndarray:
        """Rows of raw features (in the order of ``self.features``) or one dictionary, as standard scores."""
        x = [[features[k] for k in self.features]] if isinstance(features, dict) else features
        return (np.asarray(x, dtype=float) - self.mean) / self.std

    def predict_proba(self, features: dict[str, float] | np.ndarray) -> np.ndarray:
        """Probabilities of the five classes, one row per image."""
        hidden = np.maximum(self.standardise(features) @ self.weights[0] + self.biases[0], 0.0)
        logit = hidden @ self.weights[1] + self.biases[1]
        logit -= logit.max(axis=1, keepdims=True)
        p = np.exp(logit)
        return p / p.sum(axis=1, keepdims=True)

    def predict(self, features: dict[str, float] | np.ndarray) -> np.ndarray:
        """Codes of the most probable classes."""
        return self.predict_proba(features).argmax(axis=1)

    @classmethod
    def from_sklearn(cls, clf: MLPClassifier, features: list[str], mean, std, info: dict) -> PlainNetwork:
        """Copy a fitted network with one hidden layer."""
        if clf.activation != "relu" or len(clf.coefs_) != 2 or clf.out_activation_ != "softmax":
            raise ValueError("only a network with one hidden ReLU layer and a softmax output can be copied")
        return cls(
            tuple(features),
            np.asarray(mean, float),
            np.asarray(std, float),
            tuple(clf.coefs_),
            tuple(clf.intercepts_),
            info,
        )

    def save(self, path: str | Path) -> None:
        """Write the network as JSON."""
        data = {
            "info": self.info,
            "features": list(self.features),
            "mean": self.mean.tolist(),
            "std": self.std.tolist(),
            "weights": [w.tolist() for w in self.weights],
            "biases": [b.tolist() for b in self.biases],
        }
        Path(path).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path | None = None) -> PlainNetwork:
        """Read a network from JSON. Without a path: the network published in the coursework."""
        source = Path(path) if path else resources.files("skintex") / "data" / "model_17_sbs_mlp.json"
        d = json.loads(source.read_text(encoding="utf-8"))
        return cls(
            tuple(d["features"]),
            np.array(d["mean"]),
            np.array(d["std"]),
            tuple(np.array(w) for w in d["weights"]),
            tuple(np.array(b) for b in d["biases"]),
            d["info"],
        )
