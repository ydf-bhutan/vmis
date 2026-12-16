import asyncio
from datetime import UTC, datetime, timedelta
from time import monotonic
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.core.rate_limit_policies import Budget
from app.db.session import get_db
from app.main import app
from app.modules.assistant.services.provider_access import consume_request
from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.routers import turnstile
from app.modules.auth.services.auth import login
from app.modules.auth.services.mfa import digest
from app.modules.auth.services.security import REFRESH_COOKIE_NAME, hash_password
from app.modules.emails.models import EmailJob
from app.modules.files.constants import GENERAL_PRIVATE_DOCUMENT
from app.modules.files.models import FileUploadSession
from app.modules.files.routers import dependencies as file_dependencies
from app.modules.files.services.files import FileService
from app.modules.permissions.services import authorization
from app.modules.users.models import User, UserStatus
from app.modules.users.routers import management as management_router
from tests.support.auth import PASSWORD, bearer, sign_in
from tests.support.factories import make_request, make_user
from tests.support.fake_object_storage import FakeObjectStorage
from tests.support.rate_limits import limiter_settings

pytestmark = pytest.mark.asyncio
ORIGIN = "http://localhost:3000"
LOGIN = "/api/v1/auth/login"
RECOVERY = "/api/v1/auth/forgot-password"
REFRESH = "/api/v1/auth/refresh"


@pytest_asyncio.fixture
async def active_limiter(api_client, monkeypatch):
    settings = limiter_settings(
        {
            "actor": Budget(rate=1, window=60, burst=3),
            "password_account": Budget(rate=1, window=60, burst=3),
            "refresh_actor": Budget(rate=1, window=60, burst=1),
        }
    )
    settings = settings.model_copy(
        update={"rate_limit_enforce": settings.rate_limit_enforce | {"actor"}}
    )
    limiter = RateLimiter.from_settings(settings)
    assert limiter is not None
    monkeypatch.setattr(app.state, "rate_limiter", limiter)
    try:
        yield limiter
    finally:
        await limiter.close()


async def test_login_admission_is_independent_of_account_state(
    api_client, auth_user, db_session, active_limiter
):
    now = datetime.now(UTC)
    auth_user.locked_until = now + timedelta(minutes=10)
    inactive = make_user(
        email="inactive@example.org", username="inactive", status=UserStatus.DEACTIVATED
    )
    inactive_id = inactive.id
    db_session.add(inactive)
    await db_session.commit()
    results = []
    for email in (auth_user.email, inactive.email, "missing@example.org"):
        for retry in range(4):
            response = await api_client.post(
                LOGIN, json={"email": email.upper(), "password": PASSWORD}
            )
            assert "set-cookie" not in response.headers
            assert response.headers["cache-control"] == "no-store"
            assert response.status_code == (429 if retry == 3 else 401)
            if retry != 3:
                assert "retry-after" not in response.headers
                results.append(response.json())
            else:
                assert response.headers["retry-after"].isdigit()
                assert (
                    response.headers["access-control-expose-headers"] == "Retry-After"
                )
    assert all(body == {"detail": "Invalid credentials"} for body in results)
    await db_session.refresh(auth_user)
    assert auth_user.locked_until == now + timedelta(minutes=10)
    assert (
        await db_session.scalar(
            select(func.count())
            .select_from(AuthSession)
            .where(AuthSession.user_id.in_((auth_user.id, inactive_id)))
        )
        == 0
    )


async def test_shared_address_and_ordinary_fanout_use_independent_actors(
    api_client, auth_user, db_session, active_limiter
):
    other = make_user(
        email="other@example.org",
        username="other",
        password_hash=auth_user.password_hash,
    )
    db_session.add(other)
    await db_session.commit()
    first = bearer(await sign_in(api_client, auth_user))
    second = bearer(await sign_in(api_client, other))
    for _ in range(3):
        assert (
            await api_client.get("/api/v1/auth/me", headers=first)
        ).status_code == 200
    assert (await api_client.get("/api/v1/auth/me", headers=first)).status_code == 429
    assert (await api_client.get("/api/v1/auth/me", headers=second)).status_code == 200


