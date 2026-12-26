"""My definitions against the numbers that MaZda 4.6 wrote."""

import numpy as np
import pandas as pd
import pytest
from PIL import Image
from scipy.stats import spearmanr

from skintex import tables
from skintex.features import extract
from skintex.segment import Crop, cut_gray


@pytest.fixture(scope="module")
def raw(root):
    return pd.read_csv(root / tables._TABLES["extended"], sep=";")


def test_identities_hold_in_every_row(raw):
    """Symmetric matrices, one formula of the correlation: true for all 2417 images and 20 matrices."""
    for name in [c[: -len("Contrast")] for c in raw.columns if c.endswith("Contrast")]:
        contrast, var = raw[name + "Contrast"], raw[name + "SumOfSqs"]
        assert np.allclose(raw[name + "SumVarnc"], 4 * var - contrast, rtol=1e-5)
        assert np.allclose(raw[name + "Correlat"], 1 - contrast / (2 * var), rtol=1e-5)


def test_levels_are_numbered_from_one(raw):
    """Haar energies add up to the energy of the image only when one is taken away from the mean."""
    bands = raw[[f"WavEn{b}_s-1" for b in ("LL", "LH", "HL", "HH")]].sum(axis=1)
    from_zero, from_one = raw["Mean"] ** 2 + raw["Variance"], (raw["Mean"] - 1) ** 2 + raw["Variance"]
    assert (bands / from_one - 1).abs().median() < 1e-5
    assert (bands / from_zero - 1).abs().median() > 0.01


def test_areas_give_the_neighbourhoods(raw, ds):
    """Gradient: border of one pixel. Autoregressive model: one row above, one column on both sides."""
    n = ds.meta["crop_px"].to_numpy(float)
    assert np.allclose(raw["_AreaGr"], (n - 2) ** 2, rtol=1e-5)
    assert np.allclose(raw["_AreaARM"], (n - 1) * (n - 2), rtol=1e-5)
    assert np.allclose(raw["_Area_S(1,0)"], 2 * n * (n - 1), rtol=1e-5)


def test_entropies_are_decimal(raw):
    """64 x 64 cells give at most log10(4096) = 3.6. In bits the values would be about three times larger."""
    top = raw[[c for c in raw.columns if c.endswith(")Entropy")]].max().max()
    assert 2.5 < top < np.log10(4096)


def test_pictures_of_the_repository(root, raw):
    """Pictures reduced by less than 40 percent, crop brought back to the size that MaZda saw."""
    e = tables.example_images(root)
    own, scale = [], []
    for r in e.itertuples():
        image = Image.open(root / r.file).convert("RGB")
        k = image.width / r.width
        box = Crop(round(r.x0 * k), round(r.y0 * k), round(r.x1 * k), round(r.y1 * k), r.mode)
        scale.append(box.side / r.crop_px)
        if scale[-1] >= 0.6:
            own.append(extract(cut_gray(image, box, r.crop_px), distances=(1,)))
    near = np.array(scale) >= 0.6
    own = pd.DataFrame(own)
    theirs = raw.iloc[e["row"][near]].reset_index(drop=True)
    assert len(own) == 13
    assert np.allclose(own["Mean"], theirs["Mean"], rtol=0.01)
    assert np.allclose(own["Variance"], theirs["Variance"], rtol=0.05)
    strong = ("S(1,0)SumEntrp", "S(1,0)Correlat", "S(1,0)AngScMom", "S(0,1)Contrast", "Horzl_RLNonUni")
    for name in strong:
        assert spearmanr(own[name], theirs[name])[0] > 0.94, name
    # orientation: which of two directions is rougher must agree
    pairs = ("S(1,0)Contrast", "S(0,1)Contrast"), ("S(1,1)Contrast", "S(1,-1)Contrast"), ("WavEnLH_s-1", "WavEnHL_s-1")
    for a, b in pairs:
        r = np.corrcoef(np.log(own[a] / own[b]), np.log(theirs[a] / theirs[b]))[0, 1]
        assert r > 0.8, (a, b)
