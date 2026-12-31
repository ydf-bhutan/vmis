import uuid
from typing import Literal

from sqlalchemy import asc, desc, exists, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only, raiseload, selectinload, with_expression

from app.modules.resource_categories.models import ResourceCategory
from app.modules.resources.models import Resource, ResourceAttachment, ResourceRole
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import audience_role_available
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def resource_choices(
    db: AsyncSession,
) -> tuple[list[ResourceCategory], list[Role]]:
    categories = list(
        (
            await db.scalars(
                select(ResourceCategory)
                .where(ResourceCategory.is_active.is_(True))
                .order_by(ResourceCategory.name)
                .limit(500)
            )
        ).all()
    )
    roles = list(
        (
            await db.scalars(
                select(Role)
                .where(
                    audience_role_available(),
                )
                .order_by(Role.name)
                .limit(20)
            )
        ).all()
    )
    return categories, roles


async def list_visible_categories(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    manage: bool,
    role_ids: set[uuid.UUID],
    search: str | None = None,
    public_only: bool = False,
) -> tuple[list[ResourceCategory], PaginationMeta]:
    statement = (
        select(ResourceCategory)
        .join(Resource, Resource.resource_category_id == ResourceCategory.id)
        .where(ResourceCategory.is_active.is_(True), Resource.deleted_at.is_(None))
    )
    if public_only:
        statement = statement.where(*public_visibility())
    elif not manage:
        role_match = (
            exists().where(
                ResourceRole.resource_id == Resource.id,
                ResourceRole.role_id.in_(role_ids),
            )
            if role_ids
            else false()
        )
        statement = statement.where(
            Resource.status == "ACTIVE",
            or_(Resource.access_all.is_(True), role_match),
        )
    if search:
        escaped = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        statement = statement.where(
            ResourceCategory.name.ilike(f"%{escaped}%", escape="\\")
        )
    return await paginate_statement(
        db,
        statement.distinct().order_by(ResourceCategory.name, ResourceCategory.id),
        pagination,
    )


def eager(statement, *, public_only: bool = False, summary_only: bool = False):
    if public_only:
        if summary_only:
            return statement.options(
                load_only(
                    Resource.id,
                    Resource.name,
                    Resource.resource_category_id,
                    Resource.resource_date,
                    Resource.youtube_video_id,
                    Resource.learning_platform_url,
                ),
                selectinload(Resource.category),
                raiseload(Resource.roles),
                raiseload(Resource.attachments),
                with_expression(
                    Resource.public_attachment_count,
                    select(func.count(ResourceAttachment.id))
                    .where(ResourceAttachment.resource_id == Resource.id)
                    .correlate(Resource)
                    .scalar_subquery(),
                ),
            )
        return statement.options(
            selectinload(Resource.category),
            selectinload(Resource.attachments),
            raiseload(Resource.roles),
        )
    return statement.options(
        selectinload(Resource.roles), selectinload(Resource.attachments)
    )


def public_visibility():
    return (
        Resource.deleted_at.is_(None),
        Resource.status == "ACTIVE",
        Resource.is_public.is_(True),
        Resource.access_all.is_(True),
    )


async def get_public(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    statement = eager(
        select(Resource).where(Resource.id == identifier, *public_visibility()),
        public_only=True,
    )
    if lock:
        statement = statement.with_for_update()
    return await db.scalar(statement.execution_options(populate_existing=True))


async def get(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    statement = eager(
        select(Resource).where(Resource.id == identifier, Resource.deleted_at.is_(None))
    )
    if lock:
        statement = statement.with_for_update()
    return await db.scalar(statement.execution_options(populate_existing=True))


async def list_rows(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    manage: bool,
    role_ids: set[uuid.UUID],
    search: str | None,
    status: str | None,
    category_id: uuid.UUID | None,
    sort_by: Literal["name", "resource_date", "created_at"],
    sort_order: Literal["asc", "desc"],
    material_type: Literal["DOCUMENTS", "VIDEOS", "PLATFORMS", "ANY"] | None = None,
    public_only: bool = False,
) -> tuple[list[Resource], PaginationMeta]:
    statement = eager(
        select(Resource).join(ResourceCategory).where(Resource.deleted_at.is_(None)),
        public_only=public_only,
        summary_only=public_only,
    )
    if public_only:
        statement = statement.where(*public_visibility())
    elif manage:
        if status:
            statement = statement.where(Resource.status == status)
    else:
        role_match = (
            exists().where(
                ResourceRole.resource_id == Resource.id,
                ResourceRole.role_id.in_(role_ids),
            )
            if role_ids
            else false()
        )
        statement = statement.where(
            Resource.status == "ACTIVE", or_(Resource.access_all.is_(True), role_match)
        )
    if category_id:
        statement = statement.where(Resource.resource_category_id == category_id)
    if material_type == "DOCUMENTS":
        statement = statement.where(
            exists().where(ResourceAttachment.resource_id == Resource.id)
        )
    elif material_type == "VIDEOS":
        statement = statement.where(Resource.youtube_video_id.is_not(None))
    elif material_type == "PLATFORMS":
        statement = statement.where(Resource.learning_platform_url.is_not(None))
    elif material_type == "ANY":
        statement = statement.where(
            or_(
                exists().where(ResourceAttachment.resource_id == Resource.id),
                Resource.youtube_video_id.is_not(None),
            )
        )
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                Resource.name.ilike(pattern, escape="\\"),
                ResourceCategory.name.ilike(pattern, escape="\\"),
            )
        )
    direction = asc if sort_order == "asc" else desc
    sort_column = {
        "name": func.lower(Resource.name),
        "resource_date": Resource.resource_date,
        "created_at": Resource.created_at,
    }[sort_by]
    statement = statement.order_by(direction(sort_column), desc(Resource.id))
    return await paginate_statement(db, statement, pagination)
