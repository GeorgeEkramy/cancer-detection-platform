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


def answers(probabilities: np.ndarray, classes: list[str], q: dict[str, float]) -> np.ndarray:
    """The one class that is possible for each case, or "unsure": several are, or none."""
    possible = 1 - probabilities <= np.array([q[name] for name in classes])
    return np.where(possible.sum(axis=1) == 1, np.array(classes)[possible.argmax(axis=1)], "unsure")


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
