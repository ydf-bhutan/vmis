import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import changed_values
from app.modules.badge_rules.models.recognition_level import RecognitionLevel as Level
from app.modules.badge_rules.models.recognition_rule import RecognitionRule as Rule
from app.modules.badge_rules.repositories.badge_rules import get_rule
from app.modules.badge_rules.schemas.badge_rule import (
    BadgeRuleCreate,
    BadgeRuleRead,
    BadgeRuleUpdate,
)
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        state = getattr(exc.orig, "sqlstate", None)
        if state == "23505":
            raise HTTPException(
                409,
                "Badge name already exists or artwork is already attached to another badge",
            ) from None
        if state == "23503":
            raise HTTPException(
                409, "This badge or rule is in use; deactivate it instead"
            ) from None
        raise
    except BaseException:
        await db.rollback()
        raise


# These are listed by name only when they change.
NAMES_ONLY = frozenset({"description", "artwork"})


def audit_state(row: Rule) -> dict[str, Any]:
    def instant(value: datetime | None) -> str | None:
        return value.astimezone(UTC).isoformat() if value else None

    return {
        "name": row.level.name,
        "description": row.level.description,
        "artwork": row.level.badge_file_id,
        "display_order": row.level.display_order,
        "eligible_user_type": row.eligible_user_type,
        "measurement_type": row.measurement_type,
        "threshold_value": (
            None if row.threshold_value is None else float(row.threshold_value)
        ),
        "award_method": row.award_method,
        "award_certificate_when_earned": row.award_certificate_when_earned,
        "effective_at": instant(row.effective_at),
        "expires_at": instant(row.expires_at),
        "is_active": row.is_active,
    }


async def record_change(
    db: AsyncSession,
    actor: FileActor,
    row: Rule,
    action: str,
    changes: dict[str, Any],
) -> None:
    await capture(
        db,
        actor_user_id=actor.user_id,
        action=f"BADGE_RULE_{action}",
        entity_type="badge_rule",
        entity_id=row.id,
        target={"name": row.level.name},
        changes=changes,
    )


def recorded_values(state: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in state.items() if key not in NAMES_ONLY}


def read(row: Rule) -> BadgeRuleRead:
    level = row.level
    return BadgeRuleRead(
        id=row.id,
        recognition_level_id=level.id,
        code=level.code,
        name=level.name,
        description=level.description,
        badge_file_id=level.badge_file_id,
        display_order=level.display_order,
        eligible_user_type=row.eligible_user_type,
        measurement_type=row.measurement_type,
        threshold_value=row.threshold_value,
        award_method=row.award_method,
        award_certificate_when_earned=row.award_certificate_when_earned,
        effective_at=row.effective_at,
        expires_at=row.expires_at,
        is_active=row.is_active,
        created_at=row.created_at,
        updated_at=max(row.updated_at, level.updated_at),
    )


async def retrieve(db: AsyncSession, rule_id: uuid.UUID, *, lock=False) -> Rule:
    row = await get_rule(db, rule_id, lock=lock)
    if row is None:
        raise HTTPException(404, "Badge rule not found")
    return row


