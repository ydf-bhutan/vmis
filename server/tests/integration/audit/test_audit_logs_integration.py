"""Real retained deletion audit reads, access boundaries, and pagination."""

import csv
import io
import uuid
from datetime import UTC, datetime
from urllib.parse import quote

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services import audit_logs as audit_service
from app.modules.audit.services import request as audit_request
from app.modules.audit.services.capture import capture
from app.modules.audit.services.ingestion import drain_batch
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
    permission = await w["db"].scalar(
        select(Permission).where(Permission.code == "audit.review")
    )
    w["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await w["db"].commit()
    return w


async def test_deleted_user_reason_identity_and_actor_remain_readable(audit):
    w = audit
    user = await w["db"].get(User, w["users"]["volunteer"])
    email = user.email
    reason = "Duplicate account confirmed by administrator"
    await deletion_tests.remove(w, body={"confirmation_email": email, "reason": reason})
    await drain_batch(w["db"])
    logs = await flows.call(w, "GET", "/admin/audit-logs?action=DELETED")
    assert len(logs) == 1
    log = logs[0]
    assert log["actor"]["id"] == str(w["users"]["admin"])
    assert log["target"]["id"] == str(user.id)
    assert log["target"]["email"] == email
    assert log["target"]["name"] == "Volunteer Test"
    assert log["reason_code"] == "ACCOUNT_DELETED"
    assert "reason" not in log["changes"]
    assert log["outcome"] == "succeeded"
    assert log["target"]["source_unavailable"] is None
    assert log["changes"]["previous_status"] == "ACTIVE"
    detail = await flows.call(w, "GET", f"/admin/audit-logs/{log['id']}")
    assert detail["target"]["source_unavailable"] is True
    assert detail["target"]["name"] == log["target"]["name"]
    for search in [email, "Volunteer Test", str(user.id)]:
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
                target_snapshot={"name": reason},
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
    assert payload["data"][0]["actor"]["name"] == "Unavailable"
    assert payload["data"][0]["outcome"] == "unavailable"
    second = await flows.call(
        w, "GET", f"/admin/audit-logs?page_size=1&page=2&action={action}"
    )
    assert payload["data"][0]["id"] != second[0]["id"]
    matches = await flows.call(
        w, "GET", f"/admin/audit-logs?search=%25&action={action}"
    )
    assert [log["id"] for log in matches] == [str(identifiers[0])]
    assert await flows.call(w, "GET", "/admin/audit-logs?search=%27%20OR%201%3D1") == []
    await flows.call(w, "GET", f"/admin/audit-logs/{uuid.uuid4()}", expected=404)
    await flows.call(w, "GET", "/admin/audit-logs/not-a-uuid", expected=422)
    await flows.call(w, "GET", "/admin/audit-logs?page_size=101", expected=422)
    await flows.call(w, "DELETE", f"/admin/audit-logs/{identifiers[0]}", expected=405)


async def test_account_snapshots_survive_rename_and_physical_removal(audit):
    from sqlalchemy import delete

    from app.modules.users.models import UserProfile, UserStatus

    db = audit["db"]
    ids = [uuid.uuid4(), uuid.uuid4()]
    for identifier, name in zip(
        ids, ["Historical Actor", "Historical Target"], strict=True
    ):
        db.add(
            User(
                id=identifier,
                email=f"{identifier}@audit.example.com",
                username=identifier.hex,
                password_hash="synthetic-fixture",
                status=UserStatus.ACTIVE,
                profile=UserProfile(full_name=name),
            )
        )
    await db.flush()
    await capture(
        db,
        actor_user_id=ids[0],
        entity_type="user",
        entity_id=ids[1],
        action="SNAPSHOT_TEST",
        changes={
            "before": {"status": "ACTIVE", "password_hash": "never persist"},
            "after": {"status": "DEACTIVATED"},
            "raw_request": {"cookie": "never persist"},
        },
    )
    await db.commit()
    queued = await db.scalar(
        select(AuditOutbox).where(
            AuditOutbox.payload["action"].astext == "SNAPSHOT_TEST"
        )
    )
    log_id = queued.id
    assert "never persist" not in str(queued.payload)
    assert await db.get(AuditLog, log_id) is None
    for identifier in ids:
        user = await db.get(User, identifier)
        profile = await db.get(UserProfile, identifier)
        user.email = f"changed-{identifier}@audit.example.com"
        profile.full_name = "Changed"
    await db.flush()
    await db.execute(delete(UserProfile).where(UserProfile.user_id.in_(ids)))
    await db.execute(delete(User).where(User.id.in_(ids)))
    await db.commit()
    assert await drain_batch(db) >= 1

    event = await flows.call(audit, "GET", f"/admin/audit-logs/{log_id}")
    assert event["actor"]["id"] == str(ids[0])
    assert event["actor"]["name"] == "Historical Actor"
    assert event["actor"]["email"] == f"{ids[0]}@audit.example.com"
    assert event["target"]["name"] == "Historical Target"
    assert event["target"]["email"] == f"{ids[1]}@audit.example.com"
    assert event["target"]["source_unavailable"] is True
    assert event["changes"] == {
        "before": {"status": "ACTIVE"},
        "after": {"status": "DEACTIVATED"},
    }
    rows = await flows.call(
        audit,
        "GET",
        f"/admin/audit-logs?actor_id={ids[0]}&target_id={ids[1]}&outcome=succeeded",
    )
    assert [row["id"] for row in rows] == [str(log_id)]


async def test_export_permissions_and_formula_redaction(audit):
    from app.modules.roles.repositories.roles import assign_account_role

    db = audit["db"]
    row = AuditLog(
        actor_type="system",
        actor_snapshot={"name": "=1+1"},
        action="EXPORT_FIXTURE",
        target_snapshot={"name": "Synthetic target"},
        entity_type="synthetic",
        entity_id=uuid.uuid4(),
        outcome="succeeded",
        changes={"api_key": "synthetic-secret"},
    )
    db.add(row)
    await db.commit()
    path = "/api/v1/admin/audit-logs/export?action=EXPORT_FIXTURE"
    client = audit["client"]
    assert (
        await client.get(path, headers=audit["headers"]["volunteer"])
    ).status_code == 403
    # Viewing the audit log includes downloading it.
    role = await db.scalar(select(Role).where(Role.code == "TEST_LOCATION_MANAGER"))
    await assign_account_role(db, audit["users"]["volunteer"], role)
    await db.commit()
    assert (
        await client.get(path, headers=audit["headers"]["volunteer"])
    ).status_code == 200
    response = await client.get(path, headers=audit["headers"]["admin"])
    assert response.status_code == 200
    assert "'=1+1" in response.text
    assert "synthetic-secret" not in response.text
    queued = await db.scalar(
        select(AuditOutbox).where(
            AuditOutbox.payload["action"].astext == "AUDIT_LOG_EXPORTED"
        )
    )
    assert queued.payload["changes"] == {"count": 1}
    assert await db.get(AuditLog, queued.id) is None
    await db.commit()
    await drain_batch(db)
    assert (
        await db.scalar(select(AuditLog).where(AuditLog.action == "AUDIT_LOG_EXPORTED"))
        is not None
    )


async def test_export_includes_every_match_and_refuses_to_truncate(audit, monkeypatch):
    db = audit["db"]
    # All rows share a timestamp, so ordering depends on the ID tie-break.
    created_at = datetime(2026, 1, 2, tzinfo=UTC)
    rows = [
        AuditLog(
            id=uuid.uuid4(),
            actor_type="system",
            action=action,
            entity_type="synthetic",
            entity_id=uuid.uuid4(),
            outcome="succeeded",
            changes={},
            created_at=created_at,
        )
        for action in ["BULK_EXPORT"] * 25 + ["OTHER_EXPORT"]
    ]
    expected = sorted((str(row.id) for row in rows[:25]), reverse=True)
    db.add_all(rows)
    await db.commit()
    monkeypatch.setattr(audit_service, "EXPORT_BATCH_SIZE", 10)
    monkeypatch.setattr(audit_service, "MAX_EXPORT_LOGS", 25)
    client, headers = audit["client"], audit["headers"]["admin"]
    path = "/api/v1/admin/audit-logs/export"

    response = await client.get(f"{path}?action=BULK_EXPORT", headers=headers)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    exported = list(csv.DictReader(io.StringIO(response.text.removeprefix("\ufeff"))))
    assert [row["Event ID"] for row in exported] == expected

    monkeypatch.setattr(audit_service, "MAX_EXPORT_LOGS", 24)
    refused = await client.get(f"{path}?action=BULK_EXPORT", headers=headers)
    assert refused.status_code == 413
    assert "Export up to 24 audit events" in refused.json()["detail"]
    issued = (
        await db.scalars(
            select(AuditOutbox).where(
                AuditOutbox.payload["action"].astext == "AUDIT_LOG_EXPORTED"
            )
        )
    ).all()
    assert [row.payload["changes"] for row in issued] == [{"count": 25}]


async def test_retention_conflict_boundary_and_resume(audit, monkeypatch):
    from datetime import timedelta

    from sqlalchemy import func, text, update
    from sqlalchemy.exc import DBAPIError
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.core.config import get_settings
    from app.modules.audit.models import (
        AuditCleanupRun,
        AuditRetentionSettings,
    )
    from app.modules.audit.services import retention as audit_retention
    from app.modules.onboarding.services.common import now

    db = audit["db"]
    path = "/admin/audit-log-settings"
    defaults = await flows.call(audit, "GET", path)
    assert defaults["version"] == 0 and defaults["enabled"] is False
    assert set(await flows.call(audit, "GET", path + "/ingestion")) == {
        "pending_count",
        "retrying_count",
        "failed_count",
        "oldest_pending_at",
    }
    await flows.call(audit, "GET", path, as_user="volunteer", expected=403)
    current = now()
    monkeypatch.setattr(audit_retention, "now", lambda: current)
    ids = [uuid.uuid4() for _ in range(4)]
    ages = [
        current - timedelta(days=8),
        current - timedelta(days=7, seconds=1),
        current - timedelta(days=7),
        current,
    ]
    for identifier, timestamp in zip(ids, ages, strict=True):
        db.add(
            AuditLog(
                id=identifier,
                action="RETENTION_FIXTURE",
                entity_type="user",
                entity_id=audit["users"]["volunteer"],
                changes={},
                created_at=timestamp,
            )
        )
    await capture(
        db,
        actor_user_id=None,
        action="DELAYED_RETENTION_FIXTURE",
        entity_type="synthetic",
        entity_id=uuid.uuid4(),
    )
    delayed = next(item for item in db.new if isinstance(item, AuditOutbox))
    delayed_id = delayed.id
    delayed.payload = {**delayed.payload, "created_at": ages[0].isoformat()}
    await db.commit()
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.begin() as blocker:
            await blocker.execute(
                select(func.pg_advisory_xact_lock(audit_retention.LOCK_KEY))
            )
            await audit_retention.run_due_cleanup(db)
        assert await db.scalar(select(func.count()).select_from(AuditCleanupRun)) == 0
        await db.commit()
    finally:
        await engine.dispose()
    draft = {"retention_days": 7, "enabled": True, "schedule": "hourly"}
    await flows.call(
        audit, "POST", path + "/preview", draft, as_user="volunteer", expected=403
    )
    await flows.call(
        audit, "PUT", path, {**draft, "version": 0}, as_user="volunteer", expected=403
    )
    preview = await flows.call(audit, "POST", path + "/preview", draft)
    assert preview["eligible_count"] == 2
    await flows.call(audit, "PUT", path, {**draft, "version": 0}, expected=422)
    change = {**draft, "version": 0, "confirm_expiration": True}
    saved = await flows.call(audit, "PUT", path, change)
    assert saved["version"] == 1 and saved["timezone"] == "UTC"
    await flows.call(audit, "PUT", path, change, expected=409)
    await db.execute(update(AuditRetentionSettings).values(next_run_at=current))
    await db.commit()
    monkeypatch.setattr(audit_retention, "BATCHES_PER_TICK", 1)
    monkeypatch.setattr(audit_retention, "BATCH_SIZE", 1)
    await audit_retention.run_due_cleanup(db)
    started = await db.scalar(select(AuditCleanupRun))
    assert started.status == "running" and started.deleted_count == 1
    run_id = started.id
    await db.commit()

    async def fail_batch(*_args, **_kwargs):
        await db.execute(text("SELECT 1 / 0"))

    with monkeypatch.context() as patch:
        patch.setattr(db, "scalars", fail_batch)
        with pytest.raises(DBAPIError):
            await audit_retention.run_due_cleanup(db)
    failed = await db.get(AuditCleanupRun, run_id, populate_existing=True)
    assert failed.failure_code == "BATCH_FAILED_WILL_RETRY"
    assert failed.deleted_count == 1
    await db.commit()
    await audit_retention.run_due_cleanup(db)
    await audit_retention.run_due_cleanup(db)
    remaining = set(await db.scalars(select(AuditLog.id).where(AuditLog.id.in_(ids))))
    assert remaining == set(ids[2:])
    assert await db.get(User, audit["users"]["volunteer"]) is not None
    run = await db.get(AuditCleanupRun, run_id, populate_existing=True)
    assert run.status == "succeeded" and run.deleted_count == 2
    assert await db.get(AuditOutbox, delayed_id) is not None
    assert await db.get(AuditLog, delayed_id) is None
    assert await db.scalar(select(func.count()).select_from(AuditCleanupRun)) == 1
    view = await flows.call(audit, "GET", path)
    assert view["last_successful_run"]["id"] == str(run_id)
    assert view["last_run"]["deleted_count"] == 2
    cleanup_events = set(
        await db.scalars(
            select(AuditOutbox.payload["action"].astext).where(
                AuditOutbox.payload["correlation_id"].astext == str(run_id)
            )
        )
    )
    assert cleanup_events == {"AUDIT_CLEANUP_BATCH_FAILED", "AUDIT_CLEANUP_COMPLETED"}
    assert await db.scalar(
        select(AuditOutbox.id).where(
            AuditOutbox.payload["action"].astext == "AUDIT_RETENTION_UPDATED"
        )
    )
    await db.commit()
    await drain_batch(db)
    assert (await db.get(AuditLog, delayed_id)).created_at == ages[0]
    assert (
        await audit_retention.preview(
            db, audit_retention.RetentionOptions(retention_days=7)
        )
    ).eligible_count == 1


async def test_retention_save_rolls_back_policy_and_staged_success(audit, monkeypatch):
    from app.modules.audit.models import AuditRetentionSettings
    from app.modules.audit.schemas.audit_log import RetentionUpdate
    from app.modules.audit.services import retention
    from app.modules.onboarding.services.common import WorkflowActor

    db = audit["db"]
    actor = WorkflowActor(audit["users"]["admin"], frozenset(), frozenset(), True)
    draft = RetentionUpdate(version=0, retention_days=30, confirm_expiration=True)

    async def fail_after_capture(db, _policy):
        await db.flush()
        raise RuntimeError("synthetic failure after staging audit evidence")

    monkeypatch.setattr(retention, "settings", fail_after_capture)
    with pytest.raises(RuntimeError, match="synthetic failure"):
        await retention.save(db, actor, draft)

    assert await db.get(AuditRetentionSettings, 1) is None
    assert (
        await db.scalar(
            select(AuditOutbox.id).where(
                AuditOutbox.payload["action"].astext == "AUDIT_RETENTION_UPDATED"
            )
        )
        is None
    )
    assert (
        await db.scalar(
            select(AuditLog.id).where(AuditLog.action == "AUDIT_RETENTION_UPDATED")
        )
        is None
    )


async def test_hard_deleted_qualification_keeps_creation_and_deletion_history(audit):
    name = "Synthetic audit qualification"
    qualification = await flows.call(
        audit, "POST", "/admin/qualifications", {"name": name}, expected=201
    )
    path = f"/admin/qualifications/{qualification['id']}"
    await flows.call(audit, "DELETE", path)
    await flows.call(audit, "GET", path, expected=404)
    await audit["db"].commit()
    await drain_batch(audit["db"])
    logs = await flows.call(
        audit, "GET", f"/admin/audit-logs?target_id={qualification['id']}"
    )
    assert {log["action"] for log in logs} == {"CREATED", "DELETED"}
    for log in logs:
        detail = await flows.call(audit, "GET", f"/admin/audit-logs/{log['id']}")
        assert detail["target"]["name"] == name
        assert detail["target"]["source_unavailable"] is True
        if log["action"] == "DELETED":
            assert detail["changes"] == {
                "before": {"name": name, "is_active": True},
                "after": None,
            }


@pytest.mark.parametrize(
    ("method", "path", "action", "entity_type"),
    [
        ("POST", "/api/v1/auth/login", "SIGN_IN", "authentication"),
        (
            "GET",
            "/api/v1/admin/audit-log-settings/ingestion",
            "AUDIT_ACCESS",
            "audit_log_settings",
        ),
    ],
)
async def test_denied_request_persists_unknown_actor_with_request_correlation(
    audit, monkeypatch, method, path, action, entity_type
):
    from sqlalchemy import delete
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from app.core.config import get_settings

    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(audit_request, "get_session_factory", lambda: sessions)
    identifier = None
    try:
        body = (
            {
                "email": "unknown-audit-fixture@example.com",
                "password": "synthetic-incorrect-value",
            }
            if method == "POST"
            else None
        )
        response = await audit["client"].request(
            method,
            path,
            json=body,
            headers={"X-Request-ID": "untrusted-request-id"},
        )
        assert response.status_code == 401
        identifier = uuid.UUID(response.headers["X-Request-ID"])
        async with sessions() as db:
            outbox = await db.scalar(
                select(AuditOutbox).where(
                    AuditOutbox.payload["correlation_id"].astext == str(identifier)
                )
            )
            assert await db.get(AuditLog, outbox.id) is None
            await db.commit()
            await drain_batch(db)
        async with sessions() as db:
            item = await db.scalar(
                select(AuditLog).where(AuditLog.correlation_id == identifier)
            )
            assert item.action == action
            assert item.outcome == "denied" and item.reason_code == "HTTP_401"
            assert item.entity_type == entity_type
            assert item.entity_id == uuid.UUID(int=1 if action == "AUDIT_ACCESS" else 0)
            assert item.actor_type == "unknown" and item.actor_user_id is None
            assert item.actor_snapshot == item.target_snapshot == item.changes == {}
    finally:
        if identifier:
            async with sessions.begin() as db:
                await db.execute(
                    delete(AuditOutbox).where(
                        AuditOutbox.payload["correlation_id"].astext == str(identifier)
                    )
                )
                await db.execute(
                    delete(AuditLog).where(AuditLog.correlation_id == identifier)
                )
        await engine.dispose()
