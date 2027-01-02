import uuid
from typing import cast

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import validate_area
from app.modules.locations.models import Location
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.organizations.models import Organization
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.services.organizations import active_organization
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import (
    assign_account_role,
    get_participant_role,
)
from app.modules.users.models import User, UserStatus


async def notify_assignment(db: AsyncSession, row: OCA | ACA, *, ended: bool) -> None:
    """Tell the coordinator about a change that an administrator made directly."""
    if row.user_id is None:
        return
    place = (
        await db.get(Location, row.administrative_area_id)
        if isinstance(row, ACA)
        else await db.get(Organization, row.organization_id)
    )
    role = "Dzongkhag coordinator" if isinstance(row, ACA) else "coordinator"
    name = place.name if place else "your assigned place"
    await NotificationService(db).send(
        NotificationSend(
            type="COORDINATOR_ENDED" if ended else "COORDINATOR_ASSIGNED",
            category="SYSTEM",
            title="Your coordinator role has ended"
            if ended
            else "You are now a coordinator",
            body=f"You are no longer the {role} for {name}."
            if ended
            else f"An administrator made you the {role} for {name}.",
            recipient_ids=[row.user_id],
            action_path="/dashboard",
            idempotency_key=f"coordinator-assignment:{row.id}:{'ended' if ended else 'assigned'}",
        )
    )


async def ensure_role(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID, code: str
) -> None:
    role = await db.scalar(
        select(Role).where(Role.code == code, Role.is_active.is_(True))
    )
    if role is None:
        raise HTTPException(
            503, "Required coordinator role is not seeded or is inactive"
        )
    current = (
        await db.execute(
            select(Role.code, UserRole.expires_at)
            .join(UserRole)
            .where(UserRole.user_id == user_id)
        )
    ).one_or_none()
    if current is not None and current.code == "ADMIN":
        raise HTTPException(
            409, "Administrator accounts cannot take coordinator appointments"
        )
    other = OCA if code == "DZONGKHAG_COORDINATOR" else ACA
    if await db.scalar(
        select(other.id)
        .where(other.user_id == user_id, other.is_active.is_(True))
        .limit(1)
    ):
        raise HTTPException(
            409,
            "End the existing coordinator appointment before changing coordinator type",
        )
    if (
        current is not None
        and current.code == code
        and (current.expires_at is None or current.expires_at > now())
    ):
        return
    await assign_account_role(
        db, user_id, role, assigned_by=actor.user_id, coordinator_assignment=True
    )
    await emit(
        db,
        actor,
        "user_role",
        user_id,
        "ROLE_GRANTED",
        recipient=user_id,
        data={"role": code},
        audit_changes={"from": current.code if current else None},
        recorder=capture,
    )


async def revoke_assignment_role_if_unused(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID, *, area: bool
) -> None:
    """Restore the participant role when no same-type appointment remains.

    Caller holds the user's row lock and has flushed the ended assignment.
    """
    model = ACA if area else OCA
    code = "DZONGKHAG_COORDINATOR" if area else "CLUSTER_COORDINATOR"
    if (
        await db.scalar(
            select(model.id)
            .where(model.user_id == user_id, model.is_active.is_(True))
            .limit(1)
        )
        is not None
    ):
        return
    role = await db.scalar(select(Role).where(Role.code == code))
    if role is None:
        return
    relation = await db.get(UserRole, (user_id, role.id))
    if relation is None:
        return
    user = found(await db.get(User, user_id), "Account")
    restored = await get_participant_role(db, user)
    await assign_account_role(db, user_id, restored, assigned_by=actor.user_id)
    await emit(
        db,
        actor,
        "user_role",
        user_id,
        "ROLE_REVOKED",
        recipient=user_id,
        data={
            "role": code,
            "restored_role": restored.code,
            "reason": "last_assignment_ended",
        },
        reason_code="LAST_ASSIGNMENT_ENDED",
        recorder=capture,
    )


async def create_assignment(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    user_id: uuid.UUID,
    *,
    organization_id: uuid.UUID | None = None,
    area_id: uuid.UUID | None = None,
    application_id: uuid.UUID | None = None,
):
    user = found(await db.get(User, user_id), "Applicant")
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(409, "Coordinator applicant account is not active")
    if (
        settings.onboarding_require_verified_email_for_applications
        and user.email_verified_at is None
    ):
        raise HTTPException(409, "Applicant email must be verified before approval")
    model: type[OCA | ACA] = OCA if organization_id is not None else ACA
    target_id = organization_id if organization_id is not None else area_id
    assert target_id
    if organization_id is not None:
        await active_organization(db, organization_id, lock=True)
        target_column = OCA.organization_id
        code = "CLUSTER_COORDINATOR"
    else:
        await validate_area(db, target_id)
        target_column = ACA.administrative_area_id
        code = "DZONGKHAG_COORDINATOR"
    active = cast(
        list[OCA | ACA],
        list(
            (
                await db.scalars(
                    select(model)
                    .where(target_column == target_id, model.is_active.is_(True))
                    .with_for_update()
                )
            ).all()
        ),
    )
    if any(row.user_id == user_id for row in active):
        raise HTTPException(
            409, "User already holds this active coordinator assignment"
        )
    if active:
        raise HTTPException(409, "An active coordinator already holds this target")
    kwargs = {
        "user_id": user_id,
        "started_at": now(),
        "assigned_by_user_id": actor.user_id,
        "source_application_id": application_id,
        "source": "APPLICATION" if application_id else "ADMIN_MANUAL",
    }
    row: OCA | ACA
    if organization_id is not None:
        row = OCA(organization_id=organization_id, **kwargs)
    else:
        row = ACA(administrative_area_id=target_id, **kwargs)
    db.add(row)
    await db.flush()
    await ensure_role(db, actor, user_id, code)
    await emit(
        db,
        actor,
        "coordinator_assignment",
        row.id,
        "ASSIGNED",
        recipient=user_id,
        data={"target_id": str(target_id), "role": code, "source": row.source},
        audit_changes={"after": {"is_active": True}},
        recorder=capture,
    )
    return row


