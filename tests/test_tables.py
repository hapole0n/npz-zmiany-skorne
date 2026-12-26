"""The tables of the repository and the steps from 306 columns to 22 features."""

import numpy as np
import pandas as pd
import pytest
from sklearn.preprocessing import StandardScaler

from skintex import tables
from skintex.preprocess import CorrelationFilter


def test_sizes(ds):
    assert ds.x.shape == (2417, 271)
    assert np.bincount(ds.y).tolist() == [542, 498, 532, 415, 430]
    assert tables.load("first").x.shape == (1999, 271)
    new = tables.load_new_images()
    assert np.bincount(new.y).tolist() == [100, 100, 100, 87, 100]


def test_new_images_share_nothing_with_the_table(ds):
    new = tables.load_new_images()
    assert not set(new.meta["isic_id"]) & set(ds.meta["isic_id"])


def test_split_is_the_published_one(ds, split, root):
    for part, rows in zip(("train", "test"), split, strict=True):
        old = pd.read_csv(root / f"rozszerzenie/lab4_przetwarzanie_selekcja/wyniki/legenda_{part}.csv")
        assert (old["isic_id"].to_numpy() == ds.meta["isic_id"].to_numpy()[rows]).all()
        assert (old["klasa"].to_numpy() == ds.y[rows]).all()


def test_scaling_is_the_published_one(ds, split, root):
    scaler = StandardScaler().fit(ds.x.iloc[split[0]])
    for name, mine in (("MEANS", scaler.mean_), ("VARIANCES", scaler.var_)):
        old = pd.read_csv(root / tables.PREPROCESSED / f"{name}.csv", header=None)[0].to_numpy()
        assert np.allclose(old, mine, rtol=1e-9)


def test_filter_gives_the_published_features(training, root):
    names, z, _ = training
    old = pd.read_csv(root / tables.PREPROCESSED / "DATA_TRAIN.csv", sep=";")
    assert names == list(old.columns[:-1]) and len(names) == 22
    assert np.abs(old[names].to_numpy() - z).max() < 1e-4


def test_filter_leaves_no_strong_correlation():
    rng = np.random.default_rng(0)
    a, b = rng.normal(size=(2, 500))
    x = np.column_stack([a, a + 0.1 * b, b, -a, np.ones(500)])
    f = CorrelationFilter(0.9).fit(x)
    assert f.support_.tolist() == [True, False, True, False, False]
    assert f.transform(x).shape == (500, 2)


def test_two_ways_of_comparing():
    """c resembles b, b resembles a, c does not resemble a. The script drops c because of b, which is gone already."""
    rng = np.random.default_rng(0)
    a, n1, n2 = rng.normal(size=(3, 4000))
    b = a + 0.45 * n1
    c = b + 0.45 * n2
    x = np.column_stack([a, b, c])
    r = np.abs(np.corrcoef(x, rowvar=False))
    assert r[0, 1] > 0.9 and r[1, 2] > 0.9 and r[0, 2] < 0.9
    assert CorrelationFilter(0.9, "all").fit(x).support_.tolist() == [True, False, False]
    assert CorrelationFilter(0.9, "kept").fit(x).support_.tolist() == [True, False, True]
    with pytest.raises(ValueError, match="compare_with"):
        CorrelationFilter(compare_with="none").fit(x)


def test_patient_groups():
    meta = pd.DataFrame({"patient_id": ["p1", "p1", None, None, None], "lesion_id": [None, "l1", "l1", "l2", None]})
    g = tables.patient_groups(meta)
    assert g[0] == g[1] == g[2]
    assert len({g[0], g[3], g[4]}) == 3


def test_published_split_mixes_patients(ds, split):
    g = tables.patient_groups(ds.meta)
    train, test = split
    assert np.isin(g[test], g[train]).sum() == 45
    assert len(np.unique(g)) == 2303


def test_missing_tables_are_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("SKINTEX_DATA", str(tmp_path))
    assert tables.data_root() == tmp_path
    with pytest.raises(FileNotFoundError):
        tables.load()


def test_one_place_has_one_name(ds):
    """The hospital in Barcelona (337 and 57 images) and the university in Vienna (26 and 24) have two names in ISIC."""
    counts = ds.meta["source"].value_counts()
    assert counts[counts.index.str.contains("Barcelona")].tolist() == [394]
    assert counts[counts.index.str.contains("Vienna")].tolist() == [50]


def test_known_patients(ds):
    patient, lesion = ds.meta["patient_id"].notna(), ds.meta["lesion_id"].notna()
    assert (patient.sum(), (lesion & ~patient).sum(), (~lesion & ~patient).sum()) == (783, 1305, 329)
    new = tables.load_new_images().meta
    assert new["patient_id"].notna().sum() == 1
    for column in ("patient_id", "lesion_id"):
        assert not set(new[column].dropna()) & set(ds.meta[column].dropna())
