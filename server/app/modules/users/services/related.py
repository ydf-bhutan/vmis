"""Names and document details that staff need beside a record they may open.

Reviewers see who applied, decided or acted without permission to open accounts or
files. Only a display name, or a document's name, type and size, is returned.
"""

import uuid
from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.models import File
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import display_name
from app.shared.workflow_schemas import DocumentSummary, RelatedRead

IMAGES = {"avatar_file_id", "logo_file_id"}


def _ids(row, suffix: str) -> Iterable[uuid.UUID]:
    for name in type(row).model_fields:
        if name.endswith(suffix) and name not in IMAGES and getattr(row, name):
            yield getattr(row, name)


async def with_related[Record: RelatedRead](
    db: AsyncSession, schema: type[Record], rows: Sequence[object]
) -> list[Record]:
    """Use only on staff reads that already checked access to these records."""
    records = [schema.model_validate(row) for row in rows]
    people = {
        identifier
        for record in records
        for item in (record, *getattr(record, "actions", []))
        for identifier in _ids(item, "_user_id")
    }
    documents = {
        identifier for record in records for identifier in _ids(record, "_file_id")
    }
    names: dict[uuid.UUID, str] = {}
    files: dict[uuid.UUID, DocumentSummary] = {}
    if people:
        found = await db.execute(
            select(User.id, display_name())
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id.in_(people), User.deleted_at.is_(None))
        )
        names = {identifier: name for identifier, name in found}
    if documents:
        stored = await db.scalars(
            select(File).where(File.id.in_(documents), File.deleted_at.is_(None))
        )
        files = {file.id: DocumentSummary.model_validate(file) for file in stored}
    return [
        record.model_copy(
            update={
                "people": {
                    key: names[key]
                    for item in (record, *getattr(record, "actions", []))
                    for key in _ids(item, "_user_id")
                    if key in names
                },
                "documents": {
                    key: files[key] for key in _ids(record, "_file_id") if key in files
                },
            }
        )
        for record in records
    ]
