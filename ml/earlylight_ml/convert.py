"""Sets that are turned into pictures while they download, so that nothing large is kept.

A registry entry's `make` names a maker. Each reads one patient or file at a time from the host, writes the
pictures a check reads, and marks it done, so that a stopped download carries on where it was.

    pictures/{patient or class}/...    mammograms and microscope fields
    slices/{patient}/{role}-{n}.png    chosen slices of a scan volume (scans.chosen)
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import re
import shutil
import tarfile
import tempfile
import zipfile
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from earlylight_ml import fetch, remote, scans


def safe(name: str) -> str:
    """A name from someone else's file, made fit to be part of a path."""
    if not (cleaned := re.sub(r"[^A-Za-z0-9_-]", "_", str(name))):
        raise ValueError(f"unusable name: {name!r}")
    return cleaned


def _save(picture: Image.Image, target: Path, longest: int) -> None:
    picture = picture.convert("L" if picture.mode in ("L", "I", "I;16") else "RGB")
    if longest:
        picture.thumbnail((longest, longest))
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    picture.save(part, format="JPEG", quality=95)
    part.replace(target)


def _zipped_dicoms(path: Path) -> list:
    import pydicom

    with zipfile.ZipFile(path) as archive:
        names = sorted(n for n in archive.namelist() if n.lower().endswith(".dcm"))
        return [pydicom.dcmread(io.BytesIO(archive.read(name))) for name in names]


def _series(uid: str, folder: Path) -> list:
    """The DICOM files of one series, fetched into a folder that is emptied again."""
    spare = folder / "series"
    packed = fetch.download(
        fetch.File(f"{safe(uid)}.zip", f"{fetch.TCIA}/getImage?SeriesInstanceUID={uid}"), spare
    )
    frames = _zipped_dicoms(packed)
    packed.unlink()
    return frames


def _table(entry: dict, folder: Path) -> list[dict]:
    """The collection's clinical spreadsheet, as published."""
    import openpyxl

    path = fetch.download(
        fetch.File("clinical.xlsx", entry["table"], f"sha256:{entry['table_sha256']}"), folder
    )
    rows = openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True)
    header = next(rows)
    return [dict(zip(header, row, strict=False)) for row in rows]


def dicom(entry: dict, folder: Path, files: list) -> None:
    """Each file is one series, zipped: every frame becomes a picture under its patient."""
    _table(entry, folder)

    def one(file) -> None:
        done = folder / "done" / safe(file.path.removesuffix(".zip"))
        if done.exists():
            return
        uid = file.path.removesuffix(".zip")
        for number, data in enumerate(_series(uid, folder)):
            side = str(data.get("ImageLaterality") or data.get("Laterality") or "")[:1]
            name = f"{side if side in ('L', 'R') else 'X'}-{uid[-8:].replace('.', '_')}-{number}.jpg"
            picture = Image.fromarray(scans.as_shown(data))
            _save(picture, folder / "pictures" / safe(data.PatientID) / name, entry.get("shrink", 0))
        done.parent.mkdir(exist_ok=True)
        done.touch()

    with ThreadPoolExecutor(6) as threads:
        for number, _ in enumerate(threads.map(one, files), 1):
            if number % 100 == 0:
                print(f"  {entry['id']}: {number}/{len(files)} series", flush=True)


def _picture(data: bytes, name: str) -> Image.Image:
    """A member of a zip as a picture, a DICOM one as the app shows it."""
    if name.lower().endswith(".dcm"):
        import pydicom

        return Image.fromarray(scans.as_shown(pydicom.dcmread(io.BytesIO(data))))
    with Image.open(io.BytesIO(data)) as picture:
        return picture.convert("RGB")


def members(entry: dict, folder: Path, files: list) -> None:
    """A fixed sample of pictures from very large zips laid out as split/class/patient/file.

    `per_patient` says how many to keep of each patient, by class, "other" for the classes it does not name.
    `include` is a pattern a member's path must match, for zips that hold more than pictures to learn from.
    The split folder is part of the file name only: the publisher's splits share patients.
    """
    include = re.compile(entry.get("include", r"\.(png|jpe?g|tif)$"), re.IGNORECASE)
    found: dict[tuple[str, str], list] = {}
    for file in files:
        archive = remote.RangeZip(file.url)
        for name in archive.members:
            parts = name.split("/")
            if len(parts) >= 4 and include.search(name):
                split, kind, patient = parts[-4], parts[-3].lower(), parts[-2]
                found.setdefault((kind, patient), []).append((name, split, archive))
    wanted = entry["per_patient"]
    chosen = []
    for (kind, patient), pictures in sorted(found.items()):
        pictures.sort(key=lambda each: hashlib.sha256(each[0].encode()).digest())  # fixed, but in no order
        for name, split, archive in pictures[: wanted.get(kind, wanted["other"])]:
            leaf = f"{safe(split)}-{safe(name.rsplit('/', 1)[-1].rsplit('.', 1)[0])}.jpg"
            chosen.append((archive, name, folder / "pictures" / safe(kind) / safe(patient) / leaf))
    print(f"  {entry['id']}: {len(chosen)} pictures of {len(found)} patients", flush=True)

    def one(item) -> None:
        archive, name, target = item
        if not target.exists():
            _save(_picture(archive.read(name), name), target, entry.get("shrink", 0))

    with ThreadPoolExecutor(4) as threads:
        for number, _ in enumerate(threads.map(one, chosen), 1):
            if number % 100 == 0:
                print(f"  {entry['id']}: {number}/{len(chosen)}", flush=True)


