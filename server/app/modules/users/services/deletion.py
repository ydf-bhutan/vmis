"""Retained, audited account deletion; all changes commit together."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AuthSession
from app.modules.auth.repositories.account_actions import (
    invalidate_account_action_tokens,
)
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.emails.models import EmailJob
from app.modules.onboarding.models import EmailVerification
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.permissions.repositories.permissions import get_user_permission_codes
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.users import get_managed_user
from app.modules.users.schemas.deletion import UserDelete
from app.modules.users.services.management_scope import require_target


async def delete_user(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, data: UserDelete
) -> None:
    actor.require("users.delete")
    async with mutation(db):
        await lock_users(db, actor.user_id, identifier)
        acting_user = found(
            await db.get(User, actor.user_id, populate_existing=True), "Acting user"
        )
        if (
            acting_user.deleted_at is not None
            or acting_user.status != UserStatus.ACTIVE
        ):
            raise HTTPException(401, "Acting account is unavailable")
        if "users.delete" not in await get_user_permission_codes(db, actor.user_id):
            raise HTTPException(403, "User deletion permission is required")
        await require_target(db, acting_user, identifier)
        user = found(
            await get_managed_user(
                db, identifier, for_update=True, include_deleted=True
            ),
            "User",
        )
        if identifier == actor.user_id:
            raise HTTPException(409, "You cannot delete your own account")
        if str(data.confirmation_email).casefold() != user.email.casefold():
            raise HTTPException(422, "Confirmation email does not match this user")
        if user.deleted_at is not None:
            return  # A retry after an uncertain response must not create another audit.
        administrator = await db.scalar(
            select(UserRole.user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == identifier, Role.code == "ADMIN")
        )
        if administrator:
            raise HTTPException(
                409,
                "Administrator accounts cannot be deleted. Remove the administrator role first.",
            )
        for model in (OCA, ACA):
            if await db.scalar(
                select(model.id)
                .where(model.user_id == identifier, model.is_active.is_(True))
                .limit(1)
            ):
                raise HTTPException(
                    409,
                    "End this user's active coordinator assignments before deleting the account",
                )
        timestamp = now()
        previous = user.status.value
        user.status = UserStatus.DEACTIVATED
        user.deleted_at = timestamp
        user.deleted_by_user_id = actor.user_id
        user.deletion_reason = data.reason
        await db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == identifier, AuthSession.revoked_at.is_(None))
            .values(revoked_at=timestamp)
        )
        await invalidate_account_action_tokens(db, identifier)
        await db.execute(
            update(EmailVerification)
            .where(
                EmailVerification.user_id == identifier,
                EmailVerification.consumed_at.is_(None),
            )
            .values(consumed_at=timestamp)
        )
        await db.execute(
            update(EmailJob)
            .where(
                EmailJob.recipient_user_id == identifier,
                EmailJob.status.in_(["PENDING", "PROCESSING"]),
            )
            .values(
                status="CANCELLED",
                lease_owner=None,
                lease_expires_at=None,
                last_error_code="ACCOUNT_DELETED",
            )
        )
        await emit(
            db,
            actor,
            "user",
            identifier,
            "DELETED",
            data={
                "previous_status": previous,
                "reason": data.reason,
                "deleted_at": timestamp.isoformat(),
            },
        )
