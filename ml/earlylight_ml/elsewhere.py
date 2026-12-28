"""Score a trained picture model on a registered collection it never saw, answering as the app would.

A picture that does not look like the training ones gets no answer.

    python -m earlylight_ml.elsewhere thyroid-ptc-us --model artifacts/thyroid --data data/raw
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from earlylight_ml import metrics
from earlylight_ml.predict import Model
from earlylight_ml.readers import READERS, open_set


def score(model: Model, data: Path, dataset: str) -> dict:
    classes = model.meta["classes"]
    labels, chances, total = [], [], 0
    with open_set(data, dataset) as archive:
        for sample in READERS[dataset](archive):
            if sample.label not in classes:
                continue
            total += 1
            with Image.open(io.BytesIO(archive.read(sample.image))) as picture:
                said = model.answer(picture.convert("RGB"), {})
            if said["answer"] != "other_kind":
                labels.append(classes.index(sample.label))
                chances.append([said["probabilities"][name] for name in classes])
    if not labels:
        return {"pictures": total, "answered": 0.0}
    found = metrics.report(np.array(labels), np.array(chances), classes, model.meta["thresholds"])
    keep = ("cases", "malignant", "auc", "unsure", "accuracy_when_decided", "cancers_called_benign")
    return {"pictures": total, "answered": len(labels) / total} | {name: found[name] for name in keep}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("dataset", choices=sorted(READERS))
    parser.add_argument("--model", type=Path, required=True, help="folder with model.onnx and meta.json")
    parser.add_argument("--data", type=Path, required=True, help="downloaded collections")
    args = parser.parse_args()
    print(json.dumps(score(Model.load(args.model), args.data, args.dataset), indent=1))


if __name__ == "__main__":
    main()
