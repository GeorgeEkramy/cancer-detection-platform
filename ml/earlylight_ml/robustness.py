"""What everyday damage to a picture does to a released check.

Test and outside pictures are damaged in one way at a time and read by the released model exactly as the app
reads an upload, refusals included. Nothing is chosen from these figures: they describe the released models.

The damage is done to the picture at the size the model reads. That is the harsh case: on a larger original,
shrinking it to that size softens the same blur or compression.

    python -m earlylight_ml.robustness breast --work data/work --model artifacts/breast \
        --out docs/results/robustness
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from sklearn.metrics import roc_auc_score

from earlylight_ml.confidence import wilson
from earlylight_ml.predict import Model


def _jpeg(picture: Image.Image, quality: int) -> Image.Image:
    body = io.BytesIO()
    picture.save(body, "JPEG", quality=quality)
    return Image.open(body).convert(picture.mode)


def _less_detail(picture: Image.Image, rng: np.random.Generator) -> Image.Image:
    half = picture.resize((picture.width // 2, picture.height // 2), Image.Resampling.BILINEAR)
    return half.resize(picture.size, Image.Resampling.BILINEAR)


def _grain(picture: Image.Image, rng: np.random.Generator) -> Image.Image:
    pixels = np.asarray(picture, dtype=np.float32)
    return Image.fromarray(np.uint8(np.clip(pixels + rng.normal(0, 10, pixels.shape), 0, 255)))


DAMAGE = {
    "undamaged": lambda p, rng: p,
    "JPEG, quality 30": lambda p, rng: _jpeg(p, 30),
    "JPEG, quality 10": lambda p, rng: _jpeg(p, 10),
    "blurred, 1 px": lambda p, rng: p.filter(ImageFilter.GaussianBlur(1)),
    "blurred, 2 px": lambda p, rng: p.filter(ImageFilter.GaussianBlur(2)),
    "half the detail": _less_detail,
    "darker": lambda p, rng: ImageEnhance.Brightness(p).enhance(0.6),
    "brighter": lambda p, rng: ImageEnhance.Brightness(p).enhance(1.4),
    "less contrast": lambda p, rng: ImageEnhance.Contrast(p).enhance(0.6),
    "grain": _grain,
}


def tally(read: list[dict], harmful: list[bool], harmless: str) -> dict:
    """Figures from the app's answers. A refused picture is not an answer: it is never "called harmless",
    and it is left out of the AUC."""
    refused = [r["answer"] == "other_kind" for r in read]
    truth = [bad for bad, out in zip(harmful, refused, strict=True) if not out]
    worry = [r["probability"] for r in read if r["answer"] != "other_kind"]
    cancers = [r["answer"] for r, bad in zip(read, harmful, strict=True) if bad]
    return {
        "pictures": len(read),
        "harmful": len(cancers),
        "auc": float(roc_auc_score(truth, worry)) if 0 < sum(truth) < len(truth) else None,
        "harmful_called_harmless": wilson(cancers.count(harmless), len(cancers)),
        "unsure": wilson(sum(r["answer"] == "unsure" for r in read), len(read)),
        "refused": wilson(sum(refused), len(read)),
    }


def run(task: str, work: Path, folder: Path, limit: int) -> dict:
    model = Model.load(folder)
    classes = model.meta["classes"]  # the harmless one first
    with (work / task / "table.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    images = np.load(work / task / "images.npy", mmap_mode="r")
    sides = {}
    for side in ("test", "outside"):
        index = [i for i, r in enumerate(rows) if r["side"] == side and r["label"] in classes]
        if len(index) > limit:  # a fixed sample, so that every kind of damage reads the same pictures
            index = sorted(np.random.default_rng(0).choice(index, limit, replace=False).tolist())
        if not index:
            continue
        harmful = [rows[i]["label"] != classes[0] for i in index]
        sides[side] = {}
        for name, damage in DAMAGE.items():
            read = []
            for i in index:
                picture = damage(Image.fromarray(np.asarray(images[i])), np.random.default_rng(i))
                read.append(
                    model.answer(picture, rows[i]) if "answers" in model.meta else model.answer(picture)
                )
            sides[side][name] = found = tally(read, harmful, classes[0])
            missed, refused = found["harmful_called_harmless"], found["refused"]
            auc = "-" if found["auc"] is None else f"{found['auc']:.3f}"
            print(
                f"{task} {side} {name}: AUC {auc}, missed {missed[0] if missed else 0:.1%},"
                f" refused {refused[0]:.1%}",
                flush=True,
            )
    return {"task": task, "model_sha256": model.meta["sha256"]["model.onnx"], "sides": sides}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument(
        "--model", type=Path, required=True, help="folder with model.onnx, meta.json, gate.npz"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=600, help="most pictures of each side to read")
    args = parser.parse_args()
    found = run(args.task, args.work, args.model, args.limit)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.task}.json").write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
