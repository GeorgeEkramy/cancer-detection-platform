"""Which kind of picture is this? A small model that keeps each check to the kind it learned.

A check's own refusal (gate.py) cannot tell a mammogram from a brain slice: both lie close to what the check
saw in training. This model has been shown each kind, and a check answers only a picture likely enough to be
of its own group (kinds.json). The groups are coarse on purpose. Shown one collection of a kind, the model
learns that collection's machine as much as the organ: taught breast ultrasound from one, it called 98% of
another hospital's thyroid. Ultrasound against anything else, or a stained slide against a scan, it gets right
on collections it never saw.

    python -m earlylight_ml.kind --data RAW --work WORK --out DIR [--models ARTIFACTS]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageEnhance
from sklearn.linear_model import LogisticRegression
from torch import nn
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

from .picture import letterbox
from .predict import Kinds, Model, read
from .readers import Folder

HERE = Path(__file__).parent
SIZE = 224
PICTURES = (".png", ".jpg", ".jpeg", ".tif", ".bmp")


def pictures(
    data: Path, work: Path, source: str, split: str, count: int, size: int | None = SIZE
) -> Iterator[Image.Image]:
    """An even sample of a collection. `split` is "learn", "held-out" or "outside" (all of it).

    "skin:NAME" reads the prepared skin pictures of that collection; anything else, the downloaded folder.
    Pictures come as squares of `size`, or as they are where `size` is None.
    """

    def shaped(picture: Image.Image) -> Image.Image:
        return picture if size is None else letterbox(picture, size, Image.Resampling.BILINEAR)

    if source.startswith("skin:"):
        with (work / "skin" / "table.csv").open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        images = np.load(work / "skin" / "images.npy", mmap_mode="r")
        side = {"learn": ("train",), "held-out": ("test",), "outside": ("outside",)}[split]
        found = [i for i, r in enumerate(rows) if r["dataset"] == source[5:] and r["side"] in side]
        for i in found[:: max(1, len(found) // count)][:count]:
            yield shaped(Image.fromarray(np.asarray(images[i])).convert("RGB"))
        return
    with Folder(data / source) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith(PICTURES) and "mask" not in n.lower())
        names = [n for n in names if not n.rsplit("/", 1)[-1].startswith("BACK-")]  # blank glass, not tissue
        if split != "outside":
            # the publisher's own test pictures, where there are any
            given = [n for n in names if "/test/" in f"/{n}"]
            if given:
                names = given if split == "held-out" else [n for n in names if "/train/" in f"/{n}"]
            else:
                # by name, so that one patient's pictures stay on one side
                cut = int(len(names) * 0.8)
                names = names[:cut] if split == "learn" else names[cut:]
        if not names:
            raise ValueError(f"no pictures for {source} ({split})")
        for name in names[:: max(1, len(names) // count)][:count]:
            with Image.open(io.BytesIO(z.read(name))) as image:
                yield shaped(image.convert("RGB"))


def varied(picture: Image.Image, rng: np.random.Generator) -> Image.Image:
    """Mirrored, cropped and relit: so that a collection's borders and settings are not what names a kind."""
    if rng.random() < 0.5:
        picture = picture.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    side = int(picture.width * rng.uniform(0.7, 1.0))
    left, top = rng.integers(0, picture.width - side + 1, size=2)
    picture = picture.crop((left, top, left + side, top + side)).resize(
        (SIZE, SIZE), Image.Resampling.BILINEAR
    )
    picture = ImageEnhance.Brightness(picture).enhance(rng.uniform(0.7, 1.3))
    return ImageEnhance.Contrast(picture).enhance(rng.uniform(0.7, 1.3))


