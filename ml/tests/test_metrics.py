import numpy as np
import pytest

from earlylight_ml import metrics
from earlylight_ml.picture import answers

rng = np.random.default_rng(0)


def cases(n=4000):
    truth = (rng.random(n) < 0.3).astype(int)
    p = np.clip(rng.normal(0.25 + 0.5 * truth, 0.2), 0.001, 0.999)
    return truth, p


def test_sensitivity_is_read_at_the_asked_false_alarm_rate():
    truth = np.array([0] * 20 + [1] * 4)
    p = np.array([0.1] * 18 + [0.6, 0.9] + [0.95, 0.8, 0.7, 0.05])
    assert metrics.sensitivity_at_specificity(truth, p, 0.95) == 0.75  # one false alarm in 20 allowed
    assert metrics.sensitivity_at_specificity(truth, p, 1.0) == 0.25  # none allowed


def test_conformal_leaves_out_a_real_cancer_about_as_often_as_promised():
    q = metrics.thresholds(*cases(), miss=0.05)
    truth, p = cases(20000)
    said = answers(p, q)
    assert np.mean(said[truth == 1] == "benign") == pytest.approx(0.05, abs=0.015)
    assert np.mean(said[truth == 0] == "malignant") == pytest.approx(0.05, abs=0.015)
    assert 0 < np.mean(said == "unsure") < 0.6


def test_a_case_that_could_be_both_or_neither_is_unsure():
    q = {"malignant": 0.7, "benign": 0.7}
    assert list(answers(np.array([0.5, 0.05, 0.95]), q)) == ["unsure", "benign", "malignant"]
    assert list(answers(np.array([0.5]), {"malignant": 0.2, "benign": 0.2})) == ["unsure"]


def test_temperature_softens_an_overconfident_model():
    truth = (rng.random(3000) < 0.5).astype(int)
    honest = rng.normal(2 * truth - 1, 1.4)
    logit = np.log(
        np.clip(1 / (1 + np.exp(-honest)), 1e-6, 1 - 1e-6) / np.clip(1 - 1 / (1 + np.exp(-honest)), 1e-6, 1)
    )
    assert metrics.temperature(truth, logit * 4) > 2 * metrics.temperature(truth, logit)


def test_decision_curve_and_outline_overlap():
    truth = np.array([1, 0, 0, 0])
    assert metrics.net_benefit(truth, np.array([0.9, 0.1, 0.1, 0.1]), 0.5) == {
        "threshold": 0.5,
        "model": 0.25,
        "everyone": -0.5,
    }
    one, none = np.array([True, False]), np.array([False, False])
    assert (metrics.dice(one, one), metrics.dice(one, none), metrics.dice(none, none)) == (1.0, 0.0, 1.0)
