"""Owner-scoped transcript reads and atomic turn state transitions."""

import base64
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import cast

from fastapi import HTTPException
from sqlalchemy import func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.models import (
    AssistantConversation as Conversation,
)
from app.modules.assistant.models import (
    AssistantConversationTurn as Turn,
)
from app.modules.assistant.schemas.assistant import (
    ContextChange,
    ConversationPage,
    ConversationRead,
    PersistentChatRequest,
    SavedTurn,
    SavedTurnStatus,
    TurnPage,
)
from app.modules.assistant.services.capability_access import (
    Capability,
    available_capabilities,
)
from app.modules.assistant.services.evidence import REPORT_EVIDENCE_KEYS
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.users.models import User
from app.modules.users.services.management_scope import allowed_user_ids

LEASE_DURATION = timedelta(seconds=240)
COMPACTION_RETRY_COOLDOWN = timedelta(minutes=1)
# Longer than one background summary may take; after that its worker has stopped.
COMPACTING_DURATION = timedelta(seconds=120)


@dataclass(frozen=True)
class Compaction:
    summary: str
    through: int


async def owned_conversation(
    db: AsyncSession,
    owner_id: uuid.UUID,
    conversation_id: uuid.UUID,
    *,
    lock: bool = False,
) -> Conversation:
    query = select(Conversation).where(
        Conversation.id == conversation_id, Conversation.owner_id == owner_id
    )
    if lock:
        # Sessions keep loaded rows after a commit; re-read under the lock.
        query = query.with_for_update().execution_options(populate_existing=True)
    row = await db.scalar(query)
    if row is None:
        raise HTTPException(404, "Conversation not found.")
    return row


async def _now(db: AsyncSession) -> datetime:
    return cast(datetime, await db.scalar(select(func.clock_timestamp())))


def _responding(conversation: Conversation, now: datetime) -> bool:
    return bool(
        conversation.active_turn_id
        and conversation.lease_expires_at
        and conversation.lease_expires_at > now
    )


async def _mark_context(
    db: AsyncSession,
    conversation_id: uuid.UUID,
    position: int,
    change: ContextChange | None,
) -> None:
    """Show in the chat, after this turn, that Vimo's memory of it changed."""
    await db.execute(
        update(Turn)
        .where(Turn.conversation_id == conversation_id, Turn.position == position)
        .values(context_change=change)
    )


def _apply(conversation: Conversation, compaction: Compaction) -> bool:
    """Never go back to a summary of fewer turns."""
    if compaction.through <= conversation.summarized_through:
        return False
    conversation.summary = compaction.summary
    conversation.summarized_through = compaction.through
    conversation.compaction_retry_after = None
    return True


async def begin_turn(
    db: AsyncSession, owner_id: uuid.UUID, data: PersistentChatRequest
) -> Conversation:
    if data.create:
        await db.execute(
            insert(Conversation)
            .values(
                id=data.conversation_id,
                owner_id=owner_id,
                title=" ".join(data.content.split())[:120],
                updated_at=func.clock_timestamp(),
            )
            .on_conflict_do_nothing(index_elements=[Conversation.id])
        )
    conversation = await owned_conversation(
        db, owner_id, data.conversation_id, lock=True
    )
    now = await _now(db)
    if await db.get(Turn, (conversation.id, data.turn_id)) is not None:
        raise HTTPException(
            409,
            "This message was already received. Reopen the conversation to see its status.",
        )
    if _responding(conversation, now):
        raise HTTPException(409, "Vimo is already responding in this conversation.")
    conversation.last_turn += 1
    conversation.active_turn_id = data.turn_id
    conversation.lease_expires_at = now + LEASE_DURATION
    conversation.updated_at = now
    db.add(
        Turn(
            conversation_id=conversation.id,
            id=data.turn_id,
            position=conversation.last_turn,
            prompt=data.content,
            submitted_at=now,
        )
    )
    await db.commit()
    return conversation


async def finish_turn(
    db: AsyncSession,
    owner_id: uuid.UUID,
    data: PersistentChatRequest,
    *,
    answer: str | None = None,
    evidence: dict | None = None,
    compaction: Compaction | None = None,
    compaction_failed: bool = False,
) -> bool:
    conversation = await owned_conversation(
        db, owner_id, data.conversation_id, lock=True
    )
    if conversation.active_turn_id != data.turn_id:
        return False
    now = await _now(db)
    if answer is not None:
        if not _responding(conversation, now):
            return False
        turn = await db.get(Turn, (conversation.id, data.turn_id))
        assert turn is not None
        turn.answer = answer.replace("\x00", "")
        turn.answered_at = now
        turn.evidence = evidence
        conversation.updated_at = now
    if compaction and _apply(conversation, compaction):
        # It was summarized before this reply, so the line goes above it.
        position = await db.scalar(
            select(Turn.position).where(
                Turn.conversation_id == conversation.id, Turn.id == data.turn_id
            )
        )
        if position:
            await _mark_context(db, conversation.id, position - 1, "compacted")
    elif compaction_failed:
        conversation.compaction_retry_after = now + COMPACTION_RETRY_COOLDOWN
    conversation.active_turn_id = None
    conversation.lease_expires_at = None
    await db.commit()
    return True


