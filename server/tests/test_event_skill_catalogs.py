"""Validation and database-error behavior, independent of a running PostgreSQL server."""

from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.modules.resources.schemas.named_catalog import (
    CatalogStatusUpdate,
    EventTypeCreate,
    OccupationCreate,
    SkillCreate,
)
from app.modules.resources.services.named_catalogs import commit_name


@pytest.mark.parametrize(
    "schema,limit",
    [(EventTypeCreate, 100), (SkillCreate, 150), (OccupationCreate, 150)],
)
def test_normalization_and_payload_boundaries(schema, limit):
    assert schema(name=" Name ", description=" ").model_dump() == {
        "name": "Name",
        "description": None,
    }
    assert schema(name=" " + "x" * limit + " ").name == "x" * limit
    for body in [
        {"name": " "},
        {"name": "x" * (limit + 1)},
        {"name": "X", "is_active": False},
    ]:
        with pytest.raises(ValidationError):
            schema(**body)
    with pytest.raises(ValidationError):
        CatalogStatusUpdate(is_active="false")


@pytest.mark.asyncio
@pytest.mark.parametrize("sqlstate,expected", [("23505", 409), ("23514", None)])
async def test_duplicate_race_is_mapped_without_hiding_unrelated_database_errors(
    sqlstate, expected
):
    session = AsyncMock()
    original = Exception("database constraint")
    original.sqlstate = sqlstate
    failure = IntegrityError("INSERT", {}, original)
    session.commit.side_effect = failure
    with pytest.raises(HTTPException if expected else IntegrityError) as error:
        await commit_name(session, "Skill")
    if expected:
        assert error.value.status_code == expected
    session.rollback.assert_awaited_once()
