import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.modules.assistant.services import conversations
from app.modules.locations.models import Country, Location, LocationType
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.qualifications.models import Qualification
from app.modules.skills.models import Skill
from app.modules.users.models import User, UserStatus
from app.modules.volunteer_shortlists import report, selection, services
from app.modules.volunteer_shortlists.history import save_interpretation
from app.modules.volunteer_shortlists.intent import (
    IntentRequest,
    ProposedIntent,
    ShortlistIntent,
    resolve_proposal,
)
from app.modules.volunteer_shortlists.models import ShortlistSelectionResult
from app.modules.volunteer_shortlists.schemas import (
    MembershipInput,
    SelectionApply,
    SelectionCriteria,
    SelectionInput,
    ShortlistChatRef,
    ShortlistCreate,
)
from app.shared import PaginationParams


def make_user(*, enrolled=False):
    token = uuid.uuid4().hex[:16]
    return User(
        username=f"draw_{token}",
        email=f"draw-{token}@example.com",
        password_hash="synthetic-test-hash",
        status=UserStatus.ACTIVE,
        volunteer_enrolled_at=datetime.now(UTC) if enrolled else None,
    )


@pytest.mark.asyncio
async def test_shortlist_chat_resolves_every_selection_filter_against_live_catalogs(
    db_session,
):
    owner = make_user()
    country = Country(name="Fixture Country", structured_locations_enabled=True)
    institution_type = OrganizationType(name="Fixture School", code="FIXTURE_SCHOOL")
    qualification = Qualification(name="Fixture Diploma")
    skill = Skill(name="Fixture Coding")
    db_session.add_all([owner, country, institution_type, qualification, skill])
    await db_session.flush()
    location_type = LocationType(
        country_id=country.id,
        code="FIXTURE_DISTRICT",
        name="District",
        category="ADMINISTRATIVE",
        level_order=1,
    )
    institution = Organization(
        name="Fixture College of Innovation",
        acronym="FCI",
        organization_type_id=institution_type.id,
    )
    db_session.add_all([location_type, institution])
    await db_session.flush()
    location = Location(
        country_id=country.id,
        location_type_id=location_type.id,
        name="Fixture District",
    )
    db_session.add(location)
    await db_session.flush()
    actor = WorkflowActor(
        owner.id,
        frozenset({"volunteers.read_all", "hours.read", "skills.read"}),
        frozenset(),
        True,
    )
    shortlist = await services.create(
        db_session, actor, ShortlistCreate(name="Combined filters")
    )
    request = IntentRequest(
        request=(
            'Select 3 volunteers with skill "Fixture Coding" and between 20 and 40 verified hours from FCI '
            "and country Fixture Country and location Fixture District and qualification Fixture Diploma "
            "and min age criteria to 15 and max age to 24"
        )
    )
    proposed = await resolve_proposal(
        db_session,
        request,
        ProposedIntent(
            outcome="match",
            skills=["Fixture Coding"],
            min_hours="20",
            max_hours="40",
            affiliation="FCI",
            country="Fixture Country",
            location="Fixture District",
            qualification="Fixture Diploma",
            min_age=15,
            max_age=24,
            method="draw",
            capacity=3,
        ),
        "volunteer",
        actor.permissions,
        actor.user_id,
    )
    assert proposed.outcome == "match"
    criteria = SelectionCriteria(
        **proposed.additional_criteria,
        skill_id=proposed.skill_id,
        min_hours=proposed.min_hours,
        max_hours=proposed.max_hours,
    )
    assert criteria == SelectionCriteria(
        country_id=country.id,
        location_id=location.id,
        organization_id=institution.id,
        qualification_id=qualification.id,
        skill_id=skill.id,
        min_age=15,
        max_age=24,
        min_hours=20,
        max_hours=40,
    )
    preview = await selection.preview(
        db_session,
        actor,
        shortlist.id,
        SelectionInput(
            version=shortlist.version,
            method="draw",
            capacity=3,
            criteria=criteria,
            rationale="Fixture policy",
        ),
    )
    assert preview.criteria_labels.keys() == SelectionCriteria.model_fields.keys()
    assert preview.criteria_labels["organization_id"] == institution.name
    scoped = await resolve_proposal(
        db_session,
        IntentRequest(request="Select 3 volunteers from FCI"),
        ProposedIntent(outcome="match", affiliation="FCI", capacity=3),
        "volunteer",
        frozenset({"volunteers.read_scoped"}),
        owner.id,
    )
    assert scoped.outcome == "clarify"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "capacity", "selected_count"), [("all", None, 3), ("draw", 2, 2)]
)
async def test_automatic_selection_persists_one_reviewed_result(
    db_session, monkeypatch, method, capacity, selected_count
):
    owner, outsider = make_user(), make_user()
    volunteers = [make_user(enrolled=True) for _ in range(3)]
    db_session.add_all([owner, outsider, *volunteers])
    await db_session.commit()
    volunteer_ids = [person.id for person in volunteers]
    actor = WorkflowActor(
        owner.id, frozenset({"volunteers.read_all", "hours.read"}), frozenset(), True
    )
    stranger = WorkflowActor(outsider.id, actor.permissions, frozenset(), True)
    shortlist = await services.create(
        db_session, actor, ShortlistCreate(name="First aid <team>")
    )
    policy = SelectionInput(
        version=shortlist.version, method=method, capacity=capacity, criteria={}
    )
    preview = await selection.preview(db_session, actor, shortlist.id, policy)
    assert (preview.eligible_count, preview.selected_count) == (3, selected_count)
    hours_required = await selection.preview(
        db_session,
        actor,
        shortlist.id,
        SelectionInput(
            version=shortlist.version,
            method="all",
            criteria={"max_hours": 0},
        ),
    )
    assert hours_required.eligible_count == 0
    assert hours_required.missing_evidence_count == 3

    request = SelectionApply(
        **policy.model_dump(), run_id=uuid.uuid4(), preview_digest=preview.digest
    )
    late = make_user(enrolled=True)
    db_session.add(late)
    await db_session.commit()
    late_id = late.id
    with pytest.raises(HTTPException, match="eligible pool changed"):
        await selection.apply(db_session, actor, shortlist.id, request)
    assert await selection.get_run(db_session, shortlist.id) is None
    await db_session.delete(await db_session.get(User, late_id))
    await db_session.commit()

    conversation_id = uuid.uuid4()
    await save_interpretation(
        db_session,
        actor,
        shortlist.id,
        IntentRequest(
            request="Can you select 4 instead?",
            history=ShortlistChatRef(
                conversation_id=conversation_id, turn_id=uuid.uuid4(), create=True
            ),
        ),
        ShortlistIntent(outcome="match", method="draw", capacity=4),
    )
    chat_ref = ShortlistChatRef(conversation_id=conversation_id, turn_id=request.run_id)
    result = await selection.apply(
        db_session, actor, shortlist.id, request, chat_ref=chat_ref
    )
    assert result == await selection.apply(
        db_session, actor, shortlist.id, request, chat_ref=chat_ref
    )
    live_permissions = AsyncMock(return_value=set(actor.permissions))
    monkeypatch.setattr(conversations, "get_user_permission_codes", live_permissions)
    await db_session.refresh(owner)
    await db_session.refresh(outsider)
    transcript = await conversations.read_turns(
        db_session, owner, conversation_id, 20, None
    )
    assert [turn.prompt for turn in transcript.items] == [
        "Can you select 4 instead?",
        "Run selection",
    ]
    assert transcript.items[0].shortlist["intent"]["capacity"] == 4
    assert transcript.items[1].shortlist["run"]["id"] == str(result.id)
    with pytest.raises(HTTPException, match="Conversation not found"):
        await conversations.read_turns(db_session, outsider, conversation_id, 20, None)
    live_permissions.return_value = set()
    restricted = await conversations.read_turns(
        db_session, owner, conversation_id, 20, None
    )
    assert all(
        turn.status == "restricted" and turn.shortlist is None
        for turn in restricted.items
    )
    with pytest.raises(HTTPException) as stale:
        await selection.apply(
            db_session,
            actor,
            shortlist.id,
            request.model_copy(update={"run_id": uuid.uuid4()}),
        )
    assert stale.value.status_code == 409

    run = await selection.get_run(db_session, shortlist.id)
    positions = list(
        await db_session.scalars(
            select(ShortlistSelectionResult.volunteer_user_id)
            .where(ShortlistSelectionResult.run_id == result.id)
            .order_by(ShortlistSelectionResult.position)
        )
    )
    assert positions == selection.order_pool(
        volunteer_ids, bytes.fromhex(run.seed) if run.seed else None
    )
    row = await services.retrieve(db_session, actor, shortlist.id)
    current = await services.repo.read(db_session, actor, row)
    assert current.selection == result
    assert current.volunteer_count == selected_count
    with pytest.raises(HTTPException, match="membership is locked"):
        await services.change_members(
            db_session,
            actor,
            shortlist.id,
            MembershipInput(version=current.version, volunteer_ids=positions[:1]),
            add=False,
        )

    with pytest.raises(HTTPException, match="Shortlist not found"):
        await report.download(db_session, stranger, shortlist.id)
    with pytest.raises(HTTPException, match="Shortlist not found"):
        await selection.list_results(
            db_session, stranger, shortlist.id, "selected", PaginationParams()
        )
    selected_user = await db_session.get(User, positions[0])
    removed_name = selected_user.username
    selected_user.volunteer_enrolled_at = None
    await db_session.commit()

    for group, expected in (
        ("selected", list(range(2, selected_count + 1))),
        ("waitlist", list(range(selected_count + 1, 4))),
    ):
        rows, meta = await selection.list_results(
            db_session, actor, shortlist.id, group, PaginationParams(page_size=1)
        )
        assert [row["position"] for row in rows] == expected[:1]
        assert meta.total_items == len(expected)
        assert all(row["username"] != removed_name for row in rows)

    async def render(document, *, landscape):
        assert not landscape
        assert str(result.id) in document and "UTC" in document
        assert "First aid &lt;team&gt;" in document
        assert "1 historical records unavailable" in document
        assert removed_name not in document
        assert ("Waitlist 1" in document) == (method == "draw")
        return b"%PDF"

    monkeypatch.setattr(report, "render_certificate_pdf", render)
    assert await report.download(db_session, actor, shortlist.id) == (
        result.id,
        b"%PDF",
    )
    revised = SelectionInput(
        version=current.version,
        previous_run_id=result.id,
        method="all" if method == "draw" else "draw",
        capacity=None if method == "draw" else 1,
        criteria={},
    )
    revision_preview = await selection.preview(db_session, actor, shortlist.id, revised)
    revision_request = SelectionApply(
        **revised.model_dump(),
        run_id=uuid.uuid4(),
        preview_digest=revision_preview.digest,
    )
    second = await selection.apply(db_session, actor, shortlist.id, revision_request)
    assert (await selection.get_run(db_session, shortlist.id)).id == second.id
    assert await report.download(db_session, actor, shortlist.id, result.id) == (
        result.id,
        b"%PDF",
    )
    assert await selection.apply(db_session, actor, shortlist.id, request) == result
    with pytest.raises(HTTPException) as stale_revision:
        await selection.apply(
            db_session,
            actor,
            shortlist.id,
            revision_request.model_copy(update={"run_id": uuid.uuid4()}),
        )
    assert stale_revision.value.status_code == 409
