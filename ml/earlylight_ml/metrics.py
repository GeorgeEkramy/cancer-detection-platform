"""Measures that match clinical risk, and the rule for when to say "not sure".

Everything is for one question with yes (1, malignant) or no (0): probabilities of yes against the truth.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve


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


def temperature(truth: np.ndarray, logit: np.ndarray) -> float:
    """The one number to divide scores by so that probabilities mean what they say (fitted on validation)."""

    def loss(t: float) -> float:
        z = logit / t
        return float(np.mean(np.logaddexp(0, z) - truth * z))

    return float(min(np.linspace(0.25, 8, 156), key=loss))


def thresholds(truth: np.ndarray, p: np.ndarray, miss: float = 0.05) -> dict[str, float]:
    """Split conformal prediction, one quantile per class.

    A class is "possible" for a case unless the case looks less like it than 1 - `miss` of that class's
    validation cases did. On cases like those, a real cancer is then left out about `miss` of the time.
    """
    out = {}
    for name, label, score in (("malignant", 1, 1 - p), ("benign", 0, p)):
        own = np.sort(score[truth == label])
        rank = int(np.ceil((len(own) + 1) * (1 - miss)))
        out[name] = float(own[rank - 1]) if rank <= len(own) else 1.0
    return out


def answers(p: np.ndarray, q: dict[str, float]) -> np.ndarray:
    """ "malignant", "benign" or "unsure" (both possible, or neither: a case unlike anything seen)."""
    malignant = 1 - p <= q["malignant"]
    benign = p <= q["benign"]
    return np.where(malignant & ~benign, "malignant", np.where(benign & ~malignant, "benign", "unsure"))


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


def report(truth: np.ndarray, p: np.ndarray, q: dict[str, float]) -> dict:
    said = answers(p, q)
    cancers, others = truth == 1, truth == 0
    decided = said != "unsure"
    return {
        "cases": len(truth),
        "malignant": int(cancers.sum()),
        "auc": float(roc_auc_score(truth, p)),
        "average_precision": float(average_precision_score(truth, p)),
        "sensitivity_at_95_specificity": sensitivity_at_specificity(truth, p),
        "brier": float(np.mean((p - truth) ** 2)),
        "calibration_error": calibration_error(truth, p),
        "unsure": float(np.mean(~decided)),
        "cancers_called_benign": float(np.mean(said[cancers] == "benign")),
        "benign_called_malignant": float(np.mean(said[others] == "malignant")),
        "accuracy_when_decided": float(np.mean((said[decided] == "malignant") == cancers[decided]))
        if decided.any()
        else 0.0,
        "decision_curve": [net_benefit(truth, p, at) for at in (0.05, 0.1, 0.2, 0.3, 0.5)],
    }
