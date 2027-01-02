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
    crop: int | None = None  # keep a middle square this wide, so that two sets show the same field of view
    box: tuple[int, int, int, int] | None = None  # left, top, right, bottom: a rough outline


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


def _age_band(age: object) -> str:
    if not isinstance(age, int):
        return "not recorded"
    return "under 45" if age < 45 else "45 to 59" if age < 60 else "60 and over"


def _tissue(written: str) -> str:
    """What the breast is mostly made of. A lactating breast is its own group, whatever else is written."""
    for word, group in (("lactating", "lactating"), ("fibroglandular", "fibroglandular"), ("fat", "fat")):
        if word in written:
            return group
    return "not recorded"


def breast_lesions_usg(archive: Folder) -> Iterator[Sample]:
    """One scan a patient. A spreadsheet gives the diagnosis (biopsy or follow-up) and BI-RADS."""
    import openpyxl  # only the spreadsheet readers need it

    listed = next(n for n in archive.namelist() if n.endswith(".xlsx"))
    book = openpyxl.load_workbook(io.BytesIO(archive.read(listed)), read_only=True)
    sheet = book.worksheets[0].iter_rows(values_only=True)
    header = next(sheet)
    named = {Path(n).name: n for n in archive.namelist() if n.endswith(".png")}
    for row in (dict(zip(header, values, strict=False)) for values in sheet):
        if not row["Image_filename"]:
            continue
        mask = row["Mask_tumor_filename"]  # a normal breast has none
        yield Sample(
            patient=f"breast-lesions-usg:{row['CaseID']}",
            label=row["Classification"],
            image=named[row["Image_filename"]],
            masks=(named[mask],) if mask else (),
            extra={
                "birads": str(row["BIRADS"]),
                "verification": row["Verification"],
                "age": _age_band(row["Age"]),
                "tissue": _tissue(row["Tissue_composition"]),
            },
        )


def ndb_ufes(archive: Folder) -> Iterator[Sample]:
    """Mouth slide photos from Brazil with patient numbers. Leukoplakia, with or without dysplasia, is not
    carcinoma."""
    named = {Path(n).name: n for n in archive.namelist()}
    for row in rows(archive, "ndb-ufes.csv"):
        yield Sample(
            patient=f"ndb-ufes:{row['patient_id']}",
            label="carcinoma" if row["diagnosis"] == "OSCC" else "no_carcinoma",
            image=named[Path(row["path"]).name],
            extra={"diagnosis": row["diagnosis"]},
        )


def orchid(archive: Folder) -> Iterator[Sample]:
    """Fields of mouth lining from India, pictures/{class}/{patient sample}/. Normal lining and submucous
    fibrosis are not carcinoma; the three grades of squamous cell carcinoma are. The publisher's own splits
    put the same patient on both sides, so they are not used."""
    for name in sorted(archive.namelist()):
        parts = name.split("/")
        if len(parts) == 4 and parts[0] == "pictures":
            yield Sample(
                patient=f"orchid:{parts[2]}",
                label="carcinoma" if parts[1].endswith("oscc") else "no_carcinoma",
                image=name,
                extra={"diagnosis": parts[1]},
            )


def oral_histology(archive: Folder) -> Iterator[Sample]:
    """Mouth slide fields at 100x and 400x, normal or carcinoma by folder. No patients are numbered, so the
    mouth task only tests on this set."""
    for name in sorted(n for n in archive.namelist() if n.lower().endswith(".jpg")):
        folder = name.split("/")[-2]
        yield Sample(
            patient=f"oral-histology:{name}",
            label="no_carcinoma" if "Normal" in folder else "carcinoma",
            image=name,
        )


def sinaiu_omp(archive: Folder) -> Iterator[Sample]:
    """Mouth slide photos from Egypt, one folder a diagnosis. Benign tumours are neither normal lining nor
    carcinoma, and most of the "Normal" folder is not mouth lining at all: both are labelled apart, so that
    only its carcinomas are counted."""
    for name in sorted(archive.namelist()):
        folder = name.split("/")[-2] if "/" in name else ""
        if not folder.startswith("Class_"):
            continue
        written = folder.split(" ", 1)[1]
        label = "other_tissue" if written == "Normal" else "benign_tumour"
        yield Sample(
            patient=f"sinaiu-omp:{name}",
            label="carcinoma" if "Carcinoma" in written else label,
            image=name,
            extra={"diagnosis": written},
        )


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


