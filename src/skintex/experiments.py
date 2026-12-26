"""All measurements quoted in the README. ``skintex experiments`` runs them and writes results.json.

Every function returns plain numbers. Nothing here chooses a model: the network of the coursework is taken as it is.
"""

from __future__ import annotations

import json
import os
import platform
import time
import warnings
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from joblib import Parallel, delayed
from PIL import Image
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, cross_val_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

from . import evaluate as ev
from . import tables, validate
from .classes import CLASSES, SYMBOLS
from .features import extract, group_of
from .models import FAMILIES, N_CHOSEN, PlainNetwork, chosen_network, recipe
from .preprocess import CorrelationFilter
from .segment import Crop, box_iou, cut_gray, segment
from .selection import cross_validated_score, fisher_score, rank, relieff, resubstitution_score

METHODS = ("FISHER", "ANOVA", "RELIEF", "SFS", "SBS", "RFE")
SIZE_FEATURES = ("Horzl_GLevNonU", "Horzl_RLNonUni")
NEAR_NATIVE = 0.6


def _forest(seed: int = 0, leaf: int = 3) -> RandomForestClassifier:
    return RandomForestClassifier(300, min_samples_leaf=leaf, random_state=seed)


def _no_pixels(meta: pd.DataFrame) -> np.ndarray:
    """What is known about a picture without looking at it: the source (as columns of 0 and 1) and three sizes."""
    source = OneHotEncoder(sparse_output=False).fit_transform(meta[["source"]])
    return np.hstack([source, meta[["crop_px", "width", "height"]].to_numpy(float)])


def data(ds: tables.Dataset, jobs: int) -> dict:
    """Counts for the data card."""
    m = ds.meta
    groups = tables.patient_groups(m)
    sizes = pd.Series(groups).value_counts()
    patient, lesion = m["patient_id"].notna(), m["lesion_id"].notna()
    new = tables.load_new_images().meta
    new_patient, new_lesion = new["patient_id"].notna(), new["lesion_id"].notna()
    train, test = tables.published_split(len(ds))
    shared = np.isin(groups[test], groups[train])
    types = tables.skin_types()
    november = tables.load("first").meta["isic_id"]
    fitted, checked = (november.iloc[rows] for rows in tables.published_split(len(november)))
    test_ids = m["isic_id"].iloc[test]
    by_class = pd.crosstab(m["source"], ds.y)
    return {
        "images": len(ds),
        "per_class": {c.symbol: int((ds.y == c.code).sum()) for c in CLASSES},
        "train": len(train),
        "test": len(test),
        "licences": m["licence"].value_counts().to_dict(),
        "sources": {k: v.tolist() for k, v in by_class.assign(n=by_class.sum(axis=1)).nlargest(7, "n").iterrows()},
        "median_crop_px": {c.symbol: float(m["crop_px"][ds.y == c.code].median()) for c in CLASSES},
        "number_of_sources": int(m["source"].nunique()),
        "patient_known": int(patient.sum()),
        "only_lesion_known": int((lesion & ~patient).sum()),
        "neither_known": int((~lesion & ~patient).sum()),
        "new_images_patient_known": int(new_patient.sum()),
        "new_images_only_lesion_known": int((new_lesion & ~new_patient).sum()),
        "test_images_in_november_training": int(test_ids.isin(fitted).sum()),
        "test_images_in_november_test": int(test_ids.isin(checked).sum()),
        "groups": len(sizes),
        "groups_with_more_images": int((sizes > 1).sum()),
        "test_images_of_patients_in_training": int(shared.sum()),
        "skin_type_known": int(types.notna().sum()),
        "skin_types": types.value_counts().to_dict(),
    }