async def manual_assign(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    user_id: uuid.UUID,
    target_id: uuid.UUID,
    *,
    area: bool,
):
    actor.require("coordinators.assignments.manage")
    if not settings.onboarding_allow_manual_coordinator_assignment:
        raise HTTPException(
            403, "Manual coordinator assignment is disabled by onboarding policy"
        )
    async with mutation(db):
        await lock_users(db, actor.user_id, user_id)
        row = await create_assignment(
            db,
            actor,
            settings,
            user_id,
            area_id=target_id if area else None,
            organization_id=None if area else target_id,
        )
        await notify_assignment(db, row, ended=False)
        return row


async def deactivate(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, *, area: bool
):
    actor.require("coordinators.assignments.manage")
    model: type[OCA | ACA] = ACA if area else OCA
    row = cast(
        OCA | ACA,
        found(await repo.get(db, model, identifier), "Coordinator assignment"),
    )
    assigned_user = row.user_id
    async with mutation(db):
        await lock_users(db, actor.user_id, assigned_user)
        row = cast(
            OCA | ACA,
            found(
                await repo.get(db, model, identifier, lock=True),
                "Coordinator assignment",
            ),
        )
        if not row.is_active:
            raise HTTPException(409, "Coordinator assignment is already inactive")
        row.is_active, row.ended_at = False, now()
        await db.flush()
        if assigned_user is not None:
            await revoke_assignment_role_if_unused(db, actor, assigned_user, area=area)
        await emit(
            db,
            actor,
            "coordinator_assignment",
            row.id,
            "DEACTIVATED",
            recipient=row.user_id,
            data={"type": "ADMINISTRATIVE_AREA" if area else "ORGANIZATION"},
            audit_changes={
                "before": {"is_active": True},
                "after": {"is_active": False},
            },
            recorder=capture,
        )
        await notify_assignment(db, row, ended=True)
    return row


async def replace(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    new_user_id: uuid.UUID,
    *,
    area: bool,
):
    actor.require("coordinators.assignments.manage")
    if not settings.onboarding_allow_manual_coordinator_assignment:
        raise HTTPException(
            403, "Manual coordinator assignment is disabled by onboarding policy"
        )
    model: type[OCA | ACA] = ACA if area else OCA
    existing = cast(
        OCA | ACA,
        found(await repo.get(db, model, identifier), "Coordinator assignment"),
    )
    old_user_id = existing.user_id
    target_id = (
        existing.administrative_area_id
        if isinstance(existing, ACA)
        else existing.organization_id
    )
    async with mutation(db):
        await lock_users(db, actor.user_id, old_user_id, new_user_id)
        if area:
            await validate_area(db, target_id)
        else:
            await active_organization(db, target_id, lock=True)
        row = cast(
            OCA | ACA,
            found(
                await repo.get(db, model, identifier, lock=True),
                "Coordinator assignment",
            ),
        )
        if not row.is_active:
            raise HTTPException(409, "Coordinator assignment is already inactive")
        if row.user_id == new_user_id:
            raise HTTPException(409, "Choose a different coordinator")
        row.is_active, row.ended_at = False, now()
        await db.flush()
        await emit(
            db,
            actor,
            "coordinator_assignment",
            row.id,
            "DEACTIVATED",
            recipient=row.user_id,
            data={"type": "ADMINISTRATIVE_AREA" if area else "ORGANIZATION"},
            audit_changes={
                "before": {"is_active": True},
                "after": {"is_active": False},
            },
            reason_code="COORDINATOR_REPLACED",
            recorder=capture,
        )
        replacement = await create_assignment(
            db,
            actor,
            settings,
            new_user_id,
            area_id=target_id if area else None,
            organization_id=None if area else target_id,
        )
        if old_user_id is not None:
            await revoke_assignment_role_if_unused(db, actor, old_user_id, area=area)
        await notify_assignment(db, row, ended=True)
        await notify_assignment(db, replacement, ended=False)
        return replacement
