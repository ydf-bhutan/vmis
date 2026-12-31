"""Who should review a submitted event report at its current stage."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import distinct, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models.area_assignment import (
    AdministrativeAreaCoordinatorAssignment as Assignment,
)
from app.modules.coordinators.repositories.eligibility import (
    assignment_in_term,
    effective_role_code,
)
from app.modules.events.models import EventReport
from app.modules.permissions.catalog import permission_groups_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserStatus


async def report_reviewers(
    db: AsyncSession, report: EventReport
) -> tuple[list[uuid.UUID], bool]:
    """The reviewers, and whether they are admins standing in for a missing one."""
    now = datetime.now(UTC)
    district = report.workflow_stage == "DZONGKHAG_REVIEW"

    def reviewers(role: str):
        return (
            select(distinct(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                Role.is_active.is_(True),
                Role.code == role,
                Permission.is_active.is_(True),
                Permission.code.in_(permission_groups_for("reports.read")),
                UserRole.expires_at.is_(None) | (UserRole.expires_at > now),
                # Nobody reviews their own report.
                User.id != report.submitted_by_user_id,
            )
        )

    if not district:
        return list(await db.scalars(reviewers("ADMIN"))), False
    role = "DZONGKHAG_COORDINATOR"
    coordinators = list(
        await db.scalars(
            reviewers(role)
            .join(Assignment, Assignment.user_id == User.id)
            .where(
                assignment_in_term(Assignment, now),
                effective_role_code(Role.code, User.id, now, correlate=(User, Role))
                == role,
                Assignment.administrative_area_id.in_(
                    text(
                        "SELECT dzongkhag_id FROM event_reporting_dzongkhags WHERE event_id = :event_id"
                    ).bindparams(event_id=report.event_id)
                ),
            )
        )
    )
    if coordinators:
        return coordinators, False
    # Only a coordinator can review at this stage, and an admin can assign one.
    return list(await db.scalars(reviewers("ADMIN"))), True