def reproduction(ds: tables.Dataset, jobs: int) -> dict:
    """The published steps, computed again from data_full.csv."""
    root = tables.data_root()
    train, test = tables.published_split(len(ds))
    scaler = StandardScaler().fit(ds.x.iloc[train])
    z = pd.DataFrame(scaler.transform(ds.x), columns=ds.x.columns)
    keep = CorrelationFilter(0.9).fit(z.iloc[train])
    names = list(keep.get_feature_names_out())
    gap = 0.0
    for part, rows in (("TRAIN", train), ("TEST", test)):
        old = pd.read_csv(root / tables.PREPROCESSED / f"DATA_{part}.csv", sep=";")
        if list(old.columns[:-1]) != names:
            raise AssertionError("other features than published")
        gap = max(gap, float(np.abs(old[names].to_numpy() - z[names].to_numpy()[rows]).max()))
    x, y = z[names].to_numpy()[train], ds.y[train]
    same = {}
    for method in METHODS:
        corrected = method in ("FISHER", "RELIEF")
        if method == "RELIEF":
            order = list(np.argsort(-relieff(x, y, divide_by_prior=True), kind="stable"))
        else:
            order = rank(method, x, y)
        same[method] = [names[i] for i in order] == tables.published_ranking(method, corrected=corrected)
    right = [names[i] for i in rank("RELIEF", x, y)]
    wrong = tables.published_ranking("RELIEF", corrected=True)

    network = PlainNetwork.load()
    f17 = list(network.features)
    p = network.predict_proba(ds.x[f17].to_numpy())
    z17 = z[f17].to_numpy()
    again = clone(chosen_network()).fit(z17[train], y)
    q = again.predict(z17[test])
    cv = cross_val_score(chosen_network(), z17[train], y, cv=10, n_jobs=jobs)

    def in_other_order(seed: int) -> int:
        rows = np.random.default_rng(seed).permutation(train)
        return int((chosen_network().fit(z17[rows], ds.y[rows]).predict(z17[test]) == ds.y[test]).sum())

    other_order = Parallel(jobs)(delayed(in_other_order)(s) for s in range(20))
    return {
        "features_kept": len(names),
        "largest_gap_to_published_table": gap,
        "same_ranking": same,
        "relieff_spearman_paper_vs_library": float(spearmanr([right.index(n) for n in wrong], range(len(wrong)))[0]),
        "published_test": ev.report(ds.y[test], p[test].argmax(axis=1)),
        "malignant_or_benign": ev.malignant_or_benign(ds.y[test], p[test]),
        "calibration_error": ev.calibration_error(ds.y[test], p[test]),
        "retrained_hits": int((q == ds.y[test]).sum()),
        "retrained_same_answers": float((q == p[test].argmax(axis=1)).mean()),
        "retrained_iterations": int(again.n_iter_),
        "retrained_hits_rows_in_other_order": {"min": min(other_order), "max": max(other_order), "n": len(other_order)},
        "cv_published": 0.445,
        "cv_now": ev.mean_std(cv),
    }


def spread(ds: tables.Dataset, jobs: int, splits: int = 100, seeds: int = 50) -> dict:
    """How much the result depends on the seed of the network and on the split."""
    train, test = tables.published_split(len(ds))
    f17 = list(PlainNetwork.load().features)
    x = ds.x.to_numpy()
    z = StandardScaler().fit(ds.x[f17].to_numpy()[train]).transform(ds.x[f17].to_numpy())
    by_seed = Parallel(jobs)(
        delayed(lambda s: float(chosen_network(s).fit(z[train], ds.y[train]).score(z[test], ds.y[test])))(s)
        for s in range(seeds)
    )
    folds = validate.random_splits(len(ds), splits)
    blind = _no_pixels(ds.meta)
    texture = validate.fold_accuracy(recipe(), x, ds.y, folds, jobs)
    no_pixels = validate.fold_accuracy(_forest(leaf=5), blind, ds.y, folds, jobs)
    gain = texture - no_pixels
    return {
        "seeds": ev.mean_std(by_seed),
        "seeds_at_least_published": float(np.mean(np.array(by_seed) >= 313 / 726)),
        "splits": ev.mean_std(texture),
        "splits_no_pixels": ev.mean_std(no_pixels),
        "gain_over_no_pixels": ev.mean_std(gain),
        "splits_where_texture_wins": float((gain > 0).mean()),
        "splits_values": [round(v, 4) for v in texture],
        "splits_no_pixels_values": [round(v, 4) for v in no_pixels],
        "seeds_values": [round(v, 4) for v in by_seed],
    }