class Router(nn.Module):
    """ImageNet features, averaged over the picture, and one linear layer."""

    def __init__(self, kinds: int, pretrained: bool = True):
        super().__init__()
        weights = MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        self.features = mobilenet_v3_small(weights=weights).features
        self.head = nn.Linear(576, kinds)
        self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
        self.register_buffer("spread", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def summary(self, images: torch.Tensor) -> torch.Tensor:
        return self.features((images - self.mean) / self.spread).mean(dim=(2, 3))

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        return self.head(self.summary(images))


@torch.no_grad()
def features(router: Router, found: Iterator[Image.Image], batch: int = 64) -> np.ndarray:
    """One line per picture. Read a batch at a time: thousands of pictures need not sit in memory."""
    out, waiting = [], []

    def run() -> None:
        stack = np.stack([np.asarray(p, dtype=np.float32) for p in waiting]).transpose(0, 3, 1, 2) / 255
        out.append(router.summary(torch.from_numpy(stack)).numpy())
        waiting.clear()

    for picture in found:
        waiting.append(picture)
        if len(waiting) == batch:
            run()
    if waiting:
        run()
    return np.concatenate(out)


def build(data: Path, work: Path, out: Path, setup: dict, count: int, pretrained: bool = True) -> dict:
    """Learn each kind, score it, and write kind.onnx and kind.json."""
    kinds = setup["kinds"]
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    router = Router(len(kinds), pretrained).eval()
    names = list(kinds)

    def learning(kind: str) -> Iterator[Image.Image]:
        for source in kinds[kind]["learn"]:
            for picture in pictures(data, work, source, "learn", count):
                yield picture
                yield varied(picture, rng)
                yield varied(picture, rng)

    x, y = [], []
    for k, kind in enumerate(names):
        x.append(features(router, learning(kind)))
        y.append(np.full(len(x[-1]), k))
        print(f"{kind}: {len(x[-1])} pictures to learn from", flush=True)
    linear = LogisticRegression(C=0.1, class_weight="balanced", max_iter=3000)
    linear.fit(np.concatenate(x), np.concatenate(y))
    with torch.no_grad():
        router.head.weight.copy_(torch.from_numpy(linear.coef_).float())
        router.head.bias.copy_(torch.from_numpy(linear.intercept_).float())

    sets = {}  # (kind, set name) -> chances of each kind, one line per picture
    for kind in names:
        held = [p for source in kinds[kind]["learn"] for p in pictures(data, work, source, "held-out", count)]
        sets[kind, "held-out"] = linear.predict_proba(features(router, iter(held)))
        for source in kinds[kind].get("outside", []):
            found = features(router, pictures(data, work, source, "outside", count))
            sets[kind, source.removeprefix("skin:")] = linear.predict_proba(found)

    out.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        router,
        (torch.zeros(1, 3, SIZE, SIZE),),
        str(out / "kind.onnx"),
        dynamo=False,
        opset_version=17,
        input_names=["images"],
        output_names=["scores"],
        dynamic_axes={"images": {0: "batch"}, "scores": {0: "batch"}},
    )
    meta = {
        "size": SIZE,
        "kinds": names,
        "groups": {kind: spec["group"] for kind, spec in kinds.items()},
        "checks": {kind: spec["check"] for kind, spec in kinds.items() if "check" in spec},
        "floor": setup["floor"],
        "veto": setup.get("veto", {}),
        "reads": setup.get("reads", {}),
        "sha256": hashlib.sha256((out / "kind.onnx").read_bytes()).hexdigest(),
    }
    judge = Kinds(meta, session=None)  # the same rule the server applies, on the chances already at hand
    checks = sorted({*meta["checks"].values(), *meta["reads"]})
    meta["measured"] = {}
    for (kind, source), chances in sets.items():
        likely = [names[i] for i in chances.argmax(axis=1)]
        rows = [dict(zip(names, row, strict=True)) for row in chances.tolist()]
        meta["measured"][f"{kind}/{source}"] = {
            "pictures": len(rows),
            "named_right": float(np.mean([name == kind for name in likely])),
            "group_right": float(np.mean([meta["groups"][name] == meta["groups"][kind] for name in likely])),
            # the share of these pictures each check would be allowed to read
            "let_through": {
                task: float(np.mean([not judge.refuses(task, row) for row in rows])) for task in checks
            },
        }
    (out / "kind.json").write_text(json.dumps(meta, indent=1), encoding="utf-8", newline="\n")
    return meta


def together(
    data: Path, work: Path, out: Path, artifacts: Path, setup: dict, count: int, only: set[str] | None = None
) -> dict:
    """What matters in use: the share of each set each installed check answers, without and with this.

    `only` names collections, to score the model on them without going through all the others."""
    router = Kinds.load(out)
    models = {p.parent.name: Model.load(p.parent) for p in sorted(artifacts.glob("*/model.onnx"))}
    said = {}
    for kind, spec in setup["kinds"].items():
        sources = [(s, "held-out") for s in spec["learn"]] + [(s, "outside") for s in spec.get("outside", [])]
        for source, split in sources:
            if only and source not in only:
                continue
            seen = right = 0
            row = {task: {"alone": 0, "with": 0} for task in models}
            # As they are, so the checks see what a person would upload, not this model's small copy; one at a
            # time, as a few hundred whole screen captures do not fit in memory.
            for picture in pictures(data, work, source, split, count, size=None):
                seen += 1
                chances = router.chances(picture)
                right += router.meta["groups"][max(chances, key=chances.__getitem__)] == spec["group"]
                for task, model in models.items():
                    row[task]["alone"] += model.answer(picture, {})["answer"] != "other_kind"
                    # with the guard as the app reads it: a refused screen capture gets its second look
                    row[task]["with"] += read(model, picture, {}, router, task)[0]["answer"] != "other_kind"
            row = {task: {how: n / seen for how, n in counts.items()} for task, counts in row.items()}
            said[f"{kind}/{'held-out' if split == 'held-out' else source.removeprefix('skin:')}"] = row
            shares = {t: f"{v['alone']:.0%} -> {v['with']:.0%}" for t, v in row.items()}
            print(source, split, f"n={seen} group {right / seen:.1%}", shares, flush=True)
    return said


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True, help="downloaded collections")
    parser.add_argument("--work", type=Path, required=True, help="prepared pictures (the skin ones are read)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--models", type=Path, help="installed checks, to measure both refusals together")
    parser.add_argument("--count", type=int, default=400, help="pictures taken from each collection")
    parser.add_argument(
        "--only", nargs="+", help="score the model already in --out on these collections; learn nothing"
    )
    args = parser.parse_args()
    setup = json.loads((HERE / "kinds.json").read_text(encoding="utf-8"))
    if args.only:
        if not args.models:
            parser.error("--only needs --models")
        together(args.data, args.work, args.out, args.models, setup, args.count, set(args.only))
        return
    meta = build(args.data, args.work, args.out, setup, args.count)
    for name, row in meta["measured"].items():
        let = " ".join(f"{task}={share:.0%}" for task, share in row["let_through"].items())
        kind, group = row["named_right"], row["group_right"]
        print(f"{name:38} n={row['pictures']:4} kind {kind:6.1%} group {group:6.1%}  {let}", flush=True)
    if args.models:
        meta["together"] = together(args.data, args.work, args.out, args.models, setup, min(args.count, 100))
        (args.out / "kind.json").write_text(json.dumps(meta, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
