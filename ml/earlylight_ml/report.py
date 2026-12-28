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
ROWS = [
    ("Cases (malignant)", lambda r: f"{r['cases']} ({r['malignant']})"),
    ("AUC", lambda r: f"{r['auc']:.3f}"),
    ("Average precision", lambda r: f"{r['average_precision']:.3f}"),
    ("Cancers found at 95% specificity", lambda r: f"{r['sensitivity_at_95_specificity']:.0%}"),
    ('Answered "not sure"', lambda r: f"{r['unsure']:.0%}"),
    ("Cancers called benign", lambda r: f"{r['cancers_called_benign']:.1%}"),
    ("Benign called malignant", lambda r: f"{r['benign_called_malignant']:.1%}"),
    ("Accuracy when it does answer", lambda r: f"{r['accuracy_when_decided']:.1%}"),
    ("Brier score (lower is better)", lambda r: f"{r['brier']:.3f}"),
    ("Calibration error (lower is better)", lambda r: f"{r['calibration_error']:.3f}"),
    ("Outline overlap (Dice)", lambda r: f"{r['dice']:.3f}"),
]


def table(results: dict) -> str:
    sides = [s for s in SETS if s in results]
    lines = ["| | " + " | ".join(SETS[s][1] for s in sides) + " |", "|---|" + "---|" * len(sides)]
    lines += [f"| {name} | " + " | ".join(show(results[s]) for s in sides) + " |" for name, show in ROWS]
    return "\n".join(lines)


def chart(predictions: list[dict], history: list[dict], title: str, path: Path) -> None:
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
    thresholds = np.linspace(0.02, 0.6, 59)
    for side, (colour, name) in SETS.items():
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
        curve = [net_benefit(truth, p, at) for at in thresholds]
        benefit.plot(thresholds, [c["model"] for c in curve], color=colour, label=f"Model, {name.lower()}")
        benefit.plot(
            thresholds,
            [c["everyone"] for c in curve],
            color=colour,
            linestyle=":",
            label=f"Biopsy all, {name.lower()}",
        )
    for axes in (roc, calibration):
        axes.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--")
        axes.set(xlim=(0, 1), ylim=(0, 1.02))
    roc.set(title="Finding cancers against false alarms", xlabel="False alarm rate", ylabel="Cancers found")
    calibration.set(title="Does 70% mean 70%?", xlabel="Model's probability", ylabel="Share malignant")
    benefit.axhline(0, color=MUTED, linewidth=1)
    benefit.set(
        title="Net benefit (decision curve)",
        xlabel="Probability at which to biopsy",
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
    chart(predictions, history, f"{args.task.capitalize()} model", args.docs / f"{args.task}-results.png")
    print(table(meta["results"]))


if __name__ == "__main__":
    main()
