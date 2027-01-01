"""Would calibrating at each new site rescue the lymph node check? The protocol was written on #153 first.

A site labels N tiles from some of its own slides; the temperature and the two thresholds are refitted on
those with the code the release uses. A second procedure, written after the first one failed, also shifts the
scores. Each draw splits a hospital's slides in half at random: the tiles to calibrate come from one half and
every tile of the other half is measured. The network itself is not changed.

usage: python -m earlylight_ml.calibrate --model DIR --data DIR [--out FILE]
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression

from earlylight_ml import metrics
from earlylight_ml.picture import answers, softmax
from earlylight_ml.predict import Model
from earlylight_ml.readers import READERS, open_set

HOSPITALS = ("camelyon17-hospital1", "camelyon17-hospital2")  # both read before: settings are chosen on them
SIZES, TARGETS = (100, 200, 400, 800, 1600), (0.05, 0.02, 0.01)
DRAWS = 500
MISSED, OFTEN, UNSURE = 0.05, 0.9, 0.3  # the pass rule: tumour missed at most MISSED in OFTEN of the draws


def read(
    model: Model,
    data: Path,
    dataset: str,
    batch: int = 16,  # more would not fit beside a training run
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The network's scores for every tile of a set, with each tile's label and slide."""
    scores, labels, slides, tiles = [], [], [], []

    def run() -> None:
        if tiles:
            scores.append(model.session.run(["scores"], {"images": np.stack(tiles)})[0])
            tiles.clear()

    with open_set(data, dataset) as archive:
        for sample in READERS[dataset](archive):
            with Image.open(io.BytesIO(archive.read(sample.image))) as tile:
                tiles.append(np.asarray(tile.convert("RGB"), dtype=np.float32).transpose(2, 0, 1) / 255)
            labels.append(model.meta["classes"].index(sample.label))
            slides.append(sample.extra["slide"])
            if len(tiles) == batch:
                run()
    run()
    return np.concatenate(scores), np.array(labels), np.array(slides)


def measure(scores, labels, t: float, q: dict, classes: list[str]) -> tuple[float, float]:
    """The share of tumour tiles called tumour-free, and of all tiles left unsure."""
    said = answers(softmax(scores / t), classes, q)
    tumour = labels == 1
    missed = float(np.mean(said[tumour] == classes[0])) if tumour.any() else float("nan")
    return missed, float(np.mean(said == "unsure"))


def shifted(scores: np.ndarray, labels: np.ndarray, few: np.ndarray) -> np.ndarray | None:
    """Scores with a shift and a scale fitted on a site's tiles; None where those are all of one kind."""
    if len(np.unique(labels[few])) < 2:
        return None
    gap = (scores[:, 1] - scores[:, 0])[:, None]
    line = LogisticRegression(C=1e6).fit(gap[few], labels[few])
    return np.column_stack([np.zeros(len(gap)), line.decision_function(gap)])


def draws(
    scores,
    labels,
    slides,
    size: int,
    target: float,
    classes: list[str],
    shift: bool = False,
    count: int = DRAWS,
) -> dict:
    names = np.unique(slides)
    found = []
    for seed in range(count):  # the same splits for every setting
        rng = np.random.default_rng(seed)
        near = np.isin(slides, rng.permutation(names)[: len(names) // 2])
        pool = np.flatnonzero(near)
        few = rng.choice(pool, min(size, len(pool)), replace=False)
        if shift:
            fitted, t = shifted(scores, labels, few), 1.0
            if fitted is None:  # nothing to fit on: every tile is "not sure"
                found.append((0.0, 1.0))
                continue
        else:
            fitted, t = scores, metrics.temperature(labels[few], scores[few])
        q = metrics.thresholds(labels[few], softmax(fitted[few] / t), classes, miss=target)
        found.append(measure(fitted[~near], labels[~near], t, q, classes))
    missed, unsure = np.array(found).T
    missed = missed[~np.isnan(missed)]  # a half without tumour cannot miss any
    within, doubt = float(np.mean(missed <= MISSED)), float(np.median(unsure))
    return {
        "within_limit": within,
        "missed_median": float(np.median(missed)),
        "unsure_median": doubt,
        "passes": within >= OFTEN and doubt <= UNSURE,
    }


def choose(settings: list[dict]) -> dict | None:
    """The fewest tiles that pass at every hospital, then the loosest target."""
    passing = [s for s in settings if all(s[h]["passes"] for h in HOSPITALS)]
    return min(passing, key=lambda s: (s["tiles"], -s["target"]), default=None)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--model", type=Path, required=True, help="folder with model.onnx and meta.json")
    parser.add_argument("--data", type=Path, required=True, help="downloaded collections")
    parser.add_argument("--out", type=Path, help="also write the results here")
    args = parser.parse_args()
    model = Model.load(args.model)
    classes, meta = model.meta["classes"], model.meta
    sets = {name: read(model, args.data, name) for name in HOSPITALS}
    released = {}
    for name, (scores, labels, _) in sets.items():
        missed, unsure = measure(scores, labels, meta["temperature"], meta["thresholds"], classes)
        released[name] = {"tiles": len(labels), "missed": missed, "unsure": unsure}
    settings = [
        {"shift": shift, "tiles": size, "target": target}
        | {name: draws(*sets[name], size, target, classes, shift) for name in HOSPITALS}
        for shift in (False, True)
        for size in SIZES
        for target in TARGETS
    ]
    chosen = {
        name: choose([s for s in settings if s["shift"] is shift])
        for name, shift in (("temperature", False), ("shift_and_scale", True))
    }
    found = {"released_thresholds": released, "settings": settings, "chosen": chosen}
    text = json.dumps(found, indent=1)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
