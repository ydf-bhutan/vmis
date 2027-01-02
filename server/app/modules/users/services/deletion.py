"""Retained, audited account deletion; all changes commit together."""

import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import account_snapshot
from app.modules.auth.models import AuthSession
from app.modules.auth.repositories.account_actions import (
    invalidate_account_action_tokens,
)
from app.modules.auth.services.account_notices import (
    has_joined,
    queue_account_notice,
)
from app.modules.auth.services.password_attempts import check_locked_password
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
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.administrators import has_administrator_role
from app.modules.users.repositories.users import get_managed_user
from app.modules.users.schemas.deletion import UserDelete
from app.modules.users.services.administrators import require_another_administrator
from app.modules.users.services.management_scope import require_target

ASSIGNMENT_TYPES = ((OCA, "ORGANIZATION"), (ACA, "ADMINISTRATIVE_AREA"))


async def _end_coordinator_assignments(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, timestamp: datetime
) -> None:
    for model, assignment_type in ASSIGNMENT_TYPES:
        ended = await db.scalars(
            update(model)
            .where(model.user_id == identifier, model.is_active.is_(True))
            .values(
                is_active=False, ended_at=func.greatest(model.started_at, timestamp)
            )
            .returning(model.id)
        )
        for assignment_id in ended:
            await emit(
                db,
                actor,
                "coordinator_assignment",
                assignment_id,
                "DEACTIVATED",
                data={"type": assignment_type, "reason": "account_deleted"},
                audit_changes={
                    "before": {"is_active": True},
                    "after": {"is_active": False},
                },
                reason_code="ACCOUNT_DELETED",
                recorder=capture,
            )


async def _delete_unshared_drafts(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID
) -> None:
    """Remove the account's private event drafts.

    Drafts are visible only to their creator and co-managers, so nobody could
    see or finish them once the account is gone. A draft that another
    coordinator co-manages is kept for them to continue.
    """
    from app.modules.events.models import Event
    from app.modules.events.repositories.events import get_event
    from app.modules.service_hours.models import CoordinatorServiceContribution

    shared = (
        select(CoordinatorServiceContribution.id)
        .where(
            CoordinatorServiceContribution.event_id == Event.id,
            CoordinatorServiceContribution.user_id != identifier,
            CoordinatorServiceContribution.manages_event.is_(True),
        )
        .exists()
    )
    draft_ids = list(
        await db.scalars(
            select(Event.id)
            .where(
                Event.created_by_user_id == identifier,
                Event.status == "DRAFT",
                ~shared,
            )
            .order_by(Event.id)
        )
    )
    for event_id in draft_ids:
        try:
            async with db.begin_nested():
                event = await get_event(db, event_id, lock=True)
                if event is None or event.status != "DRAFT":
                    continue
                await emit(
                    db,
                    actor,
                    "event",
                    event_id,
                    "DELETED",
                    data={"before": {"status": "DRAFT"}, "after": None},
                    reason_code="CREATOR_ACCOUNT_DELETED",
                    recorder=capture,
                )
                await db.delete(event)
                await db.flush()
        except IntegrityError:
            continue  # Related records keep it; it stays hidden but intact.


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
        await _delete_locked(db, actor, user, data.reason, end_assignments=True)


async def _delete_locked(
    db: AsyncSession,
    actor: WorkflowActor,
    user: User,
    reason: str,
    *,
    end_assignments: bool = False,
    allow_administrator: bool = False,
) -> None:
    identifier = user.id
    if allow_administrator:
        await require_another_administrator(db, identifier, "deleting this account")
    elif await has_administrator_role(db, identifier):
        raise HTTPException(
            409,
            "Administrator accounts cannot be deleted. Remove the administrator role first.",
        )
    timestamp = now()
    if end_assignments:
        await _end_coordinator_assignments(db, actor, identifier, timestamp)
    else:
        for model, _ in ASSIGNMENT_TYPES:
            if await db.scalar(
                select(model.id)
                .where(model.user_id == identifier, model.is_active.is_(True))
                .limit(1)
            ):
                raise HTTPException(
                    409,
                    "End your active coordinator assignments before deleting your account",
                )
    snapshot = await account_snapshot(db, identifier)
    previous = user.status.value
    user.status = UserStatus.DEACTIVATED
    user.deleted_at = timestamp
    user.authenticator = None
    user.deleted_by_user_id = actor.user_id
    user.deletion_reason = reason
    # Release the national ID so the person can register again. Unlike email and
    # username, CID uniqueness spans deleted accounts. Certificates keep their own
    # keyed CID hash, so verifying an old certificate is unaffected.
    await db.execute(
        update(UserProfile)
        .where(UserProfile.user_id == identifier)
        .values(cid=None, cid_status=None)
    )
    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == identifier, AuthSession.revoked_at.is_(None))
        .values(revoked_at=timestamp)
    )
    await invalidate_account_action_tokens(db, identifier)
    await _delete_unshared_drafts(db, actor, identifier)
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
    # After the line above, which cancels everything still waiting for them.
    if has_joined(user):
        await queue_account_notice(
            db,
            user,
            "DELETED_BY_OWNER" if actor.user_id == identifier else "DELETED_BY_ADMIN",
        )
    await emit(
        db,
        actor,
        "user",
        identifier,
        "DELETED",
        data={
            "previous_status": previous,
            "before": {"status": previous},
            "after": {"status": UserStatus.DEACTIVATED.value},
            "deleted_at": timestamp.isoformat(),
        },
        reason_code="ACCOUNT_DELETED",
        target=snapshot,
        recorder=capture,
    )


async def delete_own_account(
    db: AsyncSession, actor: WorkflowActor, password: str
) -> None:
    # Lock before checking credentials so a concurrent password change cannot race deletion.
    await lock_users(db, actor.user_id)
    user = found(await db.get(User, actor.user_id, populate_existing=True), "User")
    if user.deleted_at is not None or user.status != UserStatus.ACTIVE:
        raise HTTPException(401, "Invalid bearer token")
    await check_locked_password(db, user, password)
    async with mutation(db):
        await _delete_locked(
            db,
            actor,
            user,
            "Account deleted by owner",
            end_assignments=True,
            allow_administrator=True,
        )