def _nifti(data: bytes, scratch: Path):
    """A volume from its bytes. A packed one is unpacked to `scratch` a piece at a time and read from there:
    the largest do not fit in memory packed, unpacked and as numbers all at once."""
    import nibabel as nib

    if data[:2] != b"\x1f\x8b":
        return nib.Nifti1Image.from_bytes(data)
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as packed, scratch.open("wb") as out:
        shutil.copyfileobj(packed, out, 1 << 20)
    return nib.load(scratch)


def _slices(folder: Path, patient: str, t1, mask) -> None:
    """Write one patient's chosen slices from a T1 volume and the tumour outline (None for a normal brain)."""
    volume = scans.windowed(t1.get_fdata(dtype=np.float32, caching="unchanged"))  # not float64
    values, spacing = scans.axial(volume, t1.affine)
    outline = None
    if mask is not None:
        drawn = (mask.get_fdata(dtype=np.float32, caching="unchanged") > 0.5).view(np.uint8)
        if drawn.shape != volume.shape or not np.allclose(mask.affine, t1.affine, atol=1e-3):
            drawn = scans.onto(drawn, mask.affine, volume.shape, t1.affine)
        outline = scans.axial(drawn, t1.affine)[0]
    _write(folder, patient, values, outline, spacing)


def _write(folder: Path, patient: str, values, outline, spacing) -> None:
    try:
        chosen = scans.chosen(values, outline, spacing)
    except ValueError as error:  # one patient with an unusable outline must not stop the rest
        print(f"  {folder.name}: {patient} left out: {error}", flush=True)
        return
    target = folder / "slices" / safe(patient)
    part = target.with_name(target.name + ".part")
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    for role, k in chosen:
        scans.square(values[k], spacing[1:]).save(part / f"{role}-{k:03d}.png")
    part.rename(target)
    print(f"  {folder.name}: {patient}", flush=True)


def _done(folder: Path, patient: str) -> bool:
    return (folder / "slices" / safe(patient)).exists()


def pituitary(entry: dict, folder: Path, files: list) -> None:
    """`{n}_T1.nii.gz` and `{n}_tumor_f.nii.gz` in one very large zip; every `every`-th patient by number."""
    archive = remote.RangeZip(next(f.url for f in files if f.path.endswith(".zip")))
    patients = sorted(
        int(m[1]) for name in archive.members if (m := re.fullmatch(r"(\d+)_T1\.nii\.gz", name))
    )
    for number in patients[:: entry.get("every", 1)]:
        patient = f"{number:03d}"
        if _done(folder, patient):
            continue
        mask = next(n for n in (f"{number}_tumor_f.nii.gz", f"{number}_tumor.nii.gz") if n in archive.members)
        with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as scratch:
            drawn = _nifti(archive.read(mask), Path(scratch) / "mask.nii")
            scan = _nifti(archive.read(f"{number}_T1.nii.gz"), Path(scratch) / "t1.nii")
            _slices(folder, patient, scan, drawn)


