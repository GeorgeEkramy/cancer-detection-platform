import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from earlylight_ml.picture import Frame, diameters, largest_region, letterbox, scan_box
from earlylight_ml.predict import SECOND_LOOK, Kinds, Model, grey

META = {
    "size": 64,
    "temperature": 1.0,
    "classes": ["benign", "malignant"],
    "thresholds": {"malignant": 0.7, "benign": 0.7},
}


class Fake:
    """Answers like a session: sure of malignant, outline in the middle of the square."""

    def __init__(self, margin: float = 4.0):
        self.margin = margin

    def run(self, _, feed):
        assert feed["images"].shape == (1, 1, 64, 64) and feed["images"].max() <= 1
        outline = np.full((1, 1, 64, 64), -5.0, dtype=np.float32)
        outline[0, 0, 24:40, 16:48] = 5
        heat = np.zeros((1, 2, 2, 2), dtype=np.float32)
        heat[0, 1, 0, 0] = 1
        features = np.full((1, 4), self.margin, dtype=np.float32)
        return [np.array([[0.0, self.margin]], dtype=np.float32), outline, heat, features]


def test_answer_is_in_the_pictures_own_pixels():
    result = Model(META, Fake()).answer(Image.new("RGB", (640, 320)))
    assert result["answer"] == "malignant" and result["probability"] == pytest.approx(0.982, abs=0.001)
    assert result["outline"].size == result["heat"].size == (640, 320)
    assert result["lesion"]["long"] == pytest.approx(345, abs=15)  # 32 by 16 model pixels, ten times larger
    assert result["lesion"]["short"] < result["lesion"]["long"]


def test_a_mammogram_is_read_at_the_breast_and_drawn_back_onto_the_film():
    film = Image.new("L", (640, 320))
    film.paste(120, (400, 60, 600, 260))  # the breast; the rest is bare film
    result = Model(META | {"crop_to_scan": True}, Fake()).answer(film)
    assert result["outline"].size == result["heat"].size == (640, 320)
    assert all(390 <= x <= 610 and 50 <= y <= 270 for x, y in result["lesion"]["ends"])
    assert np.asarray(result["outline"])[:, :380].max() == 0
    whole = Model(META, Fake()).answer(film)  # without the setting, the whole film is read
    assert np.asarray(whole["outline"])[:, :380].max() == 255


def test_the_scan_is_found_on_a_screen_and_an_ordinary_picture_is_left_alone():
    screen = Image.new("L", (800, 500))
    screen.paste(120, (100, 50, 500, 450))
    ImageDraw.Draw(screen).text((600, 100), "Gn 46  D 4.0", fill=230)  # settings beside the scan
    assert scan_box(screen) == pytest.approx((100, 50, 500, 450), abs=6)
    assert scan_box(Image.new("L", (400, 300), 90)) is None  # all scan already
    assert scan_box(Image.new("L", (400, 300))) is None  # nothing at all


def test_a_close_call_is_unsure():
    assert Model(META, Fake(margin=0.1)).answer(Image.new("L", (64, 64)))["answer"] == "unsure"


def test_a_picture_unlike_the_training_ones_gets_no_answer():
    gate = {"mean": np.zeros(4), "components": np.eye(4)[:2], "variance": np.ones(2), "rest": 1.0}
    meta = META | {"gate": {"limit": 10.0}}
    assert Model(meta, Fake(margin=1.0), gate).answer(Image.new("L", (64, 64)))["answer"] != "other_kind"
    refused = Model(meta, Fake(margin=9.0), gate).answer(Image.new("L", (64, 64)))
    assert refused["answer"] == "other_kind" and refused["probability"] is None


def test_the_second_look_at_a_screen_is_held_to_more_than_the_first():
    gate = {"mean": np.zeros(4), "components": np.eye(4)[:2], "variance": np.ones(2), "rest": 1.0}
    screen = Image.new("L", (400, 300))
    screen.paste(120, (80, 40, 280, 240))
    # distance 12 for margin 2 (4 for the two axes the gate knows, 8 off them): inside a limit of 14,
    # beyond three quarters of it
    model = Model(META | {"gate": {"limit": 14.0}}, Fake(margin=2.0), gate)
    assert model.answer(screen)["answer"] != "other_kind"
    assert model.answer(screen, within=SECOND_LOOK)["answer"] == "other_kind"


