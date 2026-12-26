"""Segmentation, prediction and the command line."""

import json

import cv2
import numpy as np
import pytest
from PIL import Image

from skintex import tables
from skintex.cli import main
from skintex.predict import predict_image
from skintex.segment import Crop, box_iou, cut_gray, iou, largest_square, segment


def _picture(centre=(250, 180), axes=(90, 60), size=(500, 380)):
    """Pale skin with noise and one dark ellipse."""
    rng = np.random.default_rng(0)
    a = np.full((size[1], size[0], 3), (225, 180, 160), float)
    truth = cv2.ellipse(np.zeros((size[1], size[0]), np.uint8), centre, axes, 20, 0, 360, 1, -1).astype(bool)
    a[truth] = (95, 60, 50)
    a = cv2.GaussianBlur(a, (0, 0), 2) + rng.normal(0, 4, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), truth


def test_ellipse_is_found():
    image, truth = _picture()
    s = segment(image)
    assert iou(s.mask, truth) > 0.93
    assert s.crop.mode == "Z"
    ys, xs = np.nonzero(truth)
    assert s.crop.x0 < xs.min() and s.crop.x1 > xs.max() and s.crop.y0 < ys.min() and s.crop.y1 > ys.max()


def test_lesion_cut_by_the_border_gives_a_square_inside():
    image, truth = _picture(centre=(60, 190), axes=(150, 120))
    s = segment(image)
    c = s.crop
    assert c.mode == "T"
    assert truth[c.y0 : c.y1, c.x0 : c.x1].mean() > 0.9


def test_hair_is_ignored():
    image, truth = _picture()
    hairy = np.array(image)
    for k in range(6):
        cv2.line(hairy, (20 + 70 * k, 0), (90 + 70 * k, 379), (40, 25, 20), 2)
    s = segment(Image.fromarray(hairy))
    assert s.hair.mean() > 0.005 and iou(s.mask, truth) > 0.85


def test_same_picture_same_answer():
    image, _ = _picture()
    cv2.setRNGSeed(5)
    first = segment(image)
    cv2.setRNGSeed(77)
    second = segment(image)
    assert first.crop == second.crop and all((first.masks[i] == second.masks[i]).all() for i in first.masks)


def test_largest_square():
    m = np.zeros((60, 80), bool)
    m[10:40, 20:71] = True
    assert largest_square(m, 1.0) == (30, 10, 30)
    assert largest_square(np.zeros((5, 5), bool)) is None


def test_crops_of_the_repository(root):
    """The mask named in the published table gives the published square again."""
    e = tables.example_images(root)
    e = e[e["candidate"].str.isdigit()].iloc[::4]
    for r in e.itertuples():
        image = Image.open(root / r.file).convert("RGB")
        k = image.width / r.width
        published = Crop(round(r.x0 * k), round(r.y0 * k), round(r.x1 * k), round(r.y1 * k), r.mode)
        assert box_iou(segment(image).crops[int(r.candidate)], published) > 0.85, r.isic_id


def test_cut_gray():
    image = Image.fromarray(np.dstack([np.full((40, 40), v, np.uint8) for v in (200, 100, 50)]))
    g = cut_gray(image, Crop(5, 5, 25, 25, "Z"))
    assert g.shape == (20, 20) and (g == round(0.299 * 200 + 0.587 * 100 + 0.114 * 50)).all()
    assert cut_gray(image, Crop(5, 5, 25, 25, "Z"), 64).shape == (64, 64)


def test_prediction_and_command_line(root, capsys):
    path = root / "docs/przyklady/1_ISIC_0022214.jpg"
    p = predict_image(path)
    assert p.probabilities.sum() == pytest.approx(1) and (p.probabilities >= 0).all()
    assert main(["predict", str(path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert "not a medical device" in out["warning"] and set(out["probabilities"]) == {"N", "SK", "MM", "SCC", "BCC"}
    assert main(["reproduce"]) == 0
    text = capsys.readouterr().out
    assert "313 of 726" in text and "197 of 487" in text
    assert main(["features", str(path)]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 271
