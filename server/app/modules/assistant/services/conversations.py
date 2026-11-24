"""Owner-scoped transcript reads and atomic turn state transitions."""

import base64
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast

from fastapi import HTTPException
from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.guidance import search
from app.modules.assistant.models import (
    AssistantConversation as Conversation,
)
from app.modules.assistant.models import (
    AssistantConversationTurn as Turn,
)
from app.modules.assistant.models import (
    AssistantNameProposal,
)
from app.modules.assistant.schemas import (
    ConversationPage,
    ConversationRead,
    PersistentChatRequest,
    SavedProposal,
    SavedProposalStatus,
    SavedTurn,
    SavedTurnStatus,
    TurnPage,
)
from app.modules.permissions.services.authorization import has_permission
from app.modules.users.models import User
from app.modules.users.services.management_scope import allowed_user_ids, require_target

LEASE_DURATION = timedelta(seconds=240)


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
    row = await db.scalar(query.with_for_update() if lock else query)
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
    proposal_id: uuid.UUID | None = None,
    compaction: Compaction | None = None,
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
        turn.evidence = evidence
        turn.proposal_id = proposal_id
        conversation.updated_at = now
    if compaction and compaction.through > conversation.summarized_through:
        conversation.summary = compaction.summary
        conversation.summarized_through = compaction.through
    conversation.active_turn_id = None
    conversation.lease_expires_at = None
    await db.commit()
    return True


async def list_conversations(
    db: AsyncSession, owner_id: uuid.UUID, limit: int, cursor: str | None
) -> ConversationPage:
    query = select(Conversation.id, Conversation.title, Conversation.updated_at).where(
        Conversation.owner_id == owner_id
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


@dataclass(frozen=True)
class ReplayAccess:
    may_read_users: bool
    users: set[str]
    guides: dict[str, int]

    def allows(self, evidence: dict | None) -> bool:
        if not evidence:
            return True
        requires_users = evidence.get("user_lookup") or evidence.get("users")
        return (
            (not requires_users or self.may_read_users)
            and self.users.issuperset(evidence.get("users", []))
            and all(
                self.guides.get(key) == version
                for key, version in evidence.get("guides", {}).items()
            )
        )


async def replay_access(
    db: AsyncSession, actor: User, turns: list[Turn]
) -> ReplayAccess:
    permissions = {
        permission
        for turn in turns
        for guide in search.GUIDES
        if guide.id in (turn.evidence or {}).get("guides", {})
        for permission in guide.permissions
    }
    granted = {
        permission
        for permission in permissions
        if await has_permission(db, actor.id, permission)
    }
    guides = {
        guide.id: guide.version
        for guide in search.GUIDES
        if search.allowed(guide, granted)
    }
    referenced = {
        uuid.UUID(user_id)
        for turn in turns
        for user_id in (turn.evidence or {}).get("users", [])
    }
    uses_users = referenced or any(
        (turn.evidence or {}).get("user_lookup") for turn in turns
    )
    if not uses_users or not await has_permission(db, actor.id, "users.read"):
        return ReplayAccess(False, set(), guides)
    try:
        scope = await allowed_user_ids(db, actor)
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return ReplayAccess(False, set(), guides)
    if scope is not None:
        referenced.intersection_update(scope)
    users: Iterable[uuid.UUID] = (
        await db.scalars(
            select(User.id).where(User.id.in_(referenced), User.deleted_at.is_(None))
        )
        if referenced
        else []
    )
    return ReplayAccess(True, {str(user_id) for user_id in users}, guides)


async def _saved_proposal(
    db: AsyncSession, actor: User, proposal: AssistantNameProposal, now: datetime
) -> SavedProposal | None:
    try:
        await require_target(db, actor, proposal.target_user_id)
    except HTTPException as exc:
        if exc.status_code not in (403, 404):
            raise
        return None
    status = proposal.status
    if status == "pending" and proposal.expires_at <= now:
        status = "expired"
    return SavedProposal(
        proposal_id=proposal.id,
        username=proposal.original["username"],
        current_name=proposal.original.get("full_name")
        or " ".join(
            proposal.original[key]
            for key in ("first_name", "middle_name", "last_name")
            if proposal.original.get(key)
        ),
        proposed_name=" ".join(
            proposal.proposed[key]
            for key in ("first_name", "middle_name", "last_name")
            if proposal.proposed.get(key)
        ),
        expires_at=proposal.expires_at,
        status=cast("SavedProposalStatus", status),
    )


async def read_turns(
    db: AsyncSession,
    actor: User,
    conversation_id: uuid.UUID,
    limit: int,
    before: int | None,
) -> TurnPage:
    conversation = await owned_conversation(db, actor.id, conversation_id)
    query = select(Turn).where(Turn.conversation_id == conversation.id)
    if before is not None:
        query = query.where(Turn.position < before)
    rows = list(await db.scalars(query.order_by(Turn.position.desc()).limit(limit + 1)))
    page = rows[:limit]
    access = await replay_access(db, actor, page)
    proposal_ids = [turn.proposal_id for turn in page if turn.proposal_id]
    proposals = (
        {
            row.id: row
            for row in await db.scalars(
                select(AssistantNameProposal).where(
                    AssistantNameProposal.id.in_(proposal_ids),
                    AssistantNameProposal.actor_user_id == actor.id,
                )
            )
        }
        if proposal_ids
        else {}
    )
    now = await _now(db)
    items = []
    for turn in reversed(page):
        restricted = not access.allows(turn.evidence)
        status = "complete"
        proposal = None
        if restricted:
            status = "restricted"
        elif turn.answer is None:
            status = (
                "responding"
                if conversation.active_turn_id == turn.id
                and _responding(conversation, now)
                else "interrupted"
            )
        elif turn.proposal_id and turn.proposal_id in proposals:
            proposal = await _saved_proposal(
                db, actor, proposals[turn.proposal_id], now
            )
        items.append(
            SavedTurn(
                id=turn.id,
                prompt=turn.prompt,
                answer=None if restricted else turn.answer,
                status=cast("SavedTurnStatus", status),
                proposal=proposal,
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
