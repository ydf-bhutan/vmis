"""Own skills and achievements, and what an administrator's menu leaves out."""

import uuid

import pytest
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import func, select, text

from app.modules.organizations.models import OrganizationMembership
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User
from tests.integration.onboarding.test_portfolio_records import (  # noqa: F401
    decide,
    evidence,
    payload,
    submit,
)
from tests.integration.roles.test_permission_simplification import (  # noqa: F401
    add_role,
    connection,
    grants,
)
from tests.support import onboarding as flows

pytestmark = flows.pytestmark
CODE = "portfolio.add_own"
OWN = "/me/portfolio-records"


async def _own_entries(w, as_user):
    return (await flows.call(w, "GET", "/me/portfolio", as_user=as_user))[
        "profile_records"
    ]


async def test_unticking_hides_and_refuses_and_ticking_restores(evidence):  # noqa: F811
    w = evidence
    row = await submit(w)
    await decide(w, row)
    data = await payload(w, "ACHIEVEMENT")
    assert [item["id"] for item in await _own_entries(w, "volunteer")] == [row["id"]]

    await flows.set_permission(w, "VOLUNTEER", CODE, False)
    try:
        for method, path, body in (
            ("GET", OWN, None),
            ("GET", f"{OWN}/policy", None),
            ("GET", f"{OWN}/options/categories", None),
            ("GET", f"{OWN}/{row['id']}", None),
            ("GET", f"{OWN}/{row['id']}/document-url", None),
            ("POST", OWN, data),
            ("POST", f"{OWN}/{row['id']}/withdraw", {"version": 2}),
        ):
            await flows.call(w, method, path, body, as_user="volunteer", expected=403)
        assert await _own_entries(w, "volunteer") == []
        # The rest of the profile still works, and reviewers still see the entry.
        await flows.call(w, "GET", "/me/portfolio", as_user="volunteer")
        kept = await flows.call(w, "GET", f"/portfolio-records/{row['id']}")
        assert kept["status"] == "APPROVED"
    finally:
        await flows.set_permission(w, "VOLUNTEER", CODE, True)
    assert [item["id"] for item in await _own_entries(w, "volunteer")] == [row["id"]]


async def test_administrators_review_but_do_not_list_their_own(evidence):  # noqa: F811
    w = evidence
    me = await flows.call(w, "GET", "/auth/me")
    assert "portfolio_records.manage_own" not in me["permissions"]
    assert "portfolio_records.review_all" in me["permissions"]
    await flows.call(w, "GET", OWN, expected=403)
    await decide(w, await submit(w))

    await flows.set_permission(w, "ADMIN", CODE, True)
    try:
        assert await flows.call(w, "GET", OWN) == []
        await submit(w, as_user="admin")
        count = select(func.count()).where(
            PortfolioRecord.user_id == w["users"]["admin"]
        )
        assert await w["db"].scalar(count) == 1
    finally:
        await flows.set_permission(w, "ADMIN", CODE, False)
    assert await w["db"].scalar(count) == 1
    assert await _own_entries(w, "admin") == []


async def test_administrators_can_still_give_the_user_role(workflow):
    w = workflow
    roles = await flows.call(w, "GET", "/lookups/roles")
    user_role = next(row for row in roles if row["name"] == "User")
    suffix = uuid.uuid4().hex[:10]
    created = await flows.call(
        w,
        "POST",
        "/users",
        {
            "email": f"invited-{suffix}@example.com",
            "username": f"invited_{suffix}",
            "first_name": "Invited",
            "role_id": user_role["id"],
        },
        expected=201,
    )
    person = await w["db"].get(User, uuid.UUID(created["id"]))
    assert person is not None


async def test_administrators_cannot_apply_as_coordinators(workflow):
    w = workflow
    drafts = "/me/coordinator-application-drafts"
    application = {
        "application_type": "ADMINISTRATIVE_AREA",
        "administrative_area_id": w["area"],
        "reason": "Coordinate this Dzongkhag",
        "supporting_file_id": str(uuid.uuid4()),
    }
    for path, body in (
        (f"{drafts}/cluster", None),
        ("/coordinator-applications", application),
    ):
        refused = await flows.call(w, "POST", path, body, expected=403)
        assert "Administrator accounts cannot apply" in str(refused)
    # Everyone else still can, and an earlier application stays readable.
    await flows.call(w, "POST", f"{drafts}/cluster", as_user="applicant")
    assert await flows.call(w, "GET", "/me/coordinator-applications") == []


async def test_a_new_administrator_can_only_withdraw_an_earlier_application(workflow):
    w = workflow
    row = await flows.application(w, (await flows.organization(w))["id"])
    await flows.call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/request-revision",
        {"comment": "Clarify your reason for applying"},
    )
    admin = await w["db"].scalar(select(Role).where(Role.code == "ADMIN"))
    await assign_account_role(w["db"], w["users"]["applicant"], admin)
    await w["db"].commit()

    own = f"/me/coordinator-applications/{row['id']}"
    await flows.call(w, "GET", own, as_user="applicant")
    for method, path, body in (
        ("PATCH", own, {"reason": "Clearer reason"}),
        ("POST", f"{own}/resubmit", None),
    ):
        await flows.call(w, method, path, body, as_user="applicant", expected=403)
    cancelled = await flows.call(w, "POST", f"{own}/cancel", as_user="applicant")
    assert cancelled["status"] == "CANCELLED"


async def test_menu_knows_whether_an_administrator_has_organizations(workflow):
    w = workflow
    db, admin = w["db"], w["users"]["admin"]

    async def shown(as_user="admin"):
        me = await flows.call(w, "GET", "/auth/me", as_user=as_user)
        return me["has_own_organizations"]

    assert await shown() is False
    assert await shown("volunteer") is None  # Never looked up for anyone else.
    organization = await flows.organization(w)
    membership = OrganizationMembership(
        user_id=admin,
        organization_id=uuid.UUID(organization["id"]),
        status="ACTIVE",
        is_primary=True,
    )
    db.add(membership)
    await db.commit()
    assert await shown() is True
    await db.delete(membership)
    await db.commit()
    assert await shown() is False


@pytest.mark.parametrize("again", [False, True])
async def test_existing_roles_keep_what_they_had(connection, again):  # noqa: F811
    migration = (
        ScriptDirectory.from_config(Config("alembic.ini"))
        .get_revision("20261231_0180")
        .module
    )

    async def run(direction):
        def migrate(sync):
            with Operations.context(MigrationContext.configure(sync)):
                getattr(migration, direction)()

        await connection.run_sync(migrate)

    installed = await grants(connection)
    await run("downgrade")
    before = await grants(connection)
    assert not any(CODE in codes for codes in before.values())
    assert not await connection.scalar(
        text("SELECT count(*) FROM permissions WHERE code = :code"), {"code": CODE}
    )
    await add_role(connection, "T_PERSONAL", {"personal.use", "events.view"})
    await add_role(connection, "T_OFFICE", {"events.view"})
    await run("upgrade")
    if again:
        await run("downgrade")
        await run("upgrade")
    after = await grants(connection)
    assert after.pop("T_PERSONAL") == {"personal.use", "events.view", CODE}
    assert after.pop("T_OFFICE") == {"events.view"}
    assert after == installed
    assert CODE not in after["ADMIN"]
    for role in ("USER", "VOLUNTEER", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"):
        assert CODE in after[role]
