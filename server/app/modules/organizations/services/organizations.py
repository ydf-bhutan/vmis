import uuid
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import target_snapshot
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import (
    area_descendants,
    organization_scope,
    require_managed_organization,
)
from app.modules.files.services import FileService
from app.modules.locations.models import Country, Location
from app.modules.locations.repositories.location_repository import (
    get_by_id as get_location,
)
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    changes,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
    OrganizationType,
)
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.schemas.organization import (
    OrganizationCreate,
    OrganizationUpdate,
)
from app.modules.organizations.schemas.organization_type import (
    OrganizationTypeCreate,
    OrganizationTypeUpdate,
)
from app.modules.organizations.services.details import (
    attach_certificate,
    validate_details,
)
from app.modules.organizations.services.logos import attach_logo


def audit_identity(
    row: Organization | OrganizationRegistrationRequest, name: str
) -> dict[str, str | None]:
    return {
        "name": name,
        "organization_type_id": str(row.organization_type_id),
        "location_id": str(row.location_id) if row.location_id else None,
        "country_id": str(row.country_id) if row.country_id else None,
    }


async def validate_fields(
    db: AsyncSession,
    type_id: uuid.UUID,
    location_id: uuid.UUID | None,
    country_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    kind = found(await repo.get(db, OrganizationType, type_id), "Organization type")
    if not kind.is_active:
        raise HTTPException(409, "Organization type is inactive")
    if location_id is not None:
        location = found(
            await get_location(db, location_id, active_only=True), "Active location"
        )
        if country_id and country_id != location.country_id:
            raise HTTPException(422, "Location does not belong to the selected country")
        country_id = location.country_id
    if country_id:
        country = await db.get(Country, country_id)
        if country is None or not country.is_active:
            raise HTTPException(422, "Selected country is unavailable")
    return country_id


async def active_organization(
    db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False
) -> Organization:
    row = found(await repo.get(db, Organization, identifier, lock=lock), "Organization")
    if row.status != "ACTIVE":
        raise HTTPException(409, "Organization is not active")
    return row


async def create(
    db: AsyncSession, actor: WorkflowActor, data: OrganizationCreate, files: FileService
) -> Organization:
    actor.require("organizations.create")
    async with mutation(db):
        country_id = await validate_fields(
            db, data.organization_type_id, data.location_id, data.country_id
        )
        if await repo.duplicate(
            db,
            data.name,
            data.organization_type_id,
            data.location_id,
            country_id=country_id,
        ):
            raise HTTPException(
                409, "Organization already exists; resolve the duplicate"
            )
        await attach_certificate(files, actor, data.registration_certificate_file_id)
        await attach_logo(files, actor, data.logo_file_id)
        row = Organization(
            **data.model_dump(mode="python"),
            created_by_user_id=actor.user_id,
            approved_by_user_id=actor.user_id,
            approved_at=now(),
        )
        row.country_id = country_id
        if row.email:
            row.email = str(row.email)
        db.add(row)
        await db.flush()
        await emit(
            db,
            actor,
            "organization",
            row.id,
            "CREATED",
            data={"status": "ACTIVE"},
            recorder=capture,
            audit_changes={
                "after": {**audit_identity(row, row.name), "status": row.status}
            },
        )
    return row


async def update(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    data: OrganizationUpdate,
    files: FileService,
) -> Organization:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = found(
            await repo.get(db, Organization, identifier, lock=True), "Organization"
        )
        await require_managed_organization(db, actor, identifier, write=True)
        values = data.model_dump(exclude_unset=True)
        if "organizations.update" not in actor.permissions and (
            "location_id" in values or "country_id" in values
        ):
            new_location = values.get("location_id", row.location_id)
            directly_assigned = await db.scalar(
                select(Organization.id).where(
                    Organization.id == identifier,
                    Organization.id.in_(organization_scope(actor.user_id)),
                )
            )
            if directly_assigned is None and (
                new_location is None
                or await db.scalar(
                    select(Location.id).where(
                        Location.id == new_location,
                        Location.id.in_(area_descendants(actor.user_id)),
                    )
                )
                is None
            ):
                raise HTTPException(
                    403, "Location must remain within your assigned Dzongkhag"
                )
        if "logo_file_id" in values and values["logo_file_id"] != row.logo_file_id:
            await attach_logo(files, actor, values["logo_file_id"])
        before = audit_identity(row, row.name)
        previous_certificate = row.registration_certificate_file_id
        changes(row, values)
        validate_details(row)
        if row.registration_certificate_file_id != previous_certificate:
            await attach_certificate(files, actor, row.registration_certificate_file_id)
        if "location_id" in values and "country_id" not in values and row.location_id:
            row.country_id = None
        with db.no_autoflush:
            row.country_id = await validate_fields(
                db, row.organization_type_id, row.location_id, row.country_id
            )
        if await repo.duplicate(
            db,
            row.name,
            row.organization_type_id,
            row.location_id,
            exclude=row.id,
            country_id=row.country_id,
        ):
            raise HTTPException(
                409, "Organization identity conflicts with an existing organization"
            )
        after = audit_identity(row, row.name)
        changed_identity = [key for key in before if before[key] != after[key]]
        await emit(
            db,
            actor,
            "organization",
            row.id,
            "UPDATED",
            data={"fields": sorted(values)},
            recorder=capture,
            audit_changes={
                "before": {key: before[key] for key in changed_identity},
                "after": {key: after[key] for key in changed_identity},
            },
        )
    return row


async def _tell_people(
    db: AsyncSession, actor: WorkflowActor, row: Organization
) -> None:
    """Coordinators lose or regain access, so they also get an email."""
    suspended = row.status == "SUSPENDED"
    title = "Organization / Institution " + (
        "suspended" if suspended else "active again"
    )
    coordinators = {
        user_id
        for user_id in await db.scalars(
            select(OCA.user_id).where(
                OCA.organization_id == row.id, OCA.is_active.is_(True)
            )
        )
        if user_id is not None and user_id != actor.user_id
    }
    key = f"organization-status:{row.id}:{uuid.uuid4()}"
    if coordinators:
        await NotificationService(db).send(
            NotificationSend(
                type="ORGANIZATION_STATUS_COORDINATOR",
                category="WORKFLOW",
                title=title,
                body=f"{row.name} was suspended. You cannot manage it in VMIS until it is active again."
                if suspended
                else f"{row.name} is active again, so you can manage it in VMIS.",
                recipient_ids=sorted(coordinators),
                action_path="/dashboard",
                idempotency_key=f"{key}:coordinators",
            )
        )

    member_ids = await db.scalars(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == row.id,
            OrganizationMembership.status == "ACTIVE",
            OrganizationMembership.user_id.is_not(None),
        )
    )
    members = sorted({*member_ids} - coordinators - {actor.user_id})

    for start in range(0, len(members), 500):
        await NotificationService(db).send(
            NotificationSend(
                type="ORGANIZATION_STATUS",
                category="WORKFLOW",
                title=title,
                body=f"{row.name} was suspended. Your affiliation and records are kept."
                if suspended
                else f"{row.name} is active again. Your affiliation is unchanged.",
                recipient_ids=members[start : start + 500],
                channels=["IN_APP"],
                action_path="/dashboard/my-organizations",
                idempotency_key=f"{key}:members",
            )
        )


