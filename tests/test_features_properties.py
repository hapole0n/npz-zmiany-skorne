"""Properties that must hold for any image."""

import numpy as np
import pytest

from skintex.features import (
    autoregressive,
    cooccurrence,
    cooccurrence_matrix,
    extract,
    feature_names,
    gradient,
    group_of,
    haar_energy,
    run_length,
    run_length_matrix,
)
from skintex.features.runlength import DIRECTIONS, runs
from skintex.texture_map import contrast_map, variance_map


def test_names_match_the_table(ds):
    """My extractor gives all 271 columns of the training table, plus nothing that MaZda does not have."""
    names = feature_names()
    assert set(ds.x.columns) <= set(names)
    assert len(names) == len(set(names)) == 271


def test_autoregressive_model_finds_known_weights():
    """A field built with known weights gives them back."""
    theta = (0.6, -0.3, 0.45, 0.2)
    rng = np.random.default_rng(1)
    n = 260
    f = np.zeros((n, n + 2))
    noise = rng.normal(size=f.shape)
    for y in range(1, n):
        for x in range(1, n + 1):
            f[y, x] = (
                theta[0] * f[y, x - 1]
                + theta[1] * f[y - 1, x - 1]
                + theta[2] * f[y - 1, x]
                + theta[3] * f[y - 1, x + 1]
                + noise[y, x]
            )
    inner = f[20:, 1:-1]
    got = autoregressive(inner)
    assert [got[f"Teta{i}"] for i in (1, 2, 3, 4)] == pytest.approx(theta, abs=0.015)
    assert got["Sigma"] * inner.std() == pytest.approx(1.0, abs=0.02)


def test_haar_keeps_the_energy(noise):
    e = haar_energy(noise)
    total = (noise.astype(float) ** 2).mean()
    assert sum(e[f"WavEn{b}_s-1"] for b in ("LL", "LH", "HL", "HH")) == pytest.approx(total, rel=1e-12)
    second = sum(e[f"WavEn{b}_s-2"] for b in ("LL", "LH", "HL", "HH"))
    assert second == pytest.approx(e["WavEnLL_s-1"], rel=1e-12)


def test_haar_orientation():
    """LH reacts to horizontal stripes, HL to vertical ones."""
    stripes = np.zeros((32, 32), np.uint8)
    stripes[::2] = 200
    e, t = haar_energy(stripes, 1), haar_energy(stripes.T, 1)
    assert e["WavEnLH_s-1"] == 10000 and e["WavEnHL_s-1"] == 0
    assert t["WavEnHL_s-1"] == 10000 and t["WavEnLH_s-1"] == 0


@pytest.mark.parametrize("direction", DIRECTIONS)
def test_runs_cover_the_image(noise, direction):
    levels = noise >> 4
    values, lengths = runs(levels, direction)
    assert lengths.sum() == levels.size
    assert np.array_equal(np.bincount(values, lengths, 16), np.bincount(levels.ravel(), minlength=16))


def test_transposed_image_swaps_directions(noise):
    levels = noise >> 2
    a = run_length(run_length_matrix(levels, "Horzl", 64))
    assert a == run_length(run_length_matrix(levels.T, "Vertl", 64))
    assert (cooccurrence_matrix(levels, 1, 0, 64) == cooccurrence_matrix(levels.T, 0, 1, 64)).all()


def test_y_axis_points_up():
    """Offset (1,1) pairs a pixel with the RIGHT UPPER neighbour, as in MaZda."""
    image = np.array([[0, 1], [1, 0]])
    assert cooccurrence_matrix(image, 1, 1, 2).tolist() == [[0, 0], [0, 2]]
    assert cooccurrence_matrix(image, 1, -1, 2).tolist() == [[2, 0], [0, 0]]


def test_constant_image():
    f = extract(np.full((32, 32), 100, np.uint8))
    assert f["Mean"] == 101 and f["Variance"] == 0 and f["GrNonZeros"] == 0
    assert f["S(1,0)AngScMom"] == 1 and f["S(1,0)Contrast"] == 0 and f["S(1,0)Entropy"] == 0
    assert f["Horzl_LngREmph"] == 32**2 and all(np.isfinite(list(f.values())))


def test_same_identities_as_in_the_tables(noise):
    c = cooccurrence(cooccurrence_matrix(noise >> 2, 1, 0, 64))
    assert c["SumVarnc"] == pytest.approx(4 * c["SumOfSqs"] - c["Contrast"], rel=1e-9)
    assert c["Correlat"] == pytest.approx(1 - c["Contrast"] / (2 * c["SumOfSqs"]), rel=1e-9)


def test_gradient_of_a_ramp():
    ramp = np.tile(np.arange(16), (16, 1))
    g = gradient(ramp)
    assert g["GrMean"] == 2 and g["GrVariance"] == 0 and g["GrNonZeros"] == 1


def test_contrast_map_averages_to_the_feature(noise):
    levels = noise >> 2
    mine = contrast_map(noise, 9)[5:-5, 5:-5].mean()
    pair = [cooccurrence(cooccurrence_matrix(levels, *d, 64))["Contrast"] for d in ((1, 0), (0, 1))]
    assert mine == pytest.approx(np.mean(pair), rel=0.05)
    assert (variance_map(np.full((20, 20), 9, np.uint8)) < 1e-9).all()


def test_wrong_input_is_refused(noise):
    with pytest.raises(TypeError):
        extract(noise.astype(float))
    with pytest.raises(ValueError, match="grey image"):
        extract(np.zeros((8, 8), np.uint8))
    with pytest.raises(ValueError, match="does not fit"):
        cooccurrence_matrix(np.zeros((4, 4), int), 5, 0, 2)
    with pytest.raises(ValueError, match="not a texture feature"):
        group_of("patient")
