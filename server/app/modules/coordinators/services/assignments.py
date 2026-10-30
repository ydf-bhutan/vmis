import uuid
from typing import cast

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import validate_area
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.organizations import repositories as repo
from app.modules.organizations.services.organizations import active_organization
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus
from app.modules.volunteers.services.registration import ensure_volunteer_access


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
    relation = await db.get(UserRole, (user_id, role.id))
    if relation is None:
        db.add(
            UserRole(
                user_id=user_id, role_id=role.id, assigned_by_user_id=actor.user_id
            )
        )
    elif relation.expires_at is not None:
        relation.expires_at = None
        relation.assigned_by_user_id = actor.user_id
        relation.assigned_at = now()
    await emit(
        db,
        actor,
        "user_role",
        user_id,
        "ROLE_GRANTED",
        recipient=user_id,
        data={"role": code},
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
    requested_primary: bool | None = None,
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
    if active and not settings.onboarding_allow_multiple_coordinators:
        raise HTTPException(409, "An active coordinator already holds this target")
    primary = (
        not any(row.is_primary for row in active)
        if requested_primary is None
        else requested_primary
    )
    if primary and any(row.is_primary for row in active):
        raise HTTPException(409, "Target already has an active primary coordinator")
    kwargs = {
        "user_id": user_id,
        "started_at": now(),
        "assigned_by_user_id": actor.user_id,
        "is_primary": primary,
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
    await ensure_volunteer_access(db, actor, user_id)
    await emit(
        db,
        actor,
        "coordinator_assignment",
        row.id,
        "ASSIGNED",
        recipient=user_id,
        data={"target_id": str(target_id), "role": code, "source": row.source},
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
    primary: bool,
):
    actor.require("coordinators.assignments.manage")
    if not settings.onboarding_allow_manual_coordinator_assignment:
        raise HTTPException(
            403, "Manual coordinator assignment is disabled by onboarding policy"
        )
    async with mutation(db):
        await lock_users(db, actor.user_id, user_id)
        return await create_assignment(
            db,
            actor,
            settings,
            user_id,
            area_id=target_id if area else None,
            organization_id=None if area else target_id,
            requested_primary=primary,
        )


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
        row.is_active, row.is_primary, row.ended_at = False, False, now()
        await emit(
            db,
            actor,
            "coordinator_assignment",
            row.id,
            "DEACTIVATED",
            recipient=row.user_id,
            data={"type": "ADMINISTRATIVE_AREA" if area else "ORGANIZATION"},
        )
    # Retain the role relation; all coordinator authority additionally requires live scope.
    return row
