"""Build the responses the Knowledge Base page shows."""

import uuid
from collections.abc import Sequence
from typing import NamedTuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.models import File
from app.modules.files.services.files import FileService
from app.modules.knowledge.constants import (
    CATEGORY_NAMES,
    FILE_PURPOSE,
    Category,
    Kind,
    VersionStatus,
)
from app.modules.knowledge.models import KnowledgeDocument, KnowledgeVersion
from app.modules.knowledge.repositories import documents as repo
from app.modules.knowledge.schemas.document import (
    Choice,
    DocumentRead,
    DocumentSummary,
    KnowledgeOptions,
    RoleRead,
    UploadLimits,
    VersionRead,
    Warning,
)
from app.modules.knowledge.services.common import retrieve


class Source(NamedTuple):
    """The file a version was read or corrected from."""

    file: File | None
    page_count: int | None


Sources = dict[uuid.UUID, Source]


async def options(files: FileService) -> KnowledgeOptions:
    policy = files.policies.get(FILE_PURPOSE)
    return KnowledgeOptions(
        categories=[
            Choice(value=item.value, label=CATEGORY_NAMES[item]) for item in Category
        ],
        roles=[
            RoleRead(id=role.id, name=role.name)
            for role in await repo.audience_roles(files.db)
        ],
        upload=UploadLimits(
            purpose=policy.purpose,
            max_size_bytes=policy.max_size_bytes,
            mime_types=sorted(policy.allowed_mime_types),
        ),
    )


async def summaries(
    db: AsyncSession, rows: Sequence[KnowledgeDocument]
) -> list[DocumentSummary]:
    latest = await repo.latest_versions(db, [row.id for row in rows])
    names, sources = await _names_and_sources(db, latest.values())
    roles = await repo.role_names(
        db, {item.role_id for row in rows for item in row.roles}
    )
    return [_summary(row, latest[row.id], names, sources, roles) for row in rows]


async def read(db: AsyncSession, document_id: uuid.UUID) -> DocumentRead:
    row = await retrieve(db, document_id)
    versions = await repo.versions(db, row.id)
    names, sources = await _names_and_sources(db, versions, row.created_by_user_id)
    roles = await repo.role_names(db, {item.role_id for item in row.roles})
    summary = _summary(row, versions[0], names, sources, roles)
    return DocumentRead(
        **summary.model_dump(),
        created_by_name=names.get(row.created_by_user_id)
        if row.created_by_user_id
        else None,
        created_at=row.created_at,
        versions=[_version(item, names, sources) for item in versions],
    )


async def _names_and_sources(
    db: AsyncSession, versions, *users: uuid.UUID | None
) -> tuple[dict[uuid.UUID, str], Sources]:
    items = list(versions)
    names = await repo.user_names(
        db, [*users, *(item.created_by_user_id for item in items)]
    )
    originals = await repo.originals(db, items)
    holders = {
        item.id: originals[item.original_version_id]
        if item.original_version_id
        else item
        for item in items
    }
    files = await repo.files(db, [holder.file_id for holder in holders.values()])
    return names, {
        version_id: Source(
            files.get(holder.file_id) if holder.file_id else None, holder.page_count
        )
        for version_id, holder in holders.items()
    }


def _version(
    item: KnowledgeVersion, names: dict[uuid.UUID, str], sources: Sources
) -> VersionRead:
    file, page_count = sources[item.id]
    return VersionRead(
        id=item.id,
        number=item.number,
        status=VersionStatus(item.status),
        error_code=item.error_code,
        warnings=[Warning.model_validate(value) for value in item.warnings],
        corrected=item.original_version_id is not None,
        page_count=page_count,
        file_name=file.original_filename if file else None,
        file_size=file.size_bytes if file else None,
        created_by_name=names.get(item.created_by_user_id)
        if item.created_by_user_id
        else None,
        created_at=item.created_at,
        processed_at=item.processed_at,
    )


def _summary(
    row: KnowledgeDocument,
    latest: KnowledgeVersion,
    names: dict[uuid.UUID, str],
    sources: Sources,
    roles: dict[uuid.UUID, str],
) -> DocumentSummary:
    return DocumentSummary(
        id=row.id,
        title=row.title,
        category=Category(row.category),
        kind=Kind(row.kind),
        status=repo.list_status(row, latest),
        access_all=row.access_all,
        roles=sorted(
            (
                RoleRead(id=item.role_id, name=roles[item.role_id])
                for item in row.roles
                if item.role_id in roles
            ),
            key=lambda role: role.name,
        ),
        review_date=row.review_date,
        published_version_id=row.published_version_id,
        published_at=row.published_at,
        latest_version=_version(latest, names, sources),
        updated_at=row.updated_at,
    )
