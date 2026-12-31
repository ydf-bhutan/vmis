"""Automatic session refreshes stay out of the audit history."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from starlette.requests import Request

from app.modules.audit.services import request as audit_request


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "actions"),
    [
        ("/api/v1/auth/refresh", []),
        ("/api/v1/auth/login", ["SIGN_IN"]),
    ],
)
async def test_denied_request_records_sign_in_but_not_refresh(
    monkeypatch, path, actions
):
    capture = AsyncMock()
    session = MagicMock()
    session.__aenter__.return_value = AsyncMock()
    monkeypatch.setattr(audit_request, "capture", capture)
    monkeypatch.setattr(audit_request, "get_session_factory", lambda: lambda: session)
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [],
            "route": SimpleNamespace(path=path),
        }
    )

    await audit_request.record_failure(request, 401, uuid.uuid4())

    assert [call.kwargs["action"] for call in capture.await_args_list] == actions