def _nested(x: np.ndarray, y: np.ndarray, fold: validate.Fold) -> tuple[float, str]:
    """Number of features and classifier chosen by an inner cross-validation, checked on the outer fold."""
    train, test = fold
    steps = recipe()[:-2].fit(x[train])
    a, b = steps.transform(x[train]), steps.transform(x[test])
    order = rank("sbs", a, y[train])
    candidates = {
        "LDA": LinearDiscriminantAnalysis(),
        "KNN": KNeighborsClassifier(10),
        "RF": RandomForestClassifier(100, max_depth=8, random_state=0),
        "SVM": SVC(C=10.0),
        "MLP": chosen_network(),
    }
    inner = StratifiedKFold(5, shuffle=True, random_state=0)
    best = (-1.0, "", 0)
    for n in (8, 12, 17, 22):
        for name, clf in candidates.items():
            score = float(cross_val_score(clf, a[:, order[:n]], y[train], cv=inner).mean())
            best = max(best, (score, name, n))
    _, name, n = best
    clf = clone(candidates[name]).fit(a[:, order[:n]], y[train])
    return float(clf.score(b[:, order[:n]], y[test])), f"{name}, {n} features"


def leakage(ds: tables.Dataset, jobs: int, repeats: int = 2) -> dict:
    """The same recipe under stricter and stricter rules of testing."""
    x, y = ds.x.to_numpy(), ds.y
    groups = tables.patient_groups(ds.meta)
    train, test = tables.published_split(len(ds))
    network = PlainNetwork.load()
    f17 = list(network.features)
    z = StandardScaler().fit(ds.x[f17].to_numpy()[train]).transform(ds.x[f17].to_numpy())
    published_folds = list(StratifiedKFold(10).split(train, y[train]))
    outside = validate.fold_accuracy(chosen_network(), z[train], y[train], published_folds, jobs)
    inside = validate.fold_accuracy(recipe(), x[train], y[train], published_folds, jobs)
    ignoring = validate.fold_accuracy(recipe(), x, y, validate.random_folds(y, 10, repeats), jobs)
    by_patient = validate.fold_accuracy(recipe(), x, y, validate.patient_folds(y, groups, 10, repeats), jobs)
    nested = Parallel(jobs)(delayed(_nested)(x, y, f) for f in validate.patient_folds(y, groups, 10))

    source = ds.meta["source"].to_numpy()
    folds = validate.source_folds(y, source)
    known_source = cross_val_predict(recipe(), x, y, cv=validate.patient_folds(y, groups, 10), n_jobs=jobs)
    models = Parallel(jobs)(delayed(lambda t: clone(recipe()).fit(x[t], y[t]))(tr) for tr, _ in folds.values())
    by_source = {}
    hits = total = 0
    for (name, (_, rows)), model in zip(folds.items(), models, strict=True):
        answer = model.predict(x[rows])
        hits, total = hits + int((answer == y[rows]).sum()), total + len(rows)
        by_source[name] = {
            "n": len(rows),
            "accuracy_seen": float((known_source[rows] == y[rows]).mean()),
            "accuracy_unseen": float((answer == y[rows]).mean()),
            "balanced_seen": float(balanced_accuracy_score(y[rows], known_source[rows])),
            "balanced_unseen": float(balanced_accuracy_score(y[rows], answer)),
            "largest_class": float(np.bincount(y[rows]).max() / len(rows)),
        }
    seen_rows = np.concatenate([rows for _, rows in folds.values()])
    shared = np.isin(groups[test], groups[train])
    ok = network.predict(ds.x[f17].to_numpy()[test]) == y[test]
    return {
        "published_way": ev.mean_std(outside),
        "steps_inside_folds": ev.mean_std(inside),
        "all_images_random_folds": ev.mean_std(ignoring),
        "all_images_patient_folds": ev.mean_std(by_patient),
        "nested_choice": ev.mean_std([a for a, _ in nested]),
        "nested_chosen": [c for _, c in nested],
        "unseen_source": {
            "n": total,
            "accuracy": hits / total,
            "ci95": list(ev.wilson(hits, total)),
            "same_images_source_seen": float((known_source[seen_rows] == y[seen_rows]).mean()),
        },
        "by_source": by_source,
        "test_without_known_patients": {
            "n": int((~shared).sum()),
            "accuracy": float(ok[~shared].mean()),
            "known_patients_n": int(shared.sum()),
            "known_patients_accuracy": float(ok[shared].mean()),
        },
    }