def glioma(entry: dict, folder: Path, files: list) -> None:
    """ReMIND: the patients whose pathology is a glioma and whose T1 with contrast has an expert outline."""
    kinds = {
        f"ReMIND-{int(r['Case Number']):03d}"
        for r in _table(entry, folder)
        if r["Histopathology"] in entry["histology"]
    }
    series = fetch._json(f"{fetch.TCIA}/getSeries?Collection={entry['ref']}")
    # Some patients were also outlined during surgery; the check is for the scan a diagnosis is made from.
    before = {
        s["StudyInstanceUID"]
        for s in fetch._json(f"{fetch.TCIA}/getPatientStudy?Collection={entry['ref']}")
        if s.get("StudyDescription") == "Preop"
    }
    # An outline names no source series: it was drawn on the post-contrast T1 of its own study.
    scan = {
        (s["PatientID"], s["StudyInstanceUID"]): s["SeriesInstanceUID"]
        for s in series
        if s.get("SeriesDescription") == "3D_AX_T1_postcontrast"
    }
    outlines = {
        s["PatientID"]: s
        for s in series
        if s.get("SeriesDescription") == "tumor seg - MR ref: 3D_AX_T1_postcontrast"
        and s["StudyInstanceUID"] in before
    }
    for patient in sorted(kinds & set(outlines)):
        if _done(folder, patient):
            continue
        outline = outlines[patient]
        if not (source := scan.get((patient, outline["StudyInstanceUID"]))):
            print(f"  {folder.name}: {patient} left out: no post-contrast T1 in that study", flush=True)
            continue
        [seg] = _series(outline["SeriesInstanceUID"], folder)
        frames = _series(source, folder)
        if frames[0].FrameOfReferenceUID != seg.FrameOfReferenceUID:
            print(f"  {folder.name}: {patient} left out: outline and scan are not aligned", flush=True)
            continue
        volume, affine = scans.dicom_grid(frames)
        mask, mask_affine = scans.outline_grid(seg)
        mask = scans.onto(mask, mask_affine, volume.shape, affine)
        values, spacing = scans.axial(volume, affine)
        _write(folder, patient, values, scans.axial(mask, affine)[0], spacing)


def _walk(url: str) -> Iterator[tuple[str, bytes]]:
    """The files of a .tar.gz on a server, read in order as it arrives."""
    stream = io.BufferedReader(remote.ResumingStream(url), 1 << 20)
    with tarfile.open(fileobj=stream, mode="r|gz") as archive:
        for member in archive:
            if member.isfile():
                yield member.name, archive.extractfile(member).read()


def meningioma(entry: dict, folder: Path, files: list) -> None:
    """data/{normals or another group}/{patient}/{date}/ with T1CE.nii.gz (T1 with contrast) and truth.nii.gz
    (the outline), all in one .tar.gz that can only be read in order. One visit a patient is used, the first
    in the archive."""
    waiting: dict[str, dict[str, bytes]] = {}
    for name, data in _walk(files[0].url):
        parts = name.split("/")
        if len(parts) != 5 or parts[-1] not in ("T1CE.nii.gz", "truth.nii.gz"):
            continue
        group, number, date, leaf = parts[1:]
        patient = f"{safe(group)}-{safe(number)}"
        if _done(folder, patient):
            continue
        scans_of = waiting.setdefault(f"{patient}/{date}", {})
        scans_of[leaf] = data
        if len(scans_of) == 2:
            with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as scratch:
                here = Path(scratch)
                mask = None if group == "normals" else _nifti(scans_of["truth.nii.gz"], here / "mask.nii")
                _slices(folder, patient, _nifti(scans_of["T1CE.nii.gz"], here / "t1.nii"), mask)
            del waiting[f"{patient}/{date}"]


def pcam(entry: dict, folder: Path, files: list) -> None:
    """PatchCamelyon keeps its tiles in one HDF5 file and their labels in another: they become one zip of PNG
    tiles with a table of each tile's label and slide."""
    import h5py

    target = folder / "tiles.zip"
    if target.exists():
        return
    got = {file.path.rsplit("_", 1)[1]: fetch.download(file, folder) for file in files}
    with got["meta.csv"].open(encoding="utf-8") as handle:
        slides = [row["wsi"] for row in csv.DictReader(handle)]
    part = target.with_name("tiles.zip.part")
    with tempfile.TemporaryDirectory(dir=folder, ignore_cleanup_errors=True) as scratch:
        for key in ("x", "y"):
            with gzip.open(got[f"{key}.h5.gz"]) as packed, (Path(scratch) / key).open("wb") as out:
                shutil.copyfileobj(packed, out, 1 << 20)
        with (
            h5py.File(Path(scratch) / "x") as x,
            h5py.File(Path(scratch) / "y") as y,
            zipfile.ZipFile(part, "w") as archive,
        ):
            labels = y["y"][:].reshape(-1)
            if not len(labels) == len(slides) == len(x["x"]):
                raise ValueError(f"{entry['id']}: tiles, labels and slides do not match")
            table = io.StringIO()
            writer = csv.writer(table)
            writer.writerow(["image", "label", "slide"])
            for start in range(0, len(labels), 1024):  # a block at a time: one tile unpacks a whole chunk
                for number, tile in enumerate(x["x"][start : start + 1024], start):
                    name, png = f"tiles/{number:05d}.png", io.BytesIO()
                    Image.fromarray(tile).save(png, "PNG")
                    archive.writestr(name, png.getvalue())
                    writer.writerow([name, int(labels[number]), slides[number]])
            archive.writestr("labels.csv", table.getvalue())
    part.rename(target)
    for path in got.values():
        path.unlink()


MAKERS = {
    "dicom": dicom,
    "members": members,
    "pituitary": pituitary,
    "meningioma": meningioma,
    "glioma": glioma,
    "pcam": pcam,
}
