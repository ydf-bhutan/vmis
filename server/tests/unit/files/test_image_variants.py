import uuid
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from app.core.config import get_settings
from app.integrations.object_storage.exceptions import ObjectNotFound
from app.modules.files.constants import FileStatus, ImageVariantStatus
from app.modules.files.repositories import image_variants as image_variants_repo
from app.modules.files.services.files import FileService
from app.modules.files.services.image_variants import (
    ImageVariantError,
    is_variant_candidate,
    render_display_variant,
    variant_filename,
)


def _jpeg(width: int, height: int, *, orientation: int | None = None) -> bytes:
    image = Image.new("RGB", (width, height), (200, 80, 20))
    output = BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "Camera maker"  # stand-in for private camera/GPS metadata
    if orientation:
        exif[0x0112] = orientation
    image.save(output, "JPEG", quality=95, exif=exif.tobytes())
    return output.getvalue()


def test_render_downscales_strips_metadata_and_auto_orients():
    rendered = render_display_variant(
        _jpeg(1600, 800, orientation=6), max_dimension=512, quality=80
    )
    with Image.open(BytesIO(rendered.content)) as image:
        assert image.format == "WEBP"
        # Orientation 6 rotates 90 degrees: portrait output, longest edge capped.
        assert image.size == (rendered.width, rendered.height) == (256, 512)
        assert not image.info.get("exif")
        assert not image.getexif()


def test_render_never_upscales_and_keeps_transparency():
    source = Image.new("RGBA", (120, 80), (0, 0, 0, 0))
    output = BytesIO()
    source.save(output, "PNG")
    rendered = render_display_variant(output.getvalue(), max_dimension=640, quality=80)
    with Image.open(BytesIO(rendered.content)) as image:
        assert image.size == (120, 80)
        assert image.mode == "RGBA"


@pytest.mark.parametrize("content", [b"not an image", b"<svg/>"])
def test_render_rejects_undecodable_content(content):
    with pytest.raises(ImageVariantError) as exc:
        render_display_variant(content, max_dimension=512, quality=80)
    assert exc.value.code == "UNDECODABLE"


@pytest.mark.parametrize(
    ("purpose", "mime", "expected"),
    [
        ("BADGE_ARTWORK", "image/png", True),
        ("BADGE_ARTWORK", "image/svg+xml", False),
        ("USER_AVATAR", "image/jpeg", True),
        ("GUARDIAN_CONSENT", "image/jpeg", False),
    ],
)
def test_variant_candidates(purpose, mime, expected):
    file = SimpleNamespace(purpose=purpose, detected_mime_type=mime)
    assert is_variant_candidate(file) is expected


def test_variant_filename():
    assert variant_filename("level-1.png") == "level-1.webp"
    assert variant_filename("avatar") == "avatar.webp"


def _service(variant, variant_head):
    service = FileService.__new__(FileService)
    service.settings = get_settings()
    service.db = AsyncMock()
    service.policies = SimpleNamespace(
        get=lambda _: SimpleNamespace(
            download_disposition="inline",
            allowed_mime_types={"image/png", "image/webp", "image/svg+xml"},
        )
    )
    file = SimpleNamespace(
        id=uuid.uuid4(),
        status=FileStatus.READY,
        deleted_at=None,
        is_temporary=False,
        expires_at=None,
        bucket="private",
        object_key="files/badge",
        etag="etag",
        size_bytes=1000,
        purpose="BADGE_ARTWORK",
        detected_mime_type="image/png",
        original_filename="badge.png",
        version_id="v1",
        attributes={"badge_artwork_validated": True},
    )
    original = SimpleNamespace(
        etag="etag", size_bytes=1000, metadata={"file-id": str(file.id)}
    )

    async def head(_bucket, key):
        if key == file.object_key:
            return original
        if isinstance(variant_head, Exception):
            raise variant_head
        return variant_head(file)

    service._storage = SimpleNamespace(
        head_object=AsyncMock(side_effect=head),
        generate_presigned_get_url=AsyncMock(return_value="https://storage.test/x"),
    )
    service.ensure_clean_for_read = AsyncMock()
    return service, file


def _ready_variant():
    return SimpleNamespace(
        status=ImageVariantStatus.READY,
        object_key="files/badge.display.webp",
        mime_type="image/webp",
        etag="vetag",
        size_bytes=200,
        version_id="v2",
    )


@pytest.mark.asyncio
async def test_download_serves_ready_variant(monkeypatch):
    variant = _ready_variant()
    monkeypatch.setattr(
        image_variants_repo, "get_ready_image_variant", AsyncMock(return_value=variant)
    )
    service, file = _service(
        variant,
        lambda f: SimpleNamespace(
            etag="vetag", size_bytes=200, metadata={"file-id": str(f.id)}
        ),
    )
    await service._download(file)
    signed = service._storage.generate_presigned_get_url.call_args
    assert signed.args[1] == "files/badge.display.webp"
    assert signed.kwargs["response_content_type"] == "image/webp"
    assert signed.kwargs["version_id"] == "v2"
    assert 'filename="badge.webp"' in signed.args[2]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "variant_head",
    [
        ObjectNotFound("missing"),
        lambda f: SimpleNamespace(
            etag="changed", size_bytes=200, metadata={"file-id": str(f.id)}
        ),
    ],
)
async def test_download_falls_back_to_original(monkeypatch, variant_head):
    monkeypatch.setattr(
        image_variants_repo,
        "get_ready_image_variant",
        AsyncMock(return_value=_ready_variant()),
    )
    service, file = _service(None, variant_head)
    await service._download(file)
    signed = service._storage.generate_presigned_get_url.call_args
    assert signed.args[1] == "files/badge"
    assert signed.kwargs["response_content_type"] == "image/png"


@pytest.mark.asyncio
async def test_download_without_variant_uses_original(monkeypatch):
    monkeypatch.setattr(
        image_variants_repo, "get_ready_image_variant", AsyncMock(return_value=None)
    )
    service, file = _service(None, ObjectNotFound("unused"))
    await service._download(file)
    assert service._storage.generate_presigned_get_url.call_args.args[1] == (
        "files/badge"
    )
