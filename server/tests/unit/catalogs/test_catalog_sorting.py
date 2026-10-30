"""Sorting is applied before pagination and retains deterministic tie-breakers."""

from unittest.mock import AsyncMock

import pytest

from app.modules.locations.repositories import location_type_repository as types
from app.modules.qualifications.repositories import qualifications
from app.shared import PaginationParams


@pytest.mark.asyncio
@pytest.mark.parametrize("direction,sql_direction", [("asc", "ASC"), ("desc", "DESC")])
async def test_qualification_sorting_before_pagination(
    monkeypatch, direction, sql_direction
):
    captured = {}

    async def paginate(db, statement, pagination):
        captured["sql"] = str(statement)
        captured["pagination"] = pagination
        return [], None

    monkeypatch.setattr(qualifications, "paginate_statement", paginate)
    pagination = PaginationParams(page=2, page_size=10)
    await qualifications.list_qualifications(
        AsyncMock(), pagination, "example", False, direction
    )
    sql = captured["sql"]
    assert f"ORDER BY qualifications.name {sql_direction}, qualifications.id" in sql
    assert "qualifications.is_active IS false" in sql
    assert "lower(qualifications.name)" in sql
    assert captured["pagination"] is pagination


@pytest.mark.asyncio
@pytest.mark.parametrize("sort", [None, "name", "-name"])
async def test_type_sorting_preserves_default_hierarchy_and_filters(monkeypatch, sort):
    captured = {}

    async def paginate(db, statement, pagination):
        captured["sql"] = str(statement)
        return [], None

    monkeypatch.setattr(types, "paginate_statement", paginate)
    await types.list_filtered(
        AsyncMock(), PaginationParams(page=2), search="example", sort=sort
    )
    sql = captured["sql"]
    if sort is None:
        assert (
            "ORDER BY location_types.level_order, location_types.sort_order, location_types.name, location_types.id"
            in sql
        )
    else:
        assert (
            f"ORDER BY location_types.name {'DESC' if sort.startswith('-') else 'ASC'}, location_types.id"
            in sql
        )
    assert "countries.is_active IS true" in sql
    assert "location_types.is_active = true" in sql
