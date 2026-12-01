import uuid
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException, Response

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.volunteer_shortlists import routers
from app.shared import PaginationParams


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("skill_id", "min_hours", "max_hours"),
    [
        (uuid.uuid4(), None, None),
        (None, Decimal(1), None),
        (None, None, Decimal(5)),
    ],
)
async def test_sensitive_filters_require_their_permissions(
    monkeypatch, skill_id, min_hours, max_hours
):
    retrieve = AsyncMock()
    query = AsyncMock()
    monkeypatch.setattr(routers.service, "retrieve", retrieve)
    monkeypatch.setattr(routers.repo, "list_candidates", query)
    actor = WorkflowActor(
        user_id=uuid.uuid4(),
        permissions=frozenset({"volunteers.read_all"}),
        roles=frozenset(),
        email_verified=True,
    )
    with pytest.raises(HTTPException) as error:
        await routers.candidates(
            identifier=uuid.uuid4(),
            response=Response(),
            search=None,
            view="all",
            skill_id=skill_id,
            min_hours=min_hours,
            max_hours=max_hours,
            actor=actor,
            db=None,
            pagination=PaginationParams(),
        )
    assert error.value.status_code == 403
    retrieve.assert_awaited_once()
    query.assert_not_awaited()


@pytest.mark.asyncio
async def test_organization_filter_rejects_out_of_scope_organization(monkeypatch):
    monkeypatch.setattr(routers.service, "retrieve", AsyncMock())
    query = AsyncMock()
    monkeypatch.setattr(routers.repo, "list_candidates", query)
    actor = WorkflowActor(
        user_id=uuid.uuid4(),
        permissions=frozenset({"volunteers.read_scoped"}),
        roles=frozenset(),
        email_verified=True,
    )
    db = AsyncMock()
    db.scalar.return_value = None
    with pytest.raises(HTTPException) as error:
        await routers.candidates(
            identifier=uuid.uuid4(),
            response=Response(),
            search=None,
            organization_id=uuid.uuid4(),
            min_hours=None,
            max_hours=None,
            actor=actor,
            db=db,
            pagination=PaginationParams(),
        )
    assert error.value.status_code == 404
    query.assert_not_awaited()


@pytest.mark.asyncio
async def test_organization_filter_is_not_available_for_coordinators(monkeypatch):
    monkeypatch.setattr(routers.service, "retrieve", AsyncMock())
    with pytest.raises(HTTPException) as error:
        await routers.candidates(
            identifier=uuid.uuid4(),
            response=Response(),
            search=None,
            kind="coordinator",
            organization_id=uuid.uuid4(),
            min_hours=None,
            max_hours=None,
            actor=object(),
            db=None,
            pagination=PaginationParams(),
        )
    assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_candidate_filters_are_applied_before_pagination(monkeypatch):
    from sqlalchemy.dialects import postgresql

    from app.modules.volunteer_shortlists import repositories

    seen = {}

    async def paginate(db, statement, pagination):
        seen["query"] = statement
        return [], {"total_items": 0}

    monkeypatch.setattr(repositories, "paginate_statement", paginate)
    db = AsyncMock()
    db.scalars.return_value = []
    country, location, organization, qualification = (uuid.uuid4() for _ in range(4))
    actor = WorkflowActor(
        user_id=uuid.uuid4(),
        permissions=frozenset({"volunteers.read_all"}),
        roles=frozenset(),
        email_verified=True,
    )
    await repositories.list_candidates(
        db,
        actor,
        uuid.uuid4(),
        PaginationParams(),
        country_id=country,
        location_id=location,
        organization_id=organization,
        qualification_id=qualification,
        min_age=18,
        max_age=30,
    )
    compiled = seen["query"].compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "WITH RECURSIVE" in sql
    assert "user_profiles.current_country_id" in sql
    assert "user_profiles.current_location_id" in sql
    assert "organization_memberships" in sql
    assert "user_profiles.qualification_id" in sql
    assert "user_profiles.date_of_birth" in sql
    assert {country, location, organization, qualification, "ACTIVE", 18, 30} <= set(
        compiled.params.values()
    )


@pytest.mark.asyncio
async def test_invalid_age_range_is_rejected(monkeypatch):
    monkeypatch.setattr(routers.service, "retrieve", AsyncMock())
    query = AsyncMock()
    monkeypatch.setattr(routers.repo, "list_candidates", query)
    with pytest.raises(HTTPException) as error:
        await routers.candidates(
            identifier=uuid.uuid4(),
            response=Response(),
            search=None,
            min_hours=None,
            max_hours=None,
            min_age=30,
            max_age=20,
            actor=object(),
            db=None,
            pagination=PaginationParams(),
        )
    assert error.value.status_code == 422
    query.assert_not_awaited()


@pytest.mark.parametrize(
    ("birth", "today"),
    [
        ("2000-02-29", "2025-02-28"),
        ("2000-02-29", "2025-03-01"),
        ("2001-11-28", "2026-11-28"),
        ("2001-11-29", "2026-11-28"),
    ],
)
def test_shortlist_age_matches_existing_eligibility_rule(birth, today):
    from datetime import date

    from sqlalchemy import Date, create_engine, literal, select

    from app.modules.volunteers.repositories.person_filters import profile_age
    from app.modules.volunteers.services.eligibility import age_on

    birth_date = date.fromisoformat(birth)
    business_date = date.fromisoformat(today)
    engine = create_engine("sqlite:///:memory:")
    with engine.connect() as connection:
        result = connection.scalar(
            select(profile_age(literal(birth_date, type_=Date), business_date))
        )
    engine.dispose()
    assert result == age_on(birth_date, business_date)
