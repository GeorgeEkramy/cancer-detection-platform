import numpy as np
import pytest

from earlylight_ml import scans


def dicom(pixels: np.ndarray, position, **tags):
    pydicom = pytest.importorskip("pydicom")
    data = pydicom.Dataset()
    data.file_meta = pydicom.dataset.FileMetaDataset()
    data.file_meta.TransferSyntaxUID = pydicom.uid.ExplicitVRLittleEndian
    data.Rows, data.Columns = pixels.shape
    data.SamplesPerPixel, data.PhotometricInterpretation = 1, "MONOCHROME2"
    data.BitsAllocated, data.BitsStored, data.HighBit, data.PixelRepresentation = 16, 16, 15, 0
    data.PixelData = pixels.astype(np.uint16).tobytes()
    data.ImageOrientationPatient, data.ImagePositionPatient = [1, 0, 0, 0, 1, 0], list(position)
    data.PixelSpacing = [2.0, 1.0]  # between rows, then between columns
    for name, value in tags.items():
        setattr(data, name, value)
    return data


def test_a_dicom_picture_is_shown_over_the_window_it_asks_for():
    frame = dicom(np.array([[0, 100, 200, 300]]), (0, 0, 0), WindowCenter=200, WindowWidth=200)
    assert scans.as_shown(frame).tolist() == [[0, 0, 128, 255]]
    frame = dicom(np.array([[10, 20, 30]]), (0, 0, 0))  # no window: darkest to brightest
    assert scans.as_shown(frame).tolist() == [[0, 128, 255]]


def test_a_volume_becomes_axial_slices_front_up_and_the_patients_right_on_the_left():
    pytest.importorskip("nibabel")
    volume = np.zeros((4, 5, 3), dtype=np.uint8)  # axes: to the right, to the front, up
    volume[3, 4, 2] = 255  # the rightmost, frontmost, top voxel
    values, spacing = scans.axial(volume, np.diag([1.0, 2.0, 3.0, 1.0]))
    assert values.shape == (3, 5, 4) and spacing == (3.0, 2.0, 1.0)
    assert values[2, 0, 0] == 255


def test_a_series_and_its_outline_meet_in_the_same_place():
    pytest.importorskip("nibabel")
    frames = [dicom(np.full((4, 6), 50 * k), (10, 20, 5.0 * k)) for k in range(3)]
    volume, affine = scans.dicom_grid(frames[::-1])  # any order: sorted by position
    assert volume.shape == (6, 4, 3)
    # DICOM counts left and back as positive; NIfTI right and front
    assert np.allclose(affine @ [1, 0, 0, 1], [-11, -20, 0, 1])
    assert np.allclose(affine @ [0, 1, 0, 1], [-10, -22, 0, 1])
    drawn = np.zeros((6, 4, 3), dtype=np.uint8)
    drawn[2, 1, 2] = 1
    assert np.array_equal(scans.onto(drawn, affine, volume.shape, affine), drawn)
    moved = affine.copy()
    moved[2, 3] += 5  # the same mask, lying one slice higher
    assert scans.onto(drawn, moved, volume.shape, affine)[2, 1].tolist() == [0, 0, 0]
    assert scans.onto(drawn, affine, volume.shape, moved)[2, 1].tolist() == [0, 1, 0]


def test_slices_are_chosen_from_the_outline():
    volume = np.full((100, 20, 20), 200, dtype=np.uint8)  # a head 200 mm tall, 2 mm a slice
    mask = np.zeros_like(volume)
    mask[40:50, :10, :10] = 1  # 100 marked voxels of 1 x 1 mm
    mask[45, :, :] = 1  # the most
    chosen = scans.chosen(volume, mask, (2.0, 1.0, 1.0))
    assert [k for role, k in chosen if role == "max"] == [45]
    more = [k for role, k in chosen if role == "more"]
    assert len(more) == 5 and all(40 <= k < 50 and k != 45 for k in more)
    clear = [k for role, k in chosen if role == "clear"]
    assert len(clear) == 3 and all(k <= 30 or k >= 59 for k in clear)  # 20 mm is ten slices
    assert [role for role, _ in scans.chosen(volume, None, (2.0, 1.0, 1.0))] == ["normal"] * 5


def test_square_pixels():
    assert scans.square(np.zeros((10, 20), dtype=np.uint8), (2.0, 1.0)).size == (20, 20)
