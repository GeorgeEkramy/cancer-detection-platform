import gzip
import io
import tarfile
import zipfile
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from earlylight_ml import convert, fetch, readers, remote


def zipped(**members) -> bytes:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for name, body in members.items():
            archive.writestr(name.replace("__", "/"), body, zipfile.ZIP_DEFLATED)
    return packed.getvalue()


@pytest.fixture
def served(monkeypatch):
    """Archives "on a web server": span() answers from memory."""
    blobs = {}
    monkeypatch.setattr(
        remote, "span", lambda url, start, end, tries=12: (blobs[url][start : end + 1], len(blobs[url]))
    )
    return blobs


def test_a_fixed_sample_is_taken_from_each_patient(served, tmp_path):
    def png(shade):
        out = io.BytesIO()
        Image.new("RGB", (40, 20), (shade, shade, shade)).save(out, "PNG")
        return out.getvalue()

    served["train.zip"] = zipped(**{f"train__Normal__p1__{k}.png": png(k) for k in range(6)})
    served["test.zip"] = zipped(**{"test__Normal__p1__9.png": png(9), "test__wdoscc__p2__1.png": png(1)})
    entry = {"id": "x", "per_patient": {"normal": 4, "other": 1}, "shrink": 10}
    files = [fetch.File("train.zip", "train.zip"), fetch.File("test.zip", "test.zip")]
    convert.members(entry, tmp_path, files)
    kept = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.jpg"))
    assert len([p for p in kept if p.startswith("pictures/normal/p1/")]) == 4
    assert [p for p in kept if "wdoscc" in p] == ["pictures/wdoscc/p2/test-1.jpg"]
    assert Image.open(tmp_path / kept[-1]).size == (10, 5)
    convert.members(entry, tmp_path, files)  # done already: the same ones, nothing new
    assert len(list(tmp_path.rglob("*.jpg"))) == len(kept)


def test_only_the_wanted_members_are_taken_and_dicom_is_shown(served, tmp_path):
    pydicom = pytest.importorskip("pydicom")
    frame = pydicom.Dataset()
    frame.file_meta = pydicom.dataset.FileMetaDataset()
    frame.file_meta.TransferSyntaxUID = pydicom.uid.ExplicitVRLittleEndian
    frame.file_meta.MediaStorageSOPClassUID = pydicom.uid.SecondaryCaptureImageStorage
    frame.file_meta.MediaStorageSOPInstanceUID = pydicom.uid.generate_uid()
    frame.Rows, frame.Columns, frame.SamplesPerPixel = 30, 20, 1
    frame.PhotometricInterpretation, frame.PixelRepresentation = "MONOCHROME2", 0
    frame.BitsAllocated, frame.BitsStored, frame.HighBit = 8, 8, 7
    frame.PixelData = bytes(range(0, 200, 10)) * 30  # dark to light across
    written = io.BytesIO()
    pydicom.dcmwrite(written, frame, enforce_file_format=True)
    served["d.zip"] = zipped(
        **{
            "D__Malignant_cases__1__CC_recent.DCM": written.getvalue(),
            "D__Malignant_cases__1__CC_prior.DCM": b"not read",
            "D__Malignant_cases__1__CC_recent_GT.jpg": b"not read",
        }
    )
    entry = {"id": "x", "per_patient": {"other": 9}, "include": r"_recent\.dcm$"}
    convert.members(entry, tmp_path, [fetch.File("d.zip", "d.zip")])
    [kept] = tmp_path.rglob("*.jpg")
    assert kept.relative_to(tmp_path).as_posix() == "pictures/malignant_cases/1/D-CC_recent.jpg"
    shown = np.asarray(Image.open(kept), dtype=int)
    assert shown.shape == (30, 20)
    assert shown[:, 0].mean() < 10 and shown[:, -1].mean() > 245  # over its whole range, as the app shows it


def test_pituitary_scans_become_slices(served, tmp_path):
    nib = pytest.importorskip("nibabel")

    def volume(values):
        return gzip.compress(nib.Nifti1Image(values.astype(np.float32), np.eye(4)).to_bytes())

    scan = np.zeros((30, 30, 60))
    scan[5:25, 5:25, 5:55] = 500
    tumour = np.zeros_like(scan)
    tumour[10:22, 10:22, 30] = 1
    served["u.zip"] = zipped(
        **{
            # one patient's scan carries stray bytes after the packed file
            "3_T1.nii.gz": volume(scan) + b"\x85Cjunk",
            "3_tumor_f.nii.gz": volume(tumour),
            "__MACOSX__._3_T1.nii.gz": b"junk",
        }
    )
    convert.pituitary({"id": "x"}, tmp_path, [fetch.File("u.zip", "u.zip")])
    names = sorted(p.name for p in (tmp_path / "slices" / "003").iterdir())
    assert "max-030.png" in names and any(n.startswith("clear-") for n in names)
    assert np.asarray(Image.open(tmp_path / "slices" / "003" / "max-030.png")).max() == 255
    assert [p.name for p in tmp_path.iterdir()] == ["slices"]  # nothing unpacked is left behind
    convert.pituitary({"id": "x"}, tmp_path, [fetch.File("u.zip", "u.zip")])  # done patients are skipped


