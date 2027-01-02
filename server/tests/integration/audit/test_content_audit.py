"""Portfolio, announcement, testimonial and resource evidence through the worker."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from app.modules.announcements.models import Announcement
from app.modules.announcements.services.publishing import publish_due
from app.modules.audit.models import AuditOutbox
from app.modules.onboarding.models import WorkflowEvent
from app.modules.resource_categories.models import ResourceCategory
from app.modules.roles.models import Role
from tests.integration.audit.test_onboarding_audit import promoted, staged
from tests.support import onboarding as flows

pytestmark = flows.pytestmark
PRIVATE = "Private wording that must stay out"


async def remove(w, path):
    response = await w["client"].delete("/api/v1" + path, headers=w["headers"]["admin"])
    assert response.status_code in {200, 204}, response.text


def actions(logs):
    return [log.action for log in logs]


async def portfolio(w):
    category = await flows.call(
        w,
        "POST",
        "/achievement-categories",
        {"name": "Audit awards", "description": PRIVATE, "entry_limit": 2},
        expected=201,
    )
    body = {
        "kind": "ACHIEVEMENT",
        "category_id": category["id"],
        "title": "Youth award",
        "description": PRIVATE,
        "issuer": "Test Academy",
        "achieved_on": "2025-01-12",
        "document_file_id": await flows.ready_document(
            w, "volunteer", purpose="PORTFOLIO_EVIDENCE"
        ),
    }
    record = await flows.call(
        w,
        "POST",
        "/me/portfolio-records",
        {**body, "request_id": str(uuid.uuid4())},
        as_user="volunteer",
        expected=201,
    )
    return category, body, record


async def test_portfolio_record_history(workflow):
    w = workflow
    _, body, record = await portfolio(w)
    path = f"/portfolio-records/{record['id']}"
    returned = await flows.call(
        w,
        "POST",
        f"{path}/decision",
        {
            "version": record["version"],
            "action": "request_revision",
            "comment": f"<p>{PRIVATE}</p>",
        },
    )
    revised = await flows.call(
        w,
        "PUT",
        f"/me{path}/resubmit",
        {**body, "issuer": "Second Academy", "version": returned["version"]},
        as_user="volunteer",
    )
    approved = await flows.call(
        w,
        "POST",
        f"{path}/decision",
        {"version": revised["version"], "action": "approve"},
    )
    # A stale decision changes nothing and adds no event.
    await flows.call(
        w,
        "POST",
        f"{path}/decision",
        {"version": revised["version"], "action": "approve"},
        expected=409,
    )
    await flows.call(
        w,
        "POST",
        f"/me{path}/withdraw",
        {"version": approved["version"]},
        as_user="volunteer",
    )
    hints = await w["db"].scalar(
        select(func.count())
        .select_from(WorkflowEvent)
        .where(
            WorkflowEvent.topic == "portfolio_record.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == record["id"],
        )
    )
    assert hints == 2

    logs = await promoted(w, "portfolio_record", record["id"])
    assert actions(logs) == [
        "SUBMITTED",
        "REVISION_REQUESTED",
        "RESUBMITTED",
        "APPROVED",
        "WITHDRAWN",
    ]
    assert [log.changes.get("previous_status") for log in logs] == [
        None,
        "PENDING",
        "REVISION_REQUIRED",
        "PENDING",
        "APPROVED",
    ]
    assert logs[2].changes["changed_fields"] == ["issuer"]
    assert all(log.changes["kind"] == "ACHIEVEMENT" for log in logs)
    assert all(
        log.target_snapshot["name"].startswith("Youth award · ")
        and log.target_snapshot["user_id"] == str(w["users"]["volunteer"])
        for log in logs
    )
    assert PRIVATE not in str([(log.changes, log.target_snapshot) for log in logs])


async def test_achievement_category_and_review_settings_history(workflow):
    w = workflow
    category, _, _ = await portfolio(w)
    path = f"/achievement-categories/{category['id']}"
    body = {"name": "Audit honours", "description": "Changed", "entry_limit": 3}
    for _ in range(2):
        await flows.call(w, "PUT", path, body)
    for _ in range(2):
        await flows.call(w, "PATCH", f"{path}/status", {"is_active": False})
    logs = await promoted(w, "achievement_category", category["id"])
    assert actions(logs) == ["CREATED", "UPDATED", "UPDATED"]
    assert logs[1].changes == {
        "fields": ["description", "entry_limit", "name"],
        "before": {"entry_limit": 2, "name": "Audit awards"},
        "after": {"entry_limit": 3, "name": "Audit honours"},
    }
    assert logs[2].changes["after"] == {"is_active": False}
    assert logs[2].target_snapshot["name"] == "Audit honours"
    assert PRIVATE not in str([log.changes for log in logs])

    endpoint = "/admin/portfolio-review-settings"
    for _ in range(2):
        current = await flows.call(w, "GET", endpoint)
        policies = [
            {key: value for key, value in policy.items() if key != "updated_at"}
            for policy in current["policies"]
        ]
        for policy in policies:
            if policy["kind"] == "SKILL":
                policy["verification_required"] = False
        await flows.call(w, "PUT", endpoint, {"policies": policies})
    logs = await promoted(w, "portfolio_review_policy", uuid.UUID(int=1))
    assert actions(logs) == ["UPDATED"]
    assert logs[0].target_snapshot["name"] == "Skill review settings"
    assert logs[0].changes["before"] == {"verification_required": True}
    assert logs[0].changes["after"] == {"verification_required": False}


async def test_setup_draft_history_excludes_draft_answers(workflow):
    w = workflow
    path = "/me/portfolio/draft"
    draft = await flows.call(
        w,
        "PUT",
        path,
        {
            "version": 0,
            "step": "personal",
            "data": {"personal": {"bio": PRIVATE}, "organization": {}},
        },
        as_user="volunteer",
    )
    response = await w["client"].request(
        "DELETE",
        f"/api/v1{path}",
        json={"version": draft["version"]},
        headers=w["headers"]["volunteer"],
    )
    assert response.status_code == 204, response.text
    await w["db"].commit()
    payloads = list(
        await w["db"].scalars(
            select(AuditOutbox.payload)
            .where(AuditOutbox.payload["entity_type"].astext == "profile_setup_draft")
            .order_by(AuditOutbox.payload["created_at"].astext)
        )
    )
    assert [event["action"] for event in payloads] == ["DRAFT_SAVED", "DRAFT_DISCARDED"]
    assert payloads[0]["changes"] == {"version": 1, "step": "personal"}
    # The owner stays identifiable after the draft row is gone.
    assert payloads[1]["target_snapshot"]["user_id"] == str(w["users"]["volunteer"])
    assert payloads[1]["target_snapshot"]["name"]
    assert PRIVATE not in str(payloads)


def announcement(**changes):
    return {
        "title": "Audit notice",
        "content": f"<p>{PRIVATE}</p>",
        "target_all": True,
        "role_ids": [],
        "location_ids": [],
        "organization_ids": [],
        **changes,
    }


async def test_announcement_lifecycle_and_scheduled_publication(workflow):
    w = workflow
    row = await flows.call(w, "POST", "/announcements", announcement(), expected=201)
    path = f"/announcements/{row['id']}"
    role_id = str(await w["db"].scalar(select(Role.id).where(Role.code == "VOLUNTEER")))
    targeted = announcement(target_all=False, role_ids=[role_id])
    for _ in range(2):
        await flows.call(w, "PATCH", path, targeted)
    when = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    for _ in range(2):
        await flows.call(w, "POST", f"{path}/schedule", {"scheduled_at": when})
    await flows.call(w, "POST", f"{path}/cancel-schedule")
    await flows.call(w, "POST", f"{path}/schedule", {"scheduled_at": when})
    await w["db"].execute(
        update(Announcement)
        .where(Announcement.id == uuid.UUID(row["id"]))
        .values(scheduled_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    await w["db"].commit()
    assert await publish_due(w["db"]) == 1
    assert await publish_due(w["db"]) == 0
    file_id = await flows.ready_document(w, "admin", purpose="ANNOUNCEMENT_ATTACHMENT")
    await flows.call(
        w, "POST", f"{path}/attachments", {"file_id": file_id}, expected=201
    )
    await flows.call(w, "POST", f"{path}/archive")
    await remove(w, path)

    logs = await promoted(w, "announcement", row["id"])
    assert actions(logs) == [
        "announcement_created",
        "announcement_updated",
        "announcement_scheduled",
        "announcement_schedule_cancelled",
        "announcement_scheduled",
        "announcement_published",
        "announcement_updated",
        "announcement_archived",
        "announcement_deleted",
    ]
    assert logs[0].changes == {"status": "DRAFT", "target_all": True}
    assert logs[1].changes == {
        "fields": ["audience"],
        "before": {"target_all": True},
        "after": {"target_all": False},
    }
    assert logs[2].changes["after"]["scheduled_at"] == when
    automatic = logs[5]
    assert automatic.actor_user_id is None and automatic.actor_type == "system"
    assert automatic.actor_snapshot["name"] == "Announcement publisher"
    assert automatic.changes["from"] == "SCHEDULED"
    assert logs[6].changes == {"fields": ["attachments"]}
    assert all(log.target_snapshot["name"] == "Audit notice" for log in logs)
    assert PRIVATE not in str([log.changes for log in logs])


async def test_announcement_created_live_records_one_event(workflow):
    w = workflow
    row = await flows.call(
        w, "POST", "/announcements", announcement(action="PUBLISH_NOW"), expected=201
    )
    events = await staged(w, "announcement", row["id"])
    assert [(event["action"], event["changes"]["status"]) for event in events] == [
        ("announcement_created", "PUBLISHED")
    ]


async def test_testimonial_moderation_history_excludes_the_story(workflow):
    w = workflow
    row = await flows.call(
        w,
        "POST",
        "/testimonials",
        {
            "title": "Working together",
            "experience_description": PRIVATE,
            "lessons_learned": PRIVATE,
        },
        as_user="volunteer",
        expected=201,
    )
    admin = f"/admin/testimonials/{row['id']}"
    for action in ("reject", "publish", "unpublish"):
        await flows.call(w, "POST", f"{admin}/{action}")
    await flows.call(w, "POST", f"{admin}/unpublish", expected=409)
    await flows.call(
        w, "POST", f"/testimonials/{row['id']}/withdraw", as_user="volunteer"
    )
    logs = await promoted(w, "testimonial", row["id"])
    assert [
        (log.action, log.changes.get("from"), log.changes.get("to")) for log in logs
    ] == [
        ("testimonial_submitted", None, None),
        ("testimonial_rejected", "PENDING", "REJECTED"),
        ("testimonial_published", "REJECTED", "PUBLISHED"),
        ("testimonial_unpublished", "PUBLISHED", "UNPUBLISHED"),
        ("testimonial_withdrawn", "UNPUBLISHED", "WITHDRAWN"),
    ]
    assert logs[0].actor_user_id == logs[4].actor_user_id == w["users"]["volunteer"]
    assert all(log.target_snapshot["name"] == "Working together" for log in logs)
    assert PRIVATE not in str([log.changes for log in logs])


async def test_resource_and_category_history(workflow):
    w = workflow
    categories = [
        await flows.call(
            w,
            "POST",
            "/resource-categories",
            {"name": name, "description": PRIVATE},
            expected=201,
        )
        for name in ("Audit guides", "Audit policies")
    ]
    body = {
        "name": "Handbook",
        "resource_category_id": categories[0]["id"],
        "resource_date": "2026-10-11",
        "description": f"<p>{PRIVATE}</p>",
        "access_all": True,
        "is_public": True,
        "role_ids": [],
    }
    row = await flows.call(
        w, "POST", "/resources", {**body, "action": "DRAFT"}, expected=201
    )
    path = f"/resources/{row['id']}"
    await flows.call(w, "PATCH", path, body)  # Nothing changed.
    role_id = str(await w["db"].scalar(select(Role.id).where(Role.code == "VOLUNTEER")))
    changed = {
        **body,
        "name": "Volunteer handbook",
        "resource_category_id": categories[1]["id"],
        "description": "<p>Rewritten</p>",
        "access_all": False,
        "is_public": False,
        "role_ids": [role_id],
        "status": "ACTIVE",
    }
    for _ in range(2):
        await flows.call(w, "PATCH", path, changed)
    file_id = await flows.ready_document(w, "admin", purpose="RESOURCE_ATTACHMENT")
    await flows.call(
        w, "POST", f"{path}/attachments", {"file_id": file_id}, expected=201
    )
    await flows.call(w, "POST", f"{path}/archive")
    await flows.call(w, "POST", f"{path}/restore")
    await remove(w, path)

    logs = await promoted(w, "resource", row["id"])
    assert actions(logs) == [
        "resource_created",
        "resource_updated",
        "resource_updated",
        "resource_archived",
        "resource_restored",
        "resource_deleted",
    ]
    assert logs[0].target_snapshot["name"] == "Handbook"
    assert logs[0].changes == {
        "status": "DRAFT",
        "category": "Audit guides",
        "is_public": True,
        "access_all": True,
        "roles": [],
    }
    assert logs[1].changes == {
        "changed_fields": [
            "access_all",
            "category",
            "description",
            "is_public",
            "name",
            "roles",
            "status",
        ],
        "before": {
            "access_all": True,
            "category": "Audit guides",
            "is_public": True,
            "name": "Handbook",
            "roles": [],
            "status": "DRAFT",
        },
        "after": {
            "access_all": False,
            "category": "Audit policies",
            "is_public": False,
            "name": "Volunteer handbook",
            "roles": ["VOLUNTEER"],
            "status": "ACTIVE",
        },
    }
    assert logs[2].changes == {"changed_fields": ["attachments"]}
    assert (logs[3].changes, logs[4].changes) == (
        {"from": "ACTIVE", "to": "ARCHIVED"},
        {"from": "ARCHIVED", "to": "ACTIVE"},
    )
    assert PRIVATE not in str([log.changes for log in logs])

    spare = await flows.call(
        w, "POST", "/resource-categories", {"name": "Audit spare"}, expected=201
    )
    path = f"/resource-categories/{spare['id']}"
    edit = {"name": "Audit extra", "description": PRIVATE}
    for _ in range(2):
        await flows.call(w, "PUT", path, edit)
    for _ in range(2):
        await flows.call(w, "PATCH", f"{path}/status", {"is_active": False})
    await remove(w, path)
    logs = await promoted(w, "resource_category", spare["id"])
    assert actions(logs) == [
        "RESOURCE_CATEGORY_CREATED",
        "RESOURCE_CATEGORY_UPDATED",
        "RESOURCE_CATEGORY_STATUS_UPDATED",
        "RESOURCE_CATEGORY_DELETED",
    ]
    assert logs[1].changes == {
        "changed_fields": ["description", "name"],
        "before": {"name": "Audit spare"},
        "after": {"name": "Audit extra"},
    }
    assert logs[3].target_snapshot["name"] == "Audit extra"
    assert all(log.actor_user_id == w["users"]["admin"] for log in logs)
    assert PRIVATE not in str([log.changes for log in logs])


async def test_rejected_resource_category_changes_add_no_event(workflow):
    w = workflow
    category = await flows.call(
        w, "POST", "/resource-categories", {"name": "Audit in use"}, expected=201
    )
    await flows.call(
        w,
        "POST",
        "/resources",
        {
            "name": "Keeps the category",
            "resource_category_id": category["id"],
            "resource_date": "2026-10-11",
            "description": "<p>Guide</p>",
            "access_all": True,
            "role_ids": [],
            "action": "DRAFT",
        },
        expected=201,
    )
    await flows.call(
        w, "POST", "/resource-categories", {"name": "Audit in use"}, expected=409
    )
    await flows.call(
        w, "DELETE", f"/resource-categories/{category['id']}", expected=409
    )
    events = await staged(w, "resource_category", category["id"])
    assert [event["action"] for event in events] == ["RESOURCE_CATEGORY_CREATED"]


@pytest.mark.parametrize(
    "module,path,body",
    [
        ("announcements.services.announcement_rules", "/announcements", announcement()),
        (
            "resource_categories.services.resource_categories",
            "/resource-categories",
            {"name": "Audit rollback"},
        ),
    ],
)
async def test_change_rolls_back_when_evidence_cannot_be_staged(
    workflow, monkeypatch, module, path, body
):
    w = workflow

    async def unavailable(*_, **__):
        raise RuntimeError("synthetic audit failure")

    monkeypatch.setattr(f"app.modules.{module}.capture", unavailable)
    with pytest.raises(RuntimeError):
        await w["client"].post(
            f"/api/v1{path}", json=body, headers=w["headers"]["admin"]
        )
    model, column, value = (
        (Announcement, Announcement.title, "Audit notice")
        if path == "/announcements"
        else (ResourceCategory, ResourceCategory.name, "Audit rollback")
    )
    await w["db"].rollback()
    assert not await w["db"].scalar(select(model.id).where(column == value))
