"""Command line: ``skintex --help``."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from . import __version__, tables
from .classes import CLASSES, SYMBOLS


def _reproduce(_: argparse.Namespace) -> int:
    from .evaluate import report
    from .models import PlainNetwork

    network = PlainNetwork.load()
    names = list(network.features)
    ds = tables.load()
    _, test = tables.published_split(len(ds))
    new = tables.load_new_images()
    rows = (
        ("published test set", ds.y[test], ds.x[names].to_numpy()[test]),
        ("new images", new.y, new.x[names].to_numpy()),
    )
    for title, y, x in rows:
        r = report(y, network.predict(x))
        print(f"\n{title}: {r['hits']} of {r['n']} right, accuracy {r['accuracy']:.3f}", end="")
        print(f" (95% CI {r['ci95'][0]:.3f} to {r['ci95'][1]:.3f}), macro F1 {r['macro_f1']:.3f}")
        print("truth \\ answer" + "".join(f"{s:>6}" for s in SYMBOLS) + "  recall")
        for c, line in zip(CLASSES, r["confusion"], strict=True):
            print(f"{c.symbol:>14}" + "".join(f"{v:>6}" for v in line) + f"  {r['classes'][c.symbol]['recall']:.2f}")
    return 0


def _predict(a: argparse.Namespace) -> int:
    from .predict import predict_image

    for path in a.image:
        print(json.dumps({"image": str(path), **predict_image(path, a.side).as_dict()}, indent=1))
    return 0


def _features(a: argparse.Namespace) -> int:
    from PIL import Image

    from .features import extract

    gray = np.asarray(Image.open(a.image).convert("L"))
    for name, value in extract(gray).items():
        print(f"{name};{value:.6g}")
    return 0


def _experiments(a: argparse.Namespace) -> int:
    from .experiments import SECTIONS, run

    run(a.section or list(SECTIONS), a.out or tables.data_root() / "results.json", a.jobs)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """All commands and options."""
    about = "Texture of skin lesions. Course project, not a medical device."
    parser = argparse.ArgumentParser(prog="skintex", description=about)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    c = commands.add_parser("reproduce", help="published network on the test set and on the new images")
    c.set_defaults(run=_reproduce)

    c = commands.add_parser("predict", help="segment pictures and print five probabilities")
    c.add_argument("image", nargs="+", type=Path)
    c.add_argument("--side", type=int, help="resize the crop to this many pixels before the features are computed")
    c.set_defaults(run=_predict)

    c = commands.add_parser("features", help="texture features of a whole grey picture, name;value")
    c.add_argument("image", type=Path)
    c.set_defaults(run=_features)

    c = commands.add_parser("experiments", help="measure everything again and write results.json")
    c.add_argument("section", nargs="*", help="only these sections")
    c.add_argument("--jobs", type=int, default=2)
    c.add_argument("--out", type=Path)
    c.set_defaults(run=_experiments)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = build_parser().parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
