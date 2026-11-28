"""Permission-scoped user lookup and reviewable, one-time name changes."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.models import (
    AssistantConversationTurn,
    AssistantNameProposal,
)
from app.modules.assistant.schemas import ProposedName
from app.modules.permissions.services.authorization import (
    get_current_user,
    has_permission,
)
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import get_managed_user
from app.modules.users.schemas import ManagedUserUpdate
from app.modules.users.services.management import get_users, update_user
from app.modules.users.services.management_scope import (
    allowed_user_ids,
    require_target,
    require_write,
)
from app.shared import PaginationParams


async def actor_with_permissions(
    db: AsyncSession,
    credentials: HTTPAuthorizationCredentials,
    settings: Settings,
    *permissions: str,
) -> User:
    actor = await get_current_user(credentials, db, settings)
    for permission in permissions:
        if not await has_permission(db, actor.id, permission):
            raise HTTPException(
                403, "You do not have permission to manage these users."
            )
    return actor


def _snapshot(user: User) -> dict:
    profile = user.profile
    return {
        "username": user.username,
        "first_name": profile.first_name if profile else None,
        "middle_name": profile.middle_name if profile else None,
        "last_name": profile.last_name if profile else None,
        "full_name": profile.full_name if profile else None,
    }


async def search_users(db: AsyncSession, actor: User, query: str) -> dict:
    query = query.strip()
    if len(query) < 2 or len(query) > 100:
        raise HTTPException(422, "Search must contain 2 to 100 characters.")
    scoped_ids = await allowed_user_ids(db, actor)
    users, meta = await get_users(
        db,
        PaginationParams(page=1, page_size=10),
        query,
        None,
        None,
        None,
        None,
        "created_at",
        "desc",
        scoped_ids=scoped_ids,
    )
    return {
        "users": [
            {"id": str(user.id), "username": user.username, "name": user.full_name}
            for user in users
        ],
        "has_more": meta.has_next,
    }


async def propose_name(
    db: AsyncSession, actor: User, target_id: uuid.UUID, proposed: ProposedName
) -> dict:
    await require_target(db, actor, target_id)
    user = await get_managed_user(db, target_id)
    if user is None:
        raise HTTPException(404, "User not found")
    await require_write(
        db,
        actor,
        None,
        user.profile.location_id if user.profile else None,
        target=user.id,
    )
    old = _snapshot(user)
    new = proposed.model_dump()
    if all(old[field] == new[field] for field in new) and old["full_name"] is None:
        raise HTTPException(422, "The requested name is unchanged.")
    await db.execute(
        delete(AssistantNameProposal).where(
            AssistantNameProposal.actor_user_id == actor.id,
            AssistantNameProposal.expires_at < datetime.now(UTC),
            ~select(AssistantConversationTurn.id)
            .where(AssistantConversationTurn.proposal_id == AssistantNameProposal.id)
            .exists(),
        )
    )
    proposal = AssistantNameProposal(
        id=uuid.uuid4(),
        actor_user_id=actor.id,
        target_user_id=user.id,
        original=old,
        proposed=new,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
        status="pending",
    )
    db.add(proposal)
    await db.commit()
    return {
        "proposal_id": str(proposal.id),
        "username": user.username,
        "current_name": old["full_name"]
        or " ".join(
            x for x in (old["first_name"], old["middle_name"], old["last_name"]) if x
        ),
        "proposed_name": " ".join(x for x in new.values() if x),
        "expires_at": proposal.expires_at.isoformat(),
    }


async def decide_name(
    db: AsyncSession, actor: User, proposal_id: uuid.UUID, approve: bool
) -> dict:
    proposal = await db.scalar(
        select(AssistantNameProposal)
        .where(
            AssistantNameProposal.id == proposal_id,
            AssistantNameProposal.actor_user_id == actor.id,
        )
        .with_for_update()
    )
    if proposal is None:
        raise HTTPException(404, "Proposal not found")
    if proposal.status == ("applied" if approve else "rejected"):
        return {"status": proposal.status}
    if proposal.status != "pending":
        raise HTTPException(409, "This proposal has already been processed.")
    if proposal.expires_at <= datetime.now(UTC):
        raise HTTPException(
            410, "This proposal has expired. Ask Vimo to prepare it again."
        )
    if not approve:
        proposal.status = "rejected"
        await db.commit()
        return {"status": "rejected"}
    await require_target(db, actor, proposal.target_user_id)
    user = await get_managed_user(db, proposal.target_user_id, for_update=True)
    if user is None:
        raise HTTPException(404, "User not found")
    await db.scalar(
        select(UserProfile)
        .where(UserProfile.user_id == user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if _snapshot(user) != proposal.original:
        raise HTTPException(
            409,
            "The name changed since this proposal was prepared. Ask Vimo to prepare it again.",
        )
    # update_user enforces the write scope, preserves current identity and role,
    # writes the existing audit event and commits this proposal in the same transaction.
    data = ManagedUserUpdate(
        email=user.email, username=user.username, role_id=None, **proposal.proposed
    )
    proposal.status = "applied"
    result = await update_user(db, user.id, data, actor)
    return {"status": "applied", "name": result.full_name, "username": result.username}
