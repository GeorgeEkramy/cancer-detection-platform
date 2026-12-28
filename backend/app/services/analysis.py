"""One uploaded picture to one answer. The picture is read in memory and never written anywhere."""

from __future__ import annotations

import base64
import io

from PIL import Image, ImageOps, UnidentifiedImageError

from earlylight_ml.predict import Model

from ..core.errors import InvalidInputError

FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG"}
SMALLEST_SIDE, MOST_PIXELS = 64, 25_000_000


def read_picture(body: bytes, content_type: str) -> Image.Image:
    """Only real PNG and JPEG files, of a sensible size: the size is checked before any pixel is unpacked."""
    kind = FORMATS.get(content_type.split(";")[0].strip().lower())
    if not kind:
        raise InvalidInputError("Send a PNG or JPEG picture.")
    try:
        with Image.open(io.BytesIO(body), formats=(kind,)) as picture:
            if min(picture.size) < SMALLEST_SIDE or picture.width * picture.height > MOST_PIXELS:
                raise InvalidInputError(
                    "The picture must be at least {smallest} pixels on each side and at most {most} "
                    "million pixels.",
                    smallest=SMALLEST_SIDE,
                    most=MOST_PIXELS // 1_000_000,
                )
            picture.load()
            return ImageOps.exif_transpose(picture).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise InvalidInputError("This file could not be read as a picture. Try saving it again.") from None


def _mask(picture: Image.Image | None) -> str | None:
    """A grey map as a PNG whose transparency is the map, ready to be tinted by the page."""
    if picture is None:
        return None
    tinted = Image.new("LA", picture.size, 255)
    tinted.putalpha(picture)
    out = io.BytesIO()
    tinted.save(out, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def suggest(models: dict[str, Model], task: str, body: bytes, content_type: str) -> str | None:
    """The installed check that a refused picture does look like, if any."""
    picture = read_picture(body, content_type)
    away = {name: model.distance_from(picture) for name, model in models.items() if name != task}
    nearest = min(away, key=away.__getitem__, default=None)
    return nearest if nearest is not None and away[nearest] <= 1 else None


def analyse(model: Model, body: bytes, content_type: str, given: dict | None = None) -> dict:
    picture = read_picture(body, content_type)
    result = model.answer(picture) if given is None else model.answer(picture, given)
    return result | {
        "width": picture.width,
        "height": picture.height,
        "outline": _mask(result["outline"]),
        "heat": _mask(result["heat"]),
    }
