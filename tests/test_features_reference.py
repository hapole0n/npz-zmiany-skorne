"""Features against published reference values and against scikit-image."""

import numpy as np
import pytest

from skintex.features import cooccurrence, cooccurrence_matrix, run_length, run_length_matrix
from skintex.features.firstorder import moments, percentile
from skintex.features.runlength import DIRECTIONS

X = -1  # voxel outside the region of interest

# Digital phantom of the Image Biomarker Standardisation Initiative, four slices of 4 x 5 voxels
PHANTOM = np.array(
    [
        [[1, 4, 4, 1, 1], [1, 4, 6, 1, 1], [4, 1, 6, 4, 1], [4, 4, 6, 4, 1]],
        [[1, 4, 4, 1, 1], [1, 1, 6, 1, 1], [X, 1, 3, 1, 1], [4, 4, 6, 1, 1]],
        [[1, 4, 4, X, X], [1, 1, 1, 1, 1], [1, 1, X, 1, 1], [1, 1, 6, 1, 1]],
        [[1, 4, 4, X, X], [1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [1, 1, 6, 1, 1]],
    ]
)


def _average(function):
    """Mean over the slices and the four directions: the method "2D, averaged" of the benchmark."""
    rows = [function(np.where(s >= 0, s, 0), s >= 0) for s in PHANTOM]
    flat = [d for r in rows for d in r]
    return {k: float(np.mean([d[k] for d in flat])) for k in flat[0]}


def test_phantom_intensity_statistics():
    values = PHANTOM[PHANTOM >= 0]
    assert len(values) == 74
    mean, var, skew, kurt = moments(values)
    assert mean == pytest.approx(2.15, abs=0.005)
    assert var == pytest.approx(3.05, abs=0.005)
    assert skew == pytest.approx(1.08, abs=0.005)
    assert kurt == pytest.approx(-0.355, abs=0.0005)
    assert (percentile(values, 10), percentile(values, 90)) == (1, 4)


def test_phantom_cooccurrence():
    got = _average(
        lambda s, m: [
            cooccurrence(cooccurrence_matrix(s, dx, dy, 7, m)) for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1))
        ]
    )
    bits = np.log2(10)  # the benchmark uses bits, MaZda decimal logarithms
    expected = {
        "AngScMom": (0.368, 1, 0),
        "Contrast": (5.28, 1, 0),
        "Correlat": (-0.0121, 1, 0),
        "SumOfSqs": (2.69, 1, 0),
        "InvDfMom": (0.619, 1, 0),
        "SumAverg": (4.28, 1, 2),  # level 1 of the phantom is number 2 when level 0 counts as 1
        "SumVarnc": (5.47, 1, 0),
        "SumEntrp": (1.60, bits, 0),
        "Entropy": (2.05, bits, 0),
        "DifVarnc": (2.90, 1, 0),
        "DifEntrp": (1.40, bits, 0),
    }
    for name, (value, scale, shift) in expected.items():
        assert got[name] * scale - shift == pytest.approx(value, rel=0.004), name


def test_phantom_run_length():
    got = _average(lambda s, m: [run_length(run_length_matrix(s, d, 7, m)) for d in DIRECTIONS])
    expected = {"GLevNonU": 5.20, "RLNonUni": 6.12, "LngREmph": 3.78, "ShrtREmp": 0.641, "Fraction": 0.627}
    for name, value in expected.items():
        assert got[name] == pytest.approx(value, rel=0.004), name


def test_haralick_example():
    """The 4 x 4 example of Haralick, Shanmugam and Dinstein (1973), all four matrices."""
    image = np.array([[0, 0, 1, 1], [0, 0, 1, 1], [0, 2, 2, 2], [2, 2, 3, 3]])
    horizontal = [[4, 2, 1, 0], [2, 4, 0, 0], [1, 0, 6, 1], [0, 0, 1, 2]]
    vertical = [[6, 0, 2, 0], [0, 4, 2, 0], [2, 2, 2, 2], [0, 0, 2, 0]]
    falling = [[2, 1, 3, 0], [1, 2, 1, 0], [3, 1, 0, 2], [0, 0, 2, 0]]
    rising = [[4, 1, 0, 0], [1, 2, 2, 0], [0, 2, 4, 1], [0, 0, 1, 0]]
    assert cooccurrence_matrix(image, 1, 0, 4).tolist() == horizontal
    assert cooccurrence_matrix(image, 0, 1, 4).tolist() == vertical
    assert cooccurrence_matrix(image, 1, -1, 4).tolist() == falling
    assert cooccurrence_matrix(image, 1, 1, 4).tolist() == rising


def test_galloway_example():
    """Run length matrices counted by hand for a 4 x 4 image."""
    image = np.array([[0, 1, 2, 3], [0, 2, 3, 3], [2, 1, 1, 1], [3, 0, 3, 0]])
    assert run_length_matrix(image, "Horzl", 4).tolist() == [[4, 0, 0], [1, 0, 1], [3, 0, 0], [3, 1, 0]]
    assert run_length_matrix(image, "Vertl", 4).tolist() == [[2, 1], [4, 0], [3, 0], [3, 1]]
    assert run_length_matrix(image, "45dgr", 4).tolist() == [[4, 0, 0], [4, 0, 0], [0, 0, 1], [3, 1, 0]]
    assert run_length_matrix(image, "135dr", 4).tolist() == [[4], [4], [3], [5]]


@pytest.mark.parametrize("distance", [1, 2, 5])
def test_against_scikit_image(noise, distance):
    skimage = pytest.importorskip("skimage.feature")
    levels = noise >> 2
    # angles of scikit-image: 0 is a step to the right, pi/2 a step down (rows), so pi/4 is the falling diagonal
    for angle, (dx, dy) in ((0, (1, 0)), (np.pi / 2, (0, 1))):
        theirs = skimage.graycomatrix(levels, [distance], [angle], levels=64, symmetric=True)
        mine = cooccurrence_matrix(levels, dx * distance, dy * distance, 64)
        assert (theirs[:, :, 0, 0] == mine).all()
        theirs = skimage.graycomatrix(levels, [distance], [angle], levels=64, symmetric=True, normed=True)
        got = cooccurrence(mine)
        for theirs_name, name in (
            ("contrast", "Contrast"),
            ("correlation", "Correlat"),
            ("homogeneity", "InvDfMom"),
            ("ASM", "AngScMom"),
        ):
            assert skimage.graycoprops(theirs, theirs_name)[0, 0] == pytest.approx(got[name], rel=1e-9)
