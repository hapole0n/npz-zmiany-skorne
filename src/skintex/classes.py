"""The five classes of the project, in the order used in every table (column ``F``)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LesionClass:
    """One lesion type: code in the tables, short symbol, names and the clinical group."""

    code: int
    symbol: str
    en: str
    pl: str
    malignant: bool


CLASSES: tuple[LesionClass, ...] = (
    LesionClass(0, "N", "nevus", "znamię barwnikowe", False),
    LesionClass(1, "SK", "seborrheic keratosis", "brodawka łojotokowa", False),
    LesionClass(2, "MM", "melanoma", "czerniak złośliwy", True),
    LesionClass(3, "SCC", "squamous cell carcinoma", "rak kolczystokomórkowy", True),
    LesionClass(4, "BCC", "basal cell carcinoma", "rak podstawnokomórkowy", True),
)

SYMBOLS: tuple[str, ...] = tuple(c.symbol for c in CLASSES)
N_CLASSES = len(CLASSES)
MALIGNANT: tuple[int, ...] = tuple(c.code for c in CLASSES if c.malignant)
