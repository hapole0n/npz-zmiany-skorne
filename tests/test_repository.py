"""Promises made in the texts of the repository."""

import json
import re
import subprocess

import pytest

TEXT = {".md", ".py", ".json", ".toml", ".yml", ".cff", ".ipynb", ".txt", ".csv", ".tex"}


@pytest.fixture(scope="module")
def tracked(root):
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git clone")
    return [root / f for f in out.stdout.split("\0") if f]


def test_no_local_paths(tracked):
    pattern = re.compile(r"[A-Z]:[\\/]+Users[\\/]+\w+|/Users/\w+/|/home/\w+/")
    found = []
    for path in tracked:
        if path.suffix not in TEXT or not path.is_file() or path.name == "test_repository.py":
            continue
        if pattern.search(path.read_text(encoding="utf-8", errors="ignore")):
            found.append(path.name)
    assert not found


def test_every_example_picture_has_a_licence(root):
    text = (root / "docs/przyklady/ATRYBUCJE.md").read_text(encoding="utf-8")
    pictures = sorted(p.name for p in (root / "docs/przyklady").glob("*.jpg"))
    assert len(pictures) == 25
    for name in pictures:
        line = next(row for row in text.splitlines() if name in row)
        assert re.search(r"CC-0|CC-BY", line), name


@pytest.mark.parametrize("name", ["README.md", "README.pl.md"])
def test_numbers_of_the_readme_come_from_the_results(root, name):
    text = (root / name).read_text(encoding="utf-8").replace(",", ".")
    r = json.loads((root / "results.json").read_text(encoding="utf-8"))
    published = r["reproduction"]["published_test"]
    quoted = [
        published["accuracy"],
        *published["ci95"],
        r["new_images"]["accuracy"],
        r["leakage"]["all_images_patient_folds"]["mean"],
        r["leakage"]["unseen_source"]["accuracy"],
        r["shortcut"]["published_vs_no_pixels_on_test"]["no_pixels"],
        r["spread"]["splits"]["mean"],
        r["spread"]["splits_no_pixels"]["mean"],
        r["reproduction"]["malignant_or_benign"]["auc"] / 100,
    ]
    for value in quoted:
        shown = f"{100 * value:.1f}" if value > 0.01 else f"{100 * value:.2f}"
        assert shown in text, f"{shown} is not in {name}"
