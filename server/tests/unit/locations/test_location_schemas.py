import uuid

import pytest
from pydantic import ValidationError

from app.modules.locations.schemas.country import CountryCreate, CountryUpdate
from app.modules.locations.schemas.location import LocationCreate, LocationUpdate
from app.modules.locations.schemas.location_type import (
    LocationTypeCreate,
    LocationTypeUpdate,
)
from app.seeders.seed_bhutan_locations import load_data


def test_country_normalization():
    row = CountryCreate(name=" Bhutan ")
    assert row.name == "Bhutan"


@pytest.mark.parametrize(
    "changes",
    [
        {"iso2": "B"},
        {"iso3": "BT"},
        {"is_bhutan": True},
        {"numeric_code": "64"},
        {"name": " "},
        {"id": str(uuid.uuid4())},
        {"created_at": "2026-01-01"},
    ],
)
def test_country_invalid_inputs(changes):
    with pytest.raises(ValidationError):
        CountryCreate(**({"name": "Bhutan"} | changes))


@pytest.mark.parametrize(
    "schema,changes",
    [
        (CountryUpdate, {"name": None}),
        (CountryUpdate, {"is_active": False}),
        (LocationUpdate, {"location_type_id": None}),
        (LocationUpdate, {"parent_id": None}),
    ],
)
def test_patch_cannot_bypass_lifecycle_or_move_permissions(schema, changes):
    with pytest.raises(ValidationError):
        schema(**changes)


@pytest.mark.parametrize(
    "changes",
    [
        {"latitude": 91},
        {"longitude": -181},
        {"latitude": "NaN"},
        {"latitude": "Infinity"},
        {"latitude": "1.1234567"},
        {"name": " "},
    ],
)
def test_invalid_location_inputs(changes):
    with pytest.raises(ValidationError):
        LocationCreate(
            **(
                {
                    "country_id": uuid.uuid4(),
                    "location_type_id": uuid.uuid4(),
                    "name": "Place",
                }
                | changes
            )
        )


def test_location_code_is_not_an_api_input():
    with pytest.raises(ValidationError):
        LocationCreate(
            country_id=uuid.uuid4(),
            location_type_id=uuid.uuid4(),
            name="Place",
            code="CUSTOM",
        )
    with pytest.raises(ValidationError):
        LocationUpdate(code="CUSTOM")


@pytest.mark.parametrize("level", [0, -1, 32768])
def test_invalid_type_order(level):
    with pytest.raises(ValidationError):
        LocationTypeCreate(
            country_id=uuid.uuid4(),
            code="STATE",
            name="State",
            category="ADMINISTRATIVE",
            level_order=level,
        )


def test_type_normalizes_extensible_code():
    row = LocationTypeCreate(
        country_id=uuid.uuid4(),
        code="new_type",
        name=" New type ",
        category="OTHER",
        level_order=15,
    )
    assert row.code == "NEW_TYPE"


def test_type_code_cannot_be_cleared():
    with pytest.raises(ValidationError):
        LocationTypeUpdate(code=None)


def test_committed_bhutan_snapshot():
    data = load_data()
    assert len(data["dzongkhags"]) == 20
    assert (
        next(t for t in data["types"] if t["code"] == "CHIWOG")["is_required"] is False
    )
    assert data["parent_rules"] == [
        ("DZONGKHAG", "GEWOG"),
        ("GEWOG", "CHIWOG"),
        ("DZONGKHAG", "THROMDE"),
        ("THROMDE", "DEMKHONG"),
    ]
    assert {t["code"] for t in data["types"]} == {
        "DZONGKHAG",
        "GEWOG",
        "CHIWOG",
        "THROMDE",
        "DEMKHONG",
    }
    levels = {t["code"]: t["level_order"] for t in data["types"]}
    assert levels["THROMDE"] == levels["GEWOG"]
    assert levels["DEMKHONG"] == levels["CHIWOG"]
    assert len(data["gewogs"]) == 205
    assert len(data["chiwogs"]) == 1044
    assert len(data["thromdes"]) == 4
    assert len(data["demkhongs"]) == 25
