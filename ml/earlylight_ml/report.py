"""The results of a trained model as one chart and one table, for the README and the model card.

python -m earlylight_ml.report breast --out artifacts --docs docs
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_curve

from earlylight_ml.metrics import net_benefit

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
SETS = {"test": ("#257de0", "Unseen patients"), "outside": ("#f47230", "Unseen hospital")}
# What a task's harmless class (its first) makes the other answers mean.
WORDS = {
    "benign": {
        "positive": "malignant",
        "found": "Cancers found",
        "missed": "Cancers called benign",
        "alarm": "Benign called malignant",
        "share": "Share malignant",
        "act": "Biopsy",
        "outside": "Unseen hospital",
    },
    "no_tumor": {
        "positive": "with a tumour",
        "found": "Tumours found",
        "missed": "Tumours called no tumour",
        "alarm": "No tumour called a tumour",
        "share": "Share with a tumour",
        "act": "Refer",
        "outside": "Other collection, copies removed",
    },
}


def table(results: dict, classes: list[str]) -> str:
    words = WORDS[classes[0]]
    rows = [
        (f"Cases ({words['positive']})", lambda r: f"{r['cases']} ({r['malignant']})"),
        ("AUC", lambda r: f"{r['auc']:.3f}"),
        ("Average precision", lambda r: f"{r['average_precision']:.3f}"),
        (f"{words['found']} at 95% specificity", lambda r: f"{r['sensitivity_at_95_specificity']:.0%}"),
        ('Answered "not sure"', lambda r: f"{r['unsure']:.0%}"),
        (words["missed"], lambda r: f"{r['cancers_called_benign']:.1%}"),
        (words["alarm"], lambda r: f"{r['benign_called_malignant']:.1%}"),
        ("Accuracy when it does answer", lambda r: f"{r['accuracy_when_decided']:.1%}"),
        ("Brier score (lower is better)", lambda r: f"{r['brier']:.3f}"),
        ("Calibration error (lower is better)", lambda r: f"{r['calibration_error']:.3f}"),
        ("Outline overlap (Dice)", lambda r: "n/a" if r["dice"] is None else f"{r['dice']:.3f}"),
    ]
    if len(classes) > 2:
        rows.append(("Right class of all, never unsure", lambda r: f"{r['accuracy']:.1%}"))
        rows += [
            (
                f"{name.capitalize()} found",
                lambda r, k=name: f"{r['per_class'][k]['found']:.1%}" if k in r["per_class"] else "n/a",
            )
            for name in classes[1:]
        ]
    sides = [side for side in SETS if side in results]
    names = {"test": SETS["test"][1], "outside": words["outside"]}
    lines = ["| | " + " | ".join(names[side] for side in sides) + " |", "|---|" + "---|" * len(sides)]
    lines += [
        f"| {name} | " + " | ".join(show(results[side]) for side in sides) + " |" for name, show in rows
    ]
    return "\n".join(lines)


def confusion(axes, rows: list[dict], classes: list[str], where: str) -> None:
    """Which class each case was taken for, as shares of the cases that truly are that class."""
    counts = np.array(
        [[sum(r["label"] == a and r["best"] == b for r in rows) for b in classes] for a in classes]
    )
    shares = counts / np.maximum(counts.sum(axis=1, keepdims=True), 1)
    axes.imshow(shares, cmap="Blues", vmin=0, vmax=1)
    for (i, j), share in np.ndenumerate(shares):
        colour = "white" if share > 0.55 else INK
        said = f"{share:.0%}" if counts[i].sum() else "n/a"  # no such case in this set
        axes.text(j, i, said, ha="center", va="center", color=colour, fontsize=9)
    names = [name.replace("_", " ") for name in classes]
    axes.set_xticks(range(len(classes)), names, fontsize=8.5)
    axes.set_yticks(range(len(classes)), names, fontsize=8.5)
    axes.grid(False)
    axes.set(title=f"What it was taken for, {where.lower()}", xlabel="Model's best guess", ylabel="Truth")


def chart(predictions: list[dict], history: list[dict], classes: list[str], title: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "axes.edgecolor": GRID,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.color": GRID,
            "lines.linewidth": 2,
            "legend.frameon": False,
            "axes.titleweight": "bold",
            "axes.titlesize": 11,
            "axes.titlelocation": "left",
        }
    )
    figure, ((roc, calibration), (benefit, learning)) = plt.subplots(2, 2, figsize=(10, 8), dpi=150)
    words, several = WORDS[classes[0]], len(classes) > 2
    thresholds = np.linspace(0.02, 0.6, 59)
    for side, (colour, name) in SETS.items():
        name = words["outside"] if side == "outside" else name
        rows = [r for r in predictions if r["side"] == side]
        if not rows:
            continue
        truth = np.array([int(r["truth"]) for r in rows])
        p = np.array([float(r["probability"]) for r in rows])
        false_alarms, found, _ = roc_curve(truth, p)
        roc.plot(false_alarms, found, color=colour, label=name)
        which = np.minimum((p * 8).astype(int), 7)
        bins = [b for b in range(8) if (which == b).sum() >= 5]
        calibration.plot(
            [p[which == b].mean() for b in bins],
            [truth[which == b].mean() for b in bins],
            color=colour,
            marker="o",
            markersize=6,
            label=name,
        )
        if several:
            continue
        curve = [net_benefit(truth, p, at) for at in thresholds]
        benefit.plot(thresholds, [c["model"] for c in curve], color=colour, label=f"Model, {name.lower()}")
        benefit.plot(
            thresholds,
            [c["everyone"] for c in curve],
            color=colour,
            linestyle=":",
            label=f"{words['act']} all, {name.lower()}",
        )
    for axes in (roc, calibration):
        axes.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--")
        axes.set(xlim=(0, 1), ylim=(0, 1.02))
    found = words["found"]
    roc.set(title=f"{found} against false alarms", xlabel="False alarm rate", ylabel=found)
    calibration.set(title="Does 70% mean 70%?", xlabel="Model's probability", ylabel=words["share"])
    if several:
        side = "outside" if any(r["side"] == "outside" for r in predictions) else "test"
        where = words["outside"] if side == "outside" else SETS[side][1]
        confusion(benefit, [r for r in predictions if r["side"] == side], classes, where)
    else:
        benefit.axhline(0, color=MUTED, linewidth=1)
        benefit.set(
            title="Net benefit (decision curve)",
            xlabel=f"Probability at which to {words['act'].lower()}",
            ylabel="Net benefit",
            ylim=(-0.1, None),
        )
    epochs = [h["epoch"] for h in history]
    learning.plot(epochs, [h["val_auc"] for h in history], color="#00b894", label="AUC")
    learning.plot(epochs, [h["val_dice"] for h in history], color="#6a4ce2", label="Outline overlap (Dice)")
    learning.set(title="Learning (first of three members), validation", xlabel="Epoch", ylim=(0, 1))
    for axes, place in (
        (roc, "lower right"),
        (calibration, "upper left"),
        (benefit, "upper right"),
        (learning, "lower right"),
    ):
        if axes.get_legend_handles_labels()[0]:
            axes.legend(loc=place, fontsize=8.5)
    figure.suptitle(title, x=0.012, ha="left", fontsize=13, fontweight="bold")
    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, facecolor="white", metadata={"Software": None})
    plt.close(figure)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--docs", type=Path, required=True)
    args = parser.parse_args()
    folder = args.out / args.task
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    with (folder / "predictions.csv").open(encoding="utf-8") as handle:
        predictions = list(csv.DictReader(handle))
    history = json.loads((folder / "history.json").read_text(encoding="utf-8"))
    title, target = f"{args.task.capitalize()} model", args.docs / f"{args.task}-results.png"
    chart(predictions, history, meta["classes"], title, target)
    print(table(meta["results"], meta["classes"]))


if __name__ == "__main__":
    main()
