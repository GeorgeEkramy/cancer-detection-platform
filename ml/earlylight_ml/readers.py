"""One reader per dataset: what each image is, whose it is and where its outline is. Zips stay zipped."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class Sample:
    patient: str  # unique across datasets; one per image where the publisher gives no patient numbers
    label: str
    image: str  # name inside the archive
    masks: tuple[str, ...] | None = None  # the lesion's outline files, () for none there, None for unknown
    extra: dict = field(default_factory=dict)


def rows(archive: zipfile.ZipFile, name: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig"))))


def bus_bra(archive: zipfile.ZipFile) -> Iterator[Sample]:
    for row in rows(archive, "BUSBRA/bus_data.csv"):
        yield Sample(
            patient=f"bus-bra:{row['Case']}",
            label=row["Pathology"],
            image=f"BUSBRA/Images/{row['ID']}.png",
            masks=(f"BUSBRA/Masks/{row['ID'].replace('bus', 'mask')}.png",),
            extra={"birads": row["BIRADS"], "histology": row["Histology"], "device": row["Device"]},
        )


def busi(archive: zipfile.ZipFile) -> Iterator[Sample]:
    names = archive.namelist()
    for name in names:
        found = re.fullmatch(r"Dataset_BUSI_with_GT/(benign|malignant|normal)/([^/]*\))\.png", name)
        if found:
            masks = tuple(n for n in names if n.startswith(name.removesuffix(".png") + "_mask"))
            yield Sample(patient=f"busi:{found[2]}", label=found[1], image=name, masks=masks)


def bus_uclm(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """No table: the colour of the outline is the diagnosis (red malignant, green benign, black none)."""
    for name in sorted(archive.namelist()):
        if not re.fullmatch(r"BUS-UCLM/images/[^/]+\.png", name):
            continue
        mask = name.replace("/images/", "/masks/")
        with Image.open(io.BytesIO(archive.read(mask))) as image:
            red, green, _ = np.moveaxis(np.asarray(image.convert("RGB")) > 127, -1, 0)
        label = "malignant" if (red & ~green).any() else "benign" if green.any() else "normal"
        patient = Path(name).stem.rsplit("_", 1)[0]
        yield Sample(patient=f"bus-uclm:{patient}", label=label, image=name, masks=(mask,))


def brisc(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """Class folders give the labels; a second folder holds the tumour outlines under the same file names."""
    names = set(archive.namelist())
    kinds = "glioma|meningioma|pituitary|no_tumor"
    pattern = rf"brisc2025/classification_task/(train|test)/({kinds})/([^/]+)\.jpg"
    for name in sorted(names):
        found = re.fullmatch(pattern, name)
        if found:
            mask = f"brisc2025/segmentation_task/{found[1]}/masks/{found[3]}.png"
            yield Sample(
                patient=f"brisc:{found[3]}",  # the publisher gives no patient numbers
                label=found[2],
                image=name,
                masks=(mask,) if mask in names else () if found[2] == "no_tumor" else None,
                extra={"plane": found[3].split("_")[-2]},
            )


def pmram(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """Raw brain scans in class folders. No outlines, no patient numbers."""
    kinds = {"Glioma": "glioma", "Meningioma": "meningioma", "Normal": "no_tumor", "Pituitary": "pituitary"}
    for name in sorted(archive.namelist()):
        found = re.fullmatch(rf"Raw/512({'|'.join(kinds)})/([^/]+)\.jpg", name)
        if found:
            yield Sample(
                patient=f"pmram:{found[1]}/{found[2]}",
                label=kinds[found[1]],
                image=name,
                masks=() if found[1] == "Normal" else None,
            )


READERS: dict[str, Callable[[zipfile.ZipFile], Iterator[Sample]]] = {
    "bus-bra": bus_bra,
    "busi": busi,
    "bus-uclm": bus_uclm,
    "brisc": brisc,
    "pmram": pmram,
}


class Folder:
    """A set published as loose files, read the way a zip is."""

    def __init__(self, root: Path):
        self.root = root

    def __enter__(self) -> Folder:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def namelist(self) -> list[str]:
        return [p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()]

    def read(self, name: str) -> bytes:
        return (self.root / name).read_bytes()


def open_set(data: Path, dataset: str) -> zipfile.ZipFile | Folder:
    """A downloaded dataset. source.json is written last, so its absence means the download did not finish."""
    folder = data / dataset
    if not (folder / "source.json").exists():
        raise FileNotFoundError(
            f"{dataset} is not downloaded: python -m earlylight_ml.fetch --data {data} {dataset}"
        )
    archives = sorted(folder.glob("*.zip"))
    return zipfile.ZipFile(archives[0]) if archives else Folder(folder)