async def retire_artwork(db: AsyncSession, file_id: uuid.UUID | None) -> None:
    if file_id:
        file = await db.scalar(
            select(File)
            .where(File.id == file_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if file and file.purpose == "BADGE_ARTWORK":
            file.is_temporary = True
            file.expires_at = datetime.now(UTC)
            file.status = FileStatus.DELETED
            file.deleted_at = file.expires_at


async def change_artwork(
    service: FileService, actor: FileActor, level: Level, next_id: uuid.UUID | None
):
    old_id = level.badge_file_id
    if old_id == next_id:
        return
    if next_id:
        file = await service.promote_file(
            actor, next_id, allowed_purposes={"BADGE_ARTWORK"}
        )
        if (
            not file.attributes
            or file.attributes.get("badge_artwork_validated") is not True
            or file.detected_mime_type
            not in service.policies.get("BADGE_ARTWORK").allowed_mime_types
        ):
            raise HTTPException(
                422, "Attach verified badge artwork uploaded with purpose BADGE_ARTWORK"
            )
    level.badge_file_id = next_id
    await service.db.flush()
    await retire_artwork(service.db, old_id)


def apply_fields(row: Rule, data: BadgeRuleCreate | BadgeRuleUpdate):
    row.level.name = data.name
    row.level.description = data.description
    row.level.display_order = data.display_order
    for key in (
        "eligible_user_type",
        "measurement_type",
        "threshold_value",
        "award_method",
        "effective_at",
        "expires_at",
    ):
        setattr(row, key, getattr(data, key))
    if isinstance(data, BadgeRuleCreate) or (
        "award_certificate_when_earned" in data.model_fields_set
    ):
        row.award_certificate_when_earned = data.award_certificate_when_earned
    if data.is_active is not None:
        row.is_active = data.is_active
        row.level.is_active = data.is_active


async def create(
    service: FileService, actor: FileActor, data: BadgeRuleCreate
) -> BadgeRuleRead:
    actor.require("badge_rules.create")
    db = service.db
    async with write(db):
        level = Level(
            code=f"BADGE_{uuid.uuid4().hex}",
            name=data.name,
            description=data.description,
            display_order=data.display_order,
            is_active=data.is_active,
        )
        row = Rule(level=level)
        apply_fields(row, data)
        db.add(row)
        await db.flush()
        await change_artwork(service, actor, level, data.badge_file_id)
        await db.flush()
        await record_change(
            db, actor, row, "CREATED", recorded_values(audit_state(row))
        )
        result = read(row)
    return result


async def update(
    service: FileService, actor: FileActor, rule_id: uuid.UUID, data: BadgeRuleUpdate
) -> BadgeRuleRead:
    actor.require("badge_rules.update")
    if data.is_active is not None:
        actor.require("badge_rules.deactivate")
    db = service.db
    async with write(db):
        row = await retrieve(db, rule_id, lock=True)
        before = audit_state(row)
        apply_fields(row, data)
        await change_artwork(service, actor, row.level, data.badge_file_id)
        await db.flush()
        changes = changed_values(before, audit_state(row), names_only=NAMES_ONLY)
        if changes:
            await record_change(db, actor, row, "UPDATED", changes)
        result = read(row)
    return result


async def status(
    service: FileService, actor: FileActor, rule_id: uuid.UUID, active: bool
) -> BadgeRuleRead:
    actor.require("badge_rules.deactivate")
    async with write(service.db):
        row = await retrieve(service.db, rule_id, lock=True)
        before = audit_state(row)
        row.is_active = row.level.is_active = active
        await service.db.flush()
        changes = changed_values(before, audit_state(row), names_only=NAMES_ONLY)
        if changes:
            await record_change(service.db, actor, row, "STATUS_UPDATED", changes)
        result = read(row)
    return result


async def delete(service: FileService, actor: FileActor, rule_id: uuid.UUID) -> None:
    actor.require("badge_rules.delete")
    async with write(service.db):
        row = await retrieve(service.db, rule_id, lock=True)
        level, old_id = row.level, row.level.badge_file_id
        await record_change(
            service.db,
            actor,
            row,
            "DELETED",
            {"before": recorded_values(audit_state(row)), "after": None},
        )
        await service.db.delete(row)
        await service.db.flush()
        await service.db.delete(level)
        await service.db.flush()
        await retire_artwork(service.db, old_id)


async def artwork_url(service: FileService, actor: FileActor, rule_id: uuid.UUID):
    actor.require("badge_rules.read")
    async with write(service.db):
        row = await retrieve(service.db, rule_id, lock=True)
        if not row.level.badge_file_id:
            return None

        async def authorize(file: File):
            return (
                file.id == row.level.badge_file_id
                and file.purpose == "BADGE_ARTWORK"
                and not file.is_temporary
            )

        try:
            return await service.create_domain_download_url(
                row.level.badge_file_id, actor=actor, authorize=authorize
            )
        except ValueError:
            # Keep the rule readable if its artwork cannot be signed.
            return None
