"""Picture geometry shared by preparation and prediction, and the answer rule. Only numpy and Pillow."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image


def letterbox(image: Image.Image, size: int, resample: Image.Resampling) -> Image.Image:
    """Fit into a square without stretching: a lesion's shape is part of what tells benign from malignant."""
    return Frame.of(image.size, size).fit(image, resample)


@dataclass(frozen=True)
class Frame:
    """Where a picture sits inside the model's square, and the way back."""

    width: int
    height: int
    size: int
    inner: tuple[int, int]
    corner: tuple[int, int]

    @classmethod
    def of(cls, shape: tuple[int, int], size: int) -> Frame:
        width, height = shape
        scale = size / max(width, height)
        inner = (max(1, round(width * scale)), max(1, round(height * scale)))
        return cls(width, height, size, inner, ((size - inner[0]) // 2, (size - inner[1]) // 2))

    def fit(self, image: Image.Image, resample: Image.Resampling = Image.Resampling.BILINEAR) -> Image.Image:
        canvas = Image.new(image.mode, (self.size, self.size))
        canvas.paste(image.resize(self.inner, resample), self.corner)
        return canvas

    def back(
        self, square: Image.Image, resample: Image.Resampling = Image.Resampling.BILINEAR
    ) -> Image.Image:
        left, top = self.corner
        box = (left, top, left + self.inner[0], top + self.inner[1])
        return square.crop(box).resize((self.width, self.height), resample)

    def restore(self, values: np.ndarray) -> np.ndarray:
        """A square array of numbers, at the picture's own size."""
        return np.asarray(self.back(Image.fromarray(values.astype(np.float32), mode="F")))


def softmax(scores: np.ndarray) -> np.ndarray:
    shifted = np.exp(scores - scores.max(axis=-1, keepdims=True))
    return shifted / shifted.sum(axis=-1, keepdims=True)


def encode(spec: dict, given: dict) -> np.ndarray:
    """The patient's answers as numbers, in the order the model learned them.

    Anything left blank counts as "no", so that a blank says nothing by itself: in the training data blanks
    are commoner for some diagnoses than for others, and a model would learn that instead of the patient.
    """
    age = given.get("age")
    values = [(float(age) - 50) / 50 if age not in (None, "") else 0.0]
    values += [float(str(given.get("region", "")).upper() == name) for name in spec["regions"]]
    values += [float(str(given.get(name, "")).lower() in ("true", "yes", "1")) for name in spec["symptoms"]]
    return np.array(values, dtype=np.float32)


def answers(probabilities: np.ndarray, classes: list[str], q: dict[str, float]) -> np.ndarray:
    """The one class that is possible for each case and also the likeliest, or "unsure".

    Unsure when several classes are possible, or none, or when the only possible one is not the likeliest:
    with one-sided thresholds that can happen, and naming a class the model thinks less likely would mislead.
    It only ever turns an answer into "unsure".
    """
    possible = 1 - probabilities <= np.array([q[name] for name in classes])
    best = probabilities.argmax(axis=1)
    named = (possible.sum(axis=1) == 1) & possible[np.arange(len(best)), best]
    return np.where(named, np.array(classes)[best], "unsure")


def largest_region(mask: np.ndarray) -> np.ndarray:
    """The biggest connected patch of an outline."""
    left = mask.copy()
    best = np.zeros_like(mask)
    height, width = mask.shape
    while left.sum() > best.sum():
        start = tuple(int(v) for v in np.unravel_index(np.argmax(left), left.shape))
        left[start] = False
        patch, stack = [start], [start]
        while stack:
            row, column = stack.pop()
            for r, c in ((row - 1, column), (row + 1, column), (row, column - 1), (row, column + 1)):
                if 0 <= r < height and 0 <= c < width and left[r, c]:
                    left[r, c] = False
                    patch.append((r, c))
                    stack.append((r, c))
        if len(patch) > best.sum():
            best = np.zeros_like(mask)
            best[tuple(np.array(patch).T)] = True
    return best


def diameters(region: np.ndarray) -> dict:
    """The longest diameter and the longest one across it, in pixels, as radiologists measure (RECIST)."""
    edge = region & ~(
        np.pad(region, 1)[:-2, 1:-1]
        & np.pad(region, 1)[2:, 1:-1]
        & np.pad(region, 1)[1:-1, :-2]
        & np.pad(region, 1)[1:-1, 2:]
    )
    points = np.argwhere(edge)[:, ::-1].astype(np.float32)  # x, y
    if len(points) > 1500:
        points = points[:: len(points) // 1500 + 1]
    squared = ((points[:, None] - points[None]) ** 2).sum(-1)
    a, b = np.unravel_index(np.argmax(squared), squared.shape)
    long = float(np.sqrt(squared[a, b]))
    along = (points[b] - points[a]) / max(long, 1e-6)
    across = points @ np.array([-along[1], along[0]], dtype=np.float32)
    short = float(across.max() - across.min())
    return {
        "long": round(long + 1, 1),  # pixel centres to outer edges
        "short": round(short + 1, 1),
        "ends": [[int(v) for v in points[a]], [int(v) for v in points[b]]],
    }
