"""Is this the kind of picture the model learned from? A skin photograph must not get a breast answer.

The texture of a picture, as an early stage of the model sees it, is compared with that of its training
pictures (principal components plus what they leave over). The model's final summary was tried first and let
through 54% of brain scans: by then everything not needed for the answer has been thrown away.

The limit is set so that about 1% of real validation pictures are refused, and the refusal rate is then
measured on test pictures and on pictures of other kinds.

    python -m earlylight_ml.gate breast --work DIR --out DIR --data DIR --wrong brisc isic2024-permissive
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from earlylight_ml.picture import letterbox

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


def features_of(session, images: np.ndarray) -> np.ndarray:
    """images: (N, size, size) bytes, as the preparation step stores grey pictures."""
    parts = [
        session.run(["features"], {"images": images[start : start + 16, None].astype(np.float32) / 255})[0]
        for start in range(0, len(images), 16)
    ]
    return np.concatenate(parts)


def pictures_in(archive: Path, size: int, count: int) -> np.ndarray:
    """An even sample of the pictures in a zip, whatever it holds: they only have to be of another kind."""
    with zipfile.ZipFile(archive) as z:
        names = sorted(n for n in z.namelist() if n.lower().endswith((".png", ".jpg", ".jpeg")))
        chosen = names[:: max(1, len(names) // count)][:count]
        squares = []
        for name in chosen:
            with Image.open(io.BytesIO(z.read(name))) as image:
                squares.append(np.asarray(letterbox(image.convert("L"), size, Image.Resampling.BILINEAR)))
    return np.stack(squares)


def build(session, work: Path, meta: dict, wrong: dict[str, np.ndarray]) -> tuple[dict, dict]:
    """The gate, and what it refused: of real pictures (little is good) and of others (much is good)."""
    import csv

    images = np.load(work / "images.npy")
    with (work / "table.csv").open(encoding="utf-8") as handle:
        side = np.array([row["side"] for row in csv.DictReader(handle)])
    gate = fit(features_of(session, images[side == "train"]))
    limit = float(np.quantile(distance(gate, features_of(session, images[side == "val"])), 1 - REFUSE_REAL))
    refused = {}
    for name, pictures in {**{s: images[side == s] for s in ("test", "outside")}, **wrong}.items():
        if len(pictures):
            refused[name] = {
                "pictures": len(pictures),
                "refused": float(np.mean(distance(gate, features_of(session, pictures)) > limit)),
                "kind": "other" if name in wrong else "real",
            }
    return gate, {"limit": limit, "refused": refused}


def main() -> None:
    import onnxruntime as ort

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--wrong", nargs="+", default=[], help="downloaded sets of other kinds of picture")
    parser.add_argument("--count", type=int, default=300)
    args = parser.parse_args()

    folder = args.out / args.task
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    session = ort.InferenceSession(str(folder / "model.onnx"), providers=["CPUExecutionProvider"])
    wrong = {
        name: pictures_in(sorted((args.data / name).glob("*.zip"))[0], meta["size"], args.count)
        for name in args.wrong
    }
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
