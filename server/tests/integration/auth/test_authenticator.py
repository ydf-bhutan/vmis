import time

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.auth.services.mfa import otp
from app.modules.emails.models import EmailJob
from tests.support.auth import PASSWORD, bearer, sign_in

BASE = "/api/v1/auth/mfa"


@pytest.mark.asyncio
async def test_enroll_and_sign_in_with_one_time_recovery(
    api_client, db_session, auth_user, monkeypatch
):
    settings = get_settings()
    monkeypatch.setattr(
        settings, "mfa_encryption_keys", SecretStr(Fernet.generate_key().decode())
    )
    original = await sign_in(api_client, auth_user)
    old_cookie = dict(api_client.cookies)
    setup = await api_client.post(
        f"{BASE}/setup", headers=bearer(original), json={"current_password": PASSWORD}
    )
    assert setup.status_code == 200, setup.text
    assert setup.headers["cache-control"] == "no-store"
    secret = setup.json()["data"]["secret"]
    confirm = await api_client.post(
        f"{BASE}/confirm",
        headers=bearer(original),
        json={"code": otp(secret, int(time.time()) // 30)},
    )
    assert confirm.status_code == 200, confirm.text
    codes = confirm.json()["data"]["recovery_codes"]
    assert len(set(codes)) == 10
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(original))
    ).status_code == 401

    api_client.cookies.clear()
    api_client.cookies.update(old_cookie)
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 401
    pending = await sign_in(api_client, auth_user)
    data = pending.json()["data"]
    assert set(data) == {"challenge_token"}
    assert (await api_client.post("/api/v1/auth/refresh")).status_code == 401
    body = {"challenge_token": data["challenge_token"], "code": codes[0]}
    finished = await api_client.post(f"{BASE}/login", json=body)
    assert finished.status_code == 200, finished.text
    assert (
        await api_client.get("/api/v1/auth/me", headers=bearer(finished))
    ).status_code == 200
    assert (await api_client.post(f"{BASE}/login", json=body)).status_code == 401

    next_login = await sign_in(api_client, auth_user)
    body["challenge_token"] = next_login.json()["data"]["challenge_token"]
    assert (await api_client.post(f"{BASE}/login", json=body)).status_code == 400
    body["code"] = codes[1]
    finished = await api_client.post(f"{BASE}/login", json=body)
    disabled = await api_client.post(
        f"{BASE}/disable",
        headers=bearer(finished),
        json={"current_password": PASSWORD, "code": codes[2]},
    )
    assert disabled.status_code == 200, disabled.text
    assert "access_token" in (await sign_in(api_client, auth_user)).json()["data"]
    notices = await db_session.scalars(
        select(EmailJob)
        .where(EmailJob.template_name == "ACCOUNT_NOTICE")
        .order_by(EmailJob.context["occurred_at"].astext)
    )
    assert [(job.recipient_email, job.context["notice"]) for job in notices] == [
        (auth_user.email, "TWO_FACTOR_ON"),
        *[(auth_user.email, "RECOVERY_CODE_USED")] * 2,
        (auth_user.email, "TWO_FACTOR_OFF"),
    ]
