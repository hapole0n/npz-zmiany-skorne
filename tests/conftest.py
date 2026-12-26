"""Shared data. The tables are read once per session."""

import numpy as np
import pytest
from sklearn.preprocessing import StandardScaler

from skintex import tables
from skintex.preprocess import CorrelationFilter


@pytest.fixture(scope="session")
def root():
    return tables.data_root()


@pytest.fixture(scope="session")
def ds(root):
    return tables.load(root=root)


@pytest.fixture(scope="session")
def split(ds):
    return tables.published_split(len(ds))


@pytest.fixture(scope="session")
def training(ds, split):
    """Names, standard scores and classes of the training part after the correlation filter."""
    train, _ = split
    z = StandardScaler().fit_transform(ds.x.iloc[train])
    keep = CorrelationFilter(0.9).fit(z).support_
    return [n for n, k in zip(ds.x.columns, keep, strict=True) if k], z[:, keep], ds.y[train]


@pytest.fixture(scope="session")
def noise():
    """A smooth random picture, 8 bits."""
    rng = np.random.default_rng(7)
    a = rng.normal(size=(96, 96))
    for axis in (0, 1):
        a = sum(np.roll(a, k, axis) for k in range(4))
    a = (a - a.min()) / (a.max() - a.min())
    return (a * 255).astype(np.uint8)
