"""The move from 70 to 45 permissions never widens a role, and can be undone."""

import uuid

import pytest
import pytest_asyncio
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.modules.roles.defaults import DEFAULT_GRANTS
from app.scripts.role_permission_report import conversion, read_roles, role_report

pytestmark = pytest.mark.asyncio
BUILT_IN = frozenset(DEFAULT_GRANTS)
# What coordinators gain by sharing one report permission. The server still checks
# the live role before every report step.
REPORT_STEPS = {
    "reports.submit_cluster",
    "reports.submit_district",
    "reports.receive_district",
    "reports.forward",
}


async def grants(connection) -> dict[str, set[str]]:
    rows = await connection.execute(
        text("""
            SELECT r.code, p.code FROM roles r
            JOIN role_permissions rp ON rp.role_id = r.id
            JOIN permissions p ON p.id = rp.permission_id
        """)
    )
    result: dict[str, set[str]] = {}
    for role, code in rows:
        result.setdefault(role, set()).add(code)
    return result


async def run(connection, direction: str) -> None:
    # Later revisions add permissions of their own, so they are undone first.
    scripts = ScriptDirectory.from_config(Config("alembic.ini"))
    later = [
        scripts.get_revision(revision).module
        for revision in ("20270101_0181", "20261231_0180")
    ]
    steps = [*later, conversion()]
    if direction == "upgrade":
        steps.reverse()

    def migrate(sync):
        with Operations.context(MigrationContext.configure(sync)):
            for step in steps:
                getattr(step, direction)()

    await connection.run_sync(migrate)


async def add_role(connection, code: str, permissions: set[str]) -> None:
    await connection.execute(
        text("""
            INSERT INTO roles (id, code, name, is_system_role, is_active)
            VALUES (:id, :code, :code, false, true)
        """),
        {"id": uuid.uuid4(), "code": code},
    )
    await grant(connection, code, permissions)


async def grant(connection, code: str, permissions: set[str]) -> None:
    for permission in permissions:
        added = await connection.execute(
            text("""
                INSERT INTO role_permissions (role_id, permission_id)
                SELECT r.id, p.id FROM roles r, permissions p
                WHERE r.code = :role AND p.code = :permission
            """),
            {"role": code, "permission": permission},
        )
        assert added.rowcount == 1, permission


@pytest_asyncio.fixture
async def connection(integration_engine):
    async with integration_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            yield connection
        finally:
            await transaction.rollback()


async def test_built_in_roles_keep_their_access(connection):
    rules = conversion()
    upgraded = await grants(connection)
    await run(connection, "downgrade")
    before = await grants(connection)
    assert set().union(*before.values()) <= rules.BEFORE.keys()
    await run(connection, "upgrade")
    assert await grants(connection) == upgraded
    for role in BUILT_IN:
        assert upgraded[role] == DEFAULT_GRANTS[role], role
        old = rules.operations(before[role], rules.BEFORE)
        new = rules.operations(upgraded[role], rules.AFTER)
        assert old <= new, role
        extra = REPORT_STEPS if "COORDINATOR" in role else set()
        assert new - old <= extra, role


async def test_custom_roles_never_gain_access_and_the_change_can_be_undone(connection):
    await run(connection, "downgrade")
    roles = {
        "T_WHOLE": {"events.organize", "events.release", "events.attendance"},
        "T_PART": {"events.organize", "events.release", "files.own"},
        "T_FEEDBACK": {"communication.manage"},
        "T_EXPORT": {"audit_logs.export"},
        "T_EMPTY": set(),
    }
    for code, permissions in roles.items():
        await add_role(connection, code, permissions)
    await run(connection, "upgrade")
    after = await grants(connection)
    assert after["T_WHOLE"] == {"events.view", "events.run"}
    assert after["T_PART"] == {"personal.use", "portfolio.add_own", "events.view"}
    assert after["T_FEEDBACK"] == {"feedback.administer"}
    assert "T_EXPORT" not in after and "T_EMPTY" not in after

    reported = {
        role.code: role_report(role.code, before, now)[1]
        for role, before, now in await read_roles(connection)
    }
    assert reported["T_WHOLE"] == []
    assert [name for name, _ in reported["T_PART"]] == [
        "View, create and edit managed events",
        "Publish managed events",
    ]
    assert reported["T_EXPORT"] == [
        ("Export audit logs", [("View audit logs", ["View audit logs"])])
    ]

    # An administrator decides one role, and creates another.
    await grant(connection, "T_EXPORT", {"audit.review"})
    await add_role(connection, "T_NEW", {"events.approvals", "accounts.administer"})
    await run(connection, "downgrade")
    restored = await grants(connection)
    for code in ("T_WHOLE", "T_PART", "T_FEEDBACK"):
        assert restored[code] == roles[code]
    assert restored["T_EXPORT"] == {"audit.view", "audit_logs.export"}
    assert restored["T_NEW"] == {
        "events.review",
        "accounts.view",
        "accounts.manage",
        "accounts.status",
        "access.view",
        "access.assign",
    }


@pytest.mark.parametrize("role", ["T_CUSTOM", "CLUSTER_COORDINATOR"])
async def test_no_combination_of_two_permissions_gains_access(role):
    rules = conversion()
    for first in rules.BEFORE:
        for second in rules.BEFORE:
            held = {first, second}
            old = rules.operations(held, rules.BEFORE)
            new = rules.operations(rules.convert(role, held), rules.AFTER)
            extra = REPORT_STEPS if role != "T_CUSTOM" else set()
            assert new <= old | rules.PERSONAL | extra, held
