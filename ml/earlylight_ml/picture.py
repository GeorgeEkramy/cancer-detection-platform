"""Picture geometry shared by preparation and prediction, and the answer rule. Only numpy and Pillow."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil

import numpy as np
from PIL import Image, ImageFilter


def letterbox(image: Image.Image, size: int, resample: Image.Resampling) -> Image.Image:
    """Fit into a square without stretching: a lesion's shape is part of what tells benign from malignant."""
    return Frame.of(image.size, size).fit(image, resample)


def sharpness(square: np.ndarray) -> float:
    """How crisp a picture is, as the model is given it (0 to 1): how sharply its edges turn (second
    differences) against how steep they are (first differences), the black surround left out. Blur lowers the
    first far more than the second; contrast and brightness move both alike, so they hardly change it."""
    grey = (square if square.ndim == 2 else square.mean(axis=2)).astype(np.float32) * 255
    inner = grey[1:-1, 1:-1]
    edges = 4 * inner - grey[:-2, 1:-1] - grey[2:, 1:-1] - grey[1:-1, :-2] - grey[1:-1, 2:]
    slopes = np.abs(grey[1:-1, 2:] - grey[1:-1, :-2]) + np.abs(grey[2:, 1:-1] - grey[:-2, 1:-1])
    ink = inner > 8
    return float(np.abs(edges[ink]).mean() / (slopes[ink].mean() + 1)) if ink.any() else 0.0


# A sonographer's measurement mark: a bright "+", arms at least MARK_ARM pixels long that end before MARK_END.
MARK_ARM, MARK_END, MARK_REACH = 4, 11, 18
MARK_BRIGHT, MARK_STEP = 130, 40  # the arms' darkest pixel, and how far the corners between them lie below


def marks(grey: np.ndarray) -> list[tuple[int, int]]:
    """Where the measurement marks of an ultrasound picture are, as (row, column)."""
    height, width = grey.shape
    pad = np.pad(grey.astype(np.int16), MARK_END)

    def moved(row: int, column: int) -> np.ndarray:
        top, left = MARK_END + row, MARK_END + column
        return pad[top : top + height, left : left + width]

    arm = [(s * d, 0) for d in range(1, MARK_ARM + 1) for s in (1, -1)]
    cross = [(0, 0), *arm, *((column, row) for row, column in arm)]
    corners = [(a * d, b * d) for d in (2, 3) for a in (1, -1) for b in (1, -1)]
    lowest = np.minimum.reduce([moved(*at) for at in cross])
    between = np.mean([moved(*at) for at in corners], axis=0)
    # A line has bright pixels far along it in two directions; a cross has ended in at least three.
    far = ((MARK_END, 0), (-MARK_END, 0), (0, MARK_END), (0, -MARK_END))
    ended = sum((moved(*at) < lowest - MARK_STEP / 2).astype(np.int8) for at in far)
    hits = (lowest > MARK_BRIGHT) & (lowest - between > MARK_STEP) & (ended >= 3)

    found: list[tuple[int, int]] = []
    for row, column in zip(*np.nonzero(hits), strict=True):
        if all(abs(row - r) > MARK_ARM or abs(column - c) > MARK_ARM for r, c in found):
            found.append((int(row), int(column)))
    return found


def erase_marks(image: Image.Image) -> tuple[Image.Image, int]:
    """The grey picture without its measurement marks and the numbers beside them, and how many there were.

    Who gets measured goes partly with the diagnosis: a model must neither learn from the marks nor read them.
    """
    grey = np.array(image.convert("L"))
    found = marks(grey)
    for row, column in found:
        window = (
            slice(max(row - MARK_REACH, 0), row + MARK_REACH + 1),
            slice(max(column - MARK_REACH, 0), column + MARK_REACH + 1),
        )
        patch = grey[window].astype(np.int16)
        usual = np.median(patch)
        bright = (patch > 150) & (patch > usual + 50)
        grown = bright.copy()  # one pixel wider, for the soft edge around each stroke
        grown[1:] |= bright[:-1]
        grown[:-1] |= bright[1:]
        grown[:, 1:] |= bright[:, :-1]
        grown[:, :-1] |= bright[:, 1:]
        grey[window][grown] = np.uint8(usual)
    return Image.fromarray(grey), len(found)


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

    Where `q` has a "rest" entry, sure or not is decided on the harmless class (the first) against all the
    others together, and the likeliest of the others is then named.
    """
    if "rest" in q and len(classes) > 2:
        two = np.stack([probabilities[:, 0], 1 - probabilities[:, 0]], axis=1)
        first = answers(two, [classes[0], "rest"], q)
        best = probabilities.argmax(axis=1)
        return np.where(first == "rest", np.where(best != 0, np.array(classes)[best], "unsure"), first)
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


# A scanner's screen puts menus, a grey bar and a ruler around the scan. Below SCREEN_DARK is background; a
# picture whose scan already covers SCREEN_SHARE of it is left alone.
SCREEN_DARK, SCREEN_SHARE = 20, 0.75


def scan_box(picture: Image.Image) -> tuple[int, int, int, int] | None:
    """(left, top, right, bottom) of the scan on a whole screen; None if there is nothing to cut."""
    small = picture.convert("L")
    small.thumbnail((192, 192))
    bright = small.point(lambda value: 255 if value > SCREEN_DARK else 0)
    opened = bright.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))  # no more text
    rows, columns = np.nonzero(largest_region(np.asarray(opened) > 0))
    if not rows.size:
        return None
    across, down = picture.width / small.width, picture.height / small.height
    left, top = int(columns.min() * across), int(rows.min() * down)
    right = min(picture.width, ceil((columns.max() + 1) * across))
    bottom = min(picture.height, ceil((rows.max() + 1) * down))
    if (right - left) * (bottom - top) >= SCREEN_SHARE * picture.width * picture.height:
        return None
    return left, top, right, bottom


def placed(found: dict, box: tuple[int, int, int, int], size: tuple[int, int]) -> dict:
    """A check's answer about the part of a picture inside `box`, drawn back onto the whole picture."""
    found = dict(found)
    for name in ("outline", "heat"):
        if found[name] is not None:
            whole = Image.new(found[name].mode, size)
            whole.paste(found[name], box[:2])
            found[name] = whole
    if found["lesion"]:
        ends = [[x + box[0], y + box[1]] for x, y in found["lesion"]["ends"]]
        found["lesion"] = found["lesion"] | {"ends": ends}
    return found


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
    width, height = np.ptp(points, axis=0)
    return {
        "long": round(long + 1, 1),  # pixel centres to outer edges
        "short": round(short + 1, 1),
        "ends": [[int(v) for v in points[a]], [int(v) for v in points[b]]],
        "tall": bool(height > width),  # on ultrasound, a lump taller than it is wide is a warning sign
    }
