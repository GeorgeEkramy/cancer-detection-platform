"""How sure the published figures are: the released model run again, with 95% intervals.

Runs the model file on the prepared test and outside pictures, so anyone with the public data and the
released file gets the same numbers. AUC intervals come from resampling the groups the data was split by
(patients where a set numbers them, else near-copies or single pictures; single pictures too where there
are too few groups) 2,000 times; shares of cases get Wilson's score interval, which stays honest at 0
and 100%.

    python -m earlylight_ml.confidence breast --work data/work --model artifacts/breast --out docs/results

A set the model has never met is measured the same way: prepare it on its own, give the result a name, and
add the downloaded pictures to count what the app itself would answer to each one.

    python -m earlylight_ml.prepare breast --datasets breast-lesions-usg --data data/raw --out data/poland
    python -m earlylight_ml.confidence breast --work data/poland --model artifacts/breast --out docs/results \
        --name breast-poland --data data/raw --dataset breast-lesions-usg --kinds artifacts/kind \
        --local 40 80 120

`--local` asks what a site would get by refitting temperature and thresholds on that many cases of its own.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import platform
from collections import Counter
from importlib import metadata
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from sklearn.metrics import roc_auc_score, roc_curve

from earlylight_ml import metrics
from earlylight_ml.picture import answers, encode, softmax

RESAMPLES = 2000
FEW = 20  # fewer groups than this and resampling them says more about chance than about the model
Z = 1.959964  # two-sided 95%
# what a set may record about a case that its figures are also counted by
GROUPS = ("birads", "age", "tissue", "role", "enhancement")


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
    both = 0 < truth.sum() < len(truth)  # a set of cancers only has no AUC, just what it missed
    false_alarms, found, _ = roc_curve(truth, worry) if both else (np.empty(0), np.empty(0), None)
    # enough points to draw the curve
    keep = np.unique(np.linspace(0, len(found) - 1, 120).astype(int)) if both else []
    bins = np.minimum((worry * 10).astype(int), 9)
    return {
        "pictures": len(labels),
        "groups": number,
        "harmful": int(truth.sum()),
        "resampled": "groups" if by_group else "pictures",
        "auc": auc_interval(truth, worry, groups if by_group else np.arange(len(labels))) if both else None,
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


def as_the_app_reads(task: str, data: Path, dataset: str, model: Path, kinds: Path) -> dict:
    """The released files on the original pictures, through the app's own steps: what a user is told.

    Counts by the true class, for everyone and, where the set records them, by BI-RADS grade, age, tissue
    and how a slice was chosen.
    """
    from earlylight_ml.predict import Kinds, Model, read
    from earlylight_ml.readers import READERS, open_set

    loaded, gate = Model.load(model), Kinds.load(kinds)
    told: dict[str, dict[str, Counter]] = {}
    with open_set(data, dataset) as archive:
        for sample in READERS[dataset](archive):
            with Image.open(io.BytesIO(archive.read(sample.image))) as image:
                picture = ImageOps.exif_transpose(image).convert("RGB")
            found = read(loaded, picture, None, gate, task)[0]
            said = found.get("reason") or found["answer"]
            groups = [f"{key}_{sample.extra[key]}" for key in GROUPS if key in sample.extra]
            for group in ("all", *groups):
                told.setdefault(group, {}).setdefault(sample.label, Counter())[said] += 1
    return told


def refitted(labels: np.ndarray, scores: np.ndarray, meta: dict, sizes: list[int], rounds: int = 500) -> dict:
    """What a site gets by refitting temperature and thresholds on `n` of its own cases, judged on the rest.

    Each size is drawn `rounds` times with the set's class mix, and the released values are judged on the same
    held-out cases. For each measure: the median, then the 5th and 95th percentile. The model is unchanged.
    """
    keys = (
        "cancers_called_benign",
        "benign_called_malignant",
        "unsure",
        "calibration_error",
        "accuracy_when_decided",
    )
    classes, rng, out = meta["classes"], np.random.default_rng(0), {}
    by_class = [np.flatnonzero(labels == k) for k in range(len(classes))]
    for n in sizes:
        values: dict[str, list] = {"released": [], "refitted": []}
        for _ in range(rounds):
            local = np.concatenate(
                [rng.choice(own, round(n * len(own) / len(labels)), replace=False) for own in by_class]
            )
            held = np.setdiff1d(np.arange(len(labels)), local)
            heat = metrics.temperature(labels[local], scores[local])
            limits = metrics.thresholds(
                labels[local],
                softmax(scores[local] / heat),
                classes,
                harmless_first="rest" in meta["thresholds"],
            )
            released = (meta["temperature"], meta["thresholds"])
            for name, (t, q) in (("released", released), ("refitted", (heat, limits))):
                found = metrics.report(labels[held], softmax(scores[held] / t), classes, q)
                values[name].append([found[k] for k in keys])
        out[str(n)] = {
            name: {
                k: [float(x) for x in np.percentile(np.array(rows)[:, i], (50, 5, 95))]
                for i, k in enumerate(keys)
            }
            for name, rows in values.items()
        }
    return out


def run(task: str, work: Path, model: Path, published: bool = True, local: list[int] | None = None) -> dict:
    import onnxruntime as ort

    meta = json.loads((model / "meta.json").read_text(encoding="utf-8"))
    classes = meta["classes"]
    with (work / task / "table.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    images = np.load(work / task / "images.npy", mmap_mode="r")
    session = ort.InferenceSession(str(model / "model.onnx"), providers=["CPUExecutionProvider"])
    outlines = meta.get("outlines", True) and (work / task / "masks.npy").exists()
    masks = np.load(work / task / "masks.npy") if outlines else None
    splits = {}
    for side in ("test", "outside"):
        index = [i for i, r in enumerate(rows) if r["side"] == side and r["label"] in classes]
        if not index:
            continue
        scores, overlaps = [], {}
        for start in range(0, len(index), 4):  # as train.evaluate: large pictures need the memory
            part = index[start : start + 4]
            pictures = np.asarray(images[part], dtype=np.float32) / 255
            colour = pictures.ndim == 4
            feed = {"images": pictures.transpose(0, 3, 1, 2) if colour else pictures[:, None]}
            if "answers" in meta:
                feed["answers"] = np.stack([encode(meta["answers"], rows[i]) for i in part])
            score, outline = session.run(["scores", "outline"], feed)
            scores.append(score)
            if masks is not None:
                for i, found in zip(part, outline, strict=True):
                    drawn = np.unpackbits(masks[i], axis=-1)[:, : images.shape[2]] > 0
                    if drawn.any() and rows[i]["outlined"] == "True":
                        overlaps[i] = metrics.dice(drawn, found[0] > 0)
        scores = np.concatenate(scores)
        chances = softmax(scores / meta["temperature"])
        labels = np.array([classes.index(rows[i]["label"]) for i in index])
        groups = np.array([rows[i]["group"] for i in index])
        sets = np.array([rows[i]["dataset"] for i in index])
        # release limits hold on every set on its own, so each is measured too where a side has several
        parts = {side: np.ones(len(index), dtype=bool)}
        if len(set(sets)) > 1:
            parts.update({f"{side}:{name}": sets == name for name in sorted(set(sets))})
        for name, mine in parts.items():
            splits[name] = measure(labels[mine], chances[mine], classes, meta["thresholds"], groups[mine])
            drawn = [overlaps[i] for i, ours in zip(index, mine, strict=True) if ours and i in overlaps]
            if drawn:
                splits[name]["dice"] = float(np.mean(drawn))
            if splits[name]["auc"] is None:
                continue
            if published and name == side:  # the released figures: this run should give them again
                was = meta["results"][side]["auc"]
                splits[side]["published_auc"] = was
                if abs(splits[side]["auc"][0] - was) > 0.002:
                    print(f"warning: {task} {side} AUC {splits[side]['auc'][0]:.4f}, published {was:.4f}")
            elif not published:  # a set met for the first time has no released figures: keep the full report
                splits[name]["report"] = metrics.report(
                    labels[mine], chances[mine], classes, meta["thresholds"]
                )
            if local and name == side:
                splits[side]["refitted_locally"] = refitted(labels, scores, meta, local)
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
    parser.add_argument("--name", help="for a set the model was not released with: the name of its figures")
    parser.add_argument("--data", type=Path, help="downloaded sets, to count what the app answers")
    parser.add_argument("--dataset", help="the set to run through the app, with --data")
    parser.add_argument("--kinds", type=Path, help="folder with the kind-of-picture model, with --data")
    parser.add_argument("--local", type=int, nargs="+", help="numbers of local cases to try refitting on")
    args = parser.parse_args()
    found = run(args.task, args.work, args.model, published=not args.name, local=args.local)
    if args.data:
        found["app"] = as_the_app_reads(args.task, args.data, args.dataset, args.model, args.kinds)
        print(args.task, "app", json.dumps(found["app"]["all"]), flush=True)
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{args.name or args.task}.json"
    path.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")
    for side, part in found["splits"].items():
        brief = {
            k: [round(x, 3) for x in v]
            for k, v in part.items()
            if k in ("auc", "harmful_called_harmless", "unsure") and v
        }
        print(args.task, side, brief, flush=True)


if __name__ == "__main__":
    main()