async def _idle_conversation(
    db: AsyncSession, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> tuple[Conversation, datetime]:
    conversation = await owned_conversation(db, owner_id, conversation_id, lock=True)
    now = await _now(db)
    if _responding(conversation, now):
        raise HTTPException(409, "Wait for Vimo to finish, then try again.")
    return conversation, now


async def claim_context(
    db: AsyncSession, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> tuple[Conversation, uuid.UUID]:
    """Hold the turn lease so no reply starts while the context is summarized."""
    conversation, now = await _idle_conversation(db, owner_id, conversation_id)
    claim = uuid.uuid4()
    conversation.active_turn_id = claim
    conversation.lease_expires_at = now + LEASE_DURATION
    await db.commit()
    return conversation, claim


async def save_compaction(
    db: AsyncSession,
    owner_id: uuid.UUID,
    conversation_id: uuid.UUID,
    claim: uuid.UUID,
    compaction: Compaction,
) -> bool:
    """Store progress; False when the claim was lost and nothing was written."""
    conversation = await owned_conversation(db, owner_id, conversation_id, lock=True)
    held = conversation.active_turn_id == claim
    # A background summary may have saved more in the meantime; continue from it.
    if held and _apply(conversation, compaction):
        await _mark_context(db, conversation.id, conversation.last_turn, "compacted")
    await db.commit()
    return held


async def begin_background_compaction(db: AsyncSession, turn: Turn) -> None:
    """Record, under the conversation lock, that a worker is summarizing it."""
    turn.context_change = "compacting"
    await db.commit()


async def is_compacting(db: AsyncSession, conversation_id: uuid.UUID) -> bool:
    now = await _now(db)
    return bool(
        await db.scalar(
            select(Turn.id)
            .where(
                Turn.conversation_id == conversation_id,
                Turn.context_change == "compacting",
                Turn.answered_at > now - COMPACTING_DURATION,
            )
            .limit(1)
        )
    )


async def finish_background_compaction(
    db: AsyncSession,
    owner_id: uuid.UUID,
    conversation_id: uuid.UUID,
    turn_id: uuid.UUID,
    started_from: int,
    compaction: Compaction | None,
) -> bool:
    """Save a summary made beside the chat, unless the memory changed meanwhile."""
    conversation = await owned_conversation(db, owner_id, conversation_id, lock=True)
    saved = False
    if compaction is None:
        conversation.compaction_retry_after = await _now(db) + COMPACTION_RETRY_COOLDOWN
    elif conversation.summarized_through == started_from:
        saved = _apply(conversation, compaction)
    turn = await db.get(Turn, (conversation_id, turn_id), populate_existing=True)
    # Another window may have cleared the chat after this turn.
    if turn is not None and turn.context_change == "compacting":
        turn.context_change = "compacted" if saved else None
    await db.commit()
    return saved


async def release_context(
    db: AsyncSession,
    owner_id: uuid.UUID,
    conversation_id: uuid.UUID,
    claim: uuid.UUID,
) -> None:
    conversation = await owned_conversation(db, owner_id, conversation_id, lock=True)
    if conversation.active_turn_id == claim:
        conversation.active_turn_id = None
        conversation.lease_expires_at = None
    await db.commit()


async def clear_context(
    db: AsyncSession, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    """Forget earlier turns in model context; the transcript stays readable."""
    conversation, _ = await _idle_conversation(db, owner_id, conversation_id)
    conversation.summary = None
    conversation.summarized_through = conversation.last_turn
    conversation.compaction_retry_after = None
    await _mark_context(db, conversation.id, conversation.last_turn, "cleared")
    await db.commit()


async def list_conversations(
    db: AsyncSession,
    owner_id: uuid.UUID,
    limit: int,
    cursor: str | None,
    search: str = "",
) -> ConversationPage:
    query = select(Conversation.id, Conversation.title, Conversation.updated_at).where(
        Conversation.owner_id == owner_id
    )
    if search.strip():
        query = query.where(
            Conversation.title.icontains(search.strip(), autoescape=True)
        )
    if cursor:
        try:
            stamp, raw_id = base64.urlsafe_b64decode(cursor).decode().split("|")
            timestamp, conversation_id = (
                datetime.fromisoformat(stamp),
                uuid.UUID(raw_id),
            )
            if timestamp.utcoffset() is None:
                raise ValueError("Missing timezone")
            timestamp = timestamp.astimezone(UTC)
        except (ValueError, OverflowError):
            raise HTTPException(422, "Invalid conversation cursor.") from None
        query = query.where(
            tuple_(Conversation.updated_at, Conversation.id)
            < (timestamp, conversation_id)
        )
    rows = (
        await db.execute(
            query.order_by(
                Conversation.updated_at.desc(), Conversation.id.desc()
            ).limit(limit + 1)
        )
    ).all()
    items = [
        ConversationRead(id=row.id, title=row.title, updated_at=row.updated_at)
        for row in rows[:limit]
    ]
    next_cursor = None
    if len(rows) > limit:
        last = items[-1]
        next_cursor = base64.urlsafe_b64encode(
            f"{last.updated_at.isoformat()}|{last.id}".encode()
        ).decode()
    return ConversationPage(items=items, next_cursor=next_cursor)


async def rename_conversation(
    db: AsyncSession, owner_id: uuid.UUID, conversation_id: uuid.UUID, title: str
) -> None:
    conversation = await owned_conversation(db, owner_id, conversation_id, lock=True)
    conversation.title = title
    await db.commit()


RETIRED_ACTIONS = frozenset({"volunteer_shortlisting"})


@dataclass(frozen=True)
class ReplayAccess:
    """What the reader may see again from saved turns, computed from live access."""

    may_read_users: bool
    users: set[str]
    # Guides that are switched on for this person, with their current version.
    guides: dict[str, int]
    # Published documents this person may use, with their current version.
    documents: dict[str, str] = field(default_factory=dict)
    report_scope: str | None = None
    report_events: frozenset[str] = frozenset()
    managed_events: frozenset[str] = frozenset()
    capabilities: frozenset[Capability] = frozenset()

    def allows(self, evidence: dict | None) -> bool:
        if not evidence:
            return True
        # Turns from the retired shortlisting workflow are no longer replayed.
        if evidence.get("shortlist") or evidence.get("action") in RETIRED_ACTIONS:
            return False
        if REPORT_EVIDENCE_KEYS.intersection(evidence) and (
            not evidence.get("report_scope")
            or evidence["report_scope"] != self.report_scope
            or not self.report_events.issuperset(evidence.get("report_events") or [])
        ):
            return False
        managed = evidence.get("managed_events") or []
        if managed and (
            Capability.COORDINATION not in self.capabilities
            or not self.managed_events.issuperset(managed)
        ):
            return False
        requires_users = evidence.get("user_lookup") or evidence.get("users")
        return (
            (not requires_users or self.may_read_users)
            and self.users.issuperset(evidence.get("users", []))
            and self.documents.keys() >= evidence.get("documents", {}).keys()
            and self.guides.keys() >= evidence.get("guides", {}).keys()
        )


async def _visible_managed_events(
    db: AsyncSession, actor: User, recorded: list[dict]
) -> frozenset[str]:
    from app.modules.events.repositories.access import visible_event_ids
    from app.modules.events.services.event_access import event_visibility_context

    event_ids = {
        uuid.UUID(event_id)
        for evidence in recorded
        for event_id in evidence.get("managed_events") or []
    }
    if not event_ids:
        return frozenset()
    is_admin, can_review = await event_visibility_context(db, actor.id)
    visible = await visible_event_ids(
        db, actor.id, event_ids, is_admin=is_admin, can_review=can_review
    )
    return frozenset(str(event_id) for event_id in visible)


async def _usable_documents(
    db: AsyncSession, actor: User, document_ids: set[uuid.UUID]
) -> dict[str, str]:
    from app.modules.knowledge.repositories.search import usable_documents
    from app.modules.roles.repositories.roles import audience_role_ids

    if not document_ids:
        return {}
    role_ids = await audience_role_ids(db, actor.id)
    usable = await usable_documents(db, document_ids, role_ids)
    return {str(key): str(version) for key, version in usable.items()}


async def _usable_guides(
    db: AsyncSession, guide_ids: set[str], granted: set[str]
) -> dict[str, int]:
    from app.modules.knowledge.services.guides import usable_guides

    if not guide_ids:
        return {}
    usable = await usable_guides(db, granted)
    return {key: guide.version for key, guide in usable.items() if key in guide_ids}


async def replay_access(
    db: AsyncSession, actor: User, turns: list[Turn]
) -> ReplayAccess:
    evidence = [turn.evidence or {} for turn in turns]
    report_access = None
    report_scope = None
    report_events: set[str] = set()
    if any(recorded.get("report_scope") for recorded in evidence):
        from app.modules.reports.services.assistant_access import get_report_access
        from app.modules.reports.services.programme_analytics import visible_event_ids

        report_access = await get_report_access(db, actor)
        if report_access:
            report_scope = await report_access.digest(db)
            event_ids = {
                uuid.UUID(event_id)
                for recorded in evidence
                if recorded.get("report_scope") == report_scope
                for event_id in (recorded.get("report_events") or [])
            }
            report_events = await visible_event_ids(db, report_access.actor, event_ids)
    referenced_guides = {
        guide_id for recorded in evidence for guide_id in recorded.get("guides", {})
    }
    referenced_documents = {
        uuid.UUID(document_id)
        for recorded in evidence
        for document_id in recorded.get("documents", {})
    }
    referenced = {
        uuid.UUID(user_id)
        for recorded in evidence
        for user_id in recorded.get("users", [])
    }
    uses_users = referenced or any(recorded.get("user_lookup") for recorded in evidence)
    uses_managed_events = any(recorded.get("managed_events") for recorded in evidence)
    granted: set[str] = set()
    if report_access:
        granted = set(report_access.actor.permissions)
    elif referenced_guides or referenced_documents or uses_users or uses_managed_events:
        granted = await get_user_permission_codes(db, actor.id)
    requested = set()
    if referenced_guides or referenced_documents:
        requested.add(Capability.GUIDANCE)
    if report_access:
        requested.add(Capability.REPORTING)
    if uses_managed_events:
        requested.add(Capability.COORDINATION)
    capabilities = await available_capabilities(db, requested, granted)
    managed_events = (
        await _visible_managed_events(db, actor, evidence)
        if Capability.COORDINATION in capabilities and "events.read" in granted
        else frozenset()
    )
    access = ReplayAccess(
        may_read_users=False,
        users=set(),
        guides=await _usable_guides(db, referenced_guides, granted),
        documents=await _usable_documents(db, actor, referenced_documents),
        report_scope=report_scope,
        report_events=frozenset(report_events),
        managed_events=managed_events,
        capabilities=capabilities,
    )
    if not uses_users or "users.read" not in granted:
        return access
    try:
        scope = await allowed_user_ids(db, actor)
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return access
    if scope is not None:
        referenced.intersection_update(scope)
    users: Iterable[uuid.UUID] = (
        await db.scalars(
            select(User.id).where(User.id.in_(referenced), User.deleted_at.is_(None))
        )
        if referenced
        else []
    )
    return replace(
        access, may_read_users=True, users={str(user_id) for user_id in users}
    )


async def read_turns(
    db: AsyncSession,
    actor: User,
    conversation_id: uuid.UUID,
    limit: int,
    before: int | None,
) -> TurnPage:
    from app.modules.assistant.actions.service import actions_for_turns

    conversation = await owned_conversation(db, actor.id, conversation_id)
    query = select(Turn).where(Turn.conversation_id == conversation.id)
    if before is not None:
        query = query.where(Turn.position < before)
    rows = list(await db.scalars(query.order_by(Turn.position.desc()).limit(limit + 1)))
    page = rows[:limit]
    access = await replay_access(db, actor, page)
    actions = await actions_for_turns(
        db, actor.id, conversation.id, [turn.id for turn in page]
    )
    now = await _now(db)
    items = []
    for turn in reversed(page):
        restricted = not access.allows(turn.evidence)
        status = "complete"
        if restricted:
            status = "restricted"
        elif turn.answer is None:
            status = (
                "responding"
                if conversation.active_turn_id == turn.id
                and _responding(conversation, now)
                else "interrupted"
            )
        change = turn.context_change
        if change == "compacting" and (
            turn.answered_at is None or turn.answered_at <= now - COMPACTING_DURATION
        ):
            change = None
        items.append(
            SavedTurn(
                id=turn.id,
                prompt=turn.prompt,
                answer=None if restricted else turn.answer,
                status=cast("SavedTurnStatus", status),
                submitted_at=turn.submitted_at,
                answered_at=turn.answered_at,
                actions=[] if restricted else actions.get(turn.id, []),
                context_change=cast("ContextChange | None", change),
            )
        )
    return TurnPage(
        items=items, next_before=page[-1].position if len(rows) > limit else None
    )


async def delete_conversation(
    db: AsyncSession, owner_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    conversation = await owned_conversation(db, owner_id, conversation_id, lock=True)
    if _responding(conversation, await _now(db)):
        raise HTTPException(
            409, "Wait for Vimo to finish before deleting this conversation."
        )
    await db.delete(conversation)
    await db.commit()
