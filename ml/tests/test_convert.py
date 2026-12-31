import gzip
import io
import zipfile

import numpy as np
import pytest
from PIL import Image

from earlylight_ml import convert, fetch, remote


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
            "3_T1.nii.gz": volume(scan),
            "3_tumor_f.nii.gz": volume(tumour),
            "__MACOSX__._3_T1.nii.gz": b"junk",
        }
    )
    convert.pituitary({"id": "x"}, tmp_path, [fetch.File("u.zip", "u.zip")])
    names = sorted(p.name for p in (tmp_path / "slices" / "003").iterdir())
    assert "max-030.png" in names and any(n.startswith("clear-") for n in names)
    assert np.asarray(Image.open(tmp_path / "slices" / "003" / "max-030.png")).max() == 255
    convert.pituitary({"id": "x"}, tmp_path, [fetch.File("u.zip", "u.zip")])  # done patients are skipped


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


def test_a_name_from_a_file_cannot_leave_the_folder():
    assert convert.safe("../../etc") == "______etc"
    with pytest.raises(ValueError, match="unusable"):
        convert.safe("")


def test_an_archive_names_its_licence_in_full():
    said = "Creative Commons Attribution 4.0 International License"
    assert fetch.licence_code(said) == "CC-BY-4.0"
    assert fetch.licence_code("Creative Commons Attribution-NonCommercial 4.0") not in fetch.ALLOWED
