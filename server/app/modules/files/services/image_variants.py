"""Background WebP display variants for inline images (avatars, logos, portraits, badges).

Lifecycle: ``FileService.promote_file`` inserts a PENDING row in the owning
domain's transaction. The reconcile tick reserves due rows with a lease token
and publishes ``vmis.files.optimize_image`` (ID + token only). The task claims
the row with that token, re-reads the verified original, renders a resized,
metadata-free WebP outside any transaction, stores it beside the original and
records its identity. Downloads use a READY variant and otherwise fall back
to the original, so processing delays or failures never break reads.
"""

import hashlib
import logging
import uuid
import warnings
from dataclasses import dataclass
from datetime import timedelta
from functools import partial
from io import BytesIO
from typing import Any

import anyio
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.integrations.object_storage.base import ObjectStorageBackend
from app.integrations.object_storage.exceptions import (
    ObjectNotFound,
    ObjectStorageError,
)
from app.modules.files.constants import (
    IMAGE_VARIANT_MAX_DIMENSION,
    IMAGE_VARIANT_MIME_TYPE,
    IMAGE_VARIANT_SOURCE_TYPES,
    FileStatus,
    ImageVariantStatus,
)
from app.modules.files.models import File, FileImageVariant
from app.modules.files.repositories import files as files_repo
from app.modules.files.repositories import image_variants as image_variants_repo
from app.modules.files.services.common import audit
from app.modules.files.services.validation import utcnow

logger = logging.getLogger("vmis.files")

TASK_NAME = "vmis.files.optimize_image"
VARIANT_NAME = "display"
# Longer than the Celery hard time limit, so a live task never loses its lease.
PROCESSING_LEASE_SECONDS = 330
MAX_INFLIGHT = 25
MAX_RETRY_DELAY_SECONDS = 3600
# Keep the original when re-encoding saves less than this fraction.
MIN_SAVING_RATIO = 0.9
DECODE_FORMATS = ("JPEG", "PNG", "WEBP")
DUE = (ImageVariantStatus.PENDING, ImageVariantStatus.PROCESSING)


class ImageVariantError(Exception):
    """Permanent rendering failure; ``code`` is safe to store and log."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class RenderedVariant:
    content: bytes
    width: int
    height: int


def is_variant_candidate(file: File) -> bool:
    return (
        file.purpose in IMAGE_VARIANT_MAX_DIMENSION
        and file.detected_mime_type in IMAGE_VARIANT_SOURCE_TYPES
    )


def variant_object_key(file: File) -> str:
    return f"{file.object_key}.{VARIANT_NAME}.webp"


def variant_filename(original: str) -> str:
    stem = original.rsplit(".", 1)[0] if "." in original else original
    return f"{stem or 'image'}.webp"


def render_display_variant(
    content: bytes, *, max_dimension: int, quality: int
) -> RenderedVariant:
    """Decode, auto-orient, downscale (never upscale) and re-encode as WebP.

    EXIF/XMP (camera, GPS) are dropped; the ICC colour profile is kept so
    colours do not shift. Pure and CPU-bound: run it in a worker thread.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content), formats=DECODE_FORMATS) as source:
                if getattr(source, "n_frames", 1) != 1:
                    raise ImageVariantError("ANIMATED")
                if source.format == "JPEG":
                    # Decode at a reduced DCT scale: much faster for large photos.
                    source.draft("RGB", (max_dimension, max_dimension))
                icc_profile = source.info.get("icc_profile")
                image = ImageOps.exif_transpose(source)
    except ImageVariantError:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ):
        raise ImageVariantError("UNDECODABLE") from None
    has_alpha = image.mode in {"RGBA", "LA", "PA"} or (
        image.mode == "P" and "transparency" in image.info
    )
    image = image.convert("RGBA" if has_alpha else "RGB")
    image.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
    options: dict[str, Any] = {"quality": quality, "method": 6, "exif": b"", "xmp": b""}
    if icc_profile:
        options["icc_profile"] = icc_profile
    output = BytesIO()
    image.save(output, "WEBP", **options)
    return RenderedVariant(output.getvalue(), image.width, image.height)


async def publish_image_variant_jobs(
    sessions: async_sessionmaker[AsyncSession], settings: Settings, celery: Any
) -> int:
    """Reserve due jobs and hand their IDs to Celery; the database stays authoritative."""
    if not settings.file_image_variants_enabled or not settings.storage_enabled:
        return 0
    current = utcnow()
    lease = settings.notification_publish_lease_seconds
    async with sessions() as db:
        inflight = await db.scalar(
            select(func.count())
            .select_from(FileImageVariant)
            .where(
                FileImageVariant.status.in_(DUE),
                FileImageVariant.lease_until > current,
            )
        )
        capacity = max(0, MAX_INFLIGHT - (inflight or 0))
        if not capacity:
            return 0
        rows = list(
            await db.scalars(
                select(FileImageVariant)
                .where(
                    FileImageVariant.status.in_(DUE),
                    FileImageVariant.available_at <= current,
                    or_(
                        FileImageVariant.lease_until.is_(None),
                        FileImageVariant.lease_until <= current,
                    ),
                )
                .order_by(FileImageVariant.available_at, FileImageVariant.file_id)
                .limit(capacity)
                .with_for_update(skip_locked=True)
            )
        )
        tasks = []
        for row in rows:
            row.lease_token = uuid.uuid4()
            row.lease_until = current + timedelta(seconds=lease)
            tasks.append((row.file_id, row.lease_token))
        await db.commit()
    from starlette.concurrency import run_in_threadpool

    published = 0
    for file_id, token in tasks:
        try:
            await run_in_threadpool(
                celery.send_task,
                TASK_NAME,
                args=[str(file_id), str(token)],
                queue=f"{settings.notification_namespace}.files",
                expires=lease,
            )
            published += 1
        except Exception:  # noqa: BLE001 - Broker outage: release now, retry next tick.
            async with sessions() as db:
                await db.execute(
                    update(FileImageVariant)
                    .where(
                        FileImageVariant.file_id.in_([f for f, _ in tasks[published:]]),
                        FileImageVariant.lease_token.in_(
                            [t for _, t in tasks[published:]]
                        ),
                    )
                    .values(lease_token=None, lease_until=None)
                )
                await db.commit()
            logger.warning("image_variant_publish_failed")
            break
    return published


