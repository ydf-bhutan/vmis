import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User
from app.modules.volunteers.models.application import (
    VolunteerApplication as Application,
)
from app.shared import PaginationParams
from app.shared.responses import paginate_statement, status_counts


async def latest_application(
    db: AsyncSession, user_id: uuid.UUID
) -> Application | None:
    return await db.scalar(
        select(Application)
        .where(Application.user_id == user_id)
        .order_by(Application.submitted_at.desc(), Application.id.desc())
        .limit(1)
    )


def visible_applications():
    return (
        select(Application)
        .join(User, User.id == Application.user_id)
        .where(User.deleted_at.is_(None))
    )


async def application_counts(db: AsyncSession) -> dict[str, int]:
    return await status_counts(
        db,
        visible_applications(),
        Application.status,
        ("PENDING", "APPROVED", "REJECTED"),
    )


async def list_applications(
    db: AsyncSession, pagination: PaginationParams, status: str
):
    return await paginate_statement(
        db,
        visible_applications()
        .where(Application.status == status)
        .order_by(Application.submitted_at.desc(), Application.id.desc()),
        pagination,
    )
