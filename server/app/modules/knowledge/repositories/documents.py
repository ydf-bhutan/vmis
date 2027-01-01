import uuid
from collections.abc import Iterable, Sequence

from sqlalchemy import ColumnElement, Select, and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.files.models import File
from app.modules.knowledge.constants import (
    Category,
    DocumentStatus,
    Kind,
    ListFilter,
    ListStatus,
    VersionStatus,
)
from app.modules.knowledge.models import (
    KnowledgeDocument,
    KnowledgeSection,
    KnowledgeVersion,
)
from app.modules.knowledge.readers.editable import StoredText
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import audience_role_available
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import display_name
from app.shared import PaginationMeta, PaginationParams, paginate_statement
from app.shared.dates import business_today

Latest = aliased(KnowledgeVersion)
LATEST_ID = (
    select(Latest.id)
    .where(Latest.document_id == KnowledgeDocument.id)
    .order_by(Latest.number.desc())
    .limit(1)
    .correlate(KnowledgeDocument)
    .scalar_subquery()
)
LIST_STATUS = case(
    (KnowledgeDocument.status == DocumentStatus.ARCHIVED, ListStatus.ARCHIVED.value),
    (KnowledgeDocument.status == DocumentStatus.PUBLISHED, ListStatus.PUBLISHED.value),
    (
        KnowledgeVersion.status == VersionStatus.PROCESSING,
        ListStatus.PROCESSING.value,
    ),
    (
        KnowledgeVersion.status == VersionStatus.FAILED,
        ListStatus.NEEDS_ATTENTION.value,
    ),
    else_=ListStatus.READY_TO_REVIEW.value,
)
SORTS = {
    "title": func.lower(KnowledgeDocument.title),
    "updated_at": KnowledgeDocument.updated_at,
    "review_date": KnowledgeDocument.review_date,
}


def list_status(document: KnowledgeDocument, latest: KnowledgeVersion) -> ListStatus:
    """The same rule as LIST_STATUS, for a loaded document."""
    if document.status != DocumentStatus.DRAFT:
        return ListStatus(document.status)
    return {
        VersionStatus.PROCESSING: ListStatus.PROCESSING,
        VersionStatus.FAILED: ListStatus.NEEDS_ATTENTION,
        VersionStatus.READY: ListStatus.READY_TO_REVIEW,
    }[VersionStatus(latest.status)]


# The numbers above the list, what needs action first.
COUNTED = (
    ListFilter.NEEDS_ATTENTION,
    ListFilter.READY_TO_REVIEW,
    ListFilter.REVIEW_DUE,
    ListFilter.PUBLISHED,
)


def _listed() -> Select[tuple[KnowledgeDocument]]:
    return (
        select(KnowledgeDocument)
        .join(KnowledgeVersion, KnowledgeVersion.id == LATEST_ID)
        .where(KnowledgeDocument.deleted_at.is_(None))
    )


def _matches(wanted: ListFilter) -> ColumnElement[bool]:
    """A published document also matches what waits in its newer version."""
    if wanted == ListFilter.REVIEW_DUE:
        return and_(
            KnowledgeDocument.status != DocumentStatus.ARCHIVED,
            KnowledgeDocument.review_date <= business_today(),
        )
    waiting = {
        ListFilter.NEEDS_ATTENTION: VersionStatus.FAILED,
        ListFilter.READY_TO_REVIEW: VersionStatus.READY,
    }.get(wanted)
    status = LIST_STATUS == wanted.value
    if waiting is None:
        return status
    return or_(
        status,
        and_(
            KnowledgeDocument.status == DocumentStatus.PUBLISHED,
            KnowledgeVersion.status == waiting,
            KnowledgeVersion.id.is_distinct_from(
                KnowledgeDocument.published_version_id
            ),
        ),
    )


async def document_counts(db: AsyncSession) -> dict[str, int]:
    row = (
        await db.execute(
            _listed().with_only_columns(
                *(
                    func.count().filter(_matches(wanted)).label(wanted.value)
                    for wanted in COUNTED
                ),
                maintain_column_froms=True,
            )
        )
    ).one()
    return dict(row._mapping)


async def get(
    db: AsyncSession, document_id: uuid.UUID, *, lock: bool = False
) -> KnowledgeDocument | None:
    statement = (
        select(KnowledgeDocument)
        .where(
            KnowledgeDocument.id == document_id, KnowledgeDocument.deleted_at.is_(None)
        )
        .execution_options(populate_existing=True)
    )
    return await db.scalar(statement.with_for_update() if lock else statement)


