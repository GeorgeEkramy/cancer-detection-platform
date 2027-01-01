"""Turn downloaded archives into one table and two arrays per task, split so that no patient is on two sides.

Images that are nearly the same picture are kept together too, because publishers repeat them, sometimes under
another patient or another label. Sets marked "outside test" in the registry are never used for training.

    python -m earlylight_ml.prepare breast --data DIR --out DIR
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import shutil
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.model_selection import StratifiedGroupKFold

from earlylight_ml.picture import erase_marks, letterbox, scan_box
from earlylight_ml.readers import READERS, Sample, open_set

HERE = Path(__file__).parent
# Differing bits of 256: up to ALIKE, two pictures stay on the same side of the split; up to SAME they are one
# picture, so different labels on them cannot both be right. Calibrated on BUS-BRA, where no pair of its
# 1,064 different patients comes within 24 bits.
ALIKE = 24
SAME = 10
FREE_DISK_GB = 5


def fingerprint(image: Image.Image) -> np.ndarray:
    """A difference hash: which of two neighbouring patches is brighter, on a 16 by 16 grid."""
    small = np.asarray(image.convert("L").resize((17, 16), Image.Resampling.BILINEAR), dtype=np.int16)
    return np.packbits(small[:, 1:] > small[:, :-1])


def copied(known: np.ndarray, new: np.ndarray, limit: int = SAME) -> np.ndarray:
    """For each `new` fingerprint, whether a near copy of it is among the `known` ones."""
    return np.concatenate(
        [
            (np.bitwise_count(new[start : start + 200, None] ^ known[None]).sum(axis=2) <= limit).any(axis=1)
            for start in range(0, len(new), 200)
        ]
    )


def alike(bits: np.ndarray, small: np.ndarray | None, i: int, limit: int, grey: float) -> np.ndarray:
    """Which of the earlier pictures (`bits` fingerprint bits away from picture `i`) are near copies of it.

    Where `small` pictures are given, a near fingerprint is not enough: close-ups of skin look alike to it, so
    their small grey copies must differ by less than `grey` levels too.
    """
    near = np.flatnonzero(bits <= limit)
    if small is None:
        return near
    return near[np.abs(small[near] - small[i]).mean(axis=(1, 2)) < grey]


def groups_of(
    patients: list[str],
    prints: np.ndarray,
    small: np.ndarray | None = None,
    grey: float = 0,
    numbered: np.ndarray | None = None,
) -> np.ndarray:
    """One number per image, shared by everything that must stay on the same side of a split.

    `numbered` marks pictures from sets that number their patients. Two of those are told apart by the
    numbers, not by their looks: with the skull cut away, different people's brain slices share one outline.
    """
    numbered = np.zeros(len(patients), dtype=bool) if numbered is None else numbered
    parent = list(range(len(patients)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    first: dict[str, int] = {}
    for i, patient in enumerate(patients):
        parent[root(i)] = root(first.setdefault(patient, i))
    for i in range(1, len(patients)):
        differing = np.bitwise_count(prints[:i] ^ prints[i]).sum(axis=1)
        for j in alike(differing, small, i, ALIKE, grey):
            if not (numbered[i] and numbered[j]):
                parent[root(int(j))] = root(i)
    return np.unique([root(i) for i in range(len(patients))], return_inverse=True)[1]


def disputed(
    groups: np.ndarray,
    labels: list[str],
    prints: np.ndarray,
    small: np.ndarray | None = None,
    grey: float = 0,
    numbered: np.ndarray | None = None,
) -> np.ndarray:
    """Images whose near-copy carries another label: one of the two is wrong and nobody can say which."""
    numbered = np.zeros(len(labels), dtype=bool) if numbered is None else numbered
    bad = np.zeros(len(labels), dtype=bool)
    for group in np.unique(groups):
        members = np.flatnonzero(groups == group)
        for i in members:
            close = members[np.bitwise_count(prints[members] ^ prints[i]).sum(axis=1) <= SAME]
            if small is not None:
                close = close[np.abs(small[close] - small[i]).mean(axis=(1, 2)) < grey]
            if numbered[i]:
                close = close[~numbered[close] | (close == i)]
            bad[i] = len({labels[j] for j in close}) > 1
    return bad


def split(
    labels: list[str],
    groups: np.ndarray,
    outside: np.ndarray,
    seed: int = 0,
) -> list[str]:
    """About 70% train, 15% validation, 15% test, by group, with the same label mix. Outside sets stay out."""
    sides = np.where(outside, "outside", "train").astype(object)
    inside = np.flatnonzero(~outside)
    if len(inside):  # a set prepared on its own, only to test on, has nothing to divide
        folds = StratifiedGroupKFold(n_splits=7, shuffle=True, random_state=seed)
        chosen = folds.split(inside, [labels[i] for i in inside], groups[inside])
        for side, (_, members) in zip(("test", "val"), chosen, strict=False):
            sides[inside[members]] = side
    # A picture that also sits in an outside set would let the model see the outside test.
    sides[~outside & np.isin(groups, groups[outside])] = "leaked"
    return list(sides)


def named_split(patients: list[str], outside: np.ndarray, named: dict[str, list[str]]) -> list[str]:
    """The sides a task names its validation and test patients for; everyone else it may learn from.

    For sets of few patients of very unequal size, where random folds can leave a side without a class.
    """
    missing = sorted({p for who in named.values() for p in who} - set(patients))
    if missing:
        raise ValueError(f"the split names patients the data does not hold: {', '.join(missing)}")
    side_of = {patient: side for side, who in named.items() for patient in who}
    return ["outside" if away else side_of.get(p, "train") for p, away in zip(patients, outside, strict=True)]


def read(archive: zipfile.ZipFile, name: str, mode: str) -> Image.Image:
    with Image.open(io.BytesIO(archive.read(name))) as image:
        return image.convert(mode)


def toned(image: Image.Image, grey: int) -> Image.Image:
    """A gamma that puts the median of what is not background at `grey`, for a set published washed out
    (`median_grey` in datasets.json). Black stays black and white stays white."""
    values = np.asarray(image, dtype=np.float32)
    if not (values > 10).any():
        return image
    gamma = np.log(grey / 255) / np.log(np.clip(np.median(values[values > 10]), 11, 254) / 255)
    return Image.fromarray(np.rint(255 * (values / 255) ** gamma).astype(np.uint8), image.mode)


def outline(archive: zipfile.ZipFile, sample: Sample, size: tuple[int, int]) -> Image.Image:
    joined = np.zeros(size[::-1], dtype=bool)
    for name in sample.masks or ():
        colours = np.asarray(read(archive, name, "RGB").resize(size, Image.Resampling.NEAREST))
        joined |= colours.max(axis=2) > 127
    if sample.box:
        left, top, right, bottom = sample.box
        joined[top:bottom, left:right] = True
    return Image.fromarray(joined.astype(np.uint8) * 255)


def prepare(task: str, data: Path, out: Path, datasets: list[str] | None = None) -> dict:
    """`datasets` takes the place of the task's own list, to prepare another set the same way for testing."""
    config = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))[task]
    registry = {e["id"]: e for e in json.loads((HERE / "datasets.json").read_text(encoding="utf-8"))}
    config["datasets"] = datasets or config["datasets"]
    size, mode = config["size"], "RGB" if config["colour"] else "L"
    out = out / task
    out.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(out).free < FREE_DISK_GB * 1e9:
        raise OSError(f"less than {FREE_DISK_GB} GB free at {out}: free some space first")

    table, masks, prints, thumbs = [], [], [], []
    # thousands of pictures held in a list and then stacked would need twice their size in memory
    part = out / "images.part"
    part.write_bytes(b"")
    shape: tuple[int, ...] = ()
    for dataset in config["datasets"]:
        with open_set(data, dataset) as archive:
            for sample in READERS[dataset](archive):
                image = read(archive, sample.image, mode)
                if grey := registry[dataset].get("median_grey"):
                    image = toned(image, grey)
                if sample.crop:
                    left, top = (image.width - sample.crop) // 2, (image.height - sample.crop) // 2
                    image = image.crop((left, top, left + sample.crop, top + sample.crop))
                full = image.size
                # the part a check looks at, cut from the picture the same way the app cuts an upload
                box = (config.get("crop_to_scan") and scan_box(image)) or (0, 0, *full)
                image = image.crop(box)
                seen = {}
                if config.get("erase_marks"):
                    image, count = erase_marks(image)
                    seen["marks"] = "yes" if count >= 2 else "no"  # a measurement takes two
                prints.append(fingerprint(image))
                if "same_grey" in config:
                    thumbs.append(np.asarray(image.convert("L").resize((32, 32)), dtype=np.float32))
                pixels = np.asarray(letterbox(image, size, Image.Resampling.BILINEAR))
                shape = pixels.shape
                with part.open("ab") as handle:
                    handle.write(pixels.tobytes())
                drawn = letterbox(outline(archive, sample, full).crop(box), size, Image.Resampling.NEAREST)
                masks.append(np.packbits(np.asarray(drawn) > 127, axis=-1))  # one bit a pixel
                table.append(
                    {
                        "dataset": dataset,
                        "patient": sample.patient,
                        "label": sample.label,
                        "outlined": sample.masks is not None or sample.box is not None,
                        "image": sample.image,
                        **sample.extra,
                        **seen,
                    }
                )
        print(f"{dataset}: {sum(r['dataset'] == dataset for r in table)} images", flush=True)

    hashes, kept = np.stack(prints), np.arange(len(table))
    outside = np.array([registry[r["dataset"]]["role"] == "outside test" for r in table])
    # An outside set that repeats training pictures would be marked on what the model studied: drop them.
    checked = np.array([registry[r["dataset"]].get("drop_copies", False) for r in table])
    if checked.any():
        twin = np.zeros(len(table), dtype=bool)
        twin[checked] = copied(hashes[~outside], hashes[checked])
        kept = np.flatnonzero(~twin)
        print(f"left out {twin.sum()} outside pictures that are copies of training pictures", flush=True)
        table, masks = ([each[i] for i in kept] for each in (table, masks))
        hashes, outside = hashes[kept], outside[kept]
    small, grey = (np.stack(thumbs)[kept], config["same_grey"]) if thumbs else (None, 0)
    patients = [r["patient"] for r in table]
    labels = [r["label"] for r in table]
    numbered = np.array([registry[r["dataset"]].get("numbered", False) for r in table])

    def grouped(who: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        theirs = [patients[i] for i in who]
        if not config.get("match_pictures", True):  # tissue tiles: bare fat looks the same from anyone
            return np.unique(theirs, return_inverse=True)[1], np.zeros(len(who), dtype=bool)
        looks = None if small is None else small[who]
        groups = groups_of(theirs, hashes[who], looks, grey, numbered[who])
        return groups, disputed(groups, [labels[i] for i in who], hashes[who], looks, grey, numbered[who])

    # Validation and test are drawn as if the sets in `train_only` were not there, so that adding pictures to
    # learn from leaves both the same people.
    added = np.isin([r["dataset"] for r in table], config.get("train_only", []))
    drawn = np.flatnonzero(~added)
    groups, bad = grouped(drawn)
    named = config.get("split")
    names, away = [patients[i] for i in drawn], outside[drawn]
    first = named_split(names, away, named) if named else split([labels[i] for i in drawn], groups, away)
    sides = np.empty(len(table), dtype=object)
    sides[drawn] = np.where(bad, "disputed", np.array(first, dtype=object))
    if added.any():  # a picture added to learn from, of someone measured on (or a near copy), is left out
        groups, bad = grouped(np.arange(len(table)))
        measured = np.isin(groups, groups[np.isin(sides, ["val", "test", "outside"])])
        sides[added] = np.where(measured[added], "leaked", np.where(bad[added], "disputed", "train"))
    for row, group, side in zip(table, groups, sides, strict=True):
        row["group"], row["side"] = int(group), str(side)

    every = np.memmap(part, dtype=np.uint8, mode="r").reshape(-1, *shape)
    images = np.lib.format.open_memmap(
        out / "images.npy", mode="w+", dtype=np.uint8, shape=(len(kept), *shape)
    )
    for start in range(0, len(kept), 500):
        images[start : start + 500] = every[kept[start : start + 500]]
    images.flush()
    del every, images
    part.unlink()
    np.save(out / "masks.npy", np.stack(masks))
    columns = list(dict.fromkeys(key for row in table for key in row))
    with (out / "table.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, columns)
        writer.writeheader()
        writer.writerows(table)

    counts: dict[str, dict[str, int]] = {}
    for row in table:
        side = counts.setdefault(row["side"], {})
        side[row["label"]] = side.get(row["label"], 0) + 1
    summary = {"images": len(table), "groups": int(groups.max()) + 1, "size": size, "counts": counts}
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--datasets", nargs="+", help="prepare these instead of the task's own, to test on")
    args = parser.parse_args()
    print(json.dumps(prepare(args.task, args.data, args.out, args.datasets), indent=1))


if __name__ == "__main__":
    main()
