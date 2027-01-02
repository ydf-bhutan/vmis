import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import changed_values
from app.modules.onboarding.services.common import (
    WorkflowActor,
    changes,
    emit,
    found,
    mutation,
)
from app.modules.qualifications.models.qualification import Qualification
from app.modules.qualifications.repositories import qualifications as repo
from app.modules.qualifications.schemas.qualification import (
    QualificationCreate,
    QualificationUpdate,
)


def state(row: Qualification) -> dict[str, Any]:
    return {
        "name": row.name,
        "description": row.description,
        "is_active": row.is_active,
    }


async def get_one(db: AsyncSession, identifier: uuid.UUID) -> Qualification:
    return found(await repo.get(db, identifier), "Qualification")


async def save(
    db: AsyncSession,
    actor: WorkflowActor,
    data: QualificationCreate | QualificationUpdate,
    identifier: uuid.UUID | None = None,
) -> Qualification:
    actor.require("qualifications.update" if identifier else "qualifications.create")
    async with mutation(db):
        if identifier:
            row = found(await repo.get(db, identifier, lock=True), "Qualification")
            before = state(row)
            changes(row, data.model_dump(exclude_unset=True))
            evidence = changed_values(before, state(row), names_only={"description"})
            if not evidence:
                return row
            await db.flush()
        else:
            row = Qualification(**data.model_dump())
            db.add(row)
            await db.flush()
            evidence = {"name": row.name, "is_active": row.is_active}
        await emit(
            db,
            actor,
            "qualification",
            row.id,
            "UPDATED" if identifier else "CREATED",
            audit_changes=evidence,
            recorder=capture,
        )
    return row


async def set_active(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, active: bool
) -> Qualification:
    actor.require("qualifications.deactivate")
    async with mutation(db):
        row = found(await repo.get(db, identifier, lock=True), "Qualification")
        if row.is_active == active:
            return row
        row.is_active = active
        await emit(
            db,
            actor,
            "qualification",
            row.id,
            "ACTIVATED" if active else "DEACTIVATED",
            audit_changes={
                "before": {"is_active": not active},
                "after": {"is_active": active},
            },
            recorder=capture,
        )
    return row


async def delete(db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID) -> None:
    actor.require("qualifications.delete")
    async with mutation(db):
        row = found(await repo.get(db, identifier, lock=True), "Qualification")
        target = {"name": row.name}
        before = {"is_active": row.is_active}
        await db.delete(row)
        await db.flush()
        await emit(
            db,
            actor,
            "qualification",
            identifier,
            "DELETED",
            data={"before": before, "after": None},
            audit_changes={"before": {**target, **before}},
            target=target,
            recorder=capture,
        )
