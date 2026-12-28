"""How much of one set is already in another? A test set that repeats the training pictures proves nothing.

python -m earlylight_ml.overlap --data DIR brisc pmram
"""

from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path

import numpy as np
from PIL import Image

from earlylight_ml.prepare import SAME, fingerprint
from earlylight_ml.readers import open_set


def pictures(data: Path, dataset: str) -> tuple[list[str], np.ndarray]:
    """A checksum and a fingerprint of every picture of a downloaded set, outlines left out."""
    checksums, prints = [], []
    with open_set(data, dataset) as archive:
        for name in sorted(archive.namelist()):
            if name.lower().endswith((".png", ".jpg", ".jpeg")) and "mask" not in name.lower():
                content = archive.read(name)
                checksums.append(hashlib.sha256(content).hexdigest())
                with Image.open(io.BytesIO(content)) as image:
                    prints.append(fingerprint(image))
    return checksums, np.stack(prints)


def shared(known: np.ndarray, new: np.ndarray, limit: int = SAME) -> float:
    """The share of `new` pictures that have a near copy among the `known` ones."""
    found = np.concatenate(
        [
            (np.bitwise_count(new[start : start + 200, None] ^ known[None]).sum(axis=2) <= limit).any(axis=1)
            for start in range(0, len(new), 200)
        ]
    )
    return float(found.mean())


def main() -> None:
    Image.MAX_IMAGE_PIXELS = 50_000_000
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("known", help="the set used for training")
    parser.add_argument("new", help="the set meant for testing")
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    (known_files, known), (new_files, new) = pictures(args.data, args.known), pictures(args.data, args.new)
    held = set(known_files)
    print(
        f"{len(new)} pictures in {args.new}: {np.mean([f in held for f in new_files]):.1%} are the very same "
        f"file as one in {args.known}, {shared(known, new):.1%} are near copies"
    )


if __name__ == "__main__":
    main()
