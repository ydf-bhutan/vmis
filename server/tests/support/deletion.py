"""User deletion permissions, retention, credential revocation, and atomicity."""

from datetime import timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.services.security import hash_refresh_token
from app.modules.emails.models import EmailJob
from app.modules.onboarding.models import EmailVerification
from app.modules.onboarding.services.common import now
from app.modules.permissions.catalog import permission_groups_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.users.models import User
from tests.support import onboarding as flows

api = flows.api

files_api = flows.files_api

workflow = flows.workflow

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def deletion(workflow):
    w = workflow
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    operations = (
        "users.delete",
        "users.read",
        "users.update",
        "users.activate",
        "users.deactivate",
        "users.resend_invitation",
        "users.send_recovery_link",
    )
    codes = set().union(*(permission_groups_for(operation) for operation in operations))
    permissions = await w["db"].scalars(
        select(Permission).where(Permission.code.in_(codes))
    )
    for permission in permissions:
        w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].commit()
    return w


async def remove(w, *, target="volunteer", actor="admin", body=None, expected=204):
    user = await w["db"].get(User, w["users"][target])
    response = await w["client"].request(
        "DELETE",
        f"/api/v1/users/{user.id}",
        headers=w["headers"].get(actor, {}),
        json=body
        if body is not None
        else {
            "confirmation_email": user.email,
            "reason": "Remove synthetic test account",
        },
    )
    assert response.status_code == expected, response.text
    if expected == 204:
        assert not response.content
    return response


async def credentials(w):
    identifier = w["users"]["volunteer"]
    user = await w["db"].get(User, identifier)
    timestamp = now()
    session = AuthSession(
        user_id=identifier,
        token_hash=hash_refresh_token("user-delete-test-refresh"),
        expires_at=timestamp + timedelta(days=1),
    )
    action = AccountActionToken(
        user_id=identifier,
        token_hash=hash_refresh_token("user-delete-test-action"),
        purpose="RECOVERY",
        expires_at=timestamp + timedelta(hours=1),
    )
    verification = EmailVerification(
        user_id=identifier,
        email=user.email,
        token_hash="d" * 64,
        expires_at=timestamp + timedelta(hours=1),
    )
    job = EmailJob(
        recipient_user_id=identifier,
        recipient_email=user.email,
        template_name="TRANSACTIONAL",
        context={},
        idempotency_key="deletion-test-email",
    )
    w["db"].add_all([session, action, verification, job])
    await w["db"].commit()
    return session.id, action.id, verification.id, job.id