async def test_public_initial_page_reads_and_search_budget(api_client, active_limiter):
    for path in (
        "/api/v1/onboarding/options",
        "/api/v1/public/resources",
        "/api/v1/public/resources/categories",
        "/api/v1/public/qualifications",
        "/api/v1/public/events",
        "/api/v1/locations/network",
    ):
        assert (await api_client.get(path)).status_code == 200
    active_limiter.settings.rate_limit_budgets["public_search"] = Budget(
        rate=1, window=60, burst=1
    )
    active_limiter.settings.rate_limit_enforce |= {"public_search"}
    await active_limiter.redis.delete(active_limiter.key("public_search", "127.0.0.1"))
    assert (await api_client.get("/api/v1/public/resources")).status_code == 200
    # Different search input does not create a separate budget.
    denied = await api_client.get("/api/v1/public/resources?search=changed")
    assert denied.status_code == 429
    assert (await api_client.get("/api/v1/onboarding/options")).status_code == 200


async def test_multipart_denial_prevents_second_upload_session(
    api_client, db_session, auth_user, active_limiter, monkeypatch
):
    active_limiter.settings.rate_limit_budgets["upload"] = Budget(
        rate=1, window=60, burst=3
    )
    active_limiter.settings.rate_limit_enforce = (
        active_limiter.settings.rate_limit_enforce - {"actor"}
    ) | {"upload"}
    backend = FakeObjectStorage()
    settings = get_settings().model_copy(update={"s3_private_bucket": "vmis-private"})
    file_service = FileService(db_session, settings, backend)
    monkeypatch.setitem(
        app.dependency_overrides,
        file_dependencies.get_file_service,
        lambda: file_service,
    )
    monkeypatch.setattr(
        file_dependencies,
        "get_user_permission_codes",
        AsyncMock(return_value={"files.upload"}),
    )
    headers = bearer(await sign_in(api_client, auth_user))
    path = "/api/v1/files/multipart"
    payload = {
        "filename": "synthetic.pdf",
        "content_type": "application/pdf",
        "size_bytes": 11 * 1024 * 1024,
        "purpose": GENERAL_PRIVATE_DOCUMENT,
    }
    started = await api_client.post(f"{path}/initiate", json=payload, headers=headers)
    assert started.status_code == 201, started.text
    upload_id = started.json()["data"]["upload_session_id"]
    for part in (1, 2):
        signed = await api_client.post(
            f"{path}/{upload_id}/parts/{part}/presign", headers=headers
        )
        assert signed.status_code == 200, signed.text
    denied = await api_client.post(f"{path}/initiate", json=payload, headers=headers)
    assert denied.status_code == 429
    assert (
        await db_session.scalar(
            select(func.count())
            .select_from(FileUploadSession)
            .where(FileUploadSession.created_by_user_id == auth_user.id)
        )
        == 1
    )


async def test_refresh_denial_does_not_rotate_cookie_and_logout_survives_outage(
    api_client, auth_user, db_session, active_limiter
):
    await sign_in(api_client, auth_user)
    assert (await api_client.post(REFRESH)).status_code == 200
    last_cookie = api_client.cookies[REFRESH_COOKIE_NAME]
    sessions = select(AuthSession).where(AuthSession.user_id == auth_user.id)
    current_hash = (await db_session.scalars(sessions)).one().token_hash
    for _ in range(3):
        response = await api_client.post(REFRESH)
        assert response.status_code == 429
        assert "set-cookie" not in response.headers
        assert api_client.cookies[REFRESH_COOKIE_NAME] == last_cookie
    record = (
        await db_session.scalars(sessions.execution_options(populate_existing=True))
    ).one()
    assert record.token_hash == current_hash
    active_limiter.retry_at = monotonic() + 30
    assert (await api_client.post(REFRESH)).status_code == 503
    assert (await api_client.get("/health/live")).status_code == 200
    preflight = await api_client.options(
        LOGIN, headers={"Access-Control-Request-Method": "POST"}
    )
    assert preflight.status_code == 200
    assert (await api_client.post("/api/v1/auth/logout")).status_code == 200
    await db_session.refresh(record)
    assert record.revoked_at is not None


