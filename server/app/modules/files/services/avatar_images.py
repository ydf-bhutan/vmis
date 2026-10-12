"""Fully decode bounded, static avatar images instead of trusting their MIME header."""

import warnings
from io import BytesIO

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError


def validate_avatar_image(content: bytes, mime: str) -> dict[str, int | bool]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content), formats=("JPEG", "PNG")) as image:
                if image.format != {"image/jpeg": "JPEG", "image/png": "PNG"}.get(mime):
                    raise ValueError("Image format mismatch")
                if not (1 <= image.width <= 4096 and 1 <= image.height <= 4096):
                    raise ValueError("Image dimensions exceed 4096 pixels")
                if getattr(image, "n_frames", 1) != 1:
                    raise ValueError("Animated images are not supported")
                width, height = image.size
                image.verify()
            # verify() validates the file structure; load() also checks pixel decoding.
            with Image.open(BytesIO(content), formats=("JPEG", "PNG")) as image:
                image.load()
        return {"avatar_validated": True, "width": width, "height": height}
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise HTTPException(
            422, "Choose a valid, non-animated JPEG or PNG up to 4096 × 4096 pixels."
        ) from None
