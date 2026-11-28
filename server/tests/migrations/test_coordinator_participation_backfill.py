"""Data-selection/idempotency proof in memory; PostgreSQL execution is separate."""

import importlib.util
from pathlib import Path

import sqlalchemy as sa


def test_backfill_keeps_expiry_and_existing_roles_and_only_enrolls_active_coordinators(
    monkeypatch,
):
    path = (
        Path(__file__).resolve().parents[2]
        / "alembic/versions/20261029_0050_coordinator_participation_access.py"
    )
    spec = importlib.util.spec_from_file_location("participation_backfill", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite://")
    with engine.begin() as db:
        db.connection.driver_connection.create_function("now", 0, lambda: "2026-10-29")
        db.exec_driver_sql("CREATE TABLE roles (id TEXT, code TEXT, is_active BOOLEAN)")
        db.exec_driver_sql("CREATE TABLE users (id TEXT, status TEXT, deleted_at TEXT)")
        db.exec_driver_sql(
            "CREATE TABLE user_roles (user_id TEXT, role_id TEXT, assigned_by_user_id TEXT, expires_at TEXT, PRIMARY KEY(user_id,role_id))"
        )
        db.exec_driver_sql(
            "INSERT INTO roles VALUES ('v','VOLUNTEER',true),('c','CLUSTER_COORDINATOR',true),('d','DZONGKHAG_COORDINATOR',true),('a','APPLICANT',true)"
        )
        db.exec_driver_sql(
            "INSERT INTO users VALUES ('new','ACTIVE',NULL),('expired','ACTIVE',NULL),('ended','ACTIVE',NULL),('applicant','ACTIVE',NULL),('suspended','SUSPENDED',NULL),('deleted','ACTIVE','2026-01-01')"
        )
        db.exec_driver_sql(
            "INSERT INTO user_roles (user_id,role_id,expires_at) VALUES ('new','c',NULL),('new','a',NULL),('expired','d',NULL),('expired','v','2026-01-01'),('ended','c','2026-01-01'),('applicant','a',NULL),('suspended','c',NULL),('deleted','d',NULL)"
        )
        monkeypatch.setattr(
            migration.op, "execute", lambda sql: db.execute(sa.text(sql))
        )
        migration.upgrade()
        migration.upgrade()
        memberships = db.exec_driver_sql(
            "SELECT user_id, expires_at FROM user_roles WHERE role_id='v' ORDER BY user_id"
        ).all()
        assert memberships == [("expired", "2026-01-01"), ("new", None)]
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM user_roles WHERE user_id='new'"
            ).scalar_one()
            == 3
        )
        migration.downgrade()
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM user_roles WHERE role_id='v'"
            ).scalar_one()
            == 2
        )
    engine.dispose()
