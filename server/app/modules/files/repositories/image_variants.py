import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.constants import ImageVariantStatus
from app.modules.files.models import FileImageVariant


async def enqueue_image_variant(db: AsyncSession, file_id: uuid.UUID) -> None:
    """Idempotent: re-promoting a file never resets an existing job or result."""
    await db.execute(
        insert(FileImageVariant)
        .values(file_id=file_id)
        .on_conflict_do_nothing(index_elements=[FileImageVariant.file_id])
    )


async def get_image_variant(
    db: AsyncSession, file_id: uuid.UUID, *, lock: bool = False
) -> FileImageVariant | None:
    stmt = (
        select(FileImageVariant)
        .where(FileImageVariant.file_id == file_id)
        .execution_options(populate_existing=True)
    )
    return await db.scalar(stmt.with_for_update() if lock else stmt)


async def get_ready_image_variant(
    db: AsyncSession, file_id: uuid.UUID
) -> FileImageVariant | None:
    return await db.scalar(
        select(FileImageVariant).where(
            FileImageVariant.file_id == file_id,
            FileImageVariant.status == ImageVariantStatus.READY,
        )
    )
