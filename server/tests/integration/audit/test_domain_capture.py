"""Exercise capture and worker delivery through authorized application routes."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.ingestion import drain_batch
from app.modules.event_types.models import EventType
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_schedule_edit_ignores_retries_and_keeps_private_fields_out(workflow):
    db = workflow["db"]
    kind = EventType(name=f"Schedule {uuid.uuid4()}", is_active=True)
    db.add(kind)
    await db.commit()
    start = datetime.now(UTC).replace(
        hour=4, minute=0, second=0, microsecond=0
    ) + timedelta(days=4)
    body = {
        "timezone_name": "UTC",
        "title": "Workshop",
        "event_type_id": str(kind.id),
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=2)).isoformat(),
        "description": "Private event narrative",
    }
    draft = await flows.call(workflow, "POST", "/events", body, expected=201)
    path = f"/events/{draft['id']}"
    body.update(
        title="Updated workshop", end_at=(start + timedelta(hours=3)).isoformat()
    )
    for _ in range(2):
        await flows.call(workflow, "PUT", path, body)
    staged = list(
        await db.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_id"].astext == draft["id"]
            )
        )
    )
    assert sorted(item["action"] for item in staged) == [
        "EVENT_CREATED",
        "EVENT_UPDATED",
    ]
    updated = next(item for item in staged if item["action"] == "EVENT_UPDATED")
    assert "end_at" in updated["changes"]["changed_fields"]
    assert (
        updated["changes"]["before"]["end_at"] != updated["changes"]["after"]["end_at"]
    )
    assert "Private event narrative" not in str(staged)


async def test_report_exports_and_deletion_retain_title_without_conclusions(workflow):
    db = workflow["db"]
    root = "/admin/reports/system"
    report = await flows.call(
        workflow,
        "POST",
        root,
        {
            "title": "Monthly activities",
            "period": "monthly",
            "date_from": "2026-01-01",
            "date_to": "2026-01-31",
            "conclusions": "Private report conclusions",
        },
    )
    path = f"/api/v1{root}/{report['id']}"
    client = workflow["client"]
    for fmt in ("xlsx", "docx"):
        response = await client.get(
            f"{path}/export.{fmt}", headers=workflow["headers"]["admin"]
        )
        assert response.status_code == 200
        assert response.content.startswith(b"PK")
    pdf = await client.post(
        "/api/v1/admin/reports/pdf-exports",
        headers=workflow["headers"]["admin"],
        json={"kind": "system", "report_id": report["id"]},
    )
    assert pdf.status_code == 204
    deleted = await client.delete(path, headers=workflow["headers"]["admin"])
    assert deleted.status_code == 204
    await db.commit()
    await drain_batch(db)
    logs = list(
        await db.scalars(
            select(AuditLog).where(AuditLog.entity_id == uuid.UUID(report["id"]))
        )
    )
    assert sorted(log.action for log in logs) == [
        "REPORT_EXPORT_ISSUED",
        "REPORT_EXPORT_ISSUED",
        "REPORT_EXPORT_ISSUED",
        "create",
        "delete",
    ]
    assert sorted(
        log.changes["format"] for log in logs if log.action == "REPORT_EXPORT_ISSUED"
    ) == ["docx", "pdf", "xlsx"]
    for log in logs:
        assert log.target_snapshot["name"] == "Monthly activities"
        assert "Private report conclusions" not in str(log.changes)


async def test_collection_exports_capture_format_without_search_text(workflow):
    db = workflow["db"]
    for path in (
        "overview/export.xlsx",
        "export/events.csv",
        "export/events.docx",
        "export/events.xlsx",
    ):
        response = await workflow["client"].get(
            "/api/v1/admin/reports/" + path,
            headers=workflow["headers"]["admin"],
            params={"search": "private search text"},
        )
        assert response.status_code == 200
        assert response.content
    response = await workflow["client"].get(
        "/api/v1/admin/reports/export/events.csv",
        headers=workflow["headers"]["admin"],
        params={"output": "pdf"},
    )
    assert response.status_code == 200
    root = "/admin/reports/pdf-exports"
    recorded = await workflow["client"].post(
        f"/api/v1{root}",
        headers=workflow["headers"]["admin"],
        json={"kind": "overview"},
    )
    assert recorded.status_code == 204
    await flows.call(workflow, "POST", root, {"kind": "system"}, expected=422)
    missing = {"kind": "system", "report_id": str(uuid.uuid4())}
    await flows.call(workflow, "POST", root, missing, expected=404)
    await flows.call(
        workflow, "POST", root, {"kind": "overview"}, as_user="volunteer", expected=403
    )
    await db.commit()
    await drain_batch(db)
    history = list(
        await db.scalars(
            select(AuditLog).where(
                AuditLog.entity_type == "report_export",
                AuditLog.actor_user_id == workflow["users"]["admin"],
            )
        )
    )
    assert sorted((row.changes["kind"], row.changes["format"]) for row in history) == [
        ("events", "csv"),
        ("events", "docx"),
        ("events", "pdf"),
        ("events", "xlsx"),
        ("overview", "pdf"),
        ("overview", "xlsx"),
    ]
    assert all("private search text" not in str(row.changes) for row in history)


async def test_profile_replay_and_redaction(workflow):
    db = workflow["db"]
    for _ in range(2):
        await flows.call(
            workflow,
            "PATCH",
            "/me/profile",
            {"bio": "Private biography", "first_name": "Renamed"},
            as_user="volunteer",
        )
    history = list(
        await db.scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_type"].astext == "user_profile",
                AuditOutbox.payload["entity_id"].astext
                == str(workflow["users"]["volunteer"]),
            )
        )
    )
    [profile] = history
    assert profile["changes"] == {"fields": ["bio", "first_name"]}
    assert profile["target_snapshot"]["name"] == "Renamed Test"
    assert "Private biography" not in str(profile)