def selection_score(ds: tables.Dataset, jobs: int) -> dict:
    """Backward selection scored on its own training rows, as in the course, or by cross-validation. Same folds."""
    x, y = ds.x.to_numpy(), ds.y
    folds = validate.patient_folds(y, tables.patient_groups(ds.meta), 5)
    train, _ = tables.published_split(len(ds))
    names = tables.published_ranking("SBS")
    best = StandardScaler().fit_transform(ds.x[names[:11]].iloc[train])  # 11 features: top of the published curve
    return {
        "training_rows": ev.mean_std(validate.fold_accuracy(recipe(), x, y, folds, jobs)),
        "cross_validated": ev.mean_std(validate.fold_accuracy(recipe(honest=True), x, y, folds, jobs)),
        "knn_11_features_on_training_rows": resubstitution_score()(best, y[train]),
        "knn_11_features_cross_validated": cross_validated_score()(best, y[train]),
    }


def _independence_weights(y: np.ndarray, source: np.ndarray) -> np.ndarray:
    """Weights that make class and source statistically independent (each cell gets the product of the margins)."""
    w = np.empty(len(y))
    for c in np.unique(y):
        for s in np.unique(source):
            cell = (y == c) & (source == s)
            if cell.any():
                w[cell] = (y == c).mean() * (source == s).mean() / cell.mean()
    return w


