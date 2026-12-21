import uuid

from sqlalchemy.ext.asyncio import AsyncSession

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
            changes(row, data.model_dump(exclude_unset=True))
        else:
            row = Qualification(**data.model_dump())
            db.add(row)
        await db.flush()
        await emit(
            db, actor, "qualification", row.id, "UPDATED" if identifier else "CREATED"
        )
    return row


async def set_active(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, active: bool
) -> Qualification:
    actor.require("qualifications.deactivate")
    async with mutation(db):
        row = found(await repo.get(db, identifier, lock=True), "Qualification")
        row.is_active = active
        await emit(
            db, actor, "qualification", row.id, "ACTIVATED" if active else "DEACTIVATED"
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
            target=target,
        )
