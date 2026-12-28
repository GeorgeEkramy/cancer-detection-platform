import numpy as np

from earlylight_ml.gate import distance, fit

rng = np.random.default_rng(0)


def test_pictures_of_another_kind_are_far_and_new_ones_of_the_same_kind_are_not():
    directions = rng.normal(size=(8, 100))

    def same(n):
        return rng.normal(size=(n, 8)) @ directions + rng.normal(scale=0.1, size=(n, 100))

    gate = fit(same(500).astype(np.float32), dimensions=8)
    limit = np.quantile(distance(gate, same(500)), 0.99)
    assert np.mean(distance(gate, same(500)) > limit) < 0.05
    assert np.mean(distance(gate, rng.normal(scale=3, size=(200, 100))) > limit) > 0.99
