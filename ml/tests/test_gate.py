import numpy as np
import pytest

from earlylight_ml.gate import distance, fit, limit_between

rng = np.random.default_rng(0)


def test_pictures_of_another_kind_are_far_and_new_ones_of_the_same_kind_are_not():
    directions = rng.normal(size=(8, 100))

    def same(n):
        return rng.normal(size=(n, 8)) @ directions + rng.normal(scale=0.1, size=(n, 100))

    gate = fit(same(500).astype(np.float32), dimensions=8)
    limit = np.quantile(distance(gate, same(500)), 0.99)
    assert np.mean(distance(gate, same(500)) > limit) < 0.05
    assert np.mean(distance(gate, rng.normal(scale=3, size=(200, 100))) > limit) > 0.99


def test_the_limit_moves_halfway_to_the_nearest_other_kind_and_never_tightens():
    real = np.linspace(0, 10, 1001)  # all but 1% of real pictures lie within 9.9
    assert limit_between(real, []) == pytest.approx(9.9)
    far, farther = np.full(100, 39.6), np.full(100, 500.0)
    assert limit_between(real, [farther, far]) == pytest.approx(np.sqrt(9.9 * 39.6))
    assert limit_between(real, [np.full(100, 2.0)]) == pytest.approx(9.9)  # an overlapping kind: no change