# PAD-UFES-20's six diagnoses as what a doctor does next. Actinic keratosis can turn into cancer.
PAD_LABELS = {"NEV": "benign", "SEK": "benign", "ACK": "precancer"}
PAD_LABELS |= dict.fromkeys(("BCC", "SCC", "MEL"), "malignant")
# What was asked of every patient. Smoking, history, sex and size are left blank for harmless spots only:
# a model given them would learn that a blank means harmless.
PAD_ASKED = ("age", "region", "itch", "grew", "hurt", "changed", "bleed", "elevation")


def pad_ufes(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """Phone photographs with the patient's answers."""
    found = {name.rsplit("/", 1)[-1]: name for name in archive.namelist()}
    for row in rows(archive, "metadata.csv"):
        yield Sample(
            patient=f"pad-ufes:{row['patient_id']}",
            label=PAD_LABELS[row["diagnostic"]],
            image=found[row["img_id"]],
            extra={"diagnosis": row["diagnostic"], **{name: row[name] for name in PAD_ASKED}},
        )


def isic2024(archive: zipfile.ZipFile, harmless: int = 1500) -> Iterator[Sample]:
    """Small crops from a 3D body scanner, a different camera: every malignant one and an even sample of the
    harmless ones. Only used to test."""
    names = {name.rsplit("/", 1)[-1]: name for name in archive.namelist()}
    table = rows(archive, "ISIC_2024_Permissive_Training_GroundTruth.csv")
    cancer = [r["isic_id"] for r in table if float(r["malignant"]) == 1]
    others = [r["isic_id"] for r in table if float(r["malignant"]) == 0]
    others = others[:: max(1, len(others) // harmless)][:harmless]
    for label, group in (("malignant", cancer), ("benign", others)):
        for name in group:
            yield Sample(patient=f"isic:{name}", label=label, image=names[f"{name}.jpg"])


# Colon tissue as two publishers name it. Complex stroma (a mix by definition) and empty glass (nothing
# to see, and all alike) are left out. Kather's "stroma" includes smooth muscle and its "debris", mucus.
COLON_TUMOUR = ("01_TUMOR", "TUM")
COLON_OTHER = ("02_STROMA", "04_LYMPHO", "05_DEBRIS", "06_MUCOSA", "07_ADIPOSE")
COLON_OTHER += ("STR", "MUS", "LYM", "DEB", "MUC", "NORM", "ADI")
COLON = dict.fromkeys(COLON_TUMOUR, "tumor") | dict.fromkeys(COLON_OTHER, "no_tumor")


def kather(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """150 px tiles at 0.5 micrometres a pixel, cut from ten slides: the slide is the patient."""
    for name in sorted(archive.namelist()):
        found = re.fullmatch(r"[^/]+/(\d\d_[A-Z]+)/[^/]*?(CRC-Prim-HE-\d+)[^/]*\.tif", name)
        if found and found[1] in COLON:
            tissue = found[1][3:].lower()
            yield Sample(
                patient=f"kather:{found[2]}", label=COLON[found[1]], image=name, extra={"tissue": tissue}
            )


def crc_val(archive: zipfile.ZipFile, each: int = 3) -> Iterator[Sample]:
    """224 px tiles at the same scale from fifty other patients (the same group's biobank), colour-normalised:
    the middle 150 px matches Kather's field.
    Every third tile is enough to measure on."""
    tiles = [n for n in sorted(archive.namelist()) if re.fullmatch(r"CRC-VAL-HE-7K/[A-Z]+/[^/]+\.tif", n)]
    for name in tiles[::each]:
        tissue = name.split("/")[1]
        if tissue in COLON:
            yield Sample(
                patient=f"crc-val:{name}",
                label=COLON[tissue],
                image=name,
                extra={"tissue": tissue.lower()},
                crop=150,
            )


# The Bethesda system's four answers for a Pap smear, as what happens next: follow up or not. Cancer has too
# few slides here (4) to be told apart from precancer, and either one is referred.
SMEARS = {
    "Negative for Intraepithelial malignancy": "normal",
    "Low squamous intra-epithelial lesion": "abnormal",
    "High squamous intra-epithelial lesion": "abnormal",
    "Squamous cell carcinoma": "abnormal",
}


def lbc_cervix(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """Liquid-based Pap smear fields in one folder per answer. The publisher gives no patient numbers, but the
    file names number the slide, "HSIL_4 (7).jpg", and the fields of one slide stay together."""
    for name in sorted(archive.namelist()):
        parts = name.split("/")
        if len(parts) >= 2 and parts[-2] in SMEARS and name.lower().endswith((".jpg", ".jpeg", ".png")):
            slide = re.sub(r"\s*\(\d+\)\.\w+$", "", parts[-1]).rstrip("_ ").lower()
            yield Sample(
                patient=f"lbc:{parts[-2]}:{slide}",
                label=SMEARS[parts[-2]],
                image=name,
                extra={"diagnosis": parts[-2]},
            )


def tn5000(archive: zipfile.ZipFile) -> Iterator[Sample]:
    """Thyroid ultrasound, every nodule biopsied: 0 benign, 1 malignant, one box a picture. The publisher
    gives no patient numbers. The files are read with patterns, not an XML parser: they are downloaded."""
    pattern = r"<object>\s*<name>([01])</name>.*?<bndbox>\s*" + r"".join(
        rf"<{side}>(\d+)</{side}>\s*" for side in ("xmin", "ymin", "xmax", "ymax")
    )
    for name in sorted(n for n in archive.namelist() if re.search(r"/Annotations/\d+\.xml$", n)):
        found = re.search(pattern, archive.read(name).decode("utf-8", "replace"), re.DOTALL)
        if not found:
            raise ValueError(f"no nodule in {name}")
        yield Sample(
            patient=f"tn5000:{Path(name).stem}",
            label="malignant" if found[1] == "1" else "benign",
            image=name.replace("/Annotations/", "/JPEGImages/").removesuffix(".xml") + ".jpg",
            box=tuple(int(v) for v in found.groups()[1:]),
        )


def cdd_cesm(archive: Folder) -> Iterator[Sample]:
    """Mammograms from one hospital in Cairo: the low-energy pictures, which are what ordinary mammograms are.
    Labels are the ones published with the collection; normal and benign are one answer, "no cancer"."""
    import openpyxl  # only this reader needs it

    notes = archive.root.parent / "cdd-cesm-notes" / "Radiology-manual-annotations.xlsx"
    sheet = openpyxl.load_workbook(notes, read_only=True)["all"].iter_rows(values_only=True)
    header = next(sheet)
    pictures = {name.rsplit("/", 1)[-1]: name for name in archive.namelist()}
    for row in (dict(zip(header, values, strict=False)) for values in sheet):
        picture = pictures.get(f"{str(row['Image_name']).strip()}.jpg")
        if row["Type"] != "DM" or picture is None:
            continue
        diagnosis = str(row["Pathology Classification/ Follow up"]).strip()
        yield Sample(
            patient=f"cdd-cesm:{row['Patient_ID']}",
            label="malignant" if diagnosis == "Malignant" else "benign",
            image=picture,
            extra={"diagnosis": diagnosis, "plane": str(row["View"]).strip()},
        )


def cmmd(archive: Folder) -> Iterator[Sample]:
    """Mammograms from China. A biopsy gives each diagnosed breast's label; both its views are read, and the
    other breast, which has none, is left out."""
    import openpyxl  # only this reader needs it

    sheet = openpyxl.load_workbook(archive.root / "clinical.xlsx", read_only=True).worksheets[0]
    rows = sheet.iter_rows(values_only=True)
    header = next(rows)
    told = {}
    for row in (dict(zip(header, values, strict=False)) for values in rows):
        told[row["ID1"], row["LeftRight"]] = row
    for name in sorted(archive.namelist()):
        parts = name.split("/")  # pictures/{patient}/{side}-{series}-{number}.jpg
        if len(parts) != 3 or parts[0] != "pictures" or (row := told.get((parts[1], parts[2][0]))) is None:
            continue
        label = str(row["classification"]).strip().lower()
        yield Sample(
            patient=f"cmmd:{parts[1]}",
            label=label,
            image=name,
            extra={"diagnosis": f"{label} {row['abnormality']}"},
        )


def cyprus_masses(archive: Folder) -> Iterator[Sample]:
    """Recent screening mammograms from Cyprus, pictures/{group}/{woman}/: a malignant mass was confirmed by
    biopsy; the normal and benign groups (BI-RADS 1 and 2) are both "no cancer"."""
    for name in sorted(archive.namelist()):
        parts = name.split("/")
        if len(parts) == 4 and parts[0] == "pictures":
            yield Sample(
                patient=f"cyprus-masses:{parts[1]}/{parts[2]}",
                label="malignant" if parts[1].startswith("malignant") else "benign",
                image=name,
                extra={"diagnosis": parts[1].split("_")[0]},
            )


def thyroid_ptc(archive: Folder) -> Iterator[Sample]:
    """Thyroid ultrasound from another place than any training set: benign nodules and papillary carcinomas,
    told apart by folder."""
    for name in sorted(n for n in archive.namelist() if n.lower().endswith(".jpg")):
        label = "malignant" if "carcinoma" in name else "benign"
        yield Sample(patient=f"thyroid-ptc-us:{name}", label=label, image=name)


def mammogram_mastery(archive: Folder) -> Iterator[Sample]:
    """Mammograms from Iraq, cancer or not, told apart by folder."""
    for name in sorted(n for n in archive.namelist() if n.lower().endswith(".jpg")):
        label = "malignant" if name.split("/")[-2] == "Cancer" else "benign"
        yield Sample(patient=f"mammogram-mastery:{name}", label=label, image=name)


def apcdata(archive: Folder) -> Iterator[Sample]:
    """Smear fields from Uruguay with every cell graded: a field is abnormal if any of its cells is.
    Picture "0001 ASC US ... .jpg" goes with cell list "0001.csv"."""
    cells = {}
    for name in archive.namelist():
        if name.endswith(".csv"):
            rows = csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))
            cells[name.rsplit("/", 1)[-1][:-4]] = {row["bethesda_system"] for row in rows}
    for name in sorted(n for n in archive.namelist() if n.lower().endswith(".jpg")):
        graded = cells.get(name.rsplit("/", 1)[-1].split(" ")[0])
        if graded:
            label = "normal" if graded == {"Negative"} else "abnormal"
            yield Sample(patient=f"apcdata:{name}", label=label, image=name)


def camelyon17(archive: Folder) -> Iterator[Sample]:
    """Lymph node tiles. The label says whether the middle third of the tile holds tumour."""
    for name in sorted(n for n in archive.namelist() if n.endswith(".csv")):
        for row in rows(archive, name):
            yield Sample(
                patient=f"camelyon17:{row['center']}-{row['patient']}",
                label="tumor" if row["label"] == "1" else "no_tumor",
                image=row["image"],
                extra={"hospital": row["center"], "slide": row["slide"]},
            )


def pcam(archive: Folder) -> Iterator[Sample]:
    """PatchCamelyon's test tiles, labelled as Camelyon17's are: tumour in the middle third or not."""
    for row in rows(archive, "labels.csv"):
        yield Sample(
            patient=f"pcam:{row['slide']}",
            label="tumor" if row["label"] == "1" else "no_tumor",
            image=row["image"],
            extra={"slide": row["slide"]},
        )


def dermoscopy(archive: Folder) -> Iterator[Sample]:
    """Dermoscope pictures from the ISIC Archive, each confirmed by biopsy. The pinned list says what each one
    is and whose; only the pictures this set downloaded are read."""
    here = set(archive.namelist())
    side = next((s for s in ("outside", "more", "fresh") if archive.root.name.endswith(f"-{s}")), "train")
    for row in rows(archive, "manifest.csv"):
        if row["set"] == side and (name := f"{row['id']}.jpg") in here:
            yield Sample(
                patient=f"isic:{row['patient']}",
                label=row["class"],
                image=name,
                extra={"diagnosis": row["diagnosis"], "hospital": row["hospital"]},
            )


def scan_slices(tumour: str) -> Callable[[Folder], Iterator[Sample]]:
    """Slices convert.py chose from one hospital's volumes, slices/{patient}/{role}-{n}.png. Those chosen away
    from the tumour ("clear") and from healthy brains ("normal") hold no tumour; see issue #37."""

    def read(archive: Folder) -> Iterator[Sample]:
        enhancing = {}
        # ReMIND's low-grade gliomas often take up no contrast: worth counting apart
        if tumour == "glioma" and (archive.root / "clinical.xlsx").exists():
            import openpyxl

            sheet = openpyxl.load_workbook(archive.root / "clinical.xlsx", read_only=True).worksheets[0]
            rows = sheet.iter_rows(values_only=True)
            header = next(rows)
            for row in (dict(zip(header, values, strict=False)) for values in rows):
                enhancing[f"ReMIND-{int(row['Case Number']):03d}"] = str(row["Enhancement"]).lower()
        for name in sorted(archive.namelist()):
            parts = name.split("/")
            if len(parts) != 3 or parts[0] != "slices":
                continue
            role = parts[2].split("-")[0]
            extra = {"role": role}
            if parts[1] in enhancing:
                extra["enhancement"] = enhancing[parts[1]]
            yield Sample(
                patient=f"{archive.root.name}:{parts[1]}",
                label="no_tumor" if role in ("clear", "normal") else tumour,
                image=name,
                extra=extra,
            )

    return read


READERS: dict[str, Callable[[zipfile.ZipFile], Iterator[Sample]]] = {
    "brain-meningioma": scan_slices("meningioma"),
    "brain-pituitary": scan_slices("pituitary"),
    "brain-pituitary-unread": scan_slices("pituitary"),
    "brain-ogm": scan_slices("meningioma"),
    "brain-glioma": scan_slices("glioma"),
    "brain-motum": scan_slices("glioma"),
    "brain-motum-metastases": scan_slices("metastasis"),
    "isic-dermoscopy": dermoscopy,
    "isic-dermoscopy-outside": dermoscopy,
    "isic-dermoscopy-more": dermoscopy,
    "isic-dermoscopy-fresh": dermoscopy,
    "camelyon17": camelyon17,
    "camelyon17-hospital1": camelyon17,
    "camelyon17-hospital2": camelyon17,
    "pcam": pcam,
    "kather-2016": kather,
    "crc-val-7k": crc_val,
    "lbc-cervix": lbc_cervix,
    "pad-ufes-20": pad_ufes,
    "isic2024-permissive": isic2024,
    "bus-bra": bus_bra,
    "busi": busi,
    "bus-uclm": bus_uclm,
    "breast-lesions-usg": breast_lesions_usg,
    "ndb-ufes": ndb_ufes,
    "orchid": orchid,
    "oral-histology": oral_histology,
    "sinaiu-omp": sinaiu_omp,
    "brisc": brisc,
    "tn5000": tn5000,
    "cdd-cesm": cdd_cesm,
    "cmmd": cmmd,
    "cyprus-masses": cyprus_masses,
    "thyroid-ptc-us": thyroid_ptc,
    "mammogram-mastery": mammogram_mastery,
    "apcdata-cervix": apcdata,
    "pmram": pmram,
}


class Folder:
    """A downloaded set read as if it were one zip: its loose files and whatever its zips hold."""

    def __init__(self, root: Path):
        self.root = root
        self.zips = [zipfile.ZipFile(path) for path in sorted(root.rglob("*.zip"))]
        self.inside = {name: z for z in self.zips for name in z.namelist() if not name.endswith("/")}

    def __enter__(self) -> Folder:
        return self

    def __exit__(self, *_: object) -> None:
        for z in self.zips:
            z.close()

    def namelist(self) -> list[str]:
        loose = [p for p in self.root.rglob("*") if p.is_file() and p.suffix != ".zip"]
        return [p.relative_to(self.root).as_posix() for p in loose] + list(self.inside)

    def read(self, name: str) -> bytes:
        z = self.inside.get(name)
        return z.read(name) if z else (self.root / name).read_bytes()


def open_set(data: Path, dataset: str) -> Folder:
    """A downloaded dataset. source.json is written last, so its absence means the download did not finish."""
    folder = data / dataset
    if not (folder / "source.json").exists():
        raise FileNotFoundError(
            f"{dataset} is not downloaded: python -m earlylight_ml.fetch --data {data} {dataset}"
        )
    return Folder(folder)
