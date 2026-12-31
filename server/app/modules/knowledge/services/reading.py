"""Build the responses the Knowledge Base page shows."""

import uuid
from collections.abc import Sequence

from fastapi import HTTPException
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
    ArticleSource,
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
    names, files = await _names_and_files(db, latest.values())
    roles = await repo.role_names(
        db, {item.role_id for row in rows for item in row.roles}
    )
    return [_summary(row, latest[row.id], names, files, roles) for row in rows]


async def read(db: AsyncSession, document_id: uuid.UUID) -> DocumentRead:
    row = await retrieve(db, document_id)
    versions = await repo.versions(db, row.id)
    names, files = await _names_and_files(db, versions, row.created_by_user_id)
    roles = await repo.role_names(db, {item.role_id for item in row.roles})
    summary = _summary(row, versions[0], names, files, roles)
    return DocumentRead(
        **summary.model_dump(),
        created_by_name=names.get(row.created_by_user_id)
        if row.created_by_user_id
        else None,
        created_at=row.created_at,
        versions=[_version(item, names, files) for item in versions],
    )


async def article(
    db: AsyncSession, document_id: uuid.UUID, version_id: uuid.UUID
) -> ArticleSource:
    row = await retrieve(db, document_id)
    version = await repo.version(db, row.id, version_id)
    if version is None or version.source_text is None:
        raise HTTPException(404, "Article text not found")
    return ArticleSource(version_id=version.id, content=version.source_text)


async def _names_and_files(
    db: AsyncSession, versions, *users: uuid.UUID | None
) -> tuple[dict[uuid.UUID, str], dict[uuid.UUID, File]]:
    items = list(versions)
    names = await repo.user_names(
        db, [*users, *(item.created_by_user_id for item in items)]
    )
    return names, await repo.files(db, [item.file_id for item in items])


def _version(
    item: KnowledgeVersion, names: dict[uuid.UUID, str], files: dict[uuid.UUID, File]
) -> VersionRead:
    file = files.get(item.file_id) if item.file_id else None
    return VersionRead(
        id=item.id,
        number=item.number,
        status=VersionStatus(item.status),
        error_code=item.error_code,
        warnings=[Warning.model_validate(value) for value in item.warnings],
        page_count=item.page_count,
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
    files: dict[uuid.UUID, File],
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
        latest_version=_version(latest, names, files),
        updated_at=row.updated_at,
    )
