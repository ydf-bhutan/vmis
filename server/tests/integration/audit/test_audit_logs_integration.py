"""Real retained deletion audit reads, access boundaries, and pagination."""

import uuid
from urllib.parse import quote

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.modules.onboarding.models import AuditLog
from app.modules.permissions.catalog import permission_groups_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.users.models import User
from tests.support import deletion as deletion_tests
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def audit(deletion):
    w = deletion
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    codes = permission_groups_for("audit_logs.read")
    permissions = await w["db"].scalars(
        select(Permission).where(Permission.code.in_(codes))
    )
    for permission in permissions:
        w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].commit()
    return w


async def test_deleted_user_reason_identity_and_actor_remain_readable(audit):
    w = audit
    user = await w["db"].get(User, w["users"]["volunteer"])
    email = user.email
    reason = "Duplicate account confirmed by administrator"
    await deletion_tests.remove(w, body={"confirmation_email": email, "reason": reason})
    logs = await flows.call(w, "GET", "/admin/audit-logs?action=DELETED")
    assert len(logs) == 1
    log = logs[0]
    assert log["actor"]["id"] == str(w["users"]["admin"])
    assert log["target"]["id"] == str(user.id)
    assert log["target"]["email"] == email
    assert log["target"]["name"] == "Volunteer Test"
    assert log["changes"]["reason"] == reason
    assert log["changes"]["previous_status"] == "ACTIVE"
    detail = await flows.call(w, "GET", f"/admin/audit-logs/{log['id']}")
    assert detail == log
    for search in [email, "Volunteer Test", reason, str(user.id)]:
        result = await flows.call(w, "GET", "/admin/audit-logs?search=" + quote(search))
        assert [row["id"] for row in result] == [log["id"]]
    await flows.call(w, "GET", f"/users/{user.id}", expected=404)


@pytest.mark.parametrize("actor,expected", [("anonymous", 401), ("volunteer", 403)])
@pytest.mark.parametrize(
    "path",
    ["/admin/audit-logs", "/admin/audit-logs/00000000-0000-0000-0000-000000000001"],
)
async def test_audit_reads_require_dedicated_permission(audit, actor, expected, path):
    await flows.call(audit, "GET", path, as_user=actor, expected=expected)


async def test_audit_pagination_system_events_literal_search_and_read_only(audit):
    w = audit
    identifiers = [uuid.uuid4(), uuid.uuid4()]
    action = f"TEST_{uuid.uuid4().hex}"
    for identifier, reason in zip(
        identifiers, ["literal 100% record", "another record"], strict=True
    ):
        w["db"].add(
            AuditLog(
                id=identifier,
                actor_user_id=None,
                action=action,
                entity_type="synthetic",
                entity_id=uuid.uuid4(),
                changes={"reason": reason},
            )
        )
    await w["db"].commit()
    first = await w["client"].get(
        f"/api/v1/admin/audit-logs?page_size=1&action={action}",
        headers=w["headers"]["admin"],
    )
    assert first.status_code == 200
    payload = first.json()
    assert payload["meta"]["total_items"] == 2
    assert payload["meta"]["has_next"] is True
    assert payload["data"][0]["actor"]["name"] == "System"
    second = await flows.call(
        w, "GET", f"/admin/audit-logs?page_size=1&page=2&action={action}"
    )
    assert payload["data"][0]["id"] != second[0]["id"]
    matches = await flows.call(
        w, "GET", f"/admin/audit-logs?search=%25&action={action}"
    )
    assert len(matches) == 1
    assert matches[0]["changes"]["reason"] == "literal 100% record"
    assert await flows.call(w, "GET", "/admin/audit-logs?search=%27%20OR%201%3D1") == []
    await flows.call(w, "GET", f"/admin/audit-logs/{uuid.uuid4()}", expected=404)
    await flows.call(w, "GET", "/admin/audit-logs/not-a-uuid", expected=422)
    await flows.call(w, "GET", "/admin/audit-logs?page_size=101", expected=422)
    await flows.call(w, "DELETE", f"/admin/audit-logs/{identifiers[0]}", expected=405)