def test_an_openneuro_run_without_its_scan_is_not_chosen(tmp_path, monkeypatch, capsys):
    """A visit lists a second T1 with contrast, but only the scan of the first run was uploaded."""
    base = "https://example"
    listed = {
        "sub-olf19/anat/sub-olf19_run-01_T1w.json": {"SeriesDescription": "sT1W_3D_CE"},
        "sub-olf19/anat/sub-olf19_run-01_T1w.nii.gz": {},
        "sub-olf19/anat/sub-olf19_run-02_T1w.json": {"SeriesDescription": "sT1W_3D_CE"},
        "sub-olf20/anat/sub-olf20_run-01_T1w.json": {"SeriesDescription": "sT1W_3D"},
        "sub-olf20/anat/sub-olf20_run-01_T1w.nii.gz": {},
        "derivatives/sub-olf19/segmentation/sub-olf19_tumor_mask.nii.gz": {},
        "derivatives/sub-olf20/segmentation/sub-olf20_tumor_mask.nii.gz": {},
    }
    files = [fetch.File(path, f"{base}/{path}") for path in listed]
    asked, written = [], []

    def download(file, folder):
        asked.append(file.url.removeprefix(base + "/"))
        target = folder / file.path
        target.write_bytes(b"scan" if file.path == "t1.nii.gz" else b"mask")
        return target

    monkeypatch.setattr(fetch, "_json", lambda url: listed[url.removeprefix(base + "/")])
    monkeypatch.setattr(fetch, "download", download)
    monkeypatch.setattr(convert, "_nifti", lambda data, scratch: data)
    monkeypatch.setattr(
        convert, "_slices", lambda folder, patient, t1, mask: written.append((patient, t1, mask))
    )

    convert.openneuro_meningioma({"id": "x"}, tmp_path, files)

    assert written == [("sub-olf19", b"scan", b"mask")]
    assert [a for a in asked if a.endswith(".nii.gz") and "/anat/" in a] == [
        "sub-olf19/anat/sub-olf19_run-01_T1w.nii.gz"
    ]
    assert "sub-olf20 left out: no T1 with contrast" in capsys.readouterr().out


def test_meningioma_volumes_are_read_from_one_stream(tmp_path, monkeypatch):
    nib = pytest.importorskip("nibabel")

    def volume(values):
        return gzip.compress(nib.Nifti1Image(values.astype(np.float32), np.eye(4)).to_bytes())

    head = np.zeros((30, 30, 60))
    head[5:25, 5:25, 5:55] = 500
    tumour = np.zeros_like(head)
    tumour[10:22, 10:22, 20] = 1
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for name, body in (
            ("data/normals/1/20200101/T1.nii.gz", b"not read"),
            ("data/normals/1/20200101/truth.nii.gz", volume(np.zeros_like(head))),
            ("data/normals/1/20200101/T1CE.nii.gz", volume(head)),
            ("data/meningioma/2/20180505/T1CE.nii.gz", volume(head)),
            ("data/meningioma/2/20180505/truth.nii.gz", volume(tumour)),
            ("data/meningioma/3/20180505/T1CE.nii.gz", volume(head)),
            ("data/meningioma/3/20180505/truth.nii.gz", volume(np.zeros_like(head))),  # empty: left out
        ):
            member = tarfile.TarInfo(name)
            member.size = len(body)
            archive.addfile(member, io.BytesIO(body))
    monkeypatch.setattr(convert.remote, "ResumingStream", lambda url: io.BytesIO(packed.getvalue()))
    convert.meningioma({"id": "x"}, tmp_path, [fetch.File("data.tar.gz", "u")])
    assert sorted(p.name for p in (tmp_path / "slices").iterdir()) == ["meningioma-2", "normals-1"]
    assert len(list((tmp_path / "slices" / "normals-1").glob("normal-*.png"))) == 5
    assert (tmp_path / "slices" / "meningioma-2" / "max-020.png").exists()


def test_each_dicom_series_becomes_its_patients_pictures(tmp_path, monkeypatch):
    class Frame(dict):
        PatientID = "D2 0001/.."

        def __init__(self):
            super().__init__(ImageLaterality="L")

    monkeypatch.setattr(convert, "_table", lambda entry, folder: [])
    monkeypatch.setattr(convert, "_series", lambda uid, folder: [Frame(), Frame()])
    monkeypatch.setattr(convert.scans, "as_shown", lambda data: np.zeros((40, 20), dtype=np.uint8))
    convert.dicom({"id": "x", "shrink": 10}, tmp_path, [fetch.File("1.2.3.zip", "u")])
    pictures = sorted((tmp_path / "pictures" / "D2_0001___").iterdir())
    assert [p.name for p in pictures] == ["L-1_2_3-0.jpg", "L-1_2_3-1.jpg"]
    assert Image.open(pictures[0]).size == (5, 10)
    assert (tmp_path / "done" / "1_2_3").exists()


