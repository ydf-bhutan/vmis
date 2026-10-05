from unittest.mock import AsyncMock

import pytest

from app.modules.lookups.repositories import validate_profile_lookups


@pytest.mark.asyncio
async def test_rejects_gewog_outside_selected_dzongkhag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.lookups.repositories.active_name_exists",
        AsyncMock(return_value=True),
    )
    session = AsyncMock()
    session.scalar.return_value = False

    error = await validate_profile_lookups(
        session,
        country="Bhutan",
        volunteer_term="1 Year",
        organization=None,
        dzongkhag="Sarpang",
        gewog="Wrong Gewog",
        village="Wrong Village",
    )

    assert error == (
        "Gewog does not exist or does not belong to the selected Dzongkhag"
    )


@pytest.mark.asyncio
async def test_rejects_village_outside_selected_gewog(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.modules.lookups.repositories.active_name_exists",
        AsyncMock(return_value=True),
    )
    session = AsyncMock()
    session.scalar.side_effect = [True, False]

    error = await validate_profile_lookups(
        session,
        country="Bhutan",
        volunteer_term="1 Year",
        organization="GCIT",
        dzongkhag="Sarpang",
        gewog="Samtenling",
        village="Wrong Village",
    )

    assert error == "Village does not exist or does not belong to the selected Gewog"
