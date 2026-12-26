"""Copy the published network (a pickle of scikit-learn 1.9.1) into plain JSON: python tools/export_model.py"""

from __future__ import annotations

import hashlib
import pickle

import numpy as np

from skintex import tables
from skintex.models import PlainNetwork


def main() -> None:
    """Write src/skintex/data/model_17_sbs_mlp.json and check that both copies give the same answers."""
    root = tables.data_root()
    path = root / tables.SAVED_MODEL
    raw = path.read_bytes()
    clf = pickle.loads(raw)[-1]  # my own file, a Pipeline with one step
    data = tables.load(root=root)
    train, test = tables.published_split(len(data))
    names = tables.published_ranking("sbs", root)[: clf.n_features_in_]
    x = data.x[names].to_numpy()
    info = {
        "name": "17_SBS_MLP",
        "trained": "2026-12-05",
        "rows": len(train),
        "source_file": path.name,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "settings": "MLPClassifier(hidden_layer_sizes=(10,), relu, lbfgs, alpha=1.0, max_iter=1000, random_state=777)",
        "classes": ["N", "SK", "MM", "SCC", "BCC"],
        "note": "course project, not a medical device",
    }
    network = PlainNetwork.from_sklearn(clf, names, x[train].mean(axis=0), x[train].std(axis=0), info)
    gap = np.abs(network.predict_proba(x) - clf.predict_proba(network.standardise(x))).max()
    target = root / "src/skintex/data/model_17_sbs_mlp.json"
    network.save(target)
    hits = int((network.predict(x[test]) == data.y[test]).sum())
    print(f"{target.name}: {network.n_parameters} parameters, largest difference {gap:.1e}, test {hits}/{len(test)}")


if __name__ == "__main__":
    main()
