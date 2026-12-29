import numpy as np
import pytest

from earlylight_ml import metrics
from earlylight_ml.picture import answers

rng = np.random.default_rng(0)


TWO = ["benign", "malignant"]


def cases(n=4000):
    truth = (rng.random(n) < 0.3).astype(int)
    p = np.clip(rng.normal(0.25 + 0.5 * truth, 0.2), 0.001, 0.999)
    return truth, np.stack([1 - p, p], axis=1)


def test_sensitivity_is_read_at_the_asked_false_alarm_rate():
    truth = np.array([0] * 20 + [1] * 4)
    p = np.array([0.1] * 18 + [0.6, 0.9] + [0.95, 0.8, 0.7, 0.05])
    assert metrics.sensitivity_at_specificity(truth, p, 0.95) == 0.75  # one false alarm in 20 allowed
    assert metrics.sensitivity_at_specificity(truth, p, 1.0) == 0.25  # none allowed


def test_conformal_leaves_out_a_real_cancer_about_as_often_as_promised():
    q = metrics.thresholds(*cases(), TWO, miss=0.05)
    truth, p = cases(20000)
    said = answers(p, TWO, q)
    assert np.mean(said[truth == 1] == "benign") == pytest.approx(0.05, abs=0.015)
    assert np.mean(said[truth == 0] == "malignant") == pytest.approx(0.05, abs=0.015)
    assert 0 < np.mean(said == "unsure") < 0.6


def test_a_case_that_could_be_both_or_neither_is_unsure():
    q = {"benign": 0.7, "malignant": 0.7}
    p = np.array([[0.5, 0.5], [0.95, 0.05], [0.05, 0.95]])
    assert list(answers(p, TWO, q)) == ["unsure", "benign", "malignant"]
    assert list(answers(p[:1], TWO, {"benign": 0.2, "malignant": 0.2})) == ["unsure"]


def test_many_classes_are_sure_about_harmless_against_the_rest():
    names = ["benign", "precancer", "melanoma"]
    truth = rng.integers(0, 3, 600)
    p = rng.dirichlet([1, 1, 1], 600)
    assert set(metrics.thresholds(truth, p, names, harmless_first=True)) == {"benign", "rest"}
    p = np.array([[0.9, 0.05, 0.05], [0.1, 0.6, 0.3], [0.45, 0.3, 0.25], [0.35, 0.33, 0.32]])
    said = answers(p, names, {"benign": 0.6, "rest": 0.6})
    # the last row is likelier not benign than benign, yet no single other class beats benign: unsure
    assert list(said) == ["benign", "precancer", "unsure", "unsure"]


def test_temperature_softens_an_overconfident_model():
    truth = (rng.random(3000) < 0.5).astype(int)
    honest = rng.normal(2 * truth - 1, 1.4)
    scores = np.stack([np.zeros(3000), honest * 1.0], axis=1)
    assert metrics.temperature(truth, scores * 4) > 2 * metrics.temperature(truth, scores)


def test_several_classes_report_each_one():
    labels = np.repeat(np.arange(4), 50)
    scores = rng.normal(size=(200, 4)) + 4 * np.eye(4)[labels]
    p = metrics.softmax(scores)
    names = ["none", "a", "b", "c"]
    out = metrics.report(labels, p, names, metrics.thresholds(labels, p, names))
    assert out["accuracy"] > 0.9 and out["auc"] > 0.95 and out["cancers_called_benign"] < 0.05
    assert sum(map(sum, out["confusion"])) == 200 and out["per_class"]["c"]["cases"] == 50


def test_decision_curve_and_outline_overlap():
    truth = np.array([1, 0, 0, 0])
    assert metrics.net_benefit(truth, np.array([0.9, 0.1, 0.1, 0.1]), 0.5) == {
        "threshold": 0.5,
        "model": 0.25,
        "everyone": -0.5,
    }
    one, none = np.array([True, False]), np.array([False, False])
    assert (metrics.dice(one, one), metrics.dice(one, none), metrics.dice(none, none)) == (1.0, 0.0, 1.0)


def test_a_class_the_model_thinks_less_likely_is_not_named():
    # A low bar for tumour and a high one for none, as a model that rarely doubts "no tumour" ends up with.
    q = {"no_tumor": 0.01, "tumor": 0.86}
    p = np.array([[0.80, 0.20], [0.30, 0.70], [0.999, 0.001]])
    assert list(answers(p, ["no_tumor", "tumor"], q)) == ["unsure", "tumor", "no_tumor"]
