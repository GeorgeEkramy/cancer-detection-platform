import io
import zipfile

import numpy as np
import pytest
from PIL import Image

from earlylight_ml.picture import encode
from earlylight_ml.predict import Model
from earlylight_ml.readers import PAD_ASKED, Folder, pad_ufes

SPEC = {"regions": ["ARM", "FACE"], "symptoms": ["itch", "grew"]}


def test_a_blank_answer_says_nothing_that_no_does_not():
    said_no = encode(SPEC, {"age": "50", "region": "FACE", "itch": "False", "grew": "UNK"})
    left_blank = encode(SPEC, {"age": "50", "region": "FACE"})
    assert np.array_equal(said_no, left_blank)
    assert list(encode(SPEC, {"age": 100, "region": "arm", "itch": True, "grew": "yes"})) == [1, 1, 0, 1, 1]
    assert list(encode(SPEC, {})) == [0, 0, 0, 0, 0]


def test_questions_asked_of_only_some_patients_are_never_read(tmp_path):
    header = "patient_id,diagnostic,img_id,smoke,drink,gender,diameter_1," + ",".join(PAD_ASKED)
    row = "P1,ACK,a.png,True,True,MALE,9,55,ARM,True,False,False,False,False,True"
    (tmp_path / "metadata.csv").write_text(f"{header}\n{row}\n", encoding="utf-8")
    with zipfile.ZipFile(tmp_path / "part.zip", "w") as archive:
        archive.writestr("imgs_part_1/a.png", b"pixels")
    with Folder(tmp_path) as folder:
        [sample] = list(pad_ufes(folder))
        assert folder.read(sample.image) == b"pixels"  # the picture is found inside the zip
    assert sample.label == "precancer" and sample.patient == "pad-ufes:P1"
    assert set(sample.extra) == {"diagnosis", *PAD_ASKED}


class Asks:
    def run(self, _, feed):
        assert feed["images"].shape == (1, 3, 32, 32)
        assert list(feed["answers"][0]) == [0, 0, 1, 1, 0]  # age 50, face, itches
        outline = np.full((1, 1, 32, 32), 9.0, dtype=np.float32)  # noise: this model never saw an outline
        return [
            np.array([[0.0, 0.0, 6.0]], np.float32),
            outline,
            np.zeros((1, 3, 1, 1), np.float32),
            np.zeros((1, 4)),
        ]


def test_a_skin_answer_uses_colour_and_the_patients_answers_and_draws_no_outline():
    meta = {
        "size": 32,
        "colour": True,
        "outlines": False,
        "answers": SPEC,
        "temperature": 1.0,
        "classes": ["benign", "precancer", "malignant"],
        "thresholds": {"benign": 0.7, "precancer": 0.7, "malignant": 0.7},
    }
    picture = Image.open(io.BytesIO(_png()))
    result = Model(meta, Asks()).answer(picture, {"age": 50, "region": "FACE", "itch": "yes"})
    assert result["answer"] == "malignant" and result["outline"] is None and result["lesion"] is None


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 120, 90)).save(buffer, "PNG")
    return buffer.getvalue()


def test_the_exported_file_takes_a_picture_and_answers(tmp_path):
    torch = pytest.importorskip("torch")
    ort = pytest.importorskip("onnxruntime")
    pytest.importorskip("onnx")
    from earlylight_ml.gate import features_of
    from earlylight_ml.model import Net
    from earlylight_ml.train import export

    weights = tmp_path / "w.pt"
    torch.save(Net(3, pretrained=False, answers=5).state_dict(), weights)
    session = ort.InferenceSession(
        str(export([weights], tmp_path, 64, 3, 3, 5)), providers=["CPUExecutionProvider"]
    )
    scores = session.run(
        ["scores"], {"images": np.zeros((2, 3, 64, 64), np.float32), "answers": np.zeros((2, 5), np.float32)}
    )
    assert scores[0].shape == (2, 3)
    assert features_of(session, np.zeros((2, 64, 64, 3), np.uint8)).shape == (2, 80)
