import numpy as np
import pytest
from PIL import Image

from earlylight_ml.robustness import DAMAGE, tally


@pytest.mark.parametrize("shape", [(64, 64), (64, 64, 3)])
def test_damage_keeps_the_picture_the_same_shape_and_changes_it(shape):
    pixels = np.random.default_rng(0).integers(40, 200, shape, dtype=np.uint8)
    picture = Image.fromarray(pixels)
    for name, damage in DAMAGE.items():
        after = damage(picture, np.random.default_rng(0))
        assert (after.size, after.mode) == (picture.size, picture.mode), name
        assert np.array_equal(np.asarray(after), pixels) == (name == "undamaged"), name


def test_a_refused_picture_is_neither_an_answer_nor_a_missed_cancer():
    read = [
        {"answer": "benign", "probability": 0.1},
        {"answer": "benign", "probability": 0.2},  # a missed cancer
        {"answer": "malignant", "probability": 0.9},
        {"answer": "other_kind", "probability": None},
    ]
    found = tally(read, [False, True, True, True], "benign")
    assert found["harmful"] == 3
    assert found["harmful_called_harmless"][0] == pytest.approx(1 / 3)
    assert found["refused"][0] == pytest.approx(1 / 4)
    assert found["auc"] == 1.0  # over the three that were read
