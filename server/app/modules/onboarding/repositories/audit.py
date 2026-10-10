"""Read-only audit queries; retained accounts remain available for identification."""

import uuid

from sqlalchemy import String, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.onboarding.models import AuditLog
from app.modules.users.models import User, UserProfile
from app.shared import PaginationParams, paginate_statement


async def list_logs(
    db: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    action: str | None,
):
    actor, target = aliased(User), aliased(User)
    actor_profile, target_profile = aliased(UserProfile), aliased(UserProfile)
    statement = (
        select(AuditLog)
        .outerjoin(actor, actor.id == AuditLog.actor_user_id)
        .outerjoin(actor_profile, actor_profile.user_id == actor.id)
        .outerjoin(
            target,
            and_(AuditLog.entity_type == "user", target.id == AuditLog.entity_id),
        )
        .outerjoin(target_profile, target_profile.user_id == target.id)
    )
    if search and search.strip():
        # Literal search: user-entered wildcard characters must not broaden results.
        pattern = search.strip().lower()
        fields = [
            AuditLog.action,
            AuditLog.entity_type,
            AuditLog.entity_id.cast(String),
            AuditLog.changes.cast(String),
        ]
        for account, profile in [(actor, actor_profile), (target, target_profile)]:
            fields.extend(
                [
                    account.email,
                    profile.full_name,
                    func.concat_ws(
                        " ", profile.first_name, profile.middle_name, profile.last_name
                    ),
                ]
            )
        statement = statement.where(
            or_(
                *(
                    func.lower(field).contains(pattern, autoescape=True)
                    for field in fields
                )
            )
        )
    if action:
        statement = statement.where(AuditLog.action == action)
    return await paginate_statement(
        db,
        statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()),
        pagination,
    )


async def get_log(db: AsyncSession, identifier: uuid.UUID):
    return await db.get(AuditLog, identifier)


async def identities(db: AsyncSession, identifiers: set[uuid.UUID]):
    if not identifiers:
        return {}
    rows = await db.execute(
        select(
            User.id,
            User.email,
            UserProfile.full_name,
            UserProfile.first_name,
            UserProfile.middle_name,
            UserProfile.last_name,
        )
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(User.id.in_(identifiers))
    )
    return {
        row.id: {
            "id": row.id,
            "email": row.email,
            "name": row.full_name
            or " ".join(
                part
                for part in [row.first_name, row.middle_name, row.last_name]
                if part
            )
            or row.email,
        }
        for row in rows
    }
