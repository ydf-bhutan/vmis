"""Account identity/security only; programme data belongs to portfolios."""

import uuid

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.repositories.eligibility import effective_account_roles
from app.modules.onboarding.services.common import WorkflowActor, mutation, now
from app.modules.roles.models import Role
from app.modules.users.models import User, UserProfile
from app.modules.users.schemas.account import AccountSettingsRead
from app.modules.users.schemas.appearance import Appearance
from app.modules.users.schemas.management import UserRoleRead
from app.modules.users.services.administrators import is_only_administrator
from app.modules.users.services.identity import current_identity


async def settings_view(
    db: AsyncSession, user: User, actor: WorkflowActor
) -> AccountSettingsRead:
    profile = await db.get(UserProfile, user.id)
    roles = (
        (
            await db.execute(
                effective_account_roles(
                    user.id, now(), Role.id, Role.code, Role.name
                ).order_by(Role.name)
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
        is_only_administrator=await is_only_administrator(db, user.id),
    )


async def save_appearance(
    db: AsyncSession, user_id: uuid.UUID, data: Appearance
) -> None:
    async with mutation(db):
        await db.execute(
            update(User)
            .where(User.id == user_id)
            # A display preference is not an account change, so keep updated_at.
            .values(appearance=data.model_dump(), updated_at=User.updated_at)
        )
