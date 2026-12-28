"""How the breast check reads captures of a whole scanner screen: its test pictures, then the same ones put
on a made-up screen, with and without the second look, and other kinds of picture, which must stay refused.

usage: python -m earlylight_ml.screens --data DIR --work DIR --models DIR
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections.abc import Iterator
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .predict import Kinds, Model, read
from .readers import open_set

SETTINGS = ["FR 27", "Frq 13.0", "Gn 46", "S/A 2/1", "Map F/0", "D 4.0", "DR 69", "AO% 100"]
STRAYS, EACH = ("brain", "colon", "mammogram"), 100


def screen(picture: Image.Image) -> Image.Image:
    """A drawing of a scanner's screen: the scan takes about half, with settings and a ruler around."""
    width, height = picture.size
    page = Image.new("RGB", (round(width / 0.66), round(height / 0.8)))
    left, top = round(width * 0.14), round(height * 0.12)
    page.paste(picture, (left, top))
    draw = ImageDraw.Draw(page)
    for row, text in enumerate(SETTINGS):
        draw.text((left + width + 12, top + row * max(14, height // 16)), text, fill=(210, 210, 210))
    for y in range(height // 2):
        draw.line([(8, top + y), (18, top + y)], fill=(255 - 500 * y // height,) * 3)
    for y in range(0, height, max(20, height // 8)):
        draw.text((left + width + 2, top + y), "-", fill=(230, 230, 230))
    draw.text((12, 6), "LOGIQ E9", fill=(230, 230, 230))
    return page


def test_pictures(data: Path, work: Path, task: str) -> Iterator[tuple[str, Image.Image]]:
    with (work / task / "table.csv").open(encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if r["side"] == "test" and r["label"]]
    if task != "breast":
        rows = rows[:: max(1, len(rows) // EACH)][:EACH]
    archives = {name: open_set(data, name) for name in sorted({r["dataset"] for r in rows})}
    for row in rows:
        with Image.open(io.BytesIO(archives[row["dataset"]].read(row["image"]))) as image:
            yield row["label"], image.convert("RGB")


def summary(truth: np.ndarray, said: np.ndarray) -> dict:
    decided, cancer = np.isin(said, ["benign", "malignant"]), truth == "malignant"
    shares = {
        "refused": said == "other_kind",
        "unsure": said == "unsure",
        "right_when_decided": (said == truth)[decided],
        "cancers_called_benign": said[cancer] == "benign",
    }
    return {name: round(float(values.mean()), 3) for name, values in shares.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for name in ("data", "work", "models"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    model, kinds = Model.load(args.models / "breast"), Kinds.load(args.models / "kind")

    def answers(picture: Image.Image) -> tuple[str, str]:
        """Without the second look, and as the app reads it, with it."""
        whole = "other_kind" if kinds.judge("breast", picture)[0] else model.answer(picture)["answer"]
        return whole, read(model, picture, kinds=kinds, task="breast")[0]["answer"]

    classes = model.meta["classes"]
    breast = [(label, p) for label, p in test_pictures(args.data, args.work, "breast") if label in classes]
    truth = np.array([label for label, _ in breast])
    for name, change in (("as published", lambda p: p), ("on a screen", screen)):
        said = np.array([answers(change(p)) for _, p in breast])
        for column, how in enumerate(("whole", "second look")):
            print(f"{name}, {how}:", json.dumps(summary(truth, said[:, column])), flush=True)
    for task in STRAYS:
        said = np.array([answers(p) for _, p in test_pictures(args.data, args.work, task)])
        accepted = (said != "other_kind").sum(axis=0)
        print(f"{task} read as breast: {accepted[0]} whole, {accepted[1]} with second look, of {len(said)}")


if __name__ == "__main__":
    main()