async def _claim(
    db: AsyncSession, file_id: uuid.UUID, token: uuid.UUID, settings: Settings
) -> bool:
    row = await image_variants_repo.get_image_variant(db, file_id, lock=True)
    if row is None or row.lease_token != token or row.status not in DUE:
        await db.rollback()
        return False
    if row.attempts >= settings.file_image_variant_max_attempts:
        row.status = ImageVariantStatus.FAILED
        row.last_error_code = "ATTEMPTS_EXHAUSTED"
        row.lease_token = row.lease_until = None
        await db.commit()
        audit("image_variant_failed", file_id, error_code=row.last_error_code)
        return False
    row.status = ImageVariantStatus.PROCESSING
    row.attempts += 1
    row.lease_until = utcnow() + timedelta(seconds=PROCESSING_LEASE_SECONDS)
    await db.commit()
    return True


async def _finish(
    db: AsyncSession,
    file_id: uuid.UUID,
    token: uuid.UUID,
    status: ImageVariantStatus,
    *,
    error_code: str | None = None,
    retry: bool = False,
    **result: Any,
) -> None:
    """Record an outcome only while this task still holds the lease."""
    row = await image_variants_repo.get_image_variant(db, file_id, lock=True)
    if row is None or row.lease_token != token:
        await db.rollback()
        return
    current = utcnow()
    row.lease_token = row.lease_until = None
    row.last_error_code = error_code
    if retry:
        row.status = ImageVariantStatus.PENDING
        row.available_at = current + timedelta(
            seconds=min(MAX_RETRY_DELAY_SECONDS, 30 * 2 ** max(0, row.attempts - 1))
        )
    else:
        row.status = status
        row.completed_at = current
        for name, value in result.items():
            setattr(row, name, value)
    await db.commit()


async def process_image_variant(
    sessions: async_sessionmaker[AsyncSession],
    settings: Settings,
    storage: ObjectStorageBackend,
    file_id: uuid.UUID,
    token: uuid.UUID,
) -> None:
    async with sessions() as db:
        if not await _claim(db, file_id, token, settings):
            return
        file = await files_repo.get_file(db, file_id)
        await db.rollback()  # No transaction or lock is held during storage/CPU work.
    if (
        file is None
        or file.status != FileStatus.READY
        or file.deleted_at
        or not file.etag
        or not file.size_bytes
        or not is_variant_candidate(file)
    ):
        async with sessions() as db:
            await _finish(
                db,
                file_id,
                token,
                ImageVariantStatus.SKIPPED,
                error_code="NOT_ELIGIBLE",
            )
        return
    try:
        content = await storage.get_object_range(
            file.bucket, file.object_key, file.size_bytes, etag=file.etag
        )
        if (
            file.checksum_sha256
            and hashlib.sha256(content).hexdigest() != file.checksum_sha256
        ):
            raise ImageVariantError("INTEGRITY")
        rendered = await anyio.to_thread.run_sync(
            partial(
                render_display_variant,
                content,
                max_dimension=IMAGE_VARIANT_MAX_DIMENSION[file.purpose],
                quality=settings.file_image_variant_quality,
            )
        )
        if len(rendered.content) >= len(content) * MIN_SAVING_RATIO:
            async with sessions() as db:
                await _finish(
                    db,
                    file_id,
                    token,
                    ImageVariantStatus.SKIPPED,
                    error_code="NO_SAVING",
                )
            audit("image_variant_skipped", file_id)
            return
        key = variant_object_key(file)
        info = await storage.put_object(
            file.bucket,
            key,
            rendered.content,
            content_type=IMAGE_VARIANT_MIME_TYPE,
            metadata={"file-id": str(file.id), "variant": VARIANT_NAME},
        )
    except ImageVariantError as exc:
        async with sessions() as db:
            await _finish(
                db, file_id, token, ImageVariantStatus.FAILED, error_code=exc.code
            )
        audit("image_variant_failed", file_id, error_code=exc.code)
        return
    except (ObjectNotFound, ObjectStorageError):
        async with sessions() as db:
            await _finish(
                db,
                file_id,
                token,
                ImageVariantStatus.PENDING,
                error_code="STORAGE_UNAVAILABLE",
                retry=True,
            )
        return
    async with sessions() as db:
        await _finish(
            db,
            file_id,
            token,
            ImageVariantStatus.READY,
            object_key=key,
            mime_type=IMAGE_VARIANT_MIME_TYPE,
            width=rendered.width,
            height=rendered.height,
            size_bytes=info.size_bytes,
            etag=info.etag,
            version_id=info.version_id,
        )
    audit(
        "image_variant_ready",
        file_id,
        original_bytes=len(content),
        variant_bytes=info.size_bytes,
    )
