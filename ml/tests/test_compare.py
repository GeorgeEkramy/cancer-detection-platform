import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("sklearn")

from earlylight_ml.compare import measure, probe


def test_a_probe_on_features_that_tell_the_classes_apart_finds_them_in_unseen_cases():
    rng = np.random.default_rng(0)
    labels = rng.integers(0, 3, 600)
    features = rng.normal(0, 1, (600, 4))
    features[np.arange(600), labels] += 5
    side = np.array(["train", "val", "test"])[np.arange(600) % 3]
    p = probe(features, labels, side)
    held = side == "test"
    result = measure(labels[held], 1 - p[held, 0], p[held].argmax(axis=1))
    assert result["auc"] > 0.99 and result["balanced_accuracy"] > 0.95
