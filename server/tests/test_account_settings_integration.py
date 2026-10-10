"""Own-account/security API tests against a disposable PostgreSQL database."""

from datetime import timedelta
from unittest.mock import AsyncMock

import test_onboarding_integration as flows
from sqlalchemy import select

from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.services.security import (
    create_access_token,
    hash_refresh_token,
    verify_password,
)
from app.modules.onboarding.models import AuditLog
from app.modules.onboarding.services.common import now
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
pytestmark = flows.pytestmark


async def change(
    w,
    current="location-test-password-123",
    new="changed-test-password-123",
    expected=200,
):
    return await flows.call(
        w,
        "POST",
        "/auth/change-password",
        {"current_password": current, "new_password": new},
        as_user="volunteer",
        expected=expected,
    )


async def test_current_user_returns_split_names_and_account_is_only_own(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Tshering", "middle_name": "Pema", "last_name": "Yangden"},
        as_user="volunteer",
    )
    me = await flows.call(w, "GET", "/auth/me", as_user="volunteer")
    assert me["full_name"] == "Tshering Pema Yangden"
    assert (me["first_name"], me["middle_name"], me["last_name"]) == (
        "Tshering",
        "Pema",
        "Yangden",
    )
    result = await flows.call(
        w, "GET", "/me/account?user_id=" + str(w["users"]["admin"]), as_user="volunteer"
    )
    assert result["account"]["id"] == str(w["users"]["volunteer"])
    assert "password_hash" not in str(result)
    assert "VOLUNTEER" in {role["code"] for role in result["roles"]}
    response = await w["client"].get(
        "/api/v1/me/account", headers=w["headers"]["volunteer"]
    )
    assert response.headers["Cache-Control"] == "no-store"
    await flows.call(w, "GET", "/me/account", as_user="anonymous", expected=401)


async def test_summary_resolves_location_membership_and_volunteer_term(workflow):
    w = workflow
    from app.modules.volunteer_terms.models import VolunteerTerm

    term = VolunteerTerm(name="Account test availability", duration_years=1)
    w["db"].add(term)
    await w["db"].commit()
    await flows.call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"volunteer_term_id": str(term.id)},
        as_user="volunteer",
    )
    await flows.call(
        w, "PATCH", "/me/profile", {"location_id": w["area"]}, as_user="volunteer"
    )
    org = await flows.organization(w)
    member = await flows.call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": org["id"]},
        as_user="volunteer",
        expected=201,
    )
    result = await flows.call(w, "GET", "/me/account", as_user="volunteer")
    assert result["country"]["iso2"] == "BT"
    assert result["location_path"][-1]["name"] == "Thimphu"
    assert result["location_path"][-1]["type_code"] == "DZONGKHAG"
    assert result["volunteer_profile"]["volunteer_term"] == "Account test availability"
    assert result["volunteer_profile"]["volunteer_term_id"] == str(term.id)
    assert result["membership"]["organization_name"] == "Workflow Organization"
    assert result["membership"]["status"] == member["status"]
    await flows.call(
        w, "POST", f"/coordinator/organization-memberships/{member['id']}/approve"
    )
    result = await flows.call(w, "GET", "/me/account", as_user="volunteer")
    assert result["membership"]["status"] == "ACTIVE"


async def test_missing_profile_and_expired_roles_do_not_break_summary(workflow):
    w = workflow
    user = await w["db"].get(User, w["users"]["applicant"])
    profile = await w["db"].get(UserProfile, user.id)
    await w["db"].delete(profile)
    role = Role(code="EXPIRED_ACCOUNT_TEST", name="Expired account test")
    w["db"].add(role)
    await w["db"].flush()
    w["db"].add(
        UserRole(user_id=user.id, role_id=role.id, expires_at=now() - timedelta(days=1))
    )
    await w["db"].commit()
    result = await flows.call(w, "GET", "/me/account", as_user="applicant")
    assert result["profile"] is None and result["volunteer_profile"] is None
    assert result["account"]["full_name"] == user.username
    assert "EXPIRED_ACCOUNT_TEST" not in {r["code"] for r in result["roles"]}


async def test_account_summary_does_not_bypass_profile_permissions(workflow):
    w = workflow
    user = User(
        email="restricted@account.example.com",
        username="restricted-account",
        password_hash="unused",
        status=flows.UserStatus.ACTIVE,
    )
    w["db"].add(user)
    await w["db"].flush()
    w["db"].add(
        UserProfile(
            user_id=user.id,
            first_name="Restricted",
            last_name="Account",
            phone="secret-contact",
        )
    )
    await w["db"].commit()
    w["headers"]["restricted"] = {
        "Authorization": "Bearer " + create_access_token(user.id, w["settings"])
    }
    result = await flows.call(w, "GET", "/me/account", as_user="restricted")
    assert result["account"]["full_name"] == "Restricted Account"
    assert result["profile"] is None and result["volunteer_profile"] is None
    assert (
        result["country"] is None
        and result["location_path"] == []
        and result["membership"] is None
    )
    assert "secret-contact" not in str(result)
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"first_name": "Changed"},
        as_user="restricted",
        expected=403,
    )


