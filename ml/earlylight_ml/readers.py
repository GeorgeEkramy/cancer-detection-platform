"""One reader per dataset: what each image is, whose it is and where its outline is. Nothing is unpacked."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Sample:
    patient: str  # unique across datasets; one per image where the publisher gives no patient numbers
    label: str
    image: str  # name inside the archive
    masks: tuple[str, ...] = ()  # the lesion's outline; several files are joined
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


READERS: dict[str, Callable[[zipfile.ZipFile], Iterator[Sample]]] = {"bus-bra": bus_bra, "busi": busi}


def archive_of(data: Path, dataset: str) -> Path:
    found = sorted((data / dataset).glob("*.zip"))
    if not found or not (data / dataset / "source.json").exists():
        raise FileNotFoundError(
            f"{dataset} is not downloaded: python -m earlylight_ml.fetch --data {data} {dataset}"
        )
    return found[0]
