"""One picture and an exported model in; probabilities, the answer or "not sure" or "not this kind of
picture", with the outline and a heat map.

Needs only numpy, Pillow and onnxruntime, so that a small server can run it.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from earlylight_ml.gate import distance
from earlylight_ml.picture import Frame, answers, diameters, encode, erase_marks, largest_region, softmax

OUTLINE_SURE = 0.5  # a pixel belongs to the lesion above this probability
SMALLEST = 0.001  # an outlined region under this share of the picture is noise, not a lesion
# Chroma (largest channel minus smallest) that even the most colourful 1% of a scan's pixels stay under. The
# least colourful skin photograph in training reaches 13; scans and X-rays saved as colour files read 0.
GREY = 6
REFUSED = {
    "answer": "other_kind",
    "probability": None,
    "probabilities": None,
    "lesion": None,
    "outline": None,
    "heat": None,
}


def grey(picture: Image.Image) -> bool:
    """Whether a picture has no colour to speak of: a scan, not a photograph or a stained slide."""
    # A sample of the pixels, each kept as it is: averaging neighbours would wash colour out.
    sample = picture.convert("RGB").resize((256, 256), Image.Resampling.NEAREST)
    pixels = np.asarray(sample, dtype=np.int16)
    return bool(np.percentile(pixels.max(axis=2) - pixels.min(axis=2), 99) < GREY)


class Model:
    def __init__(self, meta: dict, session: Any, gate: dict | None = None):
        self.meta = meta
        self.session = session
        self.gate = gate

    @classmethod
    def load(cls, folder: Path) -> Model:
        import onnxruntime as ort

        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        files = {}
        for name, checksum in meta["sha256"].items():
            path = folder / Path(name).name
            files[name] = path.read_bytes()
            if hashlib.sha256(files[name]).hexdigest() != checksum:
                raise ValueError(
                    f"{path} is not the file that was measured: its checksum differs from meta.json"
                )
        gate = dict(np.load(io.BytesIO(files["gate.npz"]))) if "gate.npz" in files else None
        session = ort.InferenceSession(files["model.onnx"], providers=["CPUExecutionProvider"])
        return cls(meta, session, gate)

    def _run(self, picture: Image.Image, given: dict | None) -> tuple[Frame, list]:
        """The picture made ready and put through the model: scores, outline, heat map and features."""
        frame = Frame.of(picture.size, self.meta["size"])
        colour = self.meta.get("colour", False)
        if self.meta.get("erase_marks"):
            picture = erase_marks(picture)[0]
        square = np.asarray(frame.fit(picture.convert("RGB" if colour else "L")), dtype=np.float32) / 255
        feed = {"images": square.transpose(2, 0, 1)[None] if colour else square[None, None]}
        if "answers" in self.meta:
            feed["answers"] = encode(self.meta["answers"], given or {})[None]
        return frame, self.session.run(None, feed)

    def distance_from(self, picture: Image.Image) -> float:
        """How unlike the training pictures this one is, as a share of the refusal limit: 1 or less is near.
        Infinite where that cannot be said: no gate, or colour where the check reads grey or the other way."""
        if self.gate is None or self.meta.get("colour", False) == grey(picture):
            return math.inf
        features = self._run(picture, None)[1][3]
        return float(distance(self.gate, features)[0] / self.meta["gate"]["limit"])

    def answer(self, picture: Image.Image, given: dict | None = None) -> dict:
        """`given` holds the patient's answers, for the checks that ask questions."""
        # surer than texture: a grey picture is not what a colour check reads
        if self.meta.get("colour", False) and grey(picture):
            return dict(REFUSED)
        frame, (scores, outline, heat, features) = self._run(picture, given)
        if self.gate is not None and distance(self.gate, features)[0] > self.meta["gate"]["limit"]:
            return dict(REFUSED)
        classes = self.meta["classes"]  # the harmless one first
        chances = softmax(scores[0] / self.meta["temperature"])
        said = str(answers(chances[None], classes, self.meta["thresholds"])[0])

        likely = int(chances.argmax())
        others = np.delete(heat[0], likely, axis=0).mean(axis=0)
        pushed = np.clip(heat[0, likely] - others, 0, None)
        if pushed.max() > 0:
            pushed = pushed / pushed.max()
        warmth = Image.fromarray(np.uint8(pushed * 255))

        found = False
        if self.meta.get("outlines", True):  # a model that never saw an outline draws noise
            region = largest_region(frame.restore(outline[0, 0]) > np.log(OUTLINE_SURE / (1 - OUTLINE_SURE)))
            found = region.sum() >= SMALLEST * region.size
        return {
            "probability": float(1 - chances[0]),  # of anything but the harmless class
            "probabilities": {name: float(chance) for name, chance in zip(classes, chances, strict=True)},
            "answer": said,
            "lesion": diameters(region) if found else None,
            "outline": Image.fromarray(np.uint8(region) * 255) if found else None,
            "heat": frame.back(warmth.resize((frame.size, frame.size), Image.Resampling.BILINEAR)),
        }