def shortcut(ds: tables.Dataset, jobs: int, seeds: int = 20) -> dict:
    """Does the network look at the skin or at the camera?"""
    train, test = tables.published_split(len(ds))
    y = ds.y
    groups = tables.patient_groups(ds.meta)
    folds = validate.patient_folds(y, groups, 5)
    f17 = list(PlainNetwork.load().features)
    names = tables.published_ranking("SBS")
    texture = ds.x[names].to_numpy()
    blind = _no_pixels(ds.meta)
    n_sources = blind.shape[1] - 3
    plain = [i for i, n in enumerate(names) if n not in SIZE_FEATURES]
    sets = {
        "source": blind[:, :n_sources],
        "sizes": blind[:, n_sources:],
        "source and sizes": blind,
        "texture": texture,
        "texture without the two features that grow with the crop": texture[:, plain],
        "texture, source and sizes": np.hstack([texture, blind]),
    }
    table = {}
    for name, x in sets.items():
        model = _forest(leaf=5 if x is blind or x.shape[1] < 20 else 3)
        cv = validate.fold_accuracy(model, x, y, folds, jobs)
        fitted = clone(model).fit(x[train], y[train])
        table[name] = {"cv": ev.mean_std(cv), "test": float(fitted.score(x[test], y[test]))}

    network = PlainNetwork.load()
    answer = network.predict(ds.x[f17].to_numpy()[test])
    no_pixels = _forest(leaf=5).fit(blind[train], y[train]).predict(blind[test])
    milk = (ds.meta["source"] == tables.MILK).to_numpy()
    on_milk = milk[test]
    guess = cross_val_predict(
        make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        texture,
        milk,
        cv=folds,
        method="predict_proba",
    )[:, 1]

    new = tables.load_new_images()
    scale = StandardScaler().fit(ds.x[f17].to_numpy()[train])
    z, z_new = scale.transform(ds.x[f17].to_numpy()), scale.transform(new.x[f17].to_numpy())
    weights = _independence_weights(y[train], milk[train])

    def fit(seed: int, w: np.ndarray | None) -> dict:
        clf = chosen_network(seed).fit(z[train], y[train], sample_weight=w)
        r_new, r_test = ev.report(new.y, clf.predict(z_new)), ev.report(y[test], clf.predict(z[test]))
        return {
            "new": r_new["accuracy"],
            "test": r_test["accuracy"],
            **{f"new_{s}": r_new["classes"][s]["recall"] for s in SYMBOLS},
        }

    runs = {
        "as published": pd.DataFrame(Parallel(jobs)(delayed(fit)(s, None) for s in range(seeds))),
        "class independent of source": pd.DataFrame(Parallel(jobs)(delayed(fit)(s, weights) for s in range(seeds))),
    }
    size = ds.meta["crop_px"].to_numpy(float)
    return {
        "what_is_known": table,
        "published_vs_no_pixels_on_test": {
            "published": float((answer == y[test]).mean()),
            "no_pixels": float((no_pixels == y[test]).mean()),
            **ev.mcnemar(y[test], answer, no_pixels),
        },
        "texture_tells_the_largest_source_auc": float(roc_auc_score(milk, guess)),
        "milk_test_images": int(on_milk.sum()),
        "milk_test_keratoses": int((y[test][on_milk] == 1).sum()),
        "milk_test_answers_keratosis": int((answer[on_milk] == 1).sum()),
        "other_test_images": int((~on_milk).sum()),
        "other_test_answers_keratosis": int((answer[~on_milk] == 1).sum()),
        "share_of_milk_in_training": {c.symbol: float(milk[train][y[train] == c.code].mean()) for c in CLASSES},
        "reweighting": {k: {c: ev.mean_std(v[c]) for c in v} for k, v in runs.items()},
        "spearman_with_crop_size": {n: float(spearmanr(ds.x[n], size)[0]) for n in names},
    }


def new_images(ds: tables.Dataset, jobs: int) -> dict:
    """The published network on 487 new images, no known patient or lesion in common."""
    new = tables.load_new_images()
    network = PlainNetwork.load()
    p = network.predict_proba(new.x[list(network.features)].to_numpy())
    old = pd.read_csv(tables.data_root() / tables.NEW_PREDICTIONS)
    out = ev.report(new.y, p.argmax(axis=1))
    out["largest_gap_to_published_probabilities"] = float(np.abs(p - old[[f"p_{s}" for s in SYMBOLS]].to_numpy()).max())
    out["malignant_or_benign"] = ev.malignant_or_benign(new.y, p)
    out["share_of_milk"] = float((new.meta["source"] == tables.MILK).mean())
    return out


def learning_curve(ds: tables.Dataset, jobs: int, repeats: int = 10) -> dict:
    """Accuracy on the published test set after training on a part of the training images (features fixed)."""
    train, test = tables.published_split(len(ds))
    names = tables.published_ranking("SBS")
    x17, x22 = ds.x[names[:N_CHOSEN]].to_numpy(), ds.x[names].to_numpy()
    y = ds.y
    models = {
        "network, 17 features": (make_pipeline(StandardScaler(), chosen_network()), x17),
        "forest, 22 features": (_forest(), x22),
    }
    shares = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)
    out: dict = {"images": [round(s * len(train)) for s in shares]}
    for name, (model, x) in models.items():

        def one(rows: np.ndarray, model=model, x=x) -> tuple[float, float]:
            fitted = clone(model).fit(x[train[rows]], y[train[rows]])
            return float(fitted.score(x[test], y[test])), float(fitted.score(x[train[rows]], y[train[rows]]))

        rows = []
        for share in shares:
            scores = np.array(Parallel(jobs)(delayed(one)(r) for r in validate.subsamples(y[train], share, repeats)))
            rows.append([*scores.mean(axis=0), *scores.std(axis=0)])
        a = np.array(rows)
        out[name] = {"test": a[:, 0].tolist(), "train": a[:, 1].tolist(), "test_std": a[:, 2].tolist()}
    return out


