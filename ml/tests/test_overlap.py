import numpy as np

from earlylight_ml.overlap import shared

rng = np.random.default_rng(0)


def test_copies_are_counted_and_strangers_are_not():
    known = rng.integers(0, 256, (500, 32), dtype=np.uint8)
    nearly = known[:30].copy()
    nearly[:, 0] ^= 0b111  # three bits differ: the same picture saved again
    new = np.concatenate([known[:20], nearly, rng.integers(0, 256, (50, 32), dtype=np.uint8)])
    assert shared(known, new, 0) == 0.2
    assert shared(known, new) == 0.5