async def set_status(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    target: Literal["ACTIVE", "SUSPENDED"],
) -> Organization:
    actor.require(
        {
            "ACTIVE": "organizations.activate",
            "SUSPENDED": "organizations.suspend",
        }[target]
    )
    async with mutation(db):
        row = found(
            await repo.get(db, Organization, identifier, lock=True), "Organization"
        )
        if row.status == target:
            return row
        if row.status == "ARCHIVED":
            raise HTTPException(
                409, "Archived organizations cannot be restored through this action"
            )
        if target == "ACTIVE":
            await validate_fields(
                db, row.organization_type_id, row.location_id, row.country_id
            )
        previous = row.status
        row.status = target
        await emit(
            db,
            actor,
            "organization",
            row.id,
            target,
            data={"from": previous, "to": target},
            recorder=capture,
        )
        await _tell_people(db, actor, row)
    return row


async def delete(db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID) -> None:
    actor.require("organizations.delete")
    async with mutation(db):
        row = found(
            await repo.get(db, Organization, identifier, lock=True), "Organization"
        )
        target = await target_snapshot(db, "organization", identifier)
        before = {**audit_identity(row, row.name), "status": row.status}
        await db.delete(row)
        # RESTRICT foreign keys protect current and historical references.
        try:
            await db.flush()
        except IntegrityError as exc:
            if (
                getattr(exc.orig, "sqlstate", None) == "23503"
                or getattr(exc.orig, "pgcode", None) == "23503"
            ):
                raise HTTPException(
                    409,
                    "Cannot delete this Organization / Institution because it has related records that must be retained.",
                ) from exc
            raise
        await emit(
            db,
            actor,
            "organization",
            identifier,
            "DELETED",
            data={"before": {"status": before["status"]}, "after": None},
            target=target,
            recorder=capture,
            audit_changes={"before": before, "after": None},
        )


