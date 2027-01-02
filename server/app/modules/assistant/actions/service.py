"""Lifecycle of confirmed actions: propose, confirm, cancel and replay.

Only the owner's confirmation request executes an action. The pending row is
claimed under a row lock before the domain call, so double-clicks and retries
can never run an action twice.
"""

import logging
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import cast

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.actions.base import (
    ActionActor,
    ActionHandler,
    ActionRejected,
)
from app.modules.assistant.actions.registry import HANDLERS
from app.modules.assistant.actions.schemas import ActionRead
from app.modules.assistant.agent.context import AgentContext, ToolError, live_actor
from app.modules.assistant.models import AssistantAction
from app.modules.assistant.services.capability_access import (
    Capability,
    capability_available,
)
from app.modules.audit.services.capture import capture
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.users.models import User

logger = logging.getLogger("uvicorn.error")
ACTION_TTL = timedelta(minutes=15)
STALE_EXECUTION = timedelta(minutes=2)
MAX_PROPOSALS_PER_TURN = 3


async def _now(db: AsyncSession) -> datetime:
    return cast(datetime, await db.scalar(select(func.clock_timestamp())))


def action_read(row: AssistantAction, now: datetime) -> ActionRead:
    status = row.status
    if status == "pending" and row.expires_at <= now:
        status = "expired"
    elif (
        status == "executing"
        and row.decided_at is not None
        and row.decided_at <= now - STALE_EXECUTION
    ):
        status = "interrupted"
    return ActionRead.model_validate(
        {**row.preview, "id": row.id, "kind": row.kind, "status": status}
        | {"expires_at": row.expires_at, "result": row.result}
    )


async def propose(
    context: AgentContext, handler: ActionHandler, arguments: BaseModel
) -> ActionRead:
    if context.turn is None:
        raise ToolError("Changes can only be offered in a saved conversation.")
    async with live_actor(context, Capability.ACTIONS) as actor:
        if not handler.allowed(actor.permissions):
            raise ToolError("This change is unavailable for your account.")
        db = actor.db
        if handler.capability and not await capability_available(
            db, handler.capability, actor.permissions
        ):
            raise ToolError("This change is unavailable for your account.")
        proposed = await db.scalar(
            select(func.count(AssistantAction.id)).where(
                AssistantAction.conversation_id == context.turn.conversation_id,
                AssistantAction.turn_id == context.turn.turn_id,
            )
        )
        if (proposed or 0) >= MAX_PROPOSALS_PER_TURN:
            raise ToolError(
                "This reply already offers the maximum number of changes. Ask the "
                "user to confirm those first."
            )
        try:
            preview = await handler.prepare(
                db, ActionActor(actor.user_id, actor.permissions), arguments
            )
        except ActionRejected as exc:
            raise ToolError(f"Not offered: {exc}") from None
        # Preparation only reads; never carry its transaction into the insert.
        await db.rollback()
        now = await _now(db)
        row = AssistantAction(
            id=uuid.uuid4(),
            owner_id=actor.user_id,
            conversation_id=context.turn.conversation_id,
            turn_id=context.turn.turn_id,
            kind=handler.kind,
            arguments=arguments.model_dump(mode="json"),
            preview=preview.as_dict(),
            status="pending",
            expires_at=now + ACTION_TTL,
        )
        db.add(row)
        await db.commit()
        return action_read(row, now)


