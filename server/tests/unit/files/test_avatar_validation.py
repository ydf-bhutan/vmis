import pytest
from fastapi import HTTPException

from app.modules.files.services.avatar_images import validate_avatar_image
from tests.support.images import image_bytes


def test_decoder_rejects_mime_mismatch_and_truncated_jpeg():
    for content, mime in [
        (image_bytes(), "image/jpeg"),
        (image_bytes("JPEG")[:-8], "image/jpeg"),
    ]:
        with pytest.raises(HTTPException) as error:
            validate_avatar_image(content, mime)
        assert error.value.status_code == 422
