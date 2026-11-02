"""Rules owned by the separately mounted catalog packages."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.modules.catalogs.routers import public as public_catalogs
from app.modules.focus_areas.schemas.focus_area import FocusAreaCreate
from app.modules.gnh_pillars.schemas.gnh_pillar import GnhPillarCreate
from app.modules.occupations.models.occupation import Occupation
from app.modules.occupations.schemas.named_catalog import OccupationCreate
from app.modules.qualifications.schemas.qualification import (
    QualificationCreate,
    QualificationUpdate,
)
from app.modules.skills.models.skill import Skill
from app.modules.skills.schemas.named_catalog import SkillCreate
from app.shared import PaginationParams, named_catalog_service


@pytest.mark.parametrize(
    "schema",
    [FocusAreaCreate, GnhPillarCreate, SkillCreate, OccupationCreate],
)
def test_catalog_input_normalizes_text_and_rejects_client_status(schema):
    row = schema(name="  Service  ", description="  ")
    assert row.name == "Service"
    assert row.description is None
    with pytest.raises(ValidationError):
        schema(name="Service", is_active=False)
    with pytest.raises(ValidationError):
        schema(name="  ")


def test_qualification_input_rejects_status_and_invalid_patch():
    with pytest.raises(ValidationError):
        QualificationCreate(name="Diploma", is_active=False)
    with pytest.raises(ValidationError):
        QualificationUpdate(name=None)
    assert QualificationUpdate(description=None).model_dump(exclude_unset=True) == {
        "description": None
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model,schema,label",
    [(Skill, SkillCreate, "Skill"), (Occupation, OccupationCreate, "Occupation")],
)
async def test_named_catalog_creation_rejects_duplicate_and_defaults_active(
    monkeypatch, model, schema, label
):
    db = AsyncMock()
    db.add = Mock()
    existing = AsyncMock(return_value=uuid.uuid4())
    monkeypatch.setattr(named_catalog_service, "find_name", existing)
    with pytest.raises(HTTPException) as error:
        await named_catalog_service.create(db, model, schema(name="Existing"), label)
    assert error.value.status_code == 409
    db.add.assert_not_called()

    existing.return_value = None
    row = await named_catalog_service.create(db, model, schema(name=" New "), label)
    assert row.name == "New"
    assert row.is_active is True
    db.add.assert_called_once_with(row)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_named_catalog_deletion_refuses_record_in_use(monkeypatch):
    db = AsyncMock()
    row = Skill(id=uuid.uuid4(), name="First aid", is_active=True)
    monkeypatch.setattr(
        named_catalog_service, "get_record", AsyncMock(return_value=row)
    )
    foreign_key = Exception("synthetic foreign key conflict")
    foreign_key.sqlstate = "23503"
    db.commit.side_effect = IntegrityError("DELETE", {}, foreign_key)

    with pytest.raises(HTTPException) as error:
        await named_catalog_service.delete(db, Skill, row.id, "Skill")

    assert error.value.status_code == 409
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_public_qualifications_only_request_active_records(monkeypatch):
    db = AsyncMock()
    pagination = PaginationParams(page=2, page_size=10)
    listing = AsyncMock(return_value=(["row"], "metadata"))
    monkeypatch.setattr(public_catalogs, "list_qualifications", listing)

    result = await public_catalogs.qualifications(
        search=None, pagination=pagination, db=db
    )

    assert result == {"data": ["row"], "meta": "metadata"}
    listing.assert_awaited_once_with(db, pagination, search=None, active=True)


@pytest.mark.asyncio
async def test_public_terms_filter_inactive_records(monkeypatch):
    db = AsyncMock()
    pagination = PaginationParams()
    captured = {}

    async def paginate(_db, statement, _pagination):
        captured["sql"] = str(statement)
        return [], "metadata"

    monkeypatch.setattr(public_catalogs, "paginate_statement", paginate)
    result = await public_catalogs.terms(pagination=pagination, db=db)

    assert result == {"data": [], "meta": "metadata"}
    assert "volunteer_terms.is_active IS true" in captured["sql"]
