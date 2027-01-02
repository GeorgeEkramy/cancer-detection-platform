from collections import Counter

import pytest

from earlylight_ml.independent import judged, tally
from earlylight_ml.readers import READERS, Folder


def test_chosen_slices_read_back_with_their_tumour_and_role(tmp_path):
    for name in ("slices/007/max-010.png", "slices/007/clear-090.png", "slices/008/normal-050.png"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(b"")
    found = list(READERS["brain-pituitary"](Folder(tmp_path)))
    assert [(s.label, s.extra["role"]) for s in found] == [
        ("no_tumor", "clear"),
        ("pituitary", "max"),
        ("no_tumor", "normal"),
    ]
    assert found[0].patient == found[1].patient != found[2].patient


def test_the_limits_are_on_the_slice_with_most_tumour():
    told = {
        "role_max": {"glioma": Counter(glioma=18, no_tumor=2, unsure=1, meningioma=1)},
        "role_clear": {"no_tumor": Counter(no_tumor=18, pituitary=2)},
    }
    found = judged(told, "glioma")
    assert found["patients"] == 22 and not found["passed"]  # 2 of 22 called no tumour
    assert found["main"]["called_no_tumour"][0] == pytest.approx(2 / 22)
    assert found["away_from_the_tumour"]["false_alarms"][0] == pytest.approx(0.1)
    told["role_max"]["glioma"] = Counter(glioma=19, other_kind=5, unsure=10, blurred=1, no_tumor=1)
    assert judged(told, "glioma")["passed"]  # 1 of 36 missed, 16 of 36 unanswered
    told["role_clear"]["no_tumor"]["pituitary"] = 3  # more than one slice in ten called a tumour
    assert not judged(told, "glioma")["passed"]
    assert tally(Counter(no_tumor=1), None)["false_alarms"][0] == 0
