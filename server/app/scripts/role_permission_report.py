"""List what each role becomes under the 45 permissions. Reads only.

Run it before revision 20261230_0178 to prepare, or after it to see what still needs
a decision. Before the upgrade, a role keeps a feature if an administrator first adds
the missing permissions named here.
"""

import asyncio
from collections import defaultdict
from types import ModuleType

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

REVISION = "20261230_0178"


def conversion() -> ModuleType:
    script = ScriptDirectory.from_config(Config("alembic.ini"))
    return script.get_revision(REVISION).module


def role_report(role_code: str, before: set[str], now: set[str] | None = None):
    """Names of the new permissions, and each lost permission with ways to keep it."""
    rules = conversion()
    granted = rules.convert(role_code, before) if now is None else now
    allowed = rules.operations(before, rules.BEFORE)
    kept = rules.operations(granted, rules.AFTER)
    decisions = []
    for code, (_, name, _, operations) in rules.BEFORE.items():
        missing = operations - kept
        if code not in before or not missing:
            continue
        options = []
        for _, new_name, _, included in rules.AFTER.values():
            if included & missing:
                extra = included - allowed - rules.PERSONAL
                options.append(
                    (
                        new_name,
                        [item[1] for item in rules.BEFORE.values() if item[3] & extra],
                    )
                )
        decisions.append((name, options))
    names = [item[1] for code, item in rules.AFTER.items() if code in granted]
    return names, decisions


async def read_roles(connection: AsyncConnection):
    upgraded = await connection.run_sync(
        lambda sync: inspect(sync).has_table("role_permission_backups")
    )
    roles = {
        row.id: row
        for row in await connection.execute(
            text("""
                SELECT r.id, r.code, r.name, r.is_system_role, count(ur.user_id) AS people
                FROM roles r LEFT JOIN user_roles ur ON ur.role_id = r.id
                GROUP BY r.id ORDER BY r.is_system_role, r.name
            """)
        )
    }
    current = defaultdict(set)
    for role_id, code in await connection.execute(
        text("""
            SELECT rp.role_id, p.code FROM role_permissions rp
            JOIN permissions p ON p.id = rp.permission_id WHERE p.is_active
        """)
    ):
        current[role_id].add(code)
    if not upgraded:
        return [(role, current[role_id], None) for role_id, role in roles.items()]
    before = defaultdict(set)
    for role_id, code in await connection.execute(
        text("SELECT role_id, permission_code FROM role_permission_backups")
    ):
        before[role_id].add(code)
    # Roles created after the upgrade already use the new permissions.
    return [
        (role, before[role_id], current[role_id])
        for role_id, role in roles.items()
        if role_id in before
    ]


async def main() -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            roles = await read_roles(connection)
    finally:
        await engine.dispose()
    undecided = 0
    for role, before, now in roles:
        names, decisions = role_report(role.code, before, now)
        kind = "built-in" if role.is_system_role else "custom"
        people = "1 person" if role.people == 1 else f"{role.people} people"
        print(f"\n{role.name} ({kind}, {people})")
        print(f"  Has: {', '.join(names) or 'nothing'}")
        for name, options in decisions:
            undecided += 1
            print(f"  Decide: '{name}' was not moved in full.")
            for new_name, extra in options:
                also = f" It also allows: {', '.join(extra)}." if extra else ""
                print(f"    To keep it, give '{new_name}'.{also}")
    print(f"\n{len(roles)} roles, {undecided} decisions needed.")


if __name__ == "__main__":
    asyncio.run(main())