def features(ds: tables.Dataset, jobs: int, repeats: int = 100) -> dict:
    """Which of the 17 features the network needs: loss of accuracy after shuffling one column of the test set."""
    train, test = tables.published_split(len(ds))
    network = PlainNetwork.load()
    x = ds.x[list(network.features)].to_numpy()[test]
    y = ds.y[test]
    base = float((network.predict(x) == y).mean())
    rng = np.random.default_rng(0)
    drop = {}
    for j, name in enumerate(network.features):
        losses = []
        for _ in range(repeats):
            shuffled = x.copy()
            shuffled[:, j] = rng.permutation(shuffled[:, j])
            losses.append(base - float((network.predict(shuffled) == y).mean()))
        drop[name] = {"group": group_of(name), "loss": float(np.mean(losses)), "std": float(np.std(losses))}
    names = tables.published_ranking("ANOVA")
    z = StandardScaler().fit(ds.x[names].iloc[train]).transform(ds.x[names].iloc[train])
    orders = {m: tables.published_ranking(m, corrected=m == "FISHER") for m in METHODS if m != "RELIEF"}
    orders["RELIEF"] = [names[i] for i in rank("RELIEF", z, ds.y[train])]
    ranks = {n: {m: o.index(n) + 1 for m, o in orders.items()} for n in names}
    return {
        "base": base,
        "drop": drop,
        "ranks": ranks,
        "fisher": dict(zip(names, fisher_score(z, ds.y[train]).tolist(), strict=True)),
    }


def series(ds: tables.Dataset, jobs: int) -> dict:
    """18 of the 36 published series trained again with their full grids (LDA, KNN, decision tree)."""
    train, _ = tables.published_split(len(ds))
    old = tables.published_series()
    y = ds.y[train]
    tasks, published = [], []
    for method in METHODS:
        names = tables.published_ranking(method)
        z = StandardScaler().fit_transform(ds.x[names].iloc[train])
        for classifier in ("LDA", "KNN", "DT"):
            for n in range(2, len(names) + 1):
                tasks.append((classifier, z[:, :n]))
                row = old[(old["method"] == method) & (old["classifier"] == classifier) & (old["N"] == n)]
                published.append(float(row["ACC"].iloc[0]))

    def one(classifier: str, x: np.ndarray) -> float:
        clf, grid = FAMILIES[classifier]
        return float(GridSearchCV(clf, grid, cv=10, scoring="accuracy").fit(x, y).best_score_)

    now = np.array(Parallel(jobs)(delayed(one)(c, x) for c, x in tasks))
    gap = np.abs(np.round(now, 2) - np.array(published))
    return {
        "series": 18,
        "models": len(tasks),
        "fits": int(sum(np.prod([len(v) for v in FAMILIES[c][1].values()]) for c, _ in tasks) * 10),
        "same_to_two_decimals": int((gap < 0.005).sum()),
        "largest_gap": float(gap.max()),
    }


def correlation_filter(ds: tables.Dataset, jobs: int) -> dict:
    """What the filter of the script costs: 271 features cut to 22, 27, 41, 105 or left alone."""
    x, y = ds.x.to_numpy(), ds.y
    folds = validate.patient_folds(y, tables.patient_groups(ds.meta), 5, 2)
    filters = {
        "script, 0.9": CorrelationFilter(0.9, "all"),
        "kept only, 0.9": CorrelationFilter(0.9, "kept"),
        "kept only, 0.95": CorrelationFilter(0.95, "kept"),
        "kept only, 0.99": CorrelationFilter(0.99, "kept"),
        "none": CorrelationFilter(1.1, "kept"),
    }
    models = {"logistic regression": LogisticRegression(C=0.1, max_iter=3000), "forest": _forest()}
    out = {}
    for name, step in filters.items():
        z = StandardScaler().fit_transform(x)
        kept = int(clone(step).fit(z).support_.sum())
        scores = {
            m: ev.mean_std(validate.fold_accuracy(make_pipeline(StandardScaler(), clone(step), clf), x, y, folds, jobs))
            for m, clf in models.items()
        }
        out[name] = {"features": kept, **scores}
    return out


