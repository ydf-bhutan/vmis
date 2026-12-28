"""The Bhutan importer links workbook rows without persisting location codes."""

import uuid
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.modules.locations.models.location import Location
from app.modules.locations.schemas.location import LocationCreate
from app.seeders.seed_bhutan_locations import upsert_locations


@pytest.mark.parametrize("apply_reference_names", [False, True])
@pytest.mark.asyncio
async def test_seed_keys_resolve_existing_names_without_becoming_location_fields(
    monkeypatch,
    apply_reference_names,
):
    country_id, type_id = uuid.uuid4(), uuid.uuid4()
    existing = Location(
        id=uuid.uuid4(),
        country_id=country_id,
        location_type_id=type_id,
        name="Existing spelling",
    )
    session = SimpleNamespace(
        scalars=AsyncMock(return_value=SimpleNamespace(all=lambda: [existing])),
        add=Mock(),
        flush=AsyncMock(),
        execute=AsyncMock(return_value=SimpleNamespace(one=lambda: ("Gewog", "GEWOG"))),
        no_autoflush=nullcontext(),
    )
    monkeypatch.setattr(
        "app.seeders.seed_bhutan_locations.location_service.validate", AsyncMock()
    )
    evidence = AsyncMock()
    monkeypatch.setattr("app.modules.locations.services.evidence.capture", evidence)
    resolved = {}

    counts = await upsert_locations(
        session,
        SimpleNamespace(id=country_id),
        [
            LocationCreate(
                country_id=country_id, location_type_id=type_id, name="Canonical"
            ),
            LocationCreate(country_id=country_id, location_type_id=type_id, name="New"),
        ],
        seed_codes=["SOURCE-1", "SOURCE-2"],
        aliases={"SOURCE-1": ["Existing spelling"]},
        resolved=resolved,
        apply_reference_names=apply_reference_names,
    )

    assert counts == {
        "created": 1,
        "updated": int(apply_reference_names),
        "skipped": int(not apply_reference_names),
    }
    assert existing.name == (
        "Canonical" if apply_reference_names else "Existing spelling"
    )
    # A renamed record is attributed to the seed; matched and new rows are not.
    assert [call.kwargs["changes"]["after"] for call in evidence.await_args_list] == (
        [{"name": "Canonical"}] if apply_reference_names else []
    )
    assert resolved["SOURCE-1"] is existing
    assert resolved["SOURCE-2"] is session.add.call_args.args[0]
    assert not hasattr(resolved["SOURCE-2"], "code")
