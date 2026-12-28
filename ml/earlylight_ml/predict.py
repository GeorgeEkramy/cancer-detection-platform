"""One picture and an exported model in; probabilities, the answer or "not sure" or "not this kind of
picture", with the outline and a heat map.

Needs only numpy, Pillow and onnxruntime, so that a small server can run it.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from earlylight_ml.gate import distance
from earlylight_ml.picture import Frame, answers, diameters, encode, largest_region, softmax

OUTLINE_SURE = 0.5  # a pixel belongs to the lesion above this probability
SMALLEST = 0.001  # an outlined region under this share of the picture is noise, not a lesion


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

    def answer(self, picture: Image.Image, given: dict | None = None) -> dict:
        """`given` holds the patient's answers, for the checks that ask questions."""
        frame = Frame.of(picture.size, self.meta["size"])
        colour = self.meta.get("colour", False)
        square = np.asarray(frame.fit(picture.convert("RGB" if colour else "L")), dtype=np.float32) / 255
        feed = {"images": square.transpose(2, 0, 1)[None] if colour else square[None, None]}
        if "answers" in self.meta:
            feed["answers"] = encode(self.meta["answers"], given or {})[None]
        scores, outline, heat, features = self.session.run(None, feed)
        if self.gate is not None and distance(self.gate, features)[0] > self.meta["gate"]["limit"]:
            return {
                "answer": "other_kind",
                "probability": None,
                "probabilities": None,
                "lesion": None,
                "outline": None,
                "heat": None,
            }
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
