import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.users.models import User, UserProfile
from app.modules.volunteers.models import VolunteerConsent
from app.shared import PaginationParams, paginate_statement


async def current_consent(
    db: AsyncSession, user_id: uuid.UUID
) -> VolunteerConsent | None:
    return await db.scalar(
        select(VolunteerConsent)
        .where(VolunteerConsent.volunteer_user_id == user_id)
        .order_by(VolunteerConsent.submitted_at.desc(), VolunteerConsent.id.desc())
        .execution_options(populate_existing=True)
    )


async def consents(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    scope,
    status=None,
    organization_id=None,
    submitted_from=None,
    submitted_to=None,
    volunteer_search=None,
):
    stmt = (
        select(VolunteerConsent)
        .join(User, User.id == VolunteerConsent.volunteer_user_id)
        .where(scope, User.deleted_at.is_(None))
    )
    for column, value in [
        (VolunteerConsent.status, status),
        (VolunteerConsent.organization_id, organization_id),
    ]:
        if value is not None:
            stmt = stmt.where(column == value)
    if submitted_from:
        stmt = stmt.where(VolunteerConsent.submitted_at >= submitted_from)
    if submitted_to:
        stmt = stmt.where(VolunteerConsent.submitted_at <= submitted_to)
    if volunteer_search:
        stmt = stmt.outerjoin(UserProfile, UserProfile.user_id == User.id).where(
            or_(
                User.username.icontains(volunteer_search, autoescape=True),
                func.concat_ws(
                    " ",
                    UserProfile.first_name,
                    UserProfile.middle_name,
                    UserProfile.last_name,
                ).icontains(volunteer_search, autoescape=True),
            )
        )
    return await paginate_statement(
        db,
        stmt.order_by(VolunteerConsent.submitted_at.desc(), VolunteerConsent.id),
        pagination,
    )


async def profile_with_programme(
    db: AsyncSession, user_id: uuid.UUID
) -> UserProfile | None:
    return await db.get(
        UserProfile,
        user_id,
        options=[
            selectinload(UserProfile.qualification_record),
            selectinload(UserProfile.profile_skill_records),
        ],
        populate_existing=True,
    )
