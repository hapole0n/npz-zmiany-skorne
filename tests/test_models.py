"""The published network and the scores."""

import json

import numpy as np
import pandas as pd
import pytest

from skintex import evaluate, tables
from skintex.classes import SYMBOLS
from skintex.models import FAMILIES, PlainNetwork, chosen_network, recipe


@pytest.fixture(scope="module")
def network():
    return PlainNetwork.load()


def test_published_result(network, ds, split):
    """313 of 726 and the confusion matrix from the report."""
    test = split[1]
    r = evaluate.report(ds.y[test], network.predict(ds.x[list(network.features)].to_numpy()[test]))
    assert r["hits"] == 313 and r["n"] == 726
    assert r["confusion"] == [
        [91, 19, 51, 12, 6],
        [28, 61, 24, 16, 21],
        [35, 27, 71, 9, 14],
        [8, 21, 9, 47, 26],
        [10, 22, 22, 33, 43],
    ]


def test_probabilities_of_new_images(network, root):
    """Every one of the 487 x 5 published probabilities."""
    new = tables.load_new_images()
    old = pd.read_csv(root / tables.NEW_PREDICTIONS)
    p = network.predict_proba(new.x[list(network.features)].to_numpy())
    assert np.abs(p - old[[f"p_{s}" for s in SYMBOLS]].to_numpy()).max() < 1e-5
    assert (p.argmax(axis=1) == new.y).sum() == 197


def test_network_is_small_and_plain(network, tmp_path):
    assert network.n_parameters == 235
    assert list(network.features) == tables.published_ranking("SBS")[:17]
    network.save(tmp_path / "copy.json")
    again = PlainNetwork.load(tmp_path / "copy.json")
    one = {n: float(i) for i, n in enumerate(network.features)}
    assert np.array_equal(network.predict_proba(one), again.predict_proba(one))
    assert json.loads((tmp_path / "copy.json").read_text())["info"]["name"] == "17_SBS_MLP"


def test_copy_equals_scikit_learn(training):
    names, z, y = training
    clf = chosen_network(max_iter=60).fit(z[:, :6], y)
    plain = PlainNetwork.from_sklearn(clf, names[:6], np.zeros(6), np.ones(6), {})
    assert np.allclose(plain.predict_proba(z[:, :6]), clf.predict_proba(z[:, :6]), atol=1e-12)


def test_retraining_stays_close(ds, split, network):
    """The optimiser stops at its limit of iterations, so another computer may differ by a few images."""
    train, test = split
    x = network.standardise(ds.x[list(network.features)].to_numpy())
    score = chosen_network().fit(x[train], ds.y[train]).score(x[test], ds.y[test])
    assert score == pytest.approx(313 / 726, abs=0.02)


def test_recipe_does_not_look_at_the_test_rows(ds, split):
    """Other values in the test rows must not change what was learnt."""
    train = split[0][:400]
    x = ds.x.to_numpy()
    a = recipe(chosen_network(max_iter=30), method="anova").fit(x[train], ds.y[train])
    assert a[:-1].transform(x[:5]).shape == (5, 17)
    changed = x.copy()
    changed[split[1]] = 0
    b = recipe(chosen_network(max_iter=30), method="anova").fit(changed[train], ds.y[train])
    assert np.array_equal(a.predict_proba(x[:50]), b.predict_proba(x[:50]))


def test_grids_are_those_of_the_course(root):
    published = json.loads((root / "rozszerzenie/lab5_trenowanie/sprawozdanie/dane.json").read_text(encoding="utf-8"))
    for name, (_, grid) in FAMILIES.items():
        assert np.prod([len(v) for v in grid.values()]) == published["siatki"][name]["kombinacje"]


def test_wilson_interval():
    assert evaluate.wilson(313, 726) == pytest.approx((0.3956, 0.4674), abs=5e-5)
    assert evaluate.wilson(0, 10)[0] == 0 and evaluate.wilson(10, 10)[1] == pytest.approx(1)
    with pytest.raises(ValueError):
        evaluate.wilson(3, 0)


def test_mcnemar_and_calibration():
    y = np.zeros(20, int)
    first, second = y.copy(), y.copy()
    first[:1], second[5:14] = 1, 1
    r = evaluate.mcnemar(y, first, second)
    assert (r["only_first"], r["only_second"]) == (9, 1)
    assert r["p"] == pytest.approx(22 / 1024)
    sure = np.eye(5)[y]
    assert evaluate.calibration_error(y, sure) == 0
    assert evaluate.calibration_error(y + 1, sure) == 1


def test_two_groups():
    p = np.array([[0.9, 0.1, 0, 0, 0], [0.1, 0.1, 0.8, 0, 0], [0, 0.6, 0.1, 0.1, 0.2], [0.2, 0, 0, 0.4, 0.4]])
    r = evaluate.malignant_or_benign(np.array([0, 2, 4, 3]), p)
    assert r["sensitivity"] == pytest.approx(2 / 3) and r["specificity"] == 1 and r["auc"] == 1
