"""Is this the kind of picture the model learned from? A skin photograph must not get a breast answer.

The texture of a picture, as an early stage of the model sees it, is compared with that of its training
pictures (principal components plus what they leave over). The model's final summary was tried first and let
through 54% of brain scans: by then everything not needed for the answer has been thrown away.

The limit refuses at most about 1% of real validation pictures. Where every other kind of picture tried sits
well beyond that point, the limit moves halfway to the nearest of them: pictures of the right kind from a new
laboratory or camera fall in between, and a limit set on validation alone turns many of them away. The refusal
rate is then measured on test pictures, outside pictures and the other kinds.

    python -m earlylight_ml.gate breast --work DIR --out DIR --data DIR --wrong brisc isic2024-permissive
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from earlylight_ml.picture import letterbox, sharpness
from earlylight_ml.readers import Folder

DIMENSIONS = 16
REFUSE_REAL = 0.01


def fit(features: np.ndarray, dimensions: int = DIMENSIONS) -> dict[str, np.ndarray]:
    mean = features.mean(axis=0)
    centred = features - mean
    _, spread, directions = np.linalg.svd(centred, full_matrices=False)
    kept = min(dimensions, len(directions) - 1)
    components = directions[:kept]
    over = centred - centred @ components.T @ components
    return {
        "mean": mean.astype(np.float32),
        "components": components.astype(np.float32),
        "variance": (spread[:kept] ** 2 / (len(features) - 1)).astype(np.float32),
        "rest": np.float32((over**2).sum(axis=1).mean()),
    }


def distance(gate: dict, features: np.ndarray) -> np.ndarray:
    centred = features - gate["mean"]
    along = centred @ gate["components"].T
    over = centred - along @ gate["components"]
    return (along**2 / gate["variance"]).mean(axis=1) + (over**2).sum(axis=1) / gate["rest"]


def limit_between(real: np.ndarray, others: list[np.ndarray]) -> float:
    """The distance past which a picture is refused: halfway, on a log scale, from where all but 1% of real
    validation pictures lie to where the nearest other kind begins (its closest 1%). Never below the former.
    """
    floor = float(np.quantile(real, 1 - REFUSE_REAL))
    nearest = min((float(np.quantile(d, REFUSE_REAL)) for d in others), default=floor)
    return float(np.sqrt(floor * max(nearest, floor)))


def blur_limit(images: np.ndarray, sides: np.ndarray) -> dict:
    """The softness past which a check refuses: all but 1% of its validation pictures are crisper. Says too
    what share of the other real pictures that turns away (little is good)."""
    found = np.array([sharpness(image / 255) for image in images])
    limit = float(np.quantile(found[sides == "val"], REFUSE_REAL))
    shares = {s: float(np.mean(found[sides == s] < limit)) for s in ("test", "outside") if (sides == s).any()}
    return {"limit": limit, "refused": shares}


def features_of(session, images: np.ndarray) -> np.ndarray:
    """images: (N, size, size) or (N, size, size, 3) bytes, as the preparation step stores them.

    The texture comes from an early stage, before any answers join in, so those are left at nothing.
    """
    images = images[:, None] if images.ndim == 3 else images.transpose(0, 3, 1, 2)
    asked = [i.shape[1] for i in session.get_inputs() if i.name == "answers"]
    parts = []
    for start in range(0, len(images), 16):
        feed = {"images": images[start : start + 16].astype(np.float32) / 255}
        if asked:
            feed["answers"] = np.zeros((len(feed["images"]), asked[0]), dtype=np.float32)
        parts.append(session.run(["features"], feed)[0])
    return np.concatenate(parts)


def pictures_in(folder: Path, size: int, count: int, mode: str = "L") -> np.ndarray:
    """An even sample of a set's pictures, whatever they show: they only have to be of another kind."""
    with Folder(folder) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith((".png", ".jpg", ".jpeg", ".tif")))
        if not names:
            raise ValueError(f"no pictures in {folder}")
        chosen = names[:: max(1, len(names) // count)][:count]
        squares = []
        for name in chosen:
            with Image.open(io.BytesIO(z.read(name))) as image:
                squares.append(np.asarray(letterbox(image.convert(mode), size, Image.Resampling.BILINEAR)))
    return np.stack(squares)


def build(session, work: Path, meta: dict, wrong: dict[str, np.ndarray]) -> tuple[dict, dict]:
    """The gate, and what it refused: of real pictures (little is good) and of others (much is good)."""
    images = np.load(work / "images.npy", mmap_mode="r")
    with (work / "table.csv").open(encoding="utf-8") as handle:
        side = np.array([row["side"] for row in csv.DictReader(handle)])
    gate = fit(features_of(session, images[side == "train"]))
    others = {name: distance(gate, features_of(session, pictures)) for name, pictures in wrong.items()}
    limit = limit_between(distance(gate, features_of(session, images[side == "val"])), list(others.values()))
    real = {s: images[side == s] for s in ("test", "outside")}
    measured = {name: distance(gate, features_of(session, p)) for name, p in real.items() if len(p)}
    refused = {
        name: {
            "pictures": len(d),
            "refused": float(np.mean(d > limit)),
            "kind": "other" if name in wrong else "real",
        }
        for name, d in {**measured, **others}.items()
    }
    return gate, {"limit": limit, "refused": refused}


def main() -> None:
    import onnxruntime as ort

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--data", type=Path, help="downloaded sets, for --wrong")
    parser.add_argument("--blur", action="store_true", help="only set the limit for blurred pictures")
    parser.add_argument("--wrong", nargs="+", default=[], help="downloaded sets of other kinds of picture")
    parser.add_argument("--count", type=int, default=300)
    args = parser.parse_args()

    folder = args.out / args.task
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    if args.blur:
        with (args.work / args.task / "table.csv").open(encoding="utf-8") as handle:
            sides = np.array([row["side"] for row in csv.DictReader(handle)])
        meta["blur"] = blur_limit(np.load(args.work / args.task / "images.npy", mmap_mode="r"), sides)
        (folder / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        print(json.dumps(meta["blur"], indent=1))
        return
    if args.wrong and not args.data:
        parser.error("--wrong needs --data")
    session = ort.InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"])
    mode = "RGB" if meta.get("colour") else "L"
    wrong = {name: pictures_in(args.data / name, meta["size"], args.count, mode) for name in args.wrong}
    gate, result = build(session, args.work / args.task, meta, wrong)
    buffer = io.BytesIO()
    np.savez(buffer, **gate)
    (folder / "gate.npz").write_bytes(buffer.getvalue())
    meta["gate"] = result
    meta["sha256"]["gate.npz"] = hashlib.sha256(buffer.getvalue()).hexdigest()
    (folder / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