def test_a_glioma_outline_meets_the_scan_of_its_own_study(tmp_path, monkeypatch, capsys):
    """ReMIND's outline files name no source series, and some patients were also outlined during surgery."""
    outline = "tumor seg - MR ref: 3D_AX_T1_postcontrast"

    def series(patient, study, uid, description="3D_AX_T1_postcontrast"):
        return {
            "PatientID": f"ReMIND-{patient:03d}",
            "StudyInstanceUID": study,
            "SeriesInstanceUID": uid,
            "SeriesDescription": description,
        }

    listed = [
        series(1, "during", "t1-during"),
        series(1, "before", "t1-before"),
        series(1, "before", "seg-before", outline),
        series(1, "during", "seg-during", outline),
        series(2, "other", "seg-without-scan", outline),
    ]
    studies = [
        {"StudyInstanceUID": uid, "StudyDescription": kind}
        for uid, kind in (("before", "Preop"), ("during", "Intraop"), ("other", "Preop"))
    ]
    asked, written = [], []
    monkeypatch.setattr(
        convert, "_table", lambda *_: [{"Case Number": n, "Histopathology": "Glioblastoma"} for n in (1, 2)]
    )
    monkeypatch.setattr(fetch, "_json", lambda url: studies if "getPatientStudy" in url else listed)
    one = SimpleNamespace(FrameOfReferenceUID="same")
    monkeypatch.setattr(convert, "_series", lambda uid, folder: asked.append(uid) or [one])
    # The geometry is tested with the other scans; here only which files are asked for matters.
    monkeypatch.setattr(convert.scans, "dicom_grid", lambda frames: (np.zeros(1), None))
    monkeypatch.setattr(convert.scans, "outline_grid", lambda seg: (None, None))
    monkeypatch.setattr(convert.scans, "onto", lambda *_: None)
    monkeypatch.setattr(convert.scans, "axial", lambda *_: (None, None))
    monkeypatch.setattr(convert, "_write", lambda folder, patient, *_: written.append(patient))

    convert.glioma({"ref": "ReMIND", "histology": ["Glioblastoma"]}, tmp_path, [])

    assert asked == ["seg-before", "t1-before"] and written == ["ReMIND-001"]
    assert "ReMIND-002 left out" in capsys.readouterr().out


def test_a_name_from_a_file_cannot_leave_the_folder():
    assert convert.safe("../../etc") == "______etc"
    with pytest.raises(ValueError, match="unusable"):
        convert.safe("")


def test_an_archive_names_its_licence_in_full():
    said = "Creative Commons Attribution 4.0 International License"
    assert fetch.licence_code(said) == "CC-BY-4.0"
    assert fetch.licence_code("Creative Commons Attribution-NonCommercial 4.0") not in fetch.ALLOWED


def test_patch_camelyon_becomes_tiles_with_their_label_and_slide(tmp_path):
    h5py = pytest.importorskip("h5py")
    tiles = np.random.default_rng(0).integers(0, 255, (3, 96, 96, 3), dtype=np.uint8)
    names = [f"camelyonpatch_level_2_split_test_{end}" for end in ("x.h5.gz", "y.h5.gz", "meta.csv")]
    for name, key, values in (
        (names[0], "x", tiles),
        (names[1], "y", np.array([0, 1, 1]).reshape(3, 1, 1, 1)),
    ):
        with h5py.File(tmp_path / "plain.h5", "w") as out:
            out.create_dataset(key, data=values, chunks=True)
        (tmp_path / name).write_bytes(gzip.compress((tmp_path / "plain.h5").read_bytes()))
    (tmp_path / "plain.h5").unlink()
    (tmp_path / names[2]).write_text(",wsi\n0,slide_1\n1,slide_1\n2,slide_2\n", encoding="utf-8")
    convert.pcam({"id": "pcam"}, tmp_path, [fetch.File(name, "not asked: already here") for name in names])
    assert [p.name for p in tmp_path.iterdir()] == ["tiles.zip"]  # nothing packed or unpacked is left
    with readers.Folder(tmp_path) as archive:
        got = list(readers.pcam(archive))
        assert [(s.label, s.extra["slide"]) for s in got] == [
            ("no_tumor", "slide_1"),
            ("tumor", "slide_1"),
            ("tumor", "slide_2"),
        ]
        assert np.array_equal(np.asarray(Image.open(io.BytesIO(archive.read(got[2].image)))), tiles[2])
