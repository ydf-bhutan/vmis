from unittest.mock import AsyncMock

import pytest


@pytest.fixture(autouse=True)
def role_assignment_counts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.modules.roles.services.roles.count_role_users",
        AsyncMock(return_value={}),
    )