async def _owned(
    db: AsyncSession, owner_id: uuid.UUID, action_id: uuid.UUID
) -> AssistantAction:
    row = await db.scalar(
        select(AssistantAction)
        .where(AssistantAction.id == action_id, AssistantAction.owner_id == owner_id)
        .with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Action not found.")
    return row


async def _audit(
    db: AsyncSession,
    row: AssistantAction,
    action: str,
    *,
    reason_code: str | None = None,
) -> None:
    """Record that a change came through Vimo.

    The domain service records the change itself. Both events share the
    request's correlation ID. Arguments and chat text are never included.
    """
    await capture(
        db,
        actor_user_id=row.owner_id,
        action=action,
        entity_type="assistant_action",
        entity_id=row.id,
        target={"name": row.preview.get("title")},
        changes={"kind": row.kind},
        outcome="failed" if reason_code else "succeeded",
        reason_code=reason_code,
    )


async def confirm(
    db: AsyncSession, user: User, action_id: uuid.UUID, settings: Settings
) -> ActionRead:
    row = await _owned(db, user.id, action_id)
    now = await _now(db)
    if row.status != "pending" or row.expires_at <= now:
        # Replays of a decided action return its recorded state.
        read = action_read(row, now)
        await db.rollback()
        return read
    handler = HANDLERS.get(row.kind)
    permissions = frozenset(await get_user_permission_codes(db, user.id))
    if (
        handler is None
        or not handler.allowed(permissions)
        or not await capability_available(db, Capability.ACTIONS, permissions)
        or (
            handler.capability is not None
            and not await capability_available(db, handler.capability, permissions)
        )
    ):
        await db.rollback()
        raise HTTPException(403, "This change is no longer available for your account.")
    try:
        arguments = handler.arguments.model_validate(row.arguments)
    except ValidationError:
        await db.rollback()
        raise HTTPException(409, "This change can no longer be applied.") from None
    kind = row.kind
    row.status = "executing"
    row.decided_at = now
    if handler.audited:
        await _audit(db, row, "VIMO_ACTION_CONFIRMED")
    await db.commit()

    status, result = "failed", None
    reason_code: str | None = None
    try:
        async with get_session_factory()() as work:
            outcome = await handler.execute(
                work, ActionActor(user.id, permissions), arguments, settings
            )
        status, result = "completed", outcome.as_dict()
    except HTTPException as exc:
        reason_code = f"HTTP_{exc.status_code}"
        message = (
            exc.detail
            if isinstance(exc.detail, str) and 400 <= exc.status_code < 500
            else "The change could not be completed."
        )
        result = {"message": message, "href": None, "link_label": None}
    except Exception:
        logger.exception("vimo_action_failed kind=%s", kind)
        reason_code = "ACTION_ERROR"
        result = {
            "message": "The change could not be completed. Please try again later.",
            "href": None,
            "link_label": None,
        }
    finished = await db.scalar(
        select(AssistantAction).where(AssistantAction.id == action_id).with_for_update()
    )
    assert finished is not None
    finished.status = status
    finished.result = result
    if handler.audited and reason_code:
        await _audit(db, finished, "VIMO_ACTION_FAILED", reason_code=reason_code)
    await db.commit()
    logger.info("vimo_action_finished kind=%s outcome=%s", kind, status)
    return action_read(finished, await _now(db))


async def cancel(db: AsyncSession, user: User, action_id: uuid.UUID) -> ActionRead:
    row = await _owned(db, user.id, action_id)
    now = await _now(db)
    if row.status == "pending" and row.expires_at > now:
        row.status = "cancelled"
        row.decided_at = now
        await db.commit()
        return action_read(row, now)
    read = action_read(row, now)
    await db.rollback()
    return read


async def cancel_turn_actions(
    owner_id: uuid.UUID, conversation_id: uuid.UUID, turn_id: uuid.UUID
) -> None:
    """Withdraw offers from a turn that did not finish, so no orphan stays pending."""
    async with get_session_factory()() as db:
        await db.execute(
            update(AssistantAction)
            .where(
                AssistantAction.owner_id == owner_id,
                AssistantAction.conversation_id == conversation_id,
                AssistantAction.turn_id == turn_id,
                AssistantAction.status == "pending",
            )
            .values(status="cancelled", decided_at=func.clock_timestamp())
        )
        await db.commit()


async def actions_for_turns(
    db: AsyncSession,
    owner_id: uuid.UUID,
    conversation_id: uuid.UUID,
    turn_ids: list[uuid.UUID],
) -> dict[uuid.UUID, list[ActionRead]]:
    if not turn_ids:
        return {}
    rows = await db.scalars(
        select(AssistantAction)
        .where(
            AssistantAction.owner_id == owner_id,
            AssistantAction.conversation_id == conversation_id,
            AssistantAction.turn_id.in_(turn_ids),
        )
        .order_by(AssistantAction.created_at, AssistantAction.id)
    )
    now = await _now(db)
    grouped: dict[uuid.UUID, list[ActionRead]] = defaultdict(list)
    for row in rows:
        grouped[row.turn_id].append(action_read(row, now))
    return grouped
