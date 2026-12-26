"""Loading of the published tables: MaZda features of the crops and the metadata of the images."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

LABEL = "F"
SPLIT_SEED = 100
TEST_SHARE = 0.3
MILK = "MILK study team"  # the largest source of images
# ISIC lists these places under two names each. For tests by source they are one place, credits keep the full name.
SAME_SOURCE = {
    "Department of Dermatology, Hospital Clínic de Barcelona": "Hospital Clínic de Barcelona",
    "ViDIR Group, Department of Dermatology, Medical University of Vienna": "Medical University of Vienna",
    "Department of Dermatology, Medical University of Vienna": "Medical University of Vienna",
}

_TABLES = {
    "extended": "rozszerzenie/lab3_cechy_mazda/dane/data_full.csv",
    "first": "lab3_cechy_mazda/dane/data_full.csv",
}
_LEGENDS = {
    "extended": "rozszerzenie/lab2_kadrowanie/legenda_rozszerzona.csv",
    "first": "lab2_kadrowanie/legenda.csv",
}
_META = {
    "isic_id": "isic_id",
    "patient_id": "patient_id",
    "lesion_id": "lesion_id",
    "attribution": "source",
    "copyright_license": "licence",
    "bok_px": "crop_px",
    "szer_oryg": "width",
    "wys_oryg": "height",
    "tryb_kadru": "crop_mode",
}
SBS_FILES = "rozszerzenie/lab4_przetwarzanie_selekcja/wyniki/WYNIKI SELEKCJI CECH"
PREPROCESSED = "rozszerzenie/lab4_przetwarzanie_selekcja/wyniki/WYNIKI PRZETWARZANIA WSTĘPNEGO"
SERIES = "rozszerzenie/lab5_trenowanie/wyniki/WYNIKI UCZENIA MODELI"
SAVED_MODEL = "rozszerzenie/lab6_walidacja_ewaluacja/wyniki/WYNIKI WALIDACJI/MODEL_17_SBS_MLP.sav"
NEW_FEATURES = "lab7_predykcja/dane/data_full_kontrolny_P8.csv"
NEW_LEGEND = "lab7_predykcja/dane/legenda.csv"
NEW_PREDICTIONS = "lab7_predykcja/wyniki/predykcje.csv"
EXAMPLES = "docs/przyklady"


@dataclass(frozen=True)
class Dataset:
    """Features (one row per image, MaZda names), class codes and metadata in the same row order."""

    x: pd.DataFrame
    y: np.ndarray
    meta: pd.DataFrame

    def __len__(self) -> int:
        return len(self.y)


def data_root(start: Path | None = None) -> Path:
    """Folder of the repository: the variable SKINTEX_DATA, or the first parent folder that holds the tables."""
    if os.environ.get("SKINTEX_DATA"):
        return Path(os.environ["SKINTEX_DATA"])
    for base in (start or Path.cwd(), Path(__file__).resolve()):
        for folder in (base, *base.parents):
            if (folder / _TABLES["extended"]).exists():
                return folder
    raise FileNotFoundError("tables not found: run inside a clone of the repository or set SKINTEX_DATA")


def texture_columns(table: pd.DataFrame) -> list[str]:
    """Texture features that exist for every image: 306 columns give 271.

    Left out: 23 helper columns ``_Area...`` (numbers of pixels, they only tell the size of the crop) and 12 wavelet
    scales that MaZda does not compute for small crops.
    """
    columns = [c for c in table.columns if c != LABEL and not c.startswith("_")]
    return [c for c in columns if not table[c].isna().any()]


def load(kind: str = "extended", root: Path | None = None) -> Dataset:
    """The table of the project: ``extended`` (2417 crops, December) or ``first`` (1999 crops, November)."""
    root = root or data_root()
    table = pd.read_csv(root / _TABLES[kind], sep=";")
    legend = pd.read_csv(root / _LEGENDS[kind], low_memory=False)
    legend = legend[legend["id_obrazu"].str.startswith("A:")].sort_values(["klasa_id", "nr_w_klasie"], kind="stable")
    if len(legend) != len(table):
        raise ValueError(f"{len(table)} rows of features, {len(legend)} rows in the legend")
    y = table[LABEL].to_numpy(int)
    if not np.array_equal(legend["klasa_id"].to_numpy(int), y):
        raise ValueError("classes in the legend and in the table differ")
    meta = legend[list(_META)].rename(columns=_META).reset_index(drop=True)
    meta["source"] = meta["source"].replace(SAME_SOURCE)
    return Dataset(table[texture_columns(table)], y, meta)


def load_new_images(root: Path | None = None) -> Dataset:
    """487 images that took no part in training, choice of the model or the test (stage 8 of the project)."""
    root = root or data_root()
    table = pd.read_csv(root / NEW_FEATURES).sort_values(["klasa", "nr"], kind="stable").reset_index(drop=True)
    legend = pd.read_csv(root / NEW_LEGEND, low_memory=False).set_index("isic_id")
    meta = legend.loc[table["isic_id"]].reset_index()
    meta = pd.DataFrame(
        {
            "isic_id": meta["isic_id"],
            "source": meta["attribution"].replace(SAME_SOURCE),
            "patient_id": meta["patient_id"],
            "lesion_id": meta["lesion_id"],
            "crop_px": meta["bok_px"],
            "licence": meta["copyright_license"],
        }
    )
    x = table.drop(columns=["klasa", "nr", "plik_bmp", "isic_id"])
    # the training table was written with six significant digits, the new one is brought to the same precision
    x = x[[c for c in x.columns if not c.startswith("_")]].map(lambda v: float(f"{v:g}"))
    return Dataset(x, table["klasa"].to_numpy(int), meta)


def published_split(n: int) -> tuple[np.ndarray, np.ndarray]:
    """Row numbers of the training and the test part, as in the coursework (70/30, seed 100, not stratified)."""
    train, test = train_test_split(np.arange(n), test_size=TEST_SHARE, random_state=SPLIT_SEED)
    return train, test


def patient_groups(meta: pd.DataFrame) -> np.ndarray:
    """One number per known patient. Images that share a patient or a lesion identifier belong together.

    Only 783 of 2417 images have a patient identifier. 1305 have only that of the lesion, 329 have none. Two lesions of
    one person can therefore end in two groups.
    """
    parent = list(range(len(meta)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for column in ("patient_id", "lesion_id"):
        values = meta[column].reset_index(drop=True)
        for rows in values[values.notna()].groupby(values).groups.values():
            first = find(int(rows[0]))
            for row in rows[1:]:
                parent[find(int(row))] = first
    return np.array([find(i) for i in range(len(meta))])


def published_ranking(method: str, root: Path | None = None, corrected: bool = False) -> list[str]:
    """The 22 features in the order given by one of the six selection methods (FISHER, ANOVA, RELIEF, SFS, SBS, RFE)."""
    folder = SBS_FILES + (" - POPRAWIONE FILTRY" if corrected else "")
    path = (root or data_root()) / folder / f"DATA_{method.upper()}_TRAIN.csv"
    return list(pd.read_csv(path, sep=";", nrows=0).columns[:-1])


def published_series(root: Path | None = None) -> pd.DataFrame:
    """Accuracy of all 36 series of December (method, classifier, number of features), two decimals as published."""
    folder = (root or data_root()) / SERIES
    parts = []
    for path in sorted(folder.glob("*/*/UCZENIE_*.csv")):
        _, method, classifier = path.stem.split("_")
        part = pd.read_csv(path, sep=";", usecols=["N", "ACC"])
        parts.append(part.assign(method=method, classifier=classifier))
    return pd.concat(parts, ignore_index=True)


def example_images(root: Path | None = None) -> pd.DataFrame:
    """The 25 example pictures of the repository with the published crop, and their row in the feature table."""
    root = root or data_root()
    legend = pd.read_csv(root / _LEGENDS["extended"], low_memory=False)
    legend = legend[legend["id_obrazu"].str.startswith("A:")].sort_values(["klasa_id", "nr_w_klasie"], kind="stable")
    legend = legend.reset_index(drop=True)
    legend["row"] = np.arange(len(legend))
    legend = legend.set_index("isic_id")
    files = sorted((root / EXAMPLES).glob("*.jpg"))
    e = legend.loc[[f.stem[2:] for f in files]].reset_index()
    return pd.DataFrame(
        {
            "isic_id": e["isic_id"],
            "file": [f.relative_to(root).as_posix() for f in files],
            "y": e["klasa_id"].astype(int),
            "row": e["row"],
            "candidate": e["kandydat"].astype(str).str.replace(".0", "", regex=False),
            "mode": e["tryb_kadru"],
            "x0": e["x0"],
            "y0": e["y0"],
            "x1": e["x1"],
            "y1": e["y1"],
            "width": e["szer_oryg"],
            "crop_px": e["bok_px"].astype(int),
            "source": e["attribution"],
            "licence": e["copyright_license"],
        }
    )


def skin_types(root: Path | None = None) -> pd.Series:
    """Fitzpatrick skin type of every image of the extended table, where ISIC gives it."""
    root = root or data_root()
    files = ("lab1_zbior_obrazow/qc/wybor_A.csv", "rozszerzenie/lab1_zbior_obrazow/qc/r1_wybor_nowe.csv")
    parts = [pd.read_csv(root / f, usecols=["isic_id", "fitzpatrick_skin_type"]) for f in files]
    known = pd.concat(parts).drop_duplicates("isic_id").set_index("isic_id")["fitzpatrick_skin_type"]
    return known.reindex(load(root=root).meta["isic_id"])
