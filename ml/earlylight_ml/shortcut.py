"""How far colour and brightness alone get on a prepared task.

The mean and spread of each channel go into a logistic regression fitted on the training pictures and
scored on the others. It cannot see shapes, so a training set on which it does nearly as well as a network may
be teaching how each class was photographed, not what is in it.

    python -m earlylight_ml.shortcut cervix --work data/work
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def statistics(picture: np.ndarray) -> np.ndarray:
    """Mean and spread of each channel; a grey picture has one."""
    channels = picture.reshape(picture.shape[0] * picture.shape[1], -1).astype(np.float32)
    return np.concatenate([channels.mean(0), channels.std(0)])


def score(work: Path, task: str, classes: list[str]) -> dict:
    """AUC of "anything but the harmless class", the first one, as the networks are measured, on each side not
    trained on, and on each of its datasets where it has several. Pictures of no class the check answers with
    are left out, as in training."""
    with (work / task / "table.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    images = np.load(work / task / "images.npy", mmap_mode="r")
    found = {
        side: [i for i, row in enumerate(rows) if row["side"] == side and row["label"] in classes]
        for side in ("train", "test", "outside")
    }
    harmless = classes[0]
    values = {i: statistics(images[i]) for index in found.values() for i in index}
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(
        np.array([values[i] for i in found["train"]]), [rows[i]["label"] for i in found["train"]]
    )
    safe = list(model.classes_).index(harmless)
    parts = {side: index for side, index in found.items() if side != "train" and index}
    for side, index in list(parts.items()):
        sets = sorted({rows[i].get("dataset", "") for i in index})
        if len(sets) > 1:
            parts |= {f"{side}:{name}": [i for i in index if rows[i]["dataset"] == name] for name in sets}
    result = {}
    for part, index in parts.items():
        truth = [rows[i]["label"] != harmless for i in index]
        worry = 1 - model.predict_proba(np.array([values[i] for i in index]))[:, safe]
        auc = round(float(roc_auc_score(truth, worry)), 3) if len(set(truth)) > 1 else None
        result[part] = {"pictures": len(index), "auc": auc}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task", nargs="+")
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    tasks = json.loads((Path(__file__).parent / "tasks.json").read_text(encoding="utf-8"))
    for task in args.task:
        print(task, score(args.work, task, tasks[task]["classes"]), flush=True)


if __name__ == "__main__":
    main()
