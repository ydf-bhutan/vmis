from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.modules.auth.routers.turnstile import SITEVERIFY_URL, require_turnstile


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("token", "result", "status"),
    [
        (None, {}, 403),
        ("x" * 2049, {}, 403),
        ("token", {"success": False, "error-codes": ["timeout-or-duplicate"]}, 403),
        ("token", {"success": False, "error-codes": ["internal-error"]}, 503),
        (
            "token",
            {"success": True, "action": "login", "hostname": "vmis.example.com"},
            403,
        ),
        (
            "token",
            {"success": True, "action": "signup", "hostname": "other.example.com"},
            403,
        ),
        (
            "token",
            {"success": True, "action": "signup", "hostname": "vmis.example.com"},
            None,
        ),
        (
            "token",
            {"success": True, "action": "signup", "hostname": "www.example.com"},
            None,
        ),
        ("token", {"success": False, "error-codes": ["invalid-input-secret"]}, 503),
        ("token", ["unexpected"], 503),
        ("token", None, 503),
    ],
)
async def test_turnstile_verifies_token_action_and_hostname(
    settings, monkeypatch, token, result, status
):
    settings = settings.model_copy(
        update={
            "frontend_url": "https://vmis.example.com",
            "cors_origins": ["https://vmis.example.com", "https://www.example.com"],
            "turnstile_secret_key": SecretStr("synthetic-key"),
        }
    )
    request = httpx.Request("POST", SITEVERIFY_URL)
    post = AsyncMock(return_value=httpx.Response(200, json=result, request=request))
    if result is None:
        post.side_effect = httpx.ConnectTimeout("timeout")
    client = MagicMock()
    client.__aenter__.return_value.post = post
    monkeypatch.setattr(httpx, "AsyncClient", lambda **_: client)

    verify = require_turnstile("signup")
    if status:
        with pytest.raises(HTTPException) as error:
            await verify(settings, token)
        assert error.value.status_code == status
    else:
        await verify(settings, token)

    if not token or len(token) > 2048:
        post.assert_not_awaited()
    else:
        data = post.await_args.kwargs["data"]
        assert data["secret"] == "synthetic-key"
        assert data["response"] == token


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "first",
    [
        httpx.ConnectTimeout("timeout"),
        httpx.Response(502, text="Bad gateway"),
        httpx.Response(200, json={"success": False, "error-codes": ["internal-error"]}),
    ],
)
async def test_turnstile_retries_a_temporary_failure_with_one_key(
    settings, monkeypatch, caplog, first
):
    settings = settings.model_copy(
        update={
            "frontend_url": "https://vmis.example.com",
            "turnstile_secret_key": SecretStr("synthetic-key"),
        }
    )
    passed = {"success": True, "action": "signup", "hostname": "vmis.example.com"}
    post = AsyncMock(side_effect=[first, httpx.Response(200, json=passed)])
    client = MagicMock()
    client.__aenter__.return_value.post = post
    monkeypatch.setattr(httpx, "AsyncClient", lambda **_: client)

    await require_turnstile("signup")(settings, "private-token")

    keys = [call.kwargs["data"]["idempotency_key"] for call in post.await_args_list]
    assert len(keys) == 2
    assert keys[0] == keys[1]
    assert "private-token" not in caplog.text