async def list_documents(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    status: ListFilter | None,
    category: Category | None,
    kind: Kind | None,
    sort_by: str,
    descending: bool,
) -> tuple[list[KnowledgeDocument], PaginationMeta]:
    statement = _listed()
    if search and search.strip():
        escaped = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        statement = statement.where(
            KnowledgeDocument.title.ilike(f"%{escaped}%", escape="\\")
        )
    if status:
        statement = statement.where(_matches(status))
    if category:
        statement = statement.where(KnowledgeDocument.category == category)
    if kind:
        statement = statement.where(KnowledgeDocument.kind == kind)
    order = SORTS[sort_by]
    return await paginate_statement(
        db,
        statement.order_by(
            (order.desc() if descending else order.asc()).nulls_last(),
            KnowledgeDocument.id,
        ),
        pagination,
    )


async def latest_versions(
    db: AsyncSession, document_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, KnowledgeVersion]:
    rows = await db.scalars(
        select(KnowledgeVersion)
        .where(KnowledgeVersion.document_id.in_(list(document_ids)))
        .distinct(KnowledgeVersion.document_id)
        .order_by(KnowledgeVersion.document_id, KnowledgeVersion.number.desc())
        .execution_options(populate_existing=True)
    )
    return {row.document_id: row for row in rows}


async def versions(db: AsyncSession, document_id: uuid.UUID) -> list[KnowledgeVersion]:
    return list(
        await db.scalars(
            select(KnowledgeVersion)
            .where(KnowledgeVersion.document_id == document_id)
            .order_by(KnowledgeVersion.number.desc())
            .execution_options(populate_existing=True)
        )
    )


async def version(
    db: AsyncSession, document_id: uuid.UUID, version_id: uuid.UUID
) -> KnowledgeVersion | None:
    return await db.scalar(
        select(KnowledgeVersion)
        .where(
            KnowledgeVersion.id == version_id,
            KnowledgeVersion.document_id == document_id,
        )
        .execution_options(populate_existing=True)
    )


async def originals(
    db: AsyncSession, rows: Iterable[KnowledgeVersion]
) -> dict[uuid.UUID, KnowledgeVersion]:
    """The versions whose files the corrected ones among these came from."""
    items = {row.id: row for row in rows}
    ids = {row.original_version_id for row in items.values() if row.original_version_id}
    missing = ids - items.keys()
    if missing:
        found = await db.scalars(
            select(KnowledgeVersion).where(KnowledgeVersion.id.in_(missing))
        )
        items.update({row.id: row for row in found})
    return {item: items[item] for item in ids}


async def same_content(
    db: AsyncSession, checksum: str, *, exclude: uuid.UUID | None
) -> KnowledgeDocument | None:
    """Another document whose newest version has exactly the same source."""
    statement = (
        select(KnowledgeDocument)
        .join(KnowledgeVersion, KnowledgeVersion.id == LATEST_ID)
        .where(
            KnowledgeDocument.deleted_at.is_(None),
            KnowledgeVersion.checksum_sha256 == checksum,
        )
        .order_by(KnowledgeDocument.created_at)
        .limit(1)
    )
    if exclude:
        statement = statement.where(KnowledgeDocument.id != exclude)
    return await db.scalar(statement)


async def sections(
    db: AsyncSession, version_id: uuid.UUID, pagination: PaginationParams
) -> tuple[list[KnowledgeSection], PaginationMeta]:
    return await paginate_statement(
        db,
        select(KnowledgeSection)
        .where(KnowledgeSection.version_id == version_id)
        .order_by(KnowledgeSection.position),
        pagination,
    )


async def stored_text(db: AsyncSession, version_id: uuid.UUID) -> list[StoredText]:
    rows = await db.execute(
        select(
            KnowledgeSection.headings,
            KnowledgeSection.content,
            KnowledgeSection.page_start,
            KnowledgeSection.page_end,
        )
        .where(KnowledgeSection.version_id == version_id)
        .order_by(KnowledgeSection.position)
    )
    return [StoredText(*row) for row in rows]


async def text_length(db: AsyncSession, version_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.sum(func.length(KnowledgeSection.content))).where(
                KnowledgeSection.version_id == version_id
            )
        )
        or 0
    )


async def user_names(
    db: AsyncSession, user_ids: Iterable[uuid.UUID | None]
) -> dict[uuid.UUID, str]:
    ids = {item for item in user_ids if item}
    if not ids:
        return {}
    rows = await db.execute(
        select(User.id, display_name().label("name"))
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(User.id.in_(ids))
    )
    return {row.id: row.name for row in rows}


async def files(
    db: AsyncSession, file_ids: Iterable[uuid.UUID | None]
) -> dict[uuid.UUID, File]:
    ids = {item for item in file_ids if item}
    if not ids:
        return {}
    return {
        row.id: row for row in await db.scalars(select(File).where(File.id.in_(ids)))
    }


async def role_names(
    db: AsyncSession, role_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, str]:
    ids = set(role_ids)
    if not ids:
        return {}
    rows = await db.execute(select(Role.id, Role.name).where(Role.id.in_(ids)))
    return {row.id: row.name for row in rows}


async def audience_roles(db: AsyncSession) -> Sequence[Role]:
    return (
        await db.scalars(
            select(Role).where(audience_role_available()).order_by(Role.name).limit(20)
        )
    ).all()