async def create_type(
    db: AsyncSession, actor: WorkflowActor, data: OrganizationTypeCreate
) -> OrganizationType:
    actor.require("organizations.types.manage")
    async with mutation(db):
        row = OrganizationType(**data.model_dump())
        db.add(row)
        await db.flush()
        await emit(
            db,
            actor,
            "organization_type",
            row.id,
            "CREATED",
            recorder=capture,
            audit_changes={
                "after": {
                    "code": row.code,
                    "name": row.name,
                    "is_active": row.is_active,
                }
            },
        )
    return row


async def delete_type(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID
) -> None:
    actor.require("organizations.types.delete")
    async with mutation(db):
        row = found(
            await repo.get(db, OrganizationType, identifier, lock=True),
            "Organization type",
        )
        target = {"name": row.name}
        before = {"is_active": row.is_active}
        await db.delete(row)
        await db.flush()
        await emit(
            db,
            actor,
            "organization_type",
            identifier,
            "DELETED",
            data={"before": before, "after": None},
            target=target,
            recorder=capture,
            audit_changes={
                "before": {**before, "name": row.name, "code": row.code},
                "after": None,
            },
        )


async def update_type(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    data: OrganizationTypeUpdate,
) -> OrganizationType:
    actor.require("organizations.types.manage")
    async with mutation(db):
        row = found(
            await repo.get(db, OrganizationType, identifier, lock=True),
            "Organization type",
        )
        before = {"code": row.code, "name": row.name, "is_active": row.is_active}
        changes(row, data.model_dump(exclude_unset=True))
        after = {"code": row.code, "name": row.name, "is_active": row.is_active}
        changed_identity = [key for key in before if before[key] != after[key]]
        await emit(
            db,
            actor,
            "organization_type",
            row.id,
            "UPDATED",
            data={"fields": sorted(data.model_fields_set)},
            recorder=capture,
            audit_changes={
                "before": {key: before[key] for key in changed_identity},
                "after": {key: after[key] for key in changed_identity},
            },
        )
    return row


async def set_type_active(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, active: bool
) -> OrganizationType:
    actor.require("organizations.types.manage")
    async with mutation(db):
        row = found(
            await repo.get(db, OrganizationType, identifier, lock=True),
            "Organization type",
        )
        if not active and await db.scalar(
            select(Organization.id)
            .where(
                Organization.organization_type_id == identifier,
                Organization.status == "ACTIVE",
            )
            .limit(1)
        ):
            raise HTTPException(
                409, "Organization type is used by an active organization"
            )
        previous = row.is_active
        row.is_active = active
        await emit(
            db,
            actor,
            "organization_type",
            row.id,
            "ACTIVATED" if active else "DEACTIVATED",
            recorder=capture,
            audit_changes={
                "before": {"is_active": previous},
                "after": {"is_active": active},
            },
        )
    return row