def mazda(ds: tables.Dataset, jobs: int) -> dict:
    """My features against MaZda: identities on the tables, then the 25 pictures of the repository.

    The pictures are smaller than the originals MaZda saw, so the crop is first brought to the size MaZda used. The
    comparison is meant for the 13 pictures that were made smaller by less than 40 percent.
    """
    root = tables.data_root()
    raw = pd.read_csv(root / tables._TABLES["extended"], sep=";")
    contrast, var = raw["S(1,0)Contrast"], raw["S(1,0)SumOfSqs"]
    energy = raw[[f"WavEn{b}_s-1" for b in ("LL", "LH", "HL", "HH")]].sum(axis=1)

    def gap(a, b) -> float:
        return float((np.abs(a - b) / np.abs(b)).median())

    identities = {
        "SumVarnc = 4 SumOfSqs - Contrast": gap(raw["S(1,0)SumVarnc"], 4 * var - contrast),
        "Correlat = 1 - Contrast / (2 SumOfSqs)": gap(raw["S(1,0)Correlat"], 1 - contrast / (2 * var)),
        "four Haar energies = energy of the image": gap(energy, (raw["Mean"] - 1) ** 2 + raw["Variance"]),
    }
    examples = tables.example_images(root)
    network = PlainNetwork.load()
    names = tables.published_ranking("ANOVA")

    def one(e) -> tuple[dict, float]:
        image = Image.open(root / e.file).convert("RGB")
        k = image.width / e.width
        box = Crop(round(e.x0 * k), round(e.y0 * k), round(e.x1 * k), round(e.y1 * k), e.mode)
        return extract(cut_gray(image, box, e.crop_px), distances=(1,)), box.side / e.crop_px

    pairs = Parallel(jobs)(delayed(one)(e) for e in examples.itertuples())
    own = pd.DataFrame([f for f, _ in pairs])
    scale = np.array([s for _, s in pairs])
    theirs = raw.iloc[examples["row"]].reset_index(drop=True)
    near = scale >= NEAR_NATIVE
    table = {}
    for n in names:
        a, b = own[n].to_numpy(), theirs[n].to_numpy(float)
        table[n] = {
            "group": group_of(n),
            "spearman_near": float(spearmanr(a[near], b[near])[0]),
            "spearman_all": float(spearmanr(a, b)[0]),
            "median_ratio_near": float(np.median(a[near] / b[near])),
            "own": [float(f"{v:.6g}") for v in a],
            "mazda": [float(v) for v in b],
        }
    f17 = list(network.features)
    p_own, p_theirs = network.predict(own[f17].to_numpy()), network.predict(theirs[f17].to_numpy(float))
    close = [n for n in names if table[n]["spearman_near"] >= 0.9]
    # which diagonal is rougher: the sign tells whether both programs mean the same diagonal by (1,1)
    rising, falling = "S(1,1)Contrast", "S(1,-1)Contrast"
    mine, his = np.log(own[rising] / own[falling]), np.log(theirs[rising] / theirs[falling])
    return {
        "identities_median_relative_gap": identities,
        "rows": len(raw),
        "pictures": len(examples),
        "near_native": int(near.sum()),
        "scale": [round(float(s), 3) for s in scale],
        "features": table,
        "features_with_rank_correlation_of_0.9": len(close),
        "median_rank_correlation_near": float(np.median([table[n]["spearman_near"] for n in names])),
        "diagonal_ratio_correlation": float(np.corrcoef(mine[near], his[near])[0, 1]),
        "same_answer_near": int((p_own == p_theirs)[near].sum()),
        "same_answer_all": int((p_own == p_theirs).sum()),
    }


