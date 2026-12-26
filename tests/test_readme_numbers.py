"""Numbers quoted in the two README files, each next to the place in results.json where it comes from."""

import json

import pytest

from skintex import tables


def _percent(value: float, digits: int = 1) -> str:
    return f"{100 * value + 1e-9:.{digits}f}%"


def _numbers(r: dict) -> dict[str, list[str]]:
    """Text that both files must contain, grouped by the part of the measurement."""
    shortcut, leak, spread = r["shortcut"], r["leakage"], r["spread"]
    test, groups = r["reproduction"]["published_test"], r["reproduction"]["malignant_or_benign"]
    pair, weights = shortcut["published_vs_no_pixels_on_test"], shortcut["reweighting"]
    old, new = weights["as published"], weights["class independent of source"]
    known, curve, near = r["mazda"], r["learning_curve"], r["reproduction"]["retrained_hits_rows_in_other_order"]
    keep, own, data = r["correlation_filter"], r["selection_score"], r["data"]
    november = [data[f"test_images_in_november_{part}"] for part in ("training", "test")]
    return {
        "test": [f"{test['hits']}", _percent(test["accuracy"]), _percent(test["largest_class"])],
        "groups": [f"{groups['auc']:.2f}", _percent(groups["sensitivity"], 0), _percent(groups["specificity"], 0)],
        "errors": [str(test["confusion"][0][2]), str(r["new_images"]["confusion"][2][2])],
        "largest source": [str(data["sources"]["MILK study team"][-1])],
        "known patients": [str(data[k]) for k in ("patient_known", "only_lesion_known", "neither_known")],
        "two versions of the split": [str(sum(november)), str(november[1])],
        "anonymous": [str(data["sources"]["Anonymous"][-1])],
        "milk": [str(shortcut[k]) for k in ("milk_test_images", "other_test_images", "other_test_answers_keratosis")],
        "milk share": [_percent(shortcut["share_of_milk_in_training"][k], 0) for k in ("SK", "BCC")],
        "auc of the source": [f"{shortcut['texture_tells_the_largest_source_auc']:.2f}"],
        "weights": [_percent(d[f"new_{c}"]["mean"], 0) for d in (old, new) for c in ("SK", "BCC")],
        "mcnemar": [str(pair["only_first"]), str(pair["only_second"]), f"{pair['p']:.4f}"],
        "wins": [
            str(round(100 * spread["splits_where_texture_wins"])),
            f"{100 * spread['gain_over_no_pixels']['mean']:.1f}",
        ],
        "ranges": [
            f"{100 * spread[k][m]:.1f}" for k in ("splits", "splits_no_pixels", "seeds") for m in ("min", "max")
        ],
        "folds": [_percent(leak[k]["mean"]) for k in ("published_way", "steps_inside_folds", "nested_choice")],
        "unseen": [_percent(leak["unseen_source"][k]) for k in ("accuracy", "same_images_source_seen")],
        "patients": [_percent(leak["test_without_known_patients"][k]) for k in ("accuracy", "known_patients_accuracy")],
        "curve": [_percent(curve["network, 17 features"]["test"][i]) for i in (6, 9)],
        "forest": [_percent(curve["forest, 22 features"]["test"][-1])],
        "filter": [_percent(keep[k]["forest"]["mean"]) for k in ("script, 0.9", "kept only, 0.9")],
        "all features": [_percent(keep["none"]["logistic regression"]["mean"])],
        "selection": [_percent(own[k]["mean"]) for k in ("training_rows", "cross_validated")],
        "neighbours": [_percent(own[f"knn_11_features_{k}"]) for k in ("on_training_rows", "cross_validated")],
        "order of rows": [str(near["min"]), str(near["max"]), str(r["reproduction"]["retrained_hits"])],
        "relieff": [f"{r['reproduction']['relieff_spearman_paper_vs_library']:.2f}"],
        "mazda": [f"{known['median_rank_correlation_near']:.2f}"],
        "mazda, worst": [
            f"{known['features'][f]['spearman_near']:.2f}" for f in ("GrSkewness", "Teta4", "S(1,0)Contrast")
        ],
        "crops": [
            f"{r['segmentation']['worst_iou_between_seeds']:.2f}",
            str(r["segmentation"]["automatic_iou_at_least_0.9"]),
        ],
        "examples": [f"{r['examples']['hits']} "],
        "minutes": [str(round(sum(p["seconds"] for p in r["run"].values()) / 60))],
    }


@pytest.mark.parametrize("name", ["README.md", "README.pl.md"])
def test_quoted_numbers_are_measured(root, name):
    text = (root / name).read_text(encoding="utf-8").replace(",", ".")
    results = json.loads((root / "results.json").read_text(encoding="utf-8"))
    missing = {part: [v for v in values if v not in text] for part, values in _numbers(results).items()}
    assert not {k: v for k, v in missing.items() if v}


@pytest.mark.parametrize("name", ["README.md", "README.pl.md"])
def test_counts_of_the_tables(root, name):
    text = (root / name).read_text(encoding="utf-8")
    ds = tables.load(root=root)
    train, test = tables.published_split(len(ds))
    groups = tables.patient_groups(ds.meta)
    both = set(groups[train]) & set(groups[test])
    assert (ds.meta["source"].nunique(), len(both), sum(g in both for g in groups[test])) == (13, 40, 45)
    for phrase in ("40 pa", "2417", str(len(train)), str(len(test))):
        assert phrase in text
    assert "from 13 sources" in text or "z 13 źródeł" in text
