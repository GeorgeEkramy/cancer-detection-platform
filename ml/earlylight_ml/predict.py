"""One picture and an exported model in; a probability, "not sure" or "not this kind of picture", with the
outline and a heat map.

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
from earlylight_ml.picture import Frame, answers, diameters, largest_region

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

    def answer(self, picture: Image.Image) -> dict:
        frame = Frame.of(picture.size, self.meta["size"])
        square = np.asarray(frame.fit(picture.convert("L")), dtype=np.float32) / 255
        scores, outline, heat, features = self.session.run(None, {"images": square[None, None]})
        if self.gate is not None and distance(self.gate, features)[0] > self.meta["gate"]["limit"]:
            return {
                "answer": "other_kind",
                "probability_malignant": None,
                "lesion": None,
                "outline": None,
                "heat": None,
            }
        margin = float(scores[0, 1] - scores[0, 0]) / self.meta["temperature"]
        probability = float(1 / (1 + np.exp(-margin)))
        said = str(answers(np.array([probability]), self.meta["thresholds"])[0])

        likely = int(probability >= 0.5)
        pushed = np.clip(heat[0, likely] - heat[0, 1 - likely], 0, None)
        if pushed.max() > 0:
            pushed = pushed / pushed.max()
        warmth = Image.fromarray(np.uint8(pushed * 255))

        region = largest_region(frame.restore(outline[0, 0]) > np.log(OUTLINE_SURE / (1 - OUTLINE_SURE)))
        found = region.sum() >= SMALLEST * region.size
        return {
            "probability_malignant": probability,
            "answer": said,
            "lesion": diameters(region) if found else None,
            "outline": Image.fromarray(np.uint8(region) * 255) if found else None,
            "heat": frame.back(warmth.resize((frame.size, frame.size), Image.Resampling.BILINEAR)),
        }
