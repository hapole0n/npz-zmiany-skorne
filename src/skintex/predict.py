"""From a picture to five probabilities, without MaZda. A demonstration, not a diagnosis."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from .classes import CLASSES
from .features import extract
from .models import PlainNetwork
from .segment import Crop, Segmentation, cut_gray, segment

WARNING = "Course project, not a medical device. Four of ten answers are right on test images."


@dataclass(frozen=True)
class Prediction:
    """Everything that was computed on the way from the picture to the answer."""

    segmentation: Segmentation
    crop: Crop
    gray: np.ndarray
    features: dict[str, float]
    probabilities: np.ndarray

    @property
    def code(self) -> int:
        """Code of the most probable class."""
        return int(self.probabilities.argmax())

    def as_dict(self) -> dict:
        """Short summary for printing."""
        return {
            "answer": CLASSES[self.code].en,
            "probabilities": {c.symbol: round(float(self.probabilities[c.code]), 4) for c in CLASSES},
            "crop": [self.crop.x0, self.crop.y0, self.crop.x1, self.crop.y1],
            "crop_mode": self.crop.mode,
            "side_px": int(self.gray.shape[0]),
            "masks_agree": round(self.segmentation.agreement, 3),
            "warning": WARNING,
        }


def predict_image(
    source: str | Path | Image.Image, side: int | None = None, model: PlainNetwork | None = None
) -> Prediction:
    """Segment, crop, compute the texture features and ask the network.

    ``side`` resizes the crop. Texture depends on the scale: use it when the picture was made smaller than the original.
    """
    image = source if isinstance(source, Image.Image) else Image.open(source)
    image = image.convert("RGB")
    network = model or PlainNetwork.load()
    found = segment(image)
    gray = cut_gray(image, found.crop, side)
    features = extract(gray)
    return Prediction(found, found.crop, gray, features, network.predict_proba(features)[0])