def test_a_blurred_picture_is_refused_and_says_why():
    crisp = Image.fromarray(np.random.default_rng(0).integers(40, 200, (64, 64), dtype=np.uint8))
    meta = META | {"blur": {"limit": 0.8}}
    assert Model(meta, Fake()).answer(crisp)["answer"] != "other_kind"
    soft = Model(meta, Fake()).answer(crisp.filter(ImageFilter.GaussianBlur(2)))
    assert (soft["answer"], soft["reason"], soft["probability"]) == ("other_kind", "blurred", None)
    faint = Image.eval(crisp, lambda v: 90 + v // 4)  # low contrast is not blur
    assert Model(meta, Fake()).answer(faint)["answer"] != "other_kind"


def test_a_grey_picture_is_not_read_by_a_check_that_needs_colour():
    class Unasked:
        def run(self, *_):
            raise AssertionError("the model must not be asked")

    colour = META | {"colour": True}
    scan = Image.new("RGB", (640, 320), (90, 90, 90))
    scan.paste((255, 255, 0), (0, 0, 20, 20))  # a few coloured marks, as calipers leave
    assert Model(colour, Unasked()).answer(scan)["answer"] == "other_kind"
    skin = Image.new("RGB", (64, 64), (182, 140, 120))
    assert not grey(skin) and grey(Image.new("L", (64, 64), 30))
    assert grey(Image.new("RGB", (64, 64), (240, 238, 236)))  # near white, as an empty field is


def test_frame_goes_there_and_back():
    frame = Frame.of((200, 100), 64)
    assert frame.inner == (64, 32) and frame.corner == (0, 16)
    picture = Image.new("L", (200, 100), 200)
    assert np.asarray(letterbox(picture, 64, Image.Resampling.BILINEAR))[0, 0] == 0
    assert np.asarray(frame.back(frame.fit(picture))).min() > 190


def test_largest_region_and_its_diameters():
    y, x = np.mgrid[:50, :50]
    ellipse = ((x - 25) / 15) ** 2 + ((y - 30) / 5) ** 2 <= 1
    mask = ellipse.copy()
    mask[2:4, 2:4] = True
    region = largest_region(mask)
    assert np.array_equal(region, ellipse)  # the speck is gone
    size = diameters(region)
    assert size["long"] == pytest.approx(31, abs=0.5)
    assert size["short"] == pytest.approx(11, abs=0.5)
    assert not size["tall"] and diameters(region.T)["tall"]  # the same lump stood on its end


def test_a_changed_model_file_is_refused(tmp_path):
    pytest.importorskip("onnxruntime")
    (tmp_path / "model.onnx").write_bytes(b"not the model")
    (tmp_path / "meta.json").write_text('{"sha256": {"model.onnx": "0"}}', encoding="utf-8")
    with pytest.raises(ValueError, match="checksum"):
        Model.load(tmp_path)


def test_a_check_reads_only_its_own_group_of_pictures():
    names = ["breast-ultrasound", "thyroid-ultrasound", "brain-mri", "mammogram"]
    meta = {
        "size": 8,
        "kinds": names,
        "groups": dict(zip(names, ["ultrasound", "ultrasound", "brain-mri", "mammogram"], strict=True)),
        "checks": {"breast-ultrasound": "breast", "brain-mri": "brain"},
        "floor": 0.2,
        "veto": {"breast": {"thyroid-ultrasound": 0.99}},
    }

    class Says:
        def __init__(self, *scores):
            self.scores = np.array([scores], dtype=np.float32)

        def run(self, _, feed):
            assert feed["images"].shape == (1, 3, 8, 8) and feed["images"].max() <= 1
            return [self.scores]

    picture = Image.new("L", (40, 20), 200)
    judge = lambda task, *scores: Kinds(meta, Says(*scores)).judge(task, picture)  # noqa: E731
    assert judge("brain", 0, 0, 9, 0) == (False, "brain")
    assert judge("brain", 9, 0, 0, 0) == (True, "breast")
    assert judge("brain", 0, 0, 0, 9) == (True, None)  # no check here reads mammograms
    assert judge("breast", 1, 3, 0, 0) == (False, None)  # maybe thyroid: still ultrasound, so it is read
    assert judge("breast", 0, 9, 0, 0) == (True, None)  # clearly thyroid
    assert judge("unlisted", 0, 0, 0, 9) == (False, None)  # nothing known, nothing refused
