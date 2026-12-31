"""Who hears about a programme report at each stage."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.services.scope import live_assignment, role_exists
from app.modules.permissions.repositories import permission_users
from app.modules.reports.models import ProgrammeReport
from app.modules.users.models import User, UserStatus


def _active_users():
    return select(User.id).where(
        User.status == UserStatus.ACTIVE, User.deleted_at.is_(None)
    )


async def administrators(
    db: AsyncSession, *, exclude: uuid.UUID | None = None
) -> list[uuid.UUID]:
    """Everyone who can open the administrator inbox, as `visibility` decides."""
    statement = _active_users().where(
        User.id.in_(permission_users("reports.receive_all")),
        role_exists(User.id, "ADMIN"),
    )
    if exclude is not None:
        statement = statement.where(User.id != exclude)
    return list(await db.scalars(statement.order_by(User.id)))


async def forwarders(
    db: AsyncSession, report: ProgrammeReport
) -> tuple[list[uuid.UUID], bool]:
    """Who can forward it, and whether they are admins because nobody can."""
    coordinators = list(
        await db.scalars(
            _active_users()
            .where(
                User.id != report.submitted_by_user_id,
                User.id.in_(
                    select(ACA.user_id).where(
                        ACA.administrative_area_id == report.dzongkhag_id,
                        live_assignment(ACA),
                    )
                ),
                role_exists(User.id, "DZONGKHAG_COORDINATOR"),
                User.id.in_(permission_users("reports.forward")),
            )
            .order_by(User.id)
        )
    )
    if coordinators:
        return coordinators, False
    return await administrators(db), True
