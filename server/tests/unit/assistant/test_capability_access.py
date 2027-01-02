from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.assistant.schemas.assistant import AssistantSettingsUpdate
from app.modules.assistant.services.capability_access import (
    Capability,
    require_capability,
)
from app.modules.permissions.catalog import permission_groups_for


@pytest.mark.asyncio
@pytest.mark.parametrize("capability", list(Capability))
@pytest.mark.parametrize(
    "condition", ["available", "no_grant", "paused", "vimo_off", "unconfigured"]
)
async def test_capability_requires_live_configuration_and_grant(capability, condition):
    row = SimpleNamespace(
        enabled=condition != "vimo_off",
        disabled_capabilities=[capability.value] if condition == "paused" else [],
    )
    db = AsyncMock()
    db.get.return_value = None if condition == "unconfigured" else row
    permissions = set() if condition == "no_grant" else {capability.permission}
    [group] = permission_groups_for(capability.permission)
    assert group in {"vimo.use", "vimo.staff"}

    if condition == "available":
        await require_capability(db, capability, permissions)
    else:
        with pytest.raises(HTTPException) as denied:
            await require_capability(db, capability, permissions)
        assert denied.value.status_code == 403


@pytest.mark.parametrize("flags", [{"unknown": False}, {"reporting": "false"}])
def test_settings_reject_unknown_capabilities_and_coerced_switches(flags):
    with pytest.raises(ValidationError):
        AssistantSettingsUpdate.model_validate(
            {
                "version": 1,
                "provider": "ollama",
                "model": "test",
                "enabled": True,
                "capabilities": flags,
            }
        )
