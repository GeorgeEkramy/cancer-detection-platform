"""Measures that match clinical risk, and the rule for when to say "not sure".

Classes are numbered as the task lists them, the harmless one first (benign, no tumour). Two classes get the
measures of one yes-or-no question; more get per-class ones too.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve

from earlylight_ml.picture import answers, softmax


def sensitivity_at_specificity(truth: np.ndarray, p: np.ndarray, specificity: float = 0.95) -> float:
    """The share of cancers found when no more than 1 - specificity of healthy cases are called cancer."""
    false_alarms, found, _ = roc_curve(truth, p)
    return float(found[false_alarms <= 1 - specificity + 1e-12].max())


def calibration_error(truth: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    """How far "70% likely" is from happening 70% of the time, averaged over the cases."""
    which = np.minimum((p * bins).astype(int), bins - 1)
    return float(
        sum(
            abs(p[which == b].mean() - truth[which == b].mean()) * (which == b).mean()
            for b in np.unique(which)
        )
    )


def temperature(labels: np.ndarray, scores: np.ndarray) -> float:
    """The one number to divide scores by so that probabilities mean what they say (fitted on validation)."""

    def loss(t: float) -> float:
        true = softmax(scores / t)[np.arange(len(labels)), labels]
        return float(-np.mean(np.log(np.maximum(true, 1e-300))))

    return float(min(np.linspace(0.25, 8, 156), key=loss))


def thresholds(
    labels: np.ndarray,
    probabilities: np.ndarray,
    classes: list[str],
    miss: float = 0.05,
    harmless_first: bool = False,
) -> dict:
    """Split conformal prediction, one quantile per class.

    A class is "possible" for a case unless the case looks less like it than 1 - `miss` of that class's
    validation cases did. On cases like those, the true class is then left out about `miss` of the time.

    With many classes, some of them rare, that leaves nearly every case unsure. `harmless_first` asks the
    question only of the first class against all the others (see `picture.answers`).
    """
    if harmless_first:
        labels = (labels != 0).astype(int)
        probabilities = np.stack([probabilities[:, 0], 1 - probabilities[:, 0]], axis=1)
        classes = [classes[0], "rest"]
    out = {}
    for number, name in enumerate(classes):
        own = np.sort(1 - probabilities[labels == number, number])
        rank = int(np.ceil((len(own) + 1) * (1 - miss)))
        out[name] = float(own[rank - 1]) if rank <= len(own) else 1.0
    return out


def net_benefit(truth: np.ndarray, p: np.ndarray, at: float) -> dict[str, float]:
    """Decision curve analysis (Vickers and Elkin 2006) at one threshold: model against treating everyone."""
    n, odds = len(truth), at / (1 - at)
    called = p >= at
    model = (called & (truth == 1)).sum() / n - (called & (truth == 0)).sum() / n * odds
    everyone = truth.mean() - (1 - truth.mean()) * odds
    return {"threshold": at, "model": float(model), "everyone": float(everyone)}


def dice(truth: np.ndarray, found: np.ndarray) -> float:
    """Overlap of two outlines, 1 when identical; two empty outlines agree."""
    both = truth.sum() + found.sum()
    return 1.0 if both == 0 else float(2 * (truth & found).sum() / both)


def report(labels: np.ndarray, probabilities: np.ndarray, classes: list[str], q: dict) -> dict:
    """Every measure for one set of cases. `labels` number the classes; class 0 is the harmless one."""
    said = answers(probabilities, classes, q)
    truth, worry = (labels != 0).astype(int), 1 - probabilities[:, 0]
    decided = said != "unsure"
    names = np.array(classes)[labels]
    out = {
        "cases": len(labels),
        "malignant": int(truth.sum()),  # cases that are not the harmless class
        "auc": float(roc_auc_score(truth, worry)),
        "average_precision": float(average_precision_score(truth, worry)),
        "sensitivity_at_95_specificity": sensitivity_at_specificity(truth, worry),
        "brier": float(np.mean((worry - truth) ** 2)),
        "calibration_error": calibration_error(truth, worry),
        "unsure": float(np.mean(~decided)),
        "cancers_called_benign": float(np.mean(said[truth == 1] == classes[0])),
        "benign_called_malignant": float(np.mean(~np.isin(said[truth == 0], (classes[0], "unsure")))),
        "accuracy_when_decided": float(np.mean(said[decided] == names[decided])) if decided.any() else 0.0,
        "decision_curve": [net_benefit(truth, worry, at) for at in (0.05, 0.1, 0.2, 0.3, 0.5)],
    }
    if len(classes) > 2:
        best = probabilities.argmax(axis=1)
        out["accuracy"] = float(np.mean(best == labels))
        out["per_class"] = {
            name: {
                "cases": int((labels == k).sum()),
                "found": float(np.mean(best[labels == k] == k)),
                "auc": float(roc_auc_score(labels == k, probabilities[:, k])),
            }
            for k, name in enumerate(classes)
            if (labels == k).any()  # an outside set may lack a class
        }
        out["balanced_accuracy"] = float(np.mean([one["found"] for one in out["per_class"].values()]))
        out["confusion"] = [
            [int(((labels == a) & (best == b)).sum()) for b in range(len(classes))]
            for a in range(len(classes))
        ]
    return out
