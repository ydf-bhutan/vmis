"""Fully decode bounded, static avatar images instead of trusting their MIME header."""

import warnings
from io import BytesIO

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError


def validate_avatar_image(
    content: bytes, mime: str, *, max_dimension: int = 4096
) -> dict[str, int | bool]:
    return {
        "avatar_validated": True,
        **validate_static_raster(
            content,
            mime,
            {"image/jpeg": "JPEG", "image/png": "PNG"},
            max_dimension=max_dimension,
        ),
    }


def validate_static_raster(
    content: bytes, mime: str, formats: dict[str, str], *, max_dimension: int = 4096
) -> dict[str, int]:
    allowed = tuple(formats.values())
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content), formats=allowed) as image:
                if image.format != formats.get(mime):
                    raise ValueError("Image format mismatch")
                if not (
                    1 <= image.width <= max_dimension
                    and 1 <= image.height <= max_dimension
                ):
                    raise ValueError("Image dimensions exceed the allowed limit")
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Animated images are not supported")
                width, height = image.size
                image.verify()
            # verify() validates the file structure; load() also checks pixel decoding.
            with Image.open(BytesIO(content), formats=allowed) as image:
                image.load()
        return {"width": width, "height": height}
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise HTTPException(
            422,
            f"Choose a valid, non-animated {' or '.join(allowed)} up to {max_dimension} × {max_dimension} pixels.",
        ) from None
