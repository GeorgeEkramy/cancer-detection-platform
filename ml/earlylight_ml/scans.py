"""Medical scans turned into the pictures a check reads.

A DICOM picture is shown as the app shows it (frontend/src/lib/dicom.ts). Volumes are turned to the usual
axial view (front at the top, the patient's right on the left) with square pixels, and the slices to be read
are chosen from the expert's outline.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

# How slices are chosen from an outlined volume, fixed on issue #37 before any scan was scored.
MARKED_MM2 = 100.0  # a further slice needs this much marked tumour
MORE_SLICES = 5
CLEAR_MM = 20.0  # a slice with no tumour must be at least this far from any marked tumour
CLEAR_SLICES = 3
NORMAL_HEIGHTS = (0.35, 0.45, 0.55, 0.65, 0.75)  # of the head's extent, for a brain with no tumour


def _first(value) -> float | None:
    if value is None or value == "":
        return None
    return float(
        value[0]
        if isinstance(value, (list, tuple)) or (hasattr(value, "__len__") and not isinstance(value, str))
        else value
    )


def as_shown(data) -> np.ndarray:
    """A DICOM frame as 8 bits: over the window the file asks for, else from darkest to brightest."""
    values = data.pixel_array
    if int(data.get("SamplesPerPixel", 1)) != 1:
        return np.asarray(values, dtype=np.uint8)
    values = values.astype(np.float64)
    slope, shift = float(data.get("RescaleSlope") or 1), float(data.get("RescaleIntercept") or 0)
    centre, width = _first(data.get("WindowCenter")), _first(data.get("WindowWidth"))
    if centre is not None and width:
        low, high = (centre - width / 2 - shift) / slope, (centre + width / 2 - shift) / slope
    else:
        low, high = float(values.min()), float(values.max())
    shade = np.clip((values - low) * 255 / ((high - low) or 1), 0, 255)
    if str(data.get("PhotometricInterpretation", "")).startswith("MONOCHROME1"):
        shade = 255 - shade
    return np.rint(shade).astype(np.uint8)


def windowed(volume: np.ndarray) -> np.ndarray:
    """A volume without window settings, over its 0.5th to 99.5th percentile, as a viewer's auto window.

    A float32 volume is used in place, and shown a slice at a time: whole-volume copies of a fine scan
    (600 x 440 x 342 voxels) ran out of memory."""
    values = volume.astype(np.float32, copy=False)
    np.nan_to_num(values, copy=False)
    low, high = np.percentile(values, (0.5, 99.5))
    shown = np.empty(values.shape, np.uint8)
    for k in range(values.shape[-1]):
        stretched = (values[..., k] - low) * 255 / ((high - low) or 1)
        shown[..., k] = np.rint(np.clip(stretched, 0, 255)).astype(np.uint8)
    return shown


def dicom_grid(frames: list) -> tuple[np.ndarray, np.ndarray]:
    """One series as an array [column, row, slice] of shown values, and its affine to RAS millimetres."""
    orientation = np.array(frames[0].ImageOrientationPatient, dtype=float)
    across, down = orientation[:3], orientation[3:]
    normal = np.cross(across, down)
    frames = sorted(
        frames, key=lambda d: float(np.dot(np.array(d.ImagePositionPatient, dtype=float), normal))
    )
    first, last = (np.array(frames[k].ImagePositionPatient, dtype=float) for k in (0, -1))
    step = (last - first) / (len(frames) - 1) if len(frames) > 1 else normal
    row_spacing, column_spacing = (float(v) for v in frames[0].PixelSpacing)
    affine = np.eye(4)
    affine[:3, 0], affine[:3, 1] = across * column_spacing, down * row_spacing
    affine[:3, 2], affine[:3, 3] = step, first
    affine[:2] *= -1  # DICOM counts left and back as positive, NIfTI right and front
    return np.stack([as_shown(d).T for d in frames], axis=2), affine


def outline_grid(seg) -> tuple[np.ndarray, np.ndarray]:
    """A DICOM segmentation as a mask [column, row, slice] and its affine to RAS millimetres."""
    shared = seg.SharedFunctionalGroupsSequence[0]
    per_frame = seg.PerFrameFunctionalGroupsSequence

    def part(frame, name):
        return getattr(frame, name)[0] if name in frame else getattr(shared, name)[0]

    orientation = np.array(
        part(per_frame[0], "PlaneOrientationSequence").ImageOrientationPatient, dtype=float
    )
    measures = part(per_frame[0], "PixelMeasuresSequence")
    across, down = orientation[:3], orientation[3:]
    normal = np.cross(across, down)
    positions = [
        np.array(part(f, "PlanePositionSequence").ImagePositionPatient, dtype=float) for f in per_frame
    ]
    depths = np.array([float(np.dot(p, normal)) for p in positions])
    gaps = np.diff(np.unique(np.round(depths, 3)))
    thick = float(gaps.min()) if len(gaps) else float(getattr(measures, "SliceThickness", 1) or 1)
    index = np.rint((depths - depths.min()) / thick).astype(int)
    planes = seg.pixel_array
    planes = planes[None] if planes.ndim == 2 else planes
    mask = np.zeros((planes.shape[2], planes.shape[1], int(index.max()) + 1), dtype=np.uint8)
    for plane, k in zip(planes, index, strict=True):
        mask[:, :, k] |= (plane > 0).T.astype(np.uint8)
    row_spacing, column_spacing = (float(v) for v in measures.PixelSpacing)
    affine = np.eye(4)
    affine[:3, 0], affine[:3, 1] = across * column_spacing, down * row_spacing
    affine[:3, 2], affine[:3, 3] = normal * thick, positions[int(np.argmin(depths))]
    affine[:2] *= -1
    return mask, affine


def onto(mask: np.ndarray, mask_affine: np.ndarray, shape: tuple, affine: np.ndarray) -> np.ndarray:
    """The mask read at every voxel of another grid of the same patient (nearest neighbour)."""
    to_mask = np.linalg.inv(mask_affine) @ affine
    out = np.zeros(shape, dtype=np.uint8)
    columns, rows = np.meshgrid(np.arange(shape[0]), np.arange(shape[1]), indexing="ij")
    for k in range(shape[2]):  # a slice at a time: a whole head at once needs gigabytes
        at = np.stack([columns, rows, np.full_like(columns, k), np.ones_like(columns)]).reshape(4, -1)
        found = np.rint((to_mask @ at)[:3]).astype(int)
        inside = np.all((found >= 0) & (found < np.array(mask.shape)[:, None]), axis=0)
        values = np.zeros(at.shape[1], dtype=np.uint8)
        values[inside] = mask[tuple(found[:, inside])]
        out[:, :, k] = values.reshape(shape[0], shape[1])
    return out


def axial(volume: np.ndarray, affine: np.ndarray) -> tuple[np.ndarray, tuple[float, float, float]]:
    """A grid as [slice, row, column] in the usual axial view, lowest slice first, and its spacing in mm."""
    import nibabel as nib

    turned = nib.as_closest_canonical(nib.Nifti1Image(volume, affine))
    values = np.asarray(turned.dataobj)
    right, front, up = (float(v) for v in turned.header.get_zooms()[:3])
    return np.ascontiguousarray(values.transpose(2, 1, 0)[:, ::-1, ::-1]), (up, front, right)


def square(picture: np.ndarray, spacing: tuple[float, float], mask: bool = False) -> Image.Image:
    """A slice with square pixels, however far apart its rows and columns are."""
    down, across = spacing
    fine = min(down, across)
    size = (round(picture.shape[1] * across / fine), round(picture.shape[0] * down / fine))
    image = Image.fromarray(picture)
    if size == image.size:
        return image
    return image.resize(size, Image.Resampling.NEAREST if mask else Image.Resampling.BILINEAR)


def _evenly(items: list[int], n: int) -> list[int]:
    if len(items) <= n:
        return items
    return [items[round(k * (len(items) - 1) / (n - 1))] for k in range(n)] if n > 1 else items[:1]


def heads(volume: np.ndarray) -> list[int]:
    """The slices that cross the head: a good share of the fullest slice's bright pixels."""
    filled = (volume > 25).reshape(volume.shape[0], -1).mean(axis=1)
    return [k for k, share in enumerate(filled) if share >= 0.25 * filled.max()]


def chosen(
    volume: np.ndarray, mask: np.ndarray | None, spacing: tuple[float, float, float]
) -> list[tuple[str, int]]:
    """(role, slice) pairs: "max" holds the most tumour, "more" others with tumour, "clear" none near it.

    Without a mask the head is taken to have no tumour, and its "normal" slices are at fixed heights.
    """
    inside = heads(volume)
    if mask is None:
        return [("normal", inside[round(h * (len(inside) - 1))]) for h in NORMAL_HEIGHTS]
    up, front, right = spacing
    area = mask.reshape(mask.shape[0], -1).sum(axis=1) * front * right
    if not area.max():
        raise ValueError("the outline is empty")
    most = int(area.argmax())
    more = [k for k in range(len(area)) if k != most and area[k] >= MARKED_MM2]
    tumour = np.flatnonzero(area)
    clear = [k for k in inside if np.abs(tumour - k).min() * up >= CLEAR_MM]
    return (
        [("max", most)]
        + [("more", k) for k in _evenly(more, MORE_SLICES)]
        + [("clear", k) for k in _evenly(clear, CLEAR_SLICES)]
    )
