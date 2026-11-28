"""Account identity/security only; programme data belongs to portfolios."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.services.common import WorkflowActor, now
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile
from app.modules.users.schemas.account import AccountSettingsRead
from app.modules.users.schemas.management import UserRoleRead
from app.modules.users.services.identity import current_identity


async def settings_view(
    db: AsyncSession, user: User, actor: WorkflowActor
) -> AccountSettingsRead:
    profile = await db.get(UserProfile, user.id)
    roles = (
        (
            await db.execute(
                select(Role.id, Role.code, Role.name)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(
                    UserRole.user_id == user.id,
                    Role.is_active.is_(True),
                    (UserRole.expires_at.is_(None)) | (UserRole.expires_at > now()),
                )
                .order_by(Role.name)
            )
        )
        .mappings()
        .all()
    )
    return AccountSettingsRead(
        account=current_identity(
            user, profile, set(actor.permissions), set(actor.roles)
        ),
        roles=[UserRoleRead.model_validate(role) for role in roles],
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        password_changed_at=user.password_changed_at,
        created_at=user.created_at,
    )
