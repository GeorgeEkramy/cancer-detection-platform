import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("sklearn")

import torch

from earlylight_ml.compare import LoRA, difference, measure, probe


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


def test_an_adapter_starts_as_the_frozen_layer_and_only_the_adapter_learns():
    base = torch.nn.Linear(6, 4)
    x = torch.randn(3, 6)
    before = base(x)
    layer = LoRA(base, 2)
    assert torch.equal(layer(x), before)
    assert [name for name, p in layer.named_parameters() if p.requires_grad] == ["down.weight", "up.weight"]


def test_the_difference_in_auc_is_theirs_minus_ours():
    truth = np.array([0, 1] * 20)
    theirs, ours = truth.astype(float), np.random.default_rng(0).random(40)
    value, low, high = difference(truth, theirs, ours, np.arange(40))
    assert 0 < low <= value <= high