async def test_recovery_cooldown_and_outage_have_generic_response(
    api_client, auth_user, db_session, active_limiter, monkeypatch
):
    settings = get_settings()
    monkeypatch.setattr(settings, "email_enabled", True)
    monkeypatch.setattr(settings, "turnstile_secret_key", SecretStr("test"))
    provider = MagicMock()
    provider.__aenter__ = AsyncMock()
    provider.__aexit__ = AsyncMock()
    provider.__aenter__.return_value.post = AsyncMock(
        return_value=httpx.Response(
            200,
            request=httpx.Request("POST", turnstile.SITEVERIFY_URL),
            json={
                "success": True,
                "action": "password_recovery",
                "hostname": "localhost",
            },
        )
    )
    monkeypatch.setattr(
        turnstile, "httpx", SimpleNamespace(AsyncClient=lambda **_: provider)
    )
    auth_user.locked_until = datetime.now(UTC) + timedelta(minutes=10)
    await db_session.commit()
    replies = []
    missing_email = f"{uuid4().hex}@example.org"
    for email in (auth_user.email, missing_email, auth_user.email.upper()):
        replies.append(
            await api_client.post(
                RECOVERY, json={"email": email}, headers={"X-Turnstile-Token": "test"}
            )
        )
    active_limiter.retry_at = monotonic() + 30
    replies.append(
        await api_client.post(
            RECOVERY,
            json={"email": auth_user.email},
            headers={"X-Turnstile-Token": "test"},
        )
    )
    for reply in replies:
        assert reply.status_code == 202
        assert reply.json() == replies[0].json()
        assert reply.headers["cache-control"] == "no-store"
        assert "retry-after" not in reply.headers
    assert (
        await db_session.scalar(
            select(func.count())
            .select_from(AccountActionToken)
            .where(AccountActionToken.user_id == auth_user.id)
        )
        == 1
    )
    recipients = await db_session.scalars(
        select(EmailJob.recipient_user_id).where(
            (EmailJob.recipient_user_id == auth_user.id)
            | (EmailJob.recipient_email == missing_email)
        )
    )
    assert recipients.all() == [auth_user.id]


async def test_administrator_links_have_a_recipient_cooldown(
    api_client, auth_user, db_session, active_limiter, monkeypatch
):
    target = make_user(email="target@example.org", username="target")
    other = make_user(email="second@example.org", username="second")
    db_session.add_all((target, other))
    await db_session.commit()
    target_id, other_id = target.id, other.id
    monkeypatch.setattr(authorization, "has_permission", AsyncMock(return_value=True))
    monkeypatch.setattr(management_router, "require_target", AsyncMock())
    headers = bearer(await sign_in(api_client, auth_user))

    async def send(user_id):
        return await api_client.post(
            f"/api/v1/users/{user_id}/recovery-link", headers=headers
        )

    assert (await send(target_id)).status_code == 200
    denied = await send(target_id)
    assert denied.status_code == 429
    assert 1 <= int(denied.headers["retry-after"]) <= 60
    # The refused request neither sends mail nor revokes the link already sent.
    tokens = await db_session.scalars(
        select(AccountActionToken).where(AccountActionToken.user_id == target_id)
    )
    assert [token.used_at for token in tokens] == [None]
    assert (await send(other_id)).status_code == 200


