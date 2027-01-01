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
from earlylight_ml.picture import (
    Frame,
    answers,
    diameters,
    encode,
    erase_marks,
    largest_region,
    letterbox,
    placed,
    scan_box,
    sharpness,
    softmax,
)

OUTLINE_SURE = 0.5  # a pixel belongs to the lesion above this probability
SMALLEST = 0.001  # an outlined region under this share of the picture is noise, not a lesion
# Chroma (largest channel minus smallest) that even the most colourful 1% of a scan's pixels stay under. The
# least colourful skin photograph in training reaches 13; scans and X-rays saved as colour files read 0.
GREY = 6
ON_SCREENS = ("breast",)  # ultrasound: often uploaded as a capture of the scanner's whole screen
# A second look reads a picture already turned away once, so its cut-out must be nearer the training pictures:
# within 0.75 of the gate's limit, which is where 99% of the breast check's validation pictures lie (#221).
SECOND_LOOK = 0.75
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


def _session(model: bytes) -> Any:
    """A server holds several models and answers several people at once. By default each model's threads spin
    while they wait for work, taking the processor from the model that has some, and each model keeps the most
    memory it ever needed."""
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.enable_cpu_mem_arena = False
    return ort.InferenceSession(model, options, providers=["CPUExecutionProvider"])


class Kinds:
    """Names the kind of picture, so that a check reads only its own (see kind.py)."""

    def __init__(self, meta: dict, session: Any):
        self.meta = meta
        self.session = session

    @classmethod
    def load(cls, folder: Path) -> Kinds:
        meta = json.loads((folder / "kind.json").read_text(encoding="utf-8"))
        body = (folder / "kind.onnx").read_bytes()
        if hashlib.sha256(body).hexdigest() != meta["sha256"]:
            raise ValueError(f"{folder / 'kind.onnx'} is not the file that was measured")
        return cls(meta, _session(body))

    def chances(self, picture: Image.Image) -> dict[str, float]:
        square = letterbox(picture.convert("RGB"), self.meta["size"], Image.Resampling.BILINEAR)
        feed = {"images": (np.asarray(square, dtype=np.float32) / 255).transpose(2, 0, 1)[None]}
        scores = self.session.run(None, feed)[0]
        return dict(zip(self.meta["kinds"], softmax(scores[0]).tolist(), strict=True))

    def vetoed(self, task: str, chances: dict[str, float]) -> bool:
        """Clearly a kind of picture the check is fooled by, such as another organ."""
        return any(chances[kind] > limit for kind, limit in self.meta.get("veto", {}).get(task, {}).items())

    def another_organ(self, task: str, picture: Image.Image) -> bool:
        return self.vetoed(task, self.chances(picture))

    def refuses(self, task: str, chances: dict[str, float]) -> bool:
        """Not likely enough to be of the check's group of kinds, or clearly a kind the check is fooled by."""
        groups = self.meta["groups"]
        own = {groups[kind] for kind, check in self.meta["checks"].items() if check == task}
        if told := self.meta.get("reads", {}).get(task):  # a check added after this model learnt its kinds
            own.add(told)
        if not own:  # a check this model was never told about: nothing to say
            return False
        share = sum(chance for kind, chance in chances.items() if groups[kind] in own)
        return share < self.meta["floor"] or self.vetoed(task, chances)

    def judge(self, task: str, picture: Image.Image) -> tuple[bool, str | None]:
        """Whether `task` must not read this picture, and which check the picture looks to be for."""
        chances = self.chances(picture)
        return self.refuses(task, chances), self.meta["checks"].get(max(chances, key=chances.__getitem__))


class Model:
    def __init__(self, meta: dict, session: Any, gate: dict | None = None):
        self.meta = meta
        self.session = session
        self.gate = gate

    @classmethod
    def load(cls, folder: Path) -> Model:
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
        session = _session(files["model.onnx"])
        return cls(meta, session, gate)

    def answer(self, picture: Image.Image, given: dict | None = None, within: float = 1.0) -> dict:
        """`given` holds the patient's answers, for the checks that ask questions. `within` narrows how far
        from the training pictures a picture may be: 1 is the gate's own limit."""
        # a mammogram is mostly black film: the model looks at the breast, and what it draws is put back
        if self.meta.get("crop_to_scan") and (box := scan_box(picture)):
            return placed(self._look(picture.crop(box), given, within), box, picture.size)
        return self._look(picture, given, within)

    def _look(self, picture: Image.Image, given: dict | None, within: float) -> dict:
        frame = Frame.of(picture.size, self.meta["size"])
        colour = self.meta.get("colour", False)
        if colour and grey(picture):  # surer than texture: a grey picture is not what a colour check reads
            return dict(REFUSED)
        if self.meta.get("erase_marks"):
            picture = erase_marks(picture)[0]
        square = np.asarray(frame.fit(picture.convert("RGB" if colour else "L")), dtype=np.float32) / 255
        if (blur := self.meta.get("blur")) and sharpness(square) < blur["limit"]:
            return dict(REFUSED, reason="blurred")  # softer than any check was shown to read
        feed = {"images": square.transpose(2, 0, 1)[None] if colour else square[None, None]}
        if "answers" in self.meta:
            feed["answers"] = encode(self.meta["answers"], given or {})[None]
        scores, outline, heat, features = self.session.run(None, feed)
        if self.gate is not None and distance(self.gate, features)[0] > self.meta["gate"]["limit"] * within:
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


def read(
    model: Model,
    picture: Image.Image,
    given: dict | None = None,
    kinds: Kinds | None = None,
    task: str = "",
) -> tuple[dict, str | None]:
    """The check's answer, and which check the picture looks to be for. With `kinds`, another kind of picture
    never reaches the check. A refused screen capture gets a second, stricter look with the scan cut out of
    it, unless the whole screen is clearly of another organ."""

    def ask(shown: Image.Image, **stricter: float) -> tuple[dict, str | None]:
        refused, other = kinds.judge(task, shown) if kinds else (False, None)
        if refused:
            return dict(REFUSED), other
        if given is None:
            return model.answer(shown, **stricter), other
        return model.answer(shown, given, **stricter), other

    found, other = ask(picture)
    if (
        found["answer"] == "other_kind"
        and task in ON_SCREENS
        and (box := scan_box(picture))
        and not (kinds and kinds.another_organ(task, picture))
    ):
        again = ask(picture.crop(box), within=SECOND_LOOK)[0]
        if again["answer"] != "other_kind":
            found = placed(again, box, picture.size)
        elif "reason" in again:  # the scan on the screen was found, and it is the scan that cannot be read
            found = again
    return found, other