def examples(ds: tables.Dataset, jobs: int) -> dict:
    """Probabilities for the 25 example pictures from networks that did not see them (ten folds)."""
    y = ds.y
    names = tables.published_ranking("SBS")[:N_CHOSEN]
    folds = validate.patient_folds(y, tables.patient_groups(ds.meta), 10)
    model = make_pipeline(StandardScaler(), chosen_network())
    p = cross_val_predict(model, ds.x[names].to_numpy(), y, cv=folds, method="predict_proba", n_jobs=jobs)
    e = tables.example_images()
    chosen = p[e["row"]]
    return {
        "hits": int((chosen.argmax(axis=1) == e["y"]).sum()),
        "pictures": {
            i: {"class": SYMBOLS[c], "probabilities": [round(float(v), 4) for v in q]}
            for i, c, q in zip(e["isic_id"], e["y"], chosen, strict=True)
        },
    }


def segmentation(ds: tables.Dataset, jobs: int, seeds: int = 8) -> dict:
    """Crops of the 25 pictures against the published ones, and the effect of the random start of GrabCut."""
    root = tables.data_root()
    e = tables.example_images(root)

    def one(r) -> tuple[float, float, float]:
        image = Image.open(root / r.file).convert("RGB")
        k = image.width / r.width
        published = Crop(round(r.x0 * k), round(r.y0 * k), round(r.x1 * k), round(r.y1 * k), r.mode)
        first = segment(image)
        same_mask = first.crops.get(int(r.candidate)) if r.candidate.isdigit() else None
        others = [segment(image, seed=s).crop for s in range(1, seeds)]
        return (
            box_iou(first.crop, published),
            box_iou(same_mask, published) if same_mask else float("nan"),
            min(box_iou(first.crop, c) for c in others),
        )

    a = np.array(Parallel(jobs)(delayed(one)(r) for r in e.itertuples()))
    return {
        "pictures": len(e),
        "automatic_iou_at_least_0.9": int((a[:, 0] >= 0.9).sum()),
        "automatic_iou_median": float(np.median(a[:, 0])),
        "same_mask_iou_min": float(np.nanmin(a[:, 1])),
        "same_mask_pictures": int(np.isfinite(a[:, 1]).sum()),
        "crops_that_depend_on_the_seed": int((a[:, 2] < 1).sum()),
        "worst_iou_between_seeds": float(a[:, 2].min()),
        "seeds": seeds,
    }


SECTIONS: dict[str, Callable[[tables.Dataset, int], dict]] = {
    "data": data,
    "reproduction": reproduction,
    "new_images": new_images,
    "examples": examples,
    "features": features,
    "segmentation": segmentation,
    "mazda": mazda,
    "shortcut": shortcut,
    "learning_curve": learning_curve,
    "correlation_filter": correlation_filter,
    "series": series,
    "leakage": leakage,
    "selection_score": selection_score,
    "spread": spread,
}


def _rounded(value):
    if isinstance(value, dict):
        return {str(k): _rounded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_rounded(v) for v in value]
    if isinstance(value, np.generic):
        value = value.item()
    return float(f"{value:.6g}") if isinstance(value, float) else value


def run(sections: list[str], path: Path, jobs: int = 2) -> dict:
    """Run the named sections and store them in the file, next to the sections that are already there."""
    unknown = set(sections) - set(SECTIONS)
    if unknown:
        raise ValueError(f"unknown sections: {sorted(unknown)}")
    # the network stops at its limit of 1000 iterations almost every time, one note in the README is enough
    warnings.filterwarnings("ignore", category=ConvergenceWarning)
    os.environ["PYTHONWARNINGS"] = "ignore"  # for the worker processes
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    ds = tables.load()
    for name in sections:
        start = time.time()
        with threadpool_limits(1):  # parallel work goes over folds, more threads only get in each other's way
            results[name] = _rounded(SECTIONS[name](ds, jobs))
        results.setdefault("run", {})[name] = {
            "seconds": round(time.time() - start, 1),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
        }
        path.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{name}: {results['run'][name]['seconds']} s", flush=True)
    return results
