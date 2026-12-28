"""Let only the audit worker write the final audit history.

Migrations and releases connect as the schema owner. The API and the other workers
connect as ``vmis_app``, and the audit worker connects as ``vmis_audit``. The owner
keeps every privilege, so it must not be a runtime login once the roles are in use.
"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

APP_ROLE = "vmis_app"
AUDIT_ROLE = "vmis_audit"
PRIVILEGES = ["SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE"]

# Other tables keep full read and write access. Views are read-only.
APP_TABLES = {
    "audit_logs": {"SELECT"},
    "audit_outbox": {"SELECT", "INSERT"},
    "audit_retention_settings": {"SELECT", "INSERT", "UPDATE"},
    "audit_cleanup_runs": {"SELECT", "UPDATE"},
    "alembic_version": {"SELECT"},
}
# History can be added and expired, but never edited.
AUDIT_TABLES = {
    "audit_logs": {"SELECT", "INSERT", "DELETE"},
    "audit_outbox": {"SELECT", "INSERT", "UPDATE", "DELETE"},
    "audit_retention_settings": {"SELECT", "UPDATE"},
    "audit_cleanup_runs": {"SELECT", "INSERT", "UPDATE"},
}


async def _relations(connection: AsyncConnection) -> list[tuple[str, bool]]:
    """List tables and views, marking which are views."""
    rows = await connection.execute(
        text(
            "SELECT c.relname, c.relkind IN ('v', 'm') FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm') ORDER BY 1"
        )
    )
    return [(name, is_view) for name, is_view in rows]


def _expected(role: str, table: str, is_view: bool) -> set[str]:
    if role == AUDIT_ROLE:
        return AUDIT_TABLES.get(table, set())
    if table.startswith("legacy_"):
        return set()
    if is_view:
        return {"SELECT"}
    return APP_TABLES.get(table, {"SELECT", "INSERT", "UPDATE", "DELETE"})


async def runtime_roles_exist(connection: AsyncConnection) -> bool:
    """Return whether the split is provisioned; reject a partial or unsafe one."""
    rows = {
        row.rolname: row
        for row in await connection.execute(
            text(
                "SELECT r.rolname, r.rolsuper, r.rolcreaterole, r.rolbypassrls, "
                "EXISTS (SELECT 1 FROM pg_auth_members m WHERE m.member = r.oid) AS member "
                "FROM pg_roles r WHERE r.rolname IN (:app, :audit)"
            ),
            {"app": APP_ROLE, "audit": AUDIT_ROLE},
        )
    }
    if not rows:
        return False
    if missing := {APP_ROLE, AUDIT_ROLE} - rows.keys():
        raise SystemExit(f"Missing database role: {', '.join(sorted(missing))}")
    for name, row in rows.items():
        if row.rolsuper or row.rolcreaterole or row.rolbypassrls or row.member:
            raise SystemExit(
                f"Database role {name} must not have elevated attributes or "
                "belong to another role"
            )
    return True


async def apply_privileges(connection: AsyncConnection) -> bool:
    """Reset both roles to the expected grants in the caller's transaction."""
    if not await runtime_roles_exist(connection):
        return False
    roles = f"{APP_ROLE}, {AUDIT_ROLE}"
    quoted = await connection.scalar(text("SELECT quote_ident(current_database())"))
    for statement in (
        f"GRANT CONNECT ON DATABASE {quoted} TO {roles}",
        f"GRANT USAGE ON SCHEMA public TO {roles}",
        f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {roles}",
        f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {roles}",
        f"GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {APP_ROLE}",
    ):
        await connection.execute(text(statement))
    quote = connection.dialect.identifier_preparer.quote
    for table, is_view in await _relations(connection):
        for role in (APP_ROLE, AUDIT_ROLE):
            if privileges := _expected(role, table, is_view):
                await connection.execute(
                    text(
                        f"GRANT {', '.join(sorted(privileges))} "
                        f"ON TABLE public.{quote(table)} TO {role}"
                    )
                )
    return True


async def privilege_problems(connection: AsyncConnection) -> list[str]:
    """Compare effective privileges, including any inherited through PUBLIC."""
    rows = await connection.execute(
        text(
            "SELECT r.name, c.relname, c.relkind IN ('v', 'm'), p.name, has_table_privilege(r.name, c.oid, p.name) "
            "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "CROSS JOIN unnest(CAST(:roles AS text[])) AS r(name) "
            "CROSS JOIN unnest(CAST(:privileges AS text[])) AS p(name) "
            "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm') ORDER BY 1, 2, 4"
        ),
        {"roles": [APP_ROLE, AUDIT_ROLE], "privileges": PRIVILEGES},
    )
    return [
        f"{role} {'has' if granted else 'lacks'} {privilege} on {table}"
        for role, table, is_view, privilege, granted in rows
        if granted != (privilege in _expected(role, table, is_view))
    ]
