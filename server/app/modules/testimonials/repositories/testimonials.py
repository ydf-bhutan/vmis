import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import and_, asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import raiseload, selectinload

from app.modules.roles.models import UserRole
from app.modules.testimonials.models import Testimonial
from app.modules.testimonials.models.testimonial import TestimonialStatusEvent
from app.modules.users.models import User
from app.modules.users.models.enums import UserStatus
from app.modules.users.models.user_profile import UserProfile
from app.shared import (
    PaginationMeta,
    PaginationParams,
    paginate_statement,
    status_counts,
)

# Staff-added stories have no account; a submitted story counts only while its
# author's account is live.
LIVE_AUTHOR = or_(Testimonial.submitter_user_id.is_(None), User.deleted_at.is_(None))


async def list_public(
    db: AsyncSession, pagination: PaginationParams
) -> tuple[list[Testimonial], PaginationMeta]:
    # published_at retains the first publication; a new publication decision
    # must bring a republished story back onto the landing page's first page.
    statement = (
        select(Testimonial)
        .outerjoin(User, User.id == Testimonial.submitter_user_id)
        .where(
            Testimonial.status == "PUBLISHED",
            Testimonial.deleted_at.is_(None),
            Testimonial.published_at.is_not(None),
            or_(
                Testimonial.submitter_user_id.is_(None),
                and_(
                    User.deleted_at.is_(None),
                    User.status == UserStatus.ACTIVE,
                ),
            ),
        )
        .options(
            raiseload(Testimonial.status_events),
            raiseload(Testimonial.status_changed_by),
            raiseload(Testimonial.created_by),
            selectinload(Testimonial.submitter).selectinload(User.profile),
            selectinload(Testimonial.submitter)
            .selectinload(User.roles)
            .selectinload(UserRole.role),
        )
        .order_by(
            desc(
                func.coalesce(Testimonial.status_changed_at, Testimonial.published_at)
            ),
            desc(Testimonial.id),
        )
    )
    return await paginate_statement(db, statement, pagination)


def eager(statement):
    return statement.options(
        selectinload(Testimonial.submitter).selectinload(User.profile),
        selectinload(Testimonial.submitter)
        .selectinload(User.roles)
        .selectinload(UserRole.role),
        selectinload(Testimonial.status_changed_by).selectinload(User.profile),
        selectinload(Testimonial.created_by).selectinload(User.profile),
        selectinload(Testimonial.status_events)
        .selectinload(TestimonialStatusEvent.actor)
        .selectinload(User.profile),
    )


async def load_submitters(db: AsyncSession, rows: list[Testimonial]) -> None:
    submitter_ids = {row.submitter_user_id for row in rows if row.submitter_user_id}
    if not submitter_ids:
        return
    result = await db.scalars(
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.roles).selectinload(UserRole.role),
        )
        .where(User.id.in_(submitter_ids))
        .execution_options(populate_existing=True)
    )
    result.all()


async def get(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    statement = eager(
        select(Testimonial)
        .outerjoin(User, User.id == Testimonial.submitter_user_id)
        .where(Testimonial.id == identifier, LIVE_AUTHOR)
    )
    if lock:
        statement = statement.with_for_update(of=Testimonial)
    row = await db.scalar(statement.execution_options(populate_existing=True))
    if row is not None:
        await load_submitters(db, [row])
    return row


def literal_pattern(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def apply_filters(
    statement,
    *,
    search: str | None,
    status: str | None,
):
    if status:
        statement = statement.where(Testimonial.status == status)
    if search:
        pattern = literal_pattern(search)
        statement = statement.where(
            or_(
                Testimonial.title.ilike(pattern, escape="\\"),
                Testimonial.experience_description.ilike(pattern, escape="\\"),
                Testimonial.lessons_learned.ilike(pattern, escape="\\"),
                Testimonial.author_name.ilike(pattern, escape="\\"),
                Testimonial.author_role.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
                User.username.ilike(pattern, escape="\\"),
                UserProfile.full_name.ilike(pattern, escape="\\"),
                UserProfile.first_name.ilike(pattern, escape="\\"),
                UserProfile.last_name.ilike(pattern, escape="\\"),
                func.concat_ws(
                    " ",
                    func.nullif(func.trim(UserProfile.first_name), ""),
                    func.nullif(func.trim(UserProfile.last_name), ""),
                ).ilike(pattern, escape="\\"),
            )
        )
    return statement


async def list_own(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    submitter_user_id: uuid.UUID,
    search: str | None,
    status: str | None,
) -> tuple[list[Testimonial], PaginationMeta]:
    statement = (
        eager(select(Testimonial))
        .join(User, User.id == Testimonial.submitter_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(
            Testimonial.submitter_user_id == submitter_user_id,
            Testimonial.deleted_at.is_(None),
        )
    )
    statement = apply_filters(statement, search=search, status=status)
    statement = statement.order_by(desc(Testimonial.created_at), desc(Testimonial.id))
    rows, meta = await paginate_statement(db, statement, pagination)
    await load_submitters(db, rows)
    return rows, meta


def _admin_testimonials():
    return (
        select(Testimonial)
        .outerjoin(User, User.id == Testimonial.submitter_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(LIVE_AUTHOR)
    )


async def admin_counts(db: AsyncSession) -> dict[str, int]:
    return await status_counts(
        db,
        _admin_testimonials(),
        Testimonial.status,
        ("PENDING", "PUBLISHED", "UNPUBLISHED", "REJECTED"),
    )


async def list_admin(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    status: str | None,
    user_type: str | None,
    sort_order: Literal["asc", "desc"],
    submitted_from: datetime | None,
    submitted_to: datetime | None,
) -> tuple[list[Testimonial], PaginationMeta]:
    statement = eager(_admin_testimonials())
    statement = apply_filters(statement, search=search, status=status)
    if submitted_from:
        statement = statement.where(Testimonial.created_at >= submitted_from)
    if submitted_to:
        statement = statement.where(Testimonial.created_at <= submitted_to)
    if user_type == "ADDED":
        statement = statement.where(Testimonial.submitter_user_id.is_(None))
    elif user_type == "VOLUNTEER":
        statement = statement.where(User.volunteer_enrolled_at.is_not(None))
    elif user_type:
        from datetime import UTC

        from app.modules.roles.models import Role

        stamp = datetime.now(UTC)
        statement = statement.join(
            UserRole, UserRole.user_id == Testimonial.submitter_user_id
        ).join(Role, Role.id == UserRole.role_id)
        statement = statement.where(
            Role.code == user_type,
            Role.is_active.is_(True),
            (UserRole.expires_at.is_(None)) | (UserRole.expires_at > stamp),
        )
    direction = asc if sort_order == "asc" else desc
    statement = statement.order_by(
        direction(Testimonial.created_at), desc(Testimonial.id)
    )
    rows, meta = await paginate_statement(db, statement, pagination)
    await load_submitters(db, rows)
    return rows, meta
