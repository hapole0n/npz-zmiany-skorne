"""Folds."""

import numpy as np

from skintex import tables, validate
from skintex.experiments import _independence_weights


def test_patient_never_on_both_sides(ds):
    g = tables.patient_groups(ds.meta)
    folds = validate.patient_folds(ds.y, g, 10)
    assert len(folds) == 10
    for train, test in folds:
        assert not set(g[train]) & set(g[test])
    assert np.array_equal(np.sort(np.concatenate([t for _, t in folds])), np.arange(len(ds)))


def test_unseen_source(ds):
    source = ds.meta["source"].to_numpy()
    folds = validate.source_folds(ds.y, source)
    assert set(folds) == {
        "MILK study team",
        "Anonymous",
        "Hospital Clínic de Barcelona",
        "Memorial Sloan Kettering Cancer Center",
        "Hospital Italiano de Buenos Aires",
    }
    for name, (train, test) in folds.items():
        assert (source[test] == name).all() and not (source[train] == name).any()


def test_random_splits_differ_from_the_published_one(ds, split):
    folds = validate.random_splits(len(ds), 3)
    assert all(len(te) == 726 and set(te) != set(split[1]) for _, te in folds)


def test_subsamples_keep_the_classes(ds):
    parts = validate.subsamples(ds.y, 0.1, 4)
    assert len(parts) == 4 and all(len(np.unique(ds.y[p])) == 5 for p in parts)
    assert len(validate.subsamples(ds.y, 1.0, 4)) == 1


def test_weights_make_class_and_source_independent():
    rng = np.random.default_rng(0)
    source = rng.integers(0, 2, 900)
    y = np.where(rng.random(900) < 0.7, source, rng.integers(0, 3, 900))
    w = _independence_weights(y, source)
    total = w.sum()
    for c in range(3):
        for s in range(2):
            joint = w[(y == c) & (source == s)].sum() / total
            assert np.isclose(joint, w[y == c].sum() / total * w[source == s].sum() / total)
