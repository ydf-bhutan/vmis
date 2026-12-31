import uuid
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.volunteers.repositories import directory as directory_repo
from app.modules.volunteers.routers import directory as directory_router
from app.shared import PaginationParams


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "criteria", [{"min_hours": Decimal(1)}, {"max_hours": Decimal(1)}]
)
async def test_directory_rejects_filters_without_permission(criteria):
    actor = WorkflowActor(
        uuid.uuid4(), frozenset({"volunteers.read_scoped"}), frozenset(), True
    )
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await directory_router.directory(
            search=None, actor=actor, db=db, pagination=PaginationParams(), **criteria
        )
    assert error.value.status_code == 403
    db.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_directory_applies_person_filters_to_scoped_query_before_pagination(
    monkeypatch,
):
    captured = {}

    async def paginate(db, statement, pagination):
        captured["statement"] = statement
        return [], {}

    monkeypatch.setattr(directory_repo, "paginate_statement", paginate)
    actor = WorkflowActor(
        uuid.uuid4(),
        frozenset({"volunteers.read_scoped", "hours.read_others"}),
        frozenset(),
        True,
    )
    db = AsyncMock()
    db.scalars.return_value = []
    skill, qualification = uuid.uuid4(), uuid.uuid4()
    await directory_router.directory(
        search=None,
        actor=actor,
        db=db,
        pagination=PaginationParams(),
        skill_id=skill,
        qualification_id=qualification,
        min_age=18,
        max_age=30,
        min_hours=Decimal(2),
        max_hours=Decimal(10),
    )
    compiled = captured["statement"].compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert all(
        table in sql
        for table in (
            "user_profiles.qualification_id",
            "user_profiles",
            "portfolio_records",
            "service_hour_records",
        )
    )
    assert {
        skill,
        qualification,
        18,
        30,
        Decimal(2),
        Decimal(10),
        "APPROVED",
        "VERIFIED",
    } <= set(compiled.params.values())


@pytest.mark.asyncio
async def test_directory_rejects_reversed_ranges():
    actor = WorkflowActor(
        uuid.uuid4(),
        frozenset({"volunteers.read_all", "hours.read_others"}),
        frozenset(),
        True,
    )
    for criteria in (
        {"min_age": 30, "max_age": 20},
        {"min_hours": Decimal(5), "max_hours": Decimal(2)},
    ):
        with pytest.raises(HTTPException) as error:
            await directory_router.directory(
                search=None,
                actor=actor,
                db=AsyncMock(),
                pagination=PaginationParams(),
                **criteria,
            )
        assert error.value.status_code == 422
