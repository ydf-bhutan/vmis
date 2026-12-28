import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.capture import AuditRecorder
from app.modules.coordinators.eligibility import effective_account_roles
from app.modules.files.policies.access import FileActor
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.audit_capture import record
from app.modules.permissions.repositories.permissions import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user
from app.modules.roles.models import Role
from app.modules.users.models import User
from app.modules.users.repositories.users import undeleted_user_exists


def now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class WorkflowActor(FileActor):
    roles: frozenset[str]
    email_verified: bool
    volunteer_enrolled: bool = False

    def require_volunteer_enrollment(self) -> None:
        if not self.volunteer_enrolled:
            raise HTTPException(403, "Complete volunteer registration first")

    def require_role(self, code: str) -> None:
        if code not in self.roles:
            raise HTTPException(403, "Required role is missing")


async def active_roles(db: AsyncSession, user_id: uuid.UUID) -> set[str]:
    rows = await db.scalars(effective_account_roles(user_id, now(), Role.code))
    return set(rows)


async def get_actor(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> WorkflowActor:
    return WorkflowActor(
        user.id,
        frozenset(await get_user_permission_codes(db, user.id)),
        frozenset(await active_roles(db, user.id)),
        user.email_verified_at is not None,
        user.volunteer_enrolled_at is not None,
    )


def require_actor_permission(permission_code: str):
    """Declare the coarse route right; services still enforce record scope/state."""

    async def dependency(actor: WorkflowActor = Depends(get_actor)) -> WorkflowActor:
        actor.require(permission_code)
        return actor

    return dependency


def require_any_actor_permission(*permission_codes: str):
    async def dependency(actor: WorkflowActor = Depends(get_actor)) -> WorkflowActor:
        if not actor.permissions.intersection(permission_codes):
            raise HTTPException(403, "Insufficient permissions")
        return actor

    return dependency


async def lock_users(db: AsyncSession, *user_ids: uuid.UUID | None) -> None:
    ids = sorted({i for i in user_ids if i is not None})
    if ids:
        await db.scalars(
            select(User)
            .where(User.id.in_(ids))
            .order_by(User.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )


async def require_submission_owner(
    db: AsyncSession, user_id: uuid.UUID | None, label: str
) -> None:
    """Check visibility after locking the owner when deciding a submission."""
    if user_id is None or not await db.scalar(select(undeleted_user_exists(user_id))):
        raise HTTPException(404, f"{label} not found")


@asynccontextmanager
async def mutation(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "Workflow constraint conflict; check duplicates and references"
        ) from None
    except BaseException:
        await db.rollback()
        raise


def found[T](record: T | None, label: str) -> T:
    if record is None:
        raise HTTPException(404, f"{label} not found")
    return record


def transition(record: Any, target: str, *, allowed: set[str]) -> str:
    previous = record.status
    if previous not in allowed:
        raise HTTPException(409, f"Cannot transition {previous} to {target}")
    record.status = target
    return previous


def require_comment(action: str, comment: str | None) -> None:
    if action in {"REJECTED", "REVISION_REQUIRED", "REMOVED"} and not (
        comment and comment.strip()
    ):
        raise HTTPException(422, "A review reason is required")


def changes(row: Any, values: dict[str, Any]) -> None:
    for name, value in values.items():
        setattr(
            row, name, str(value) if name == "email" and value is not None else value
        )


async def emit(
    db: AsyncSession,
    actor: WorkflowActor,
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    *,
    occurred_at: datetime | None = None,
    recipient: uuid.UUID | None = None,
    data: dict[str, Any] | None = None,
    target: dict[str, Any] | None = None,
    reason_code: str | None = None,
    recorder: AuditRecorder | None = None,
    audit_changes: dict[str, Any] | None = None,
) -> None:
    # Only IDs, states and changed-field names; never guardian data, tokens or URLs.
    safe = data or {}
    await (record if recorder is None else recorder)(
        db,
        actor_user_id=actor.user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        changes=safe if audit_changes is None else {**safe, **audit_changes},
        target=target,
        actor_roles=actor.roles,
        reason_code=reason_code,
        occurred_at=occurred_at,
    )
    db.add(
        WorkflowEvent(
            topic=f"{entity_type}.{action}",
            recipient_user_id=recipient,
            payload={"entity_type": entity_type, "entity_id": str(entity_id), **safe},
        )
    )
    await (
        db.flush()
    )  # A failed audit/outbox write rolls the whole domain transaction back.
