"""Owner-scoped transcript reads and atomic turn state transitions."""

import base64
import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import cast

from fastapi import HTTPException
from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.agent.capabilities import SHORTLIST_PERMISSIONS
from app.modules.assistant.guidance import search
from app.modules.assistant.models import (
    AssistantConversation as Conversation,
)
from app.modules.assistant.models import (
    AssistantConversationTurn as Turn,
)
from app.modules.assistant.schemas import (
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
from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.organizations.models import Organization
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.users.models import User
from app.modules.users.services.management_scope import allowed_user_ids
from app.modules.volunteer_shortlists.models import VolunteerShortlist
from app.modules.volunteer_shortlists.schemas import ShortlistChatRef

LEASE_DURATION = timedelta(seconds=240)
COMPACTION_RETRY_COOLDOWN = timedelta(minutes=1)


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


async def append_shortlist_turn(
    db: AsyncSession,
    owner_id: uuid.UUID,
    ref: ShortlistChatRef,
    shortlist_id: uuid.UUID,
    *,
    prompt: str,
    answer: str,
    details: dict,
    permissions: list[str] | None = None,
    organization_id: uuid.UUID | None = None,
    hide_prompt: bool = False,
    elapsed: timedelta = timedelta(),
) -> None:
    """Append a completed workflow turn within the caller's transaction."""
    if ref.create:
        await db.execute(
            insert(Conversation)
            .values(
                id=ref.conversation_id,
                owner_id=owner_id,
                title="Volunteer shortlisting",
                updated_at=func.clock_timestamp(),
            )
            .on_conflict_do_nothing(index_elements=[Conversation.id])
        )
    row = await owned_conversation(db, owner_id, ref.conversation_id, lock=True)
    now = await _now(db)
    evidence = {
        "action": "volunteer_shortlisting",
        "shortlist": {"id": str(shortlist_id), **details},
        "permissions": permissions or [],
        "organization_id": str(organization_id) if organization_id else None,
        "hide_prompt": hide_prompt and not ref.create,
    }
    existing = await db.get(Turn, (row.id, ref.turn_id))
    if existing is not None:
        if existing.evidence != evidence or existing.prompt != prompt:
            raise HTTPException(409, "This shortlist message was already received.")
        return
    if _responding(row, now):
        raise HTTPException(409, "Vimo is already responding in this conversation.")
    row.last_turn += 1
    row.updated_at = now
    db.add(
        Turn(
            conversation_id=row.id,
            id=ref.turn_id,
            position=row.last_turn,
            prompt=prompt.replace("\x00", ""),
            answer=answer.replace("\x00", ""),
            submitted_at=now - elapsed,
            answered_at=now,
            evidence=evidence,
        )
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
    if compaction and compaction.through > conversation.summarized_through:
        conversation.summary = compaction.summary
        conversation.summarized_through = compaction.through
        conversation.compaction_retry_after = None
    elif compaction_failed:
        conversation.compaction_retry_after = now + COMPACTION_RETRY_COOLDOWN
    conversation.active_turn_id = None
    conversation.lease_expires_at = None
    await db.commit()
    return True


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


@dataclass(frozen=True)
class ReplayAccess:
    may_read_users: bool
    users: set[str]
    guides: dict[str, int]
    may_shortlist: bool = False
    shortlists: set[str] = field(default_factory=set)
    permissions: set[str] = field(default_factory=set)
    organizations: set[str] = field(default_factory=set)
    report_scope: str | None = None
    report_events: set[str] = field(default_factory=set)
    capabilities: frozenset[Capability] = frozenset()

    def allows(self, evidence: dict | None) -> bool:
        if not evidence:
            return True
        if REPORT_EVIDENCE_KEYS.intersection(evidence) and (
            not evidence.get("report_scope")
            or evidence["report_scope"] != self.report_scope
            or not self.report_events.issuperset(evidence.get("report_events") or [])
        ):
            return False
        shortlist = evidence.get("shortlist")
        if shortlist:
            return (
                self.may_shortlist
                and shortlist["id"] in self.shortlists
                and self.permissions.issuperset(evidence.get("permissions", []))
                and (
                    not evidence.get("organization_id")
                    or evidence["organization_id"] in self.organizations
                )
            )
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
    evidence = [turn.evidence or {} for turn in turns]
    report_access = None
    report_scope = None
    report_events: set[str] = set()
    if any(recorded.get("report_scope") for recorded in evidence):
        from app.modules.reports.assistant import get_report_access
        from app.modules.reports.programme_analytics import visible_event_ids

        report_access = await get_report_access(db, actor)
        if report_access:
            report_scope = await report_access.digest(db)
            event_ids = {
                uuid.UUID(event_id)
                for turn in turns
                if (turn.evidence or {}).get("report_scope") == report_scope
                for event_id in ((turn.evidence or {}).get("report_events") or [])
            }
            report_events = await visible_event_ids(
                db, report_access.actor, event_ids
            )
    referenced_guides = {
        guide_id
        for turn in turns
        for guide_id in (turn.evidence or {}).get("guides", {})
    }
    referenced = {
        uuid.UUID(user_id)
        for turn in turns
        for user_id in (turn.evidence or {}).get("users", [])
    }
    uses_users = referenced or any(
        (turn.evidence or {}).get("user_lookup") for turn in turns
    )
    uses_shortlists = any(
        recorded.get("shortlist") or recorded.get("action") == "volunteer_shortlisting"
        for recorded in evidence
    )
    granted = set()
    if report_access:
        granted = set(report_access.actor.permissions)
    elif referenced_guides or uses_users or uses_shortlists:
        granted = await get_user_permission_codes(db, actor.id)
    may_shortlist = bool(SHORTLIST_PERMISSIONS.intersection(granted))
    requested = set()
    if referenced_guides:
        requested.add(Capability.GUIDANCE)
    if report_access:
        requested.add(Capability.REPORTING)
    if uses_shortlists and may_shortlist:
        requested.add(Capability.SHORTLISTING)
    capabilities = await available_capabilities(db, requested, granted)
    organization_ids = {
        uuid.UUID(turn.evidence["organization_id"])
        for turn in turns
        if (turn.evidence or {}).get("organization_id")
    }
    organizations = set()
    if organization_ids and may_shortlist:
        organizations_query = select(Organization.id).where(
            Organization.id.in_(organization_ids)
        )
        if "volunteers.read_all" not in granted:
            organizations_query = organizations_query.where(
                managed_organization_scope(actor.id)
            )
        organizations = {
            str(identifier) for identifier in await db.scalars(organizations_query)
        }
    shortlist_ids = {
        uuid.UUID(turn.evidence["shortlist"]["id"])
        for turn in turns
        if (turn.evidence or {}).get("shortlist")
    }
    shortlists = (
        {
            str(identifier)
            for identifier in await db.scalars(
                select(VolunteerShortlist.id).where(
                    VolunteerShortlist.id.in_(shortlist_ids),
                    VolunteerShortlist.owner_user_id == actor.id,
                    VolunteerShortlist.kind == "volunteer",
                )
            )
        }
        if shortlist_ids and may_shortlist
        else set()
    )
    guides = {
        guide.id: guide.version
        for guide in search.GUIDES
        if guide.id in referenced_guides and search.allowed(guide, granted)
    }
    access = ReplayAccess(
        may_read_users=False,
        users=set(),
        guides=guides,
        may_shortlist=may_shortlist,
        shortlists=shortlists,
        permissions=granted,
        organizations=organizations,
        report_scope=report_scope,
        report_events=report_events,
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
    conversation = await owned_conversation(db, actor.id, conversation_id)
    query = select(Turn).where(Turn.conversation_id == conversation.id)
    if before is not None:
        query = query.where(Turn.position < before)
    rows = list(await db.scalars(query.order_by(Turn.position.desc()).limit(limit + 1)))
    page = rows[:limit]
    access = await replay_access(db, actor, page)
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
        items.append(
            SavedTurn(
                id=turn.id,
                prompt=""
                if restricted and (turn.evidence or {}).get("shortlist")
                else turn.prompt,
                answer=None if restricted else turn.answer,
                status=cast("SavedTurnStatus", status),
                submitted_at=turn.submitted_at,
                answered_at=turn.answered_at,
                shortlist=None
                if restricted
                else (turn.evidence or {}).get("shortlist"),
                hide_prompt=(
                    bool((turn.evidence or {}).get("hide_prompt"))
                    or (restricted and bool((turn.evidence or {}).get("shortlist")))
                ),
                capability=(
                    "volunteer_shortlisting"
                    if not restricted
                    and Capability.SHORTLISTING in access.capabilities
                    and (turn.evidence or {}).get("action") == "volunteer_shortlisting"
                    else None
                ),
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
