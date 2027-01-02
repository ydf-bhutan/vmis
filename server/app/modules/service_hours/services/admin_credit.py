"""Whether an administrator's own service counts toward hours and badges.

Attendance credit is always recorded, because event certificates depend on it.
This rule decides what counts, so changing the setting never rewrites a record.
"""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.events.models import EventSettings
from app.modules.roles.models import Role, UserRole


def counts_toward_hours(user_id: Any, served_at: Any) -> ColumnElement[bool]:
    """Everything counts except service given while an administrator.

    An account has one role, so the date it was assigned separates earlier
    volunteer service from work done as an administrator. Written as a single
    NOT EXISTS so that PostgreSQL can plan it as an anti-join against the few
    administrators, and read the setting and the role once per query.
    """
    assignment, role, settings = (
        aliased(UserRole),
        aliased(Role),
        aliased(EventSettings),
    )
    admin_role = (
        select(role.id)
        .where(role.code == "ADMIN", role.is_active.is_(True))
        .correlate_except(role)
        .scalar_subquery()
    )
    setting_on = (
        select(settings.id)
        .where(settings.id == 1, settings.admins_earn_service_hours.is_(True))
        .correlate_except(settings)
        .exists()
    )
    return ~(
        select(assignment.user_id)
        .where(
            assignment.user_id == user_id,
            assignment.role_id == admin_role,
            assignment.assigned_at <= served_at,
            assignment.expires_at.is_(None) | (assignment.expires_at > func.now()),
            ~setting_on,
        )
        .correlate_except(assignment)
        .exists()
    )


# The same rule for raw report SQL that has service_hour_records as ``sh`` and
# events as ``e``.
COUNTED_HOURS_SQL = """NOT EXISTS (
  SELECT 1 FROM user_roles admin_assignment
  WHERE admin_assignment.user_id=sh.volunteer_user_id
    AND admin_assignment.role_id=(SELECT id FROM roles WHERE code='ADMIN' AND is_active)
    AND admin_assignment.assigned_at<=e.start_at
    AND (admin_assignment.expires_at IS NULL OR admin_assignment.expires_at>now())
    AND NOT EXISTS (
      SELECT 1 FROM event_settings WHERE id=1 AND admins_earn_service_hours
    )
)"""


async def earns_hours(db: AsyncSession, user_id: uuid.UUID) -> bool:
    """Whether service this person gives now counts."""
    return bool(await db.scalar(select(counts_toward_hours(user_id, func.now()))))
