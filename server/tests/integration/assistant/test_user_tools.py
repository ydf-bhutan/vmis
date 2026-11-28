import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.modules.assistant.models import AssistantNameProposal
from app.modules.assistant.schemas import ProposedName
from app.modules.assistant.services import user_tools
from app.modules.onboarding.models import AuditLog
from app.modules.users.models import UserProfile
from tests.support.factories import make_user


@pytest.mark.asyncio
async def test_name_proposal_needs_approval_and_cannot_be_replayed(
    db_session, monkeypatch
):
    actor = make_user(
        username=f"admin-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    target = make_user(
        username=f"user-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    target.profile = UserProfile(first_name="Before", last_name="Name")
    db_session.add_all([actor, target])
    await db_session.commit()

    async def allowed(*args, **kwargs):
        return None

    monkeypatch.setattr(user_tools, "require_target", allowed)
    monkeypatch.setattr(user_tools, "require_write", allowed)
    monkeypatch.setattr(
        "app.modules.users.services.management_scope.require_write", allowed
    )
    proposal = await user_tools.propose_name(
        db_session, actor, target.id, ProposedName(first_name="After", last_name="Name")
    )
    assert target.profile.first_name == "Before"
    result = await user_tools.decide_name(
        db_session, actor, uuid.UUID(proposal["proposal_id"]), True
    )
    assert result["status"] == "applied"
    assert target.profile.first_name == "After"
    assert (
        await db_session.scalar(
            select(AuditLog).where(
                AuditLog.entity_id == target.id, AuditLog.action == "UPDATED"
            )
        )
    ) is not None
    replay = await user_tools.decide_name(
        db_session, actor, uuid.UUID(proposal["proposal_id"]), True
    )
    assert replay["status"] == "applied"


@pytest.mark.asyncio
async def test_proposal_cannot_be_approved_by_another_actor_or_after_name_change(
    db_session, monkeypatch
):
    actor = make_user(
        username=f"admin-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    other = make_user(
        username=f"other-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    target = make_user(
        username=f"user-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    target.profile = UserProfile(first_name="Before")
    db_session.add_all([actor, other, target])
    await db_session.commit()

    async def allowed(*args, **kwargs):
        return None

    monkeypatch.setattr(user_tools, "require_target", allowed)
    monkeypatch.setattr(user_tools, "require_write", allowed)
    proposal = await user_tools.propose_name(
        db_session, actor, target.id, ProposedName(first_name="After")
    )
    proposal_id = uuid.UUID(proposal["proposal_id"])
    with pytest.raises(HTTPException) as exc:
        await user_tools.decide_name(db_session, other, proposal_id, True)
    assert exc.value.status_code == 404
    target.profile.first_name = "Changed"
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await user_tools.decide_name(db_session, actor, proposal_id, True)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_rejected_expired_and_unscoped_proposals_do_not_update(
    db_session, monkeypatch
):
    actor = make_user(
        username=f"admin-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    target = make_user(
        username=f"user-{uuid.uuid4().hex[:10]}",
        email=f"{uuid.uuid4().hex}@example.com",
    )
    target.profile = UserProfile(first_name="Before")
    db_session.add_all([actor, target])
    await db_session.commit()

    async def allowed(*args, **kwargs):
        return None

    monkeypatch.setattr(user_tools, "require_target", allowed)
    monkeypatch.setattr(user_tools, "require_write", allowed)
    value = await user_tools.propose_name(
        db_session, actor, target.id, ProposedName(first_name="After")
    )
    proposal_id = uuid.UUID(value["proposal_id"])
    assert (await user_tools.decide_name(db_session, actor, proposal_id, False))[
        "status"
    ] == "rejected"
    with pytest.raises(HTTPException) as exc:
        await user_tools.decide_name(db_session, actor, proposal_id, True)
    assert exc.value.status_code == 409
    value = await user_tools.propose_name(
        db_session, actor, target.id, ProposedName(first_name="After")
    )
    proposal = await db_session.get(
        AssistantNameProposal, uuid.UUID(value["proposal_id"])
    )
    proposal.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.flush()
    with pytest.raises(HTTPException) as exc:
        await user_tools.decide_name(db_session, actor, proposal.id, True)
    assert exc.value.status_code == 410
    assert target.profile.first_name == "Before"
