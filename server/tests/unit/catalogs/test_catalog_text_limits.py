"""Current mounted catalog schemas and mapped storage share the same text bounds."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError
from sqlalchemy import CheckConstraint

from app.db.base import Base
from app.modules.badge_rules.schemas.badge_rule import BadgeRuleCreate, BadgeRuleUpdate
from app.modules.event_types.schemas.named_catalog import EventTypeCreate
from app.modules.focus_areas.models import FocusArea
from app.modules.focus_areas.schemas.focus_area import FocusAreaCreate
from app.modules.gnh_pillars.models import GnhPillar
from app.modules.gnh_pillars.schemas.gnh_pillar import GnhPillarCreate
from app.modules.locations.schemas.country import CountryCreate, CountryUpdate
from app.modules.locations.schemas.location import LocationCreate, LocationUpdate
from app.modules.locations.schemas.location_type import (
    LocationTypeCreate,
    LocationTypeUpdate,
)
from app.modules.occupations.schemas.named_catalog import OccupationCreate
from app.modules.organizations.schemas import (
    OrganizationTypeCreate,
    OrganizationTypeUpdate,
)
from app.modules.qualifications.schemas.qualification import (
    QualificationCreate,
    QualificationUpdate,
)
from app.modules.resource_categories.schemas.resource_category import (
    ResourceCategoryCreate,
    ResourceCategoryUpdate,
)
from app.modules.sdgs.models import Sdg
from app.modules.sdgs.schemas.sdg import SdgCreate
from app.modules.skills.schemas.named_catalog import SkillCreate
from app.modules.volunteer_terms.schemas.volunteer_term import (
    VolunteerTermCreate,
    VolunteerTermUpdate,
)
from app.shared import catalog_service
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)
from tests.support.badges import payload

CATALOGS = [
    (SdgCreate, {}),
    (GnhPillarCreate, {}),
    (FocusAreaCreate, {}),
    (EventTypeCreate, {}),
    (SkillCreate, {}),
    (OccupationCreate, {}),
    (QualificationCreate, {}),
    (QualificationUpdate, {}),
    (OrganizationTypeCreate, {"code": "TEST_TYPE"}),
    (OrganizationTypeUpdate, {}),
    (ResourceCategoryCreate, {}),
    (ResourceCategoryUpdate, {}),
    (VolunteerTermCreate, {"duration_years": 1}),
    (VolunteerTermUpdate, {"duration_years": 1}),
    (BadgeRuleCreate, payload()),
    (BadgeRuleUpdate, payload()),
]
GEOGRAPHY = [
    (CountryCreate, {"iso2": "BT", "iso3": "BTN"}),
    (CountryUpdate, {}),
    (
        LocationTypeCreate,
        {
            "country_id": str(uuid.uuid4()),
            "code": "TEST",
            "category": "OTHER",
            "level_order": 1,
        },
    ),
    (LocationTypeUpdate, {}),
    (
        LocationCreate,
        {"country_id": str(uuid.uuid4()), "location_type_id": str(uuid.uuid4())},
    ),
    (LocationUpdate, {}),
]
DESCRIPTION_TABLES = [
    "sdgs",
    "gnh_pillars",
    "focus_areas",
    "event_types",
    "skills",
    "occupations",
    "qualifications",
    "organization_types",
    "resource_categories",
    "volunteer_terms",
    "recognition_levels",
]


@pytest.mark.parametrize("schema,extra", CATALOGS + GEOGRAPHY)
def test_shared_name_boundary(schema, extra):
    value = "N" * CATALOG_NAME_MAX_LENGTH
    assert schema(**(extra | {"name": value})).name == value
    with pytest.raises(ValidationError):
        schema(**(extra | {"name": value + "N"}))


@pytest.mark.parametrize("schema,extra", CATALOGS)
def test_shared_description_boundary(schema, extra):
    value = "D" * CATALOG_DESCRIPTION_MAX_LENGTH
    assert (
        schema(**(extra | {"name": "Valid", "description": value})).description == value
    )
    assert (
        schema(**(extra | {"name": "Valid", "description": None})).description is None
    )
    with pytest.raises(ValidationError):
        schema(**(extra | {"name": "Valid", "description": value + "D"}))


@pytest.mark.parametrize(
    "table", DESCRIPTION_TABLES + ["countries", "location_types", "locations"]
)
def test_storage_name_bounds_match_request_schemas(table):
    assert Base.metadata.tables[table].c.name.type.length == CATALOG_NAME_MAX_LENGTH
    if table == "locations":
        assert (
            Base.metadata.tables[table].c.local_name.type.length
            == CATALOG_NAME_MAX_LENGTH
        )


@pytest.mark.parametrize("table", DESCRIPTION_TABLES)
def test_storage_enforces_description_limit(table):
    constraints = {
        c.name: str(c.sqltext)
        for c in Base.metadata.tables[table].constraints
        if isinstance(c, CheckConstraint)
    }
    assert (
        constraints[f"ck_{table}_description"]
        == "description IS NULL OR length(description) <= 10000"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model,schema",
    [(Sdg, SdgCreate), (GnhPillar, GnhPillarCreate), (FocusArea, FocusAreaCreate)],
)
async def test_framework_persistence_accepts_the_shared_limits(
    monkeypatch, model, schema
):
    db = AsyncMock()
    db.add = Mock()
    db.scalar.return_value = None
    data = schema(name="N" * 255, description="D" * 10000)
    created = await catalog_service.create_record(db, model, data, "Catalog")
    assert created.name == data.name
    if hasattr(created, "code"):
        assert len(created.code) <= 50
    row = model(id=uuid.uuid4(), name="Original", is_active=True)
    monkeypatch.setattr(catalog_service, "get_record", AsyncMock(return_value=row))
    updated = await catalog_service.update_record(db, model, row.id, data, "Catalog")
    assert updated.name == data.name
    assert updated.description == data.description
    assert db.commit.await_count == 2
