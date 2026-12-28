"""How sure the published figures are: the released model run again, with 95% intervals.

Runs the model file on the prepared test and outside pictures, so anyone with the public data and the
released file gets the same numbers. AUC intervals come from resampling the groups the data was split by
(patients where a set numbers them, else near-copies or single pictures; single pictures too where there
are too few groups) 2,000 times; shares of cases get Wilson's score interval, which stays honest at 0
and 100%.

    python -m earlylight_ml.confidence breast --work data/work --model artifacts/breast --out docs/results
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
from importlib import metadata
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve

from earlylight_ml.picture import answers, encode, softmax

RESAMPLES = 2000
FEW = 20  # fewer groups than this and resampling them says more about chance than about the model
Z = 1.959964  # two-sided 95%


def wilson(hits: int, of: int) -> list[float] | None:
    """A share with its 95% score interval: [value, low, high]."""
    if not of:
        return None
    share, spread = hits / of, Z * Z / of
    centre = (share + spread / 2) / (1 + spread)
    half = Z * math.sqrt(share * (1 - share) / of + spread / (4 * of)) / (1 + spread)
    return [share, max(0.0, centre - half), min(1.0, centre + half)]


def auc_interval(truth: np.ndarray, worry: np.ndarray, groups: np.ndarray, seed: int = 0) -> list[float]:
    """AUC with the middle 95% of its values over resampled groups: [value, low, high]."""
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    draw = np.random.default_rng(seed)
    found = []
    for _ in range(RESAMPLES):
        picked = np.concatenate([members[i] for i in draw.integers(0, len(members), len(members))])
        if 0 < truth[picked].sum() < len(picked):  # one kind only has no AUC
            found.append(roc_auc_score(truth[picked], worry[picked]))
    low, high = np.percentile(found, [2.5, 97.5])
    return [float(roc_auc_score(truth, worry)), float(low), float(high)]


def measure(labels: np.ndarray, chances: np.ndarray, classes: list[str], q: dict, groups: np.ndarray) -> dict:
    """One side's figures. `labels` number the classes; class 0 is the harmless one."""
    said, truth, worry = answers(chances, classes, q), labels != 0, 1 - chances[:, 0]
    decided, names = said != "unsure", np.array(classes)[labels]
    number = len(np.unique(groups))
    by_group = number >= FEW
    false_alarms, found, _ = roc_curve(truth, worry)
    keep = np.unique(np.linspace(0, len(found) - 1, 120).astype(int))  # enough points to draw the curve
    bins = np.minimum((worry * 10).astype(int), 9)
    return {
        "pictures": len(labels),
        "groups": number,
        "harmful": int(truth.sum()),
        "resampled": "groups" if by_group else "pictures",
        "auc": auc_interval(truth, worry, groups if by_group else np.arange(len(labels))),
        "harmful_called_harmless": wilson(int((said[truth] == classes[0]).sum()), int(truth.sum())),
        "harmless_called_harmful": wilson(
            int((~np.isin(said[~truth], (classes[0], "unsure"))).sum()), int((~truth).sum())
        ),
        "unsure": wilson(int((~decided).sum()), len(labels)),
        "right_when_decided": wilson(int((said[decided] == names[decided]).sum()), int(decided.sum())),
        "roc": [[round(float(false_alarms[i]), 4), round(float(found[i]), 4)] for i in keep],
        "calibration": [
            {"said": float(worry[bins == b].mean()), "happened": float(truth[bins == b].mean()), "n": int(n)}
            for b, n in zip(*np.unique(bins, return_counts=True), strict=True)
        ],
    }


def run(task: str, work: Path, model: Path) -> dict:
    import onnxruntime as ort

    meta = json.loads((model / "meta.json").read_text(encoding="utf-8"))
    classes = meta["classes"]
    with (work / task / "table.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    images = np.load(work / task / "images.npy", mmap_mode="r")
    session = ort.InferenceSession(str(model / "model.onnx"), providers=["CPUExecutionProvider"])
    splits = {}
    for side in ("test", "outside"):
        index = [i for i, r in enumerate(rows) if r["side"] == side and r["label"] in classes]
        if not index:
            continue
        scores = []
        for start in range(0, len(index), 16):
            part = index[start : start + 16]
            pictures = np.asarray(images[part], dtype=np.float32) / 255
            colour = pictures.ndim == 4
            feed = {"images": pictures.transpose(0, 3, 1, 2) if colour else pictures[:, None]}
            if "answers" in meta:
                feed["answers"] = np.stack([encode(meta["answers"], rows[i]) for i in part])
            scores.append(session.run(["scores"], feed)[0])
        chances = softmax(np.concatenate(scores) / meta["temperature"])
        labels = np.array([classes.index(rows[i]["label"]) for i in index])
        groups = np.array([rows[i]["group"] for i in index])
        splits[side] = measure(labels, chances, classes, meta["thresholds"], groups)
        published = meta["results"][side]["auc"]
        splits[side]["published_auc"] = published
        if abs(splits[side]["auc"][0] - published) > 0.002:
            print(f"warning: {task} {side} AUC {splits[side]['auc'][0]:.4f}, published {published:.4f}")
    software = {name: metadata.version(name) for name in ("numpy", "onnxruntime", "scikit-learn")}
    return {
        "task": task,
        "model_sha256": meta["sha256"]["model.onnx"],
        "software": {"python": platform.python_version(), **software},
        "splits": splits,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True, help="folder with model.onnx and meta.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    found = run(args.task, args.work, args.model)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.task}.json").write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    for side, part in found["splits"].items():
        brief = {
            k: [round(x, 3) for x in v]
            for k, v in part.items()
            if k in ("auc", "harmful_called_harmless", "unsure")
        }
        print(args.task, side, brief, flush=True)


if __name__ == "__main__":
    main()