async def test_mfa_denial_preserves_challenge_and_single_use_code(
    api_client, auth_user, db_session, active_limiter, monkeypatch
):
    settings_key = Fernet.generate_key()
    fernet = Fernet(settings_key)
    monkeypatch.setattr(
        get_settings(), "mfa_encryption_keys", SecretStr(settings_key.decode())
    )
    recovery_code = "12AB" * 8
    auth_user.authenticator = {
        "secret": fernet.encrypt(b"JBSWY3DPEHPK3PXP").decode(),
        "recovery": [digest(recovery_code)],
        "last_step": -1,
    }
    await db_session.commit()
    active_limiter.settings.rate_limit_budgets["mfa_challenge"] = Budget(
        rate=1, window=60, burst=1
    )
    challenge = (await sign_in(api_client, auth_user)).json()["data"]["challenge_token"]
    path = "/api/v1/auth/mfa/login"
    failed = await api_client.post(
        path, json={"challenge_token": challenge, "code": "not-an-otp"}
    )
    assert failed.status_code == 400
    denied = await api_client.post(
        path, json={"challenge_token": challenge, "code": recovery_code}
    )
    assert denied.status_code == 429
    await db_session.refresh(auth_user)
    assert len(auth_user.authenticator["recovery"]) == 1
    assert auth_user.authenticator["failures"] == 1
    await active_limiter.redis.delete(active_limiter.key("mfa_challenge", challenge))
    assert (
        await api_client.post(
            path, json={"challenge_token": challenge, "code": recovery_code}
        )
    ).status_code == 200
    await db_session.refresh(auth_user)
    assert not auth_user.authenticator["recovery"]
    assert "challenge" not in auth_user.authenticator


async def test_vimo_sql_quota_returns_retry_after(db_session, auth_user):
    settings = get_settings().model_copy(update={"vimo_chat_requests_per_minute": 1})
    await consume_request(db_session, settings, auth_user.id)
    await db_session.commit()
    with pytest.raises(HTTPException, match="429") as denied:
        await consume_request(db_session, settings, auth_user.id)
    assert 1 <= int(denied.value.headers["Retry-After"]) <= 60
    assert denied.value.headers["Cache-Control"] == "no-store"


async def test_password_failures_and_verified_success_serialize_independently(
    integration_engine, monkeypatch
):
    sessions = async_sessionmaker(integration_engine, expire_on_commit=False)
    identifier = uuid4()
    user = make_user(
        id=identifier,
        email=f"{identifier.hex}@example.org",
        username=identifier.hex,
        password_hash=hash_password(PASSWORD),
    )
    limiter = RateLimiter.from_settings(limiter_settings())
    assert limiter
    async with sessions.begin() as db:
        db.add(user)

    async def get_session():
        async with sessions() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, get_session)
    monkeypatch.setattr(app.state, "rate_limiter", limiter, raising=False)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="https://api.vmis.test",
            headers={"Origin": ORIGIN},
        ) as client:
            replies = await asyncio.gather(
                *(
                    client.post(LOGIN, json={"email": user.email, "password": "wrong"})
                    for _ in range(8)
                )
            )
            assert all(reply.status_code == 401 for reply in replies)
            async with sessions.begin() as db:
                stored = await db.get(User, identifier)
                assert stored.password_cooldown_level == 1
                assert stored.failed_login_attempts == 0
                assert stored.locked_until > datetime.now(UTC)
            # Lose the entire account admission key. The database lock still applies.
            await limiter.redis.delete(limiter.key("password_account", user.email))
            blocked = await client.post(
                LOGIN, json={"email": user.email, "password": PASSWORD}
            )
            assert blocked.status_code == 401

        # Start a successful transaction while holding the row lock, then
        # let a separate pending request record its failure after the reset.
        async with sessions() as db:
            stored = await db.get(User, identifier, with_for_update=True)
            stored.locked_until = datetime.now(UTC) - timedelta(seconds=1)
            stored.failed_login_attempts = 4
            await db.flush()

            async def wrong():
                async with sessions() as other:
                    with pytest.raises(HTTPException) as rejected:
                        await login(
                            other, user.email, "wrong", make_request(), get_settings()
                        )
                    assert rejected.value.status_code == 401

            waiting = asyncio.create_task(wrong())
            await login(db, user.email, PASSWORD, make_request(), get_settings())
            await asyncio.wait_for(waiting, timeout=10)
        async with sessions() as db:
            stored = await db.get(User, identifier)
            assert stored.failed_login_attempts == 1
            assert stored.password_cooldown_level == 0
            assert stored.locked_until is None
    finally:
        await limiter.close()
        async with sessions.begin() as db:
            await db.execute(
                delete(AuthSession).where(AuthSession.user_id == identifier)
            )
            await db.execute(delete(User).where(User.id == identifier))
