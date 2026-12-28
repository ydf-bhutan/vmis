import pytest
from sqlalchemy import func, select

from app.modules.audit.models import AuditOutbox
from app.modules.roles.models import Role
from app.modules.users.models import User
from tests.support import onboarding as flows

pytestmark = [pytest.mark.asyncio, pytest.mark.database]
workflow = flows.workflow
SETTINGS = "/admin/onboarding-settings"


def account(email):
    return {
        "email": email,
        "password": "switch-registration-password-123",
        "first_name": "Switch",
    }


async def set_open(w, value):
    policy = await flows.call(w, "GET", SETTINGS)
    policy.pop("updated_at")
    return await flows.call(
        w, "PUT", SETTINGS, {**policy, "allow_public_registration": value}
    )


async def test_closed_registration_blocks_sign_ups_but_not_invitations(workflow):
    w = workflow
    existing = account("switch-existing@example.com")
    assert (await flows.call(w, "GET", "/onboarding/options"))[
        "allow_public_registration"
    ] is True
    await flows.call(
        w, "POST", "/auth/register", existing, as_user="anonymous", expected=201
    )

    assert (await set_open(w, False))["allow_public_registration"] is False
    options = await w["client"].get("/api/v1/onboarding/options")
    assert options.json()["data"]["allow_public_registration"] is False
    before = await w["db"].scalar(select(func.count()).select_from(User))
    # A registered address gets the same answer, so nothing is disclosed.
    for body in (existing, account("switch-new@example.com")):
        response = await w["client"].post("/api/v1/auth/register", json=body)
        assert response.status_code == 403, response.text
        assert response.json()["detail"]["code"] == "REGISTRATION_CLOSED"
    assert await w["db"].scalar(select(func.count()).select_from(User)) == before

    role = await w["db"].scalar(select(Role).where(Role.code == "USER"))
    await flows.call(
        w,
        "POST",
        "/users",
        {
            "email": "switch-invited@example.com",
            "first_name": "Invited",
            "role_id": str(role.id),
        },
        expected=201,
    )

    await set_open(w, True)
    await flows.call(
        w,
        "POST",
        "/auth/register",
        account("switch-new@example.com"),
        as_user="anonymous",
        expected=201,
    )


async def test_switch_needs_permission_and_is_kept_by_older_clients(workflow):
    w = workflow
    saved = await set_open(w, False)
    saved.pop("updated_at")
    await flows.call(w, "PUT", SETTINGS, saved, as_user="applicant", expected=403)
    # A client that does not know the field must not reopen sign-ups.
    del saved["allow_public_registration"]
    kept = await flows.call(w, "PUT", SETTINGS, saved)
    assert kept["allow_public_registration"] is False
    assert await w["db"].scalar(
        select(func.count())
        .select_from(AuditOutbox)
        .where(AuditOutbox.payload["entity_type"].astext == "onboarding_policy")
    )
