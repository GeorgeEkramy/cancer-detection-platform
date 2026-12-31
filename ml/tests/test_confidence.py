import numpy as np
import pytest

from earlylight_ml.confidence import auc_interval, measure, refitted, wilson


def test_a_share_keeps_an_interval_even_when_nothing_happened():
    value, low, high = wilson(0, 10)
    assert (value, low) == (0, 0) and high == pytest.approx(0.278, abs=0.001)
    assert wilson(5, 10) == pytest.approx([0.5, 0.237, 0.763], abs=0.001)
    assert wilson(0, 0) is None


def test_auc_is_resampled_by_patient_and_repeatable():
    rng = np.random.default_rng(1)
    truth = np.repeat([False, True], 40)
    worry = np.clip(truth * 0.3 + rng.random(80), 0, 1)
    patients = np.repeat(np.arange(40), 2)
    value, low, high = auc_interval(truth, worry, patients)
    assert low < value < high
    assert auc_interval(truth, worry, patients) == [value, low, high]
    assert auc_interval(truth, truth.astype(float), patients) == [1.0, 1.0, 1.0]


def test_one_side_is_measured_as_the_app_would_answer():
    classes, q = ["benign", "malignant"], {"benign": 0.3, "malignant": 0.3}
    chances = np.array([[0.9, 0.1], [0.5, 0.5], [0.95, 0.05], [0.05, 0.95]])
    found = measure(np.array([0, 0, 1, 1]), chances, classes, q, np.array(["a", "b", "c", "d"]))
    assert found["resampled"] == "pictures"  # four patients are too few to resample
    assert found["harmful_called_harmless"][0] == 0.5 and found["unsure"][0] == 0.25
    assert found["right_when_decided"][0] == pytest.approx(2 / 3)
    assert sum(b["n"] for b in found["calibration"]) == 4


def test_refitting_on_local_cases_takes_back_false_alarms_from_scores_that_have_shifted():
    rng = np.random.default_rng(2)
    labels = np.repeat([0, 1], 100)
    # a new place where every picture looks more worrying than where the thresholds were fitted
    worry = rng.normal(np.where(labels, 2.0, -2.0), 1.0) + 2.0
    scores = np.stack([np.zeros(200), worry], axis=1)
    meta = {
        "classes": ["benign", "malignant"],
        "temperature": 1.0,
        "thresholds": {"benign": 0.5, "malignant": 0.5},
    }
    found = refitted(labels, scores, meta, [80], rounds=20)["80"]
    assert found["released"]["benign_called_malignant"][0] > 0.3
    assert found["refitted"]["benign_called_malignant"][0] < 0.1


def test_a_set_of_cancers_only_counts_what_was_missed_and_has_no_auc():
    classes, q = ["benign", "malignant"], {"benign": 0.3, "malignant": 0.3}
    chances = np.array([[0.9, 0.1], [0.05, 0.95]])
    found = measure(np.array([1, 1]), chances, classes, q, np.array(["a", "b"]))
    assert found["auc"] is None and found["roc"] == []
    assert found["harmful_called_harmless"][0] == 0.5 and found["harmless_called_harmful"] is None