async def test_password_change_revokes_credentials_and_old_access_tokens(workflow):
    w = workflow
    user = await w["db"].get(User, w["users"]["volunteer"])
    # The fixtures use a shared cached Argon2 password.
    from test_locations_integration import password_hash

    user.password_hash = password_hash()
    token = "opaque-refresh-test-token"
    session = AuthSession(
        user_id=user.id,
        token_hash=hash_refresh_token(token),
        expires_at=now() + timedelta(days=1),
    )
    action = AccountActionToken(
        user_id=user.id,
        token_hash=hash_refresh_token("recovery-test"),
        purpose="RECOVERY",
        expires_at=now() + timedelta(hours=1),
    )
    w["db"].add_all([session, action])
    await w["db"].commit()
    response = await w["client"].post(
        "/api/v1/auth/change-password",
        headers=w["headers"]["volunteer"],
        json={
            "current_password": "location-test-password-123",
            "new_password": "changed-test-password-123",
        },
    )
    assert response.status_code == 200, response.text
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert verify_password("changed-test-password-123", user.password_hash)
    await w["db"].refresh(session)
    await w["db"].refresh(action)
    assert session.revoked_at and action.used_at
    audit = await w["db"].scalar(
        select(AuditLog).where(
            AuditLog.entity_id == user.id, AuditLog.action == "PASSWORD_CHANGED"
        )
    )
    assert audit.changes == {"fields": ["password"], "sessions_revoked": True}
    await flows.call(w, "GET", "/auth/me", as_user="volunteer", expected=401)
    await flows.call(w, "GET", "/me/account", as_user="volunteer", expected=401)
    await flows.call(w, "GET", "/me/profile", as_user="volunteer", expected=401)
    w["headers"]["volunteer"] = {
        "Authorization": "Bearer "
        + create_access_token(
            user.id, w["settings"], password_changed_at=user.password_changed_at
        )
    }
    await flows.call(w, "GET", "/auth/me", as_user="volunteer")
    await w["client"].post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "location-test-password-123"},
        headers={"Origin": "http://localhost:3000"},
    )
    login = await w["client"].post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": "changed-test-password-123"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert login.status_code == 200, login.text
    refresh = await w["client"].post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000", "Cookie": f"vmis_refresh={token}"},
    )
    assert refresh.status_code == 401


async def test_wrong_password_is_limited_and_does_not_change_hash(workflow):
    w = workflow
    user = await w["db"].get(User, w["users"]["volunteer"])
    original = user.password_hash
    for _ in range(5):
        await change(w, current="incorrect", expected=400)
    assert user.password_hash == original and user.locked_until > now()
    response = await w["client"].post(
        "/api/v1/auth/change-password",
        headers=w["headers"]["volunteer"],
        json={"current_password": "incorrect", "new_password": "another-password-123"},
    )
    assert response.status_code == 429 and int(response.headers["Retry-After"]) > 0


async def test_password_body_validation_and_spoofed_identity_are_rejected(workflow):
    w = workflow
    for payload in [
        {"current_password": "incorrect", "new_password": "short"},
        {
            "current_password": "incorrect",
            "new_password": "password-long-enough",
            "user_id": str(w["users"]["admin"]),
        },
    ]:
        result = await flows.call(
            w,
            "POST",
            "/auth/change-password",
            payload,
            as_user="volunteer",
            expected=422,
        )
        assert "password-long-enough" not in str(result)
        assert "incorrect" not in str(result)
    await flows.call(
        w,
        "POST",
        "/auth/change-password",
        {"current_password": "abc", "new_password": "password-long-enough"},
        as_user="anonymous",
        expected=401,
    )


async def test_password_whitespace_is_preserved_and_same_password_rejected(workflow):
    from app.modules.auth.services.security import hash_password

    w = workflow
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.password_hash = hash_password("  existing-password-123  ")
    await w["db"].commit()
    await change(
        w,
        current="  existing-password-123  ",
        new="  existing-password-123  ",
        expected=400,
    )
    await change(w, current="  existing-password-123  ", new="  changed-password-123  ")
    assert verify_password("  changed-password-123  ", user.password_hash)
    assert not verify_password("changed-password-123", user.password_hash)


async def test_audit_failure_rolls_back_password_and_session_revocation(
    workflow, monkeypatch
):
    from fastapi import HTTPException

    from app.modules.auth.services.security import hash_password

    w = workflow
    user = await w["db"].get(User, w["users"]["volunteer"])
    identifier = user.id
    user.password_hash = hash_password("existing-test-password-123")
    session = AuthSession(
        user_id=identifier,
        token_hash=hash_refresh_token("rollback-session"),
        expires_at=now() + timedelta(days=1),
    )
    w["db"].add(session)
    await w["db"].commit()
    session_id, original = session.id, user.password_hash
    monkeypatch.setattr(
        "app.modules.auth.services.passwords.emit",
        AsyncMock(side_effect=HTTPException(503, "Audit unavailable")),
    )
    await change(w, current="existing-test-password-123", expected=503)
    user = await w["db"].get(User, identifier, populate_existing=True)
    session = await w["db"].get(AuthSession, session_id, populate_existing=True)
    assert user.password_hash == original and user.password_changed_at is None
    assert session.revoked_at is None
