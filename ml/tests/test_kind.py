"""The kind model end to end, on made-up pictures and an untrained backbone."""

import numpy as np
import pytest
from PIL import Image

pytest.importorskip("torch")  # the training libraries are not installed where only the data is checked
pytest.importorskip("torchvision")

from earlylight_ml.kind import build, pictures
from earlylight_ml.predict import Kinds


def collection(folder, grey: int, names):
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        Image.new("L", (48, 32), grey).save(folder / name)


def test_masks_are_never_learned_and_the_two_sides_do_not_meet(tmp_path):
    collection(tmp_path / "a", 50, [f"images/{i}.png" for i in range(10)])
    collection(tmp_path / "a", 255, [f"masks/{i}.png" for i in range(10)] + ["images/1_mask.png"])
    learn, held = (list(pictures(tmp_path, tmp_path, "a", split, 100)) for split in ("learn", "held-out"))
    assert (len(learn), len(held)) == (8, 2)
    assert max(np.asarray(p).max() for p in learn + held) == 50
    # where the publisher set test pictures apart, those are the ones held out
    collection(tmp_path / "b", 10, ["train/1.png", "train/2.png"])
    collection(tmp_path / "b", 90, ["test/1.png"])
    assert [np.asarray(p).max() for p in pictures(tmp_path, tmp_path, "b", "held-out", 100)] == [90]


def test_pictures_can_be_had_as_they_are(tmp_path):
    collection(tmp_path / "a", 50, [f"{i}.png" for i in range(5)])
    assert next(pictures(tmp_path, tmp_path, "a", "outside", 1)).size == (224, 224)
    assert next(pictures(tmp_path, tmp_path, "a", "outside", 1, size=None)).size == (48, 32)


def test_what_is_built_loads_and_judges(tmp_path):
    collection(tmp_path / "dark", 20, [f"{i}.png" for i in range(10)])
    collection(tmp_path / "light", 220, [f"{i}.png" for i in range(10)])
    setup = {
        "floor": 0.2,
        "kinds": {
            "brain-mri": {"group": "scan", "check": "brain", "learn": ["dark"]},
            "colon-slide": {"group": "slide", "check": "colon", "learn": ["light"]},
        },
    }
    meta = build(tmp_path, tmp_path, tmp_path / "out", setup, count=10, pretrained=False)
    assert meta["measured"]["brain-mri/held-out"]["pictures"] == 2
    kinds = Kinds.load(tmp_path / "out")
    chances = kinds.chances(Image.new("L", (100, 60), 20))
    assert set(chances) == {"brain-mri", "colon-slide"} and sum(chances.values()) == pytest.approx(1)
    refused, looks_like = kinds.judge("brain", Image.new("L", (100, 60), 20))
    assert isinstance(refused, bool) and looks_like in {"brain", "colon"}


def test_a_check_added_after_the_kinds_were_learnt_reads_the_group_it_is_told():
    meta = {
        "groups": {"colon-slide": "slide", "brain-mri": "scan"},
        "checks": {"colon-slide": "colon"},
        "reads": {"lymph": "slide"},
        "floor": 0.2,
    }
    kinds = Kinds(meta, session=None)
    assert not kinds.refuses("lymph", {"colon-slide": 0.9, "brain-mri": 0.1})
    assert kinds.refuses("lymph", {"colon-slide": 0.1, "brain-mri": 0.9})
