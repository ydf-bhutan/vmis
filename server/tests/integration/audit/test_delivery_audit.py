"""Notification, email, feedback, shortlist, Vimo and award evidence through the worker."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.modules.assistant.actions import service as action_service
from app.modules.assistant.models import (
    AssistantAction,
    AssistantConversation,
    AssistantConversationTurn,
    AssistantSettings,
)
from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.auth.models import AuthSession
from app.modules.badge_rules.models import RecognitionLevel, RecognitionRule
from app.modules.emails.models import EmailJob
from app.modules.notifications.models import NotificationMessage
from app.modules.organizations.models import OrganizationType
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.service_hours.services import badge_awards as hours
from app.modules.users.models import User
from app.modules.volunteer_shortlists.services import report
from app.modules.volunteer_shortlists.services import shortlists as services
from app.seeders import restore_admin as recovery
from app.seeders.seed_organization_types import seed as seed_types
from app.seeders.seed_rbac import seed as seed_rbac
from tests.integration.audit.test_onboarding_audit import promoted, staged
from tests.support import onboarding as flows

pytestmark = flows.pytestmark
PRIVATE = "Private wording that must stay out"


def actions(logs):
    return [log.action for log in logs]


def evidence(logs):
    return str([(log.changes, log.target_snapshot, log.actor_snapshot) for log in logs])


async def sessions(w):
    """Sessions for code that opens its own, inside the test's outer transaction."""
    return async_sessionmaker(
        bind=await w["db"].connection(),
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )


async def by_type(w, entity_type):
    await promoted(w, entity_type, uuid.uuid4())
    return list(
        await w["db"].scalars(
            select(AuditLog)
            .where(AuditLog.entity_type == entity_type)
            .order_by(AuditLog.created_at)
        )
    )


async def test_privileged_notification_is_recorded_once(workflow):
    w = workflow
    path = "/admin/notifications"
    body = {
        "type": "STAFF_NOTICE",
        "title": PRIVATE,
        "body": PRIVATE,
        "recipient_ids": [str(w["users"]["volunteer"])],
        "idempotency_key": "audit-notice",
    }
    sent = await flows.call(w, "POST", path, body, expected=201)
    assert set(sent) == {
        "message_id",
        "eligible_recipients",
        "in_app",
        "email",
        "skipped_recipients",
    }
    # A replay delivers nothing new; an added recipient does.
    await flows.call(w, "POST", path, body, expected=201)
    more = [*body["recipient_ids"], str(w["users"]["admin"])]
    await flows.call(w, "POST", path, {**body, "recipient_ids": more}, expected=201)
    await flows.call(w, "POST", path, {**body, "title": "Other"}, expected=409)
    await flows.call(w, "POST", path, body, as_user="volunteer", expected=403)

    logs = await promoted(w, "notification_message", sent["message_id"])
    assert actions(logs) == ["NOTIFICATION_SENT"] * 2
    assert [log.changes["recipient_count"] for log in logs] == [1, 1]
    assert logs[0].changes == {
        "type": "STAFF_NOTICE",
        "category": "SYSTEM",
        "channels": ["EMAIL", "IN_APP"],
        "recipient_count": 1,
        "in_app_count": 1,
        "email_count": 1,
        "skipped_count": 0,
    }
    assert logs[0].target_snapshot == {"name": "System notification"}
    assert logs[0].actor_snapshot["roles"] == ["ADMIN"]
    assert PRIVATE not in evidence(logs)


async def test_email_job_and_settings_history(workflow):
    w = workflow
    job = EmailJob(
        idempotency_key=f"audit:{uuid.uuid4()}",
        recipient_email="recipient@example.com",
        recipient_user_id=w["users"]["volunteer"],
        template_name="ACCOUNT_ACTION",
        context={"text": PRIVATE},
        status="FAILED",
    )
    w["db"].add(job)
    await w["db"].commit()
    identifier = job.id
    path = f"/admin/emails/{identifier}"
    await flows.call(w, "POST", f"{path}/retry")
    await flows.call(w, "POST", f"{path}/retry", expected=409)
    await flows.call(w, "POST", f"{path}/cancel")
    logs = await promoted(w, "email_job", identifier)
    assert [(log.action, log.changes) for log in logs] == [
        ("RETRIED", {"previous_status": "FAILED", "status": "PENDING"}),
        ("CANCELLED", {"previous_status": "PENDING", "status": "CANCELLED"}),
    ]
    assert logs[0].target_snapshot["name"].startswith("Account action email · ")
    assert logs[0].target_snapshot["recipient_user_id"] == str(w["users"]["volunteer"])
    assert PRIVATE not in evidence(logs)
    assert "recipient@example.com" not in evidence(logs)

    path = "/admin/email-settings"
    current = await flows.call(w, "GET", path)
    fields = {
        key: value
        for key, value in current.items()
        if key.startswith(("email_", "notification_"))
    }
    # Resetting settings that were never saved changes nothing.
    await flows.call(w, "POST", f"{path}/reset", {"version": 0})
    draft = {**fields, "email_enabled": False, "email_daily_limit": 77}
    saved = await flows.call(w, "PUT", path, {**draft, "version": 0})
    again = await flows.call(w, "PUT", path, {**draft, "version": saved["version"]})
    assert again["version"] == saved["version"] == 1
    await flows.call(w, "POST", f"{path}/reset", {"version": 1})
    logs = await by_type(w, "email_settings")
    assert actions(logs) == ["UPDATED", "RESET"]
    assert logs[0].changes["after"]["email_daily_limit"] == 77
    assert logs[1].changes["before"]["email_daily_limit"] == 77
    assert logs[0].target_snapshot["name"] == "Email Settings"


async def test_feedback_history_keeps_answers_out(workflow):
    w = workflow
    form = await flows.call(w, "GET", "/feedback/form", as_user="volunteer")
    body = {
        "form_version_id": form["id"],
        "answers": [
            {
                "question_id": question["id"],
                **(
                    {"rating_value": 4}
                    if question["question_type"] == "RATING"
                    else {"text_value": PRIVATE}
                ),
            }
            for question in form["questions"]
        ],
    }
    request = {**body, "request_id": str(uuid.uuid4())}
    for _ in range(2):
        row = await flows.call(
            w,
            "POST",
            "/feedback/submissions",
            request,
            as_user="volunteer",
            expected=201,
        )
    for view in ("individual", "summary"):
        response = await w["client"].get(
            f"/api/v1/admin/feedback/export?view={view}",
            headers=w["headers"]["admin"],
        )
        assert response.status_code == 200, response.text
    response = await w["client"].delete(
        f"/api/v1/admin/feedback/submissions/{row['id']}", headers=w["headers"]["admin"]
    )
    assert response.status_code == 204

    logs = await promoted(w, "feedback_submission", row["id"])
    assert actions(logs) == ["submitted", "deleted_by_administrator"]
    # The deletion still names the person whose feedback was removed.
    assert logs[1].actor_user_id == w["users"]["admin"]
    assert logs[1].target_snapshot == logs[0].target_snapshot
    assert logs[1].target_snapshot["user_id"] == str(w["users"]["volunteer"])
    assert logs[1].target_snapshot["name"]
    exports = await by_type(w, "feedback_export")
    assert [log.changes for log in exports] == [
        {"count": 1, "format": "csv", "type": view}
        for view in ("individual", "summary")
    ]
    assert PRIVATE not in evidence(logs + exports)


async def test_feedback_form_edits_are_counted(workflow):
    w = workflow
    path = "/admin/feedback/settings"
    current = await flows.call(w, "GET", path)
    read_only = {"id", "has_answers"}
    questions = [
        {key: value for key, value in question.items() if key not in read_only}
        for question in current["questions"]
    ]
    questions[0]["prompt"] = PRIVATE
    questions.append(
        {
            "question_type": "PARAGRAPH",
            "prompt": PRIVATE,
            "position": 99,
            "text_limit": 200,
        }
    )
    draft = await flows.call(
        w,
        "PUT",
        path,
        {"expected_version": current["editable_version"], "questions": questions},
    )
    same = [
        {key: value for key, value in question.items() if key not in read_only}
        for question in draft["questions"]
    ]
    await flows.call(
        w,
        "PUT",
        path,
        {"expected_version": draft["editable_version"], "questions": same},
    )
    await flows.call(
        w, "POST", f"{path}/publish?expected_version={draft['editable_version']}"
    )
    logs = await by_type(w, "feedback_settings")
    count = len(questions)
    assert [(log.action, log.changes) for log in logs] == [
        (
            "saved",
            {
                "version": draft["editable_version"],
                "question_count": count,
                "questions_added": 1,
                "questions_edited": 1,
                "questions_removed": 0,
            },
        ),
        ("published", {"version": draft["editable_version"], "question_count": count}),
    ]
    assert logs[0].target_snapshot["name"] == "Feedback form"
    assert PRIVATE not in evidence(logs)


async def test_shortlist_history_names_members(workflow, monkeypatch):
    w = workflow
    path = "/volunteer-shortlists"
    row = await flows.call(
        w, "POST", path, {"name": "Finalists", "purpose": PRIVATE}, expected=201
    )
    path = f"{path}/{row['id']}"
    edit = {"name": "Final list", "purpose": "Changed"}
    row = await flows.call(w, "PUT", path, {**edit, "version": row["version"]})
    same = await flows.call(w, "PUT", path, {**edit, "version": row["version"]})
    assert same["version"] == row["version"]
    volunteer = str(w["users"]["volunteer"])
    for action in ("add", "add", "remove", "remove"):
        before = row["version"]
        row = await flows.call(
            w,
            "POST",
            f"{path}/volunteers/{action}",
            {"volunteer_ids": [volunteer], "version": before},
        )
    for action in ("archive", "restore"):
        row = await flows.call(
            w, "POST", f"{path}/{action}", {"version": row["version"]}
        )

    async def download(db, actor, identifier, run_id, *, current):
        await services.retrieve(db, actor, identifier)
        return identifier, b"%PDF-test"

    monkeypatch.setattr(report, "download", download)
    response = await w["client"].get(
        f"/api/v1{path}/selection/report?current=true", headers=w["headers"]["admin"]
    )
    assert response.status_code == 200, response.text
    response = await w["client"].request(
        "DELETE",
        f"/api/v1{path}",
        json={"version": row["version"]},
        headers=w["headers"]["admin"],
    )
    assert response.status_code == 204, response.text

    logs = await promoted(w, "volunteer_shortlist", row["id"])
    assert actions(logs) == [
        "created",
        "updated",
        "members_added",
        "members_removed",
        "archived",
        "restored",
        "report_exported",
        "deleted",
    ]
    assert logs[1].changes == {
        "kind": "volunteer",
        "changed_fields": ["name", "purpose"],
        "before": {"name": "Finalists"},
        "after": {"name": "Final list"},
    }
    username = await w["db"].scalar(
        select(User.username).where(User.id == w["users"]["volunteer"])
    )
    for log in logs[2:4]:
        assert log.changes["count"] == 1
        assert f"@{username}" in log.changes["volunteers"][0]
        assert volunteer not in str(log.changes)
    assert logs[4].changes["to"] == "ARCHIVED"
    assert logs[6].changes == {"format": "pdf", "type": "current_members"}
    assert logs[7].changes == {"kind": "volunteer", "status": "ACTIVE", "count": 0}
    assert {log.target_snapshot["name"] for log in logs[1:]} == {"Final list"}
    assert PRIVATE not in evidence(logs)


async def test_shortlist_change_rolls_back_without_its_evidence(workflow, monkeypatch):
    w = workflow
    row = await flows.call(
        w, "POST", "/volunteer-shortlists", {"name": "Before"}, expected=201
    )

    async def fail(*args, **kwargs):
        raise HTTPException(503, "Evidence store unavailable")

    monkeypatch.setattr(services, "capture", fail)
    path = f"/volunteer-shortlists/{row['id']}"
    await flows.call(
        w, "PUT", path, {"name": "After", "version": row["version"]}, expected=503
    )
    assert (await flows.call(w, "GET", path))["name"] == "Before"


async def test_vimo_settings_history(workflow):
    w = workflow
    path = "/admin/assistant-settings"
    body = {"provider": "ollama", "model": "local-model", "enabled": True}
    row = await flows.call(w, "PUT", path, {**body, "version": 0})
    edit = {**body, "model": "second-model", "capabilities": {"reporting": False}}
    row = await flows.call(w, "PUT", path, {**edit, "version": row["version"]})
    other = {
        **edit,
        "edit_provider": "gemini",
        "edit_model": "gemini-model",
        "activate": False,
    }
    row = await flows.call(w, "PUT", path, {**other, "version": row["version"]})
    # Neither an identical save nor clearing a key that was never saved is a change.
    for body in (edit, other, {**other, "clear_api_key": True}):
        same = await flows.call(w, "PUT", path, {**body, "version": row["version"]})
        assert same["version"] == row["version"]
    logs = await by_type(w, "assistant_settings")
    assert len(logs) == 3
    assert logs[2].changes["changed_fields"] == ["provider_model"]
    assert logs[2].changes["edited_provider"] == "gemini"
    assert logs[0].changes["after"]["provider"] == "ollama"
    assert logs[1].changes == {
        "version": 2,
        "changed_fields": ["model", "capabilities.reporting"],
        "before": {"model": "local-model", "disabled_capabilities": []},
        "after": {"model": "second-model", "disabled_capabilities": ["reporting"]},
    }
    assert logs[1].target_snapshot["name"] == "Vimo Settings"


async def propose(w, kind, arguments, title):
    owner = w["users"]["admin"]
    conversation = AssistantConversation(
        id=uuid.uuid4(), owner_id=owner, title=PRIVATE, updated_at=datetime.now(UTC)
    )
    w["db"].add(conversation)
    await w["db"].flush()
    turn = AssistantConversationTurn(
        id=uuid.uuid4(),
        conversation_id=conversation.id,
        position=1,
        prompt=PRIVATE,
        answer=PRIVATE,
    )
    w["db"].add(turn)
    await w["db"].flush()
    row = AssistantAction(
        owner_id=owner,
        conversation_id=conversation.id,
        turn_id=turn.id,
        kind=kind,
        arguments=arguments,
        preview={"title": title, "summary": "", "confirm_label": "Go", "details": []},
        expires_at=datetime.now(UTC) + timedelta(minutes=5),
    )
    w["db"].add(row)
    await w["db"].commit()
    return row.id


async def test_vimo_action_shares_its_correlation_with_the_change(
    workflow, monkeypatch
):
    w = workflow
    factory = await sessions(w)
    monkeypatch.setattr(action_service, "get_session_factory", lambda: factory)
    w["db"].add(
        AssistantSettings(id=1, provider="ollama", model="fixture", enabled=True)
    )
    arguments = {"title": "Vimo draft notice", "body": PRIVATE}
    draft = await propose(
        w, "announcement.create_draft", arguments, "Save announcement draft"
    )
    for _ in range(2):
        result = await flows.call(w, "POST", f"/assistant/actions/{draft}/confirm")
        assert result["status"] == "completed", result
    [confirmed] = await promoted(w, "assistant_action", draft)
    assert confirmed.action == "VIMO_ACTION_CONFIRMED"
    assert confirmed.changes == {"kind": "announcement.create_draft"}
    assert confirmed.target_snapshot == {"name": "Save announcement draft"}
    [created] = await by_type(w, "announcement")
    assert created.correlation_id == confirmed.correlation_id
    assert created.target_snapshot["name"] == "Vimo draft notice"

    missing = {"event_id": str(uuid.uuid4())}
    failed = await propose(w, "event.register", missing, "Register for an event")
    result = await flows.call(w, "POST", f"/assistant/actions/{failed}/confirm")
    assert result["status"] == "failed"
    logs = await promoted(w, "assistant_action", failed)
    assert [(log.action, log.outcome) for log in logs] == [
        ("VIMO_ACTION_CONFIRMED", "succeeded"),
        ("VIMO_ACTION_FAILED", "failed"),
    ]
    assert logs[1].reason_code == "HTTP_404"

    # Clearing one's own inbox stays out of the history.
    inbox = await propose(w, "notifications.mark_all_read", {}, "Mark as read")
    result = await flows.call(w, "POST", f"/assistant/actions/{inbox}/confirm")
    assert result["status"] == "completed", result
    assert await promoted(w, "assistant_action", inbox) == []
    assert PRIVATE not in evidence([confirmed, created, *logs])


async def test_badge_award_is_recorded_once(workflow, monkeypatch):
    w = workflow
    level = RecognitionLevel(
        code="AUDIT_HELPER", name="Audit helper", display_order=901
    )
    w["db"].add(level)
    await w["db"].flush()
    w["db"].add(
        RecognitionRule(
            recognition_level_id=level.id,
            eligible_user_type="VOLUNTEER",
            measurement_type="VERIFIED_VOLUNTEER_HOURS",
            threshold_value=Decimal(10),
            award_method="AUTOMATIC",
            is_active=True,
            effective_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    await w["db"].commit()

    async def verified(db, user_id):
        return Decimal("12.5"), Decimal(0), Decimal("12.5")

    monkeypatch.setattr(hours, "verified_service_hours", verified)
    for _ in range(2):
        await hours.award_service_hour_badges(w["db"], w["users"]["volunteer"])
        await w["db"].commit()
    logs = [
        log
        for log in await by_type(w, "volunteer_award")
        if log.target_snapshot["name"].startswith("Audit helper · ")
    ]
    [award] = logs
    assert award.action == "BADGE_AWARDED"
    assert award.actor_type == "system"
    assert award.actor_snapshot == {"name": "Badge awards"}
    assert award.changes == {"verified_hours": 12.5, "threshold_value": 10.0}
    assert award.target_snapshot["volunteer_user_id"] == str(w["users"]["volunteer"])
    notice = await w["db"].scalar(
        select(NotificationMessage).where(
            NotificationMessage.idempotency_key == f"badge-earned:{award.entity_id}"
        )
    )
    assert "Audit helper" in notice.body and notice.channels == ["IN_APP"]


async def test_seed_runs_record_only_what_they_changed(workflow):
    w = workflow
    db = w["db"]
    seeded = await by_type(w, "catalog_import")
    row = await db.scalar(
        select(OrganizationType).where(OrganizationType.code == "OTHER")
    )
    row.code, row.name = "RETIRED_OTHER", "Retired other"
    await db.commit()
    for _ in range(2):
        await seed_types(db)
        await seed_rbac(db)
    logs = (await by_type(w, "catalog_import"))[len(seeded) :]
    assert [(log.action, log.changes) for log in logs] == [
        ("REFERENCE_CATALOGS_SEEDED", {"organization_types": 1})
    ]
    assert logs[0].actor_snapshot == {"name": "Catalog seed"}
    # The fixture's own seed created the administrator exactly once.
    admin_id = await db.scalar(
        select(User.id).where(User.email == "workflow-seed@example.com")
    )
    [created] = await promoted(w, "user", admin_id)
    [granted] = await promoted(w, "user_role", admin_id)
    assert (created.action, granted.action) == ("CREATED", "ROLE_GRANTED")
    assert granted.changes["role"] == "ADMIN"
    assert granted.actor_snapshot == {"name": "Access seed"}


async def test_admin_recovery_is_recorded_and_ends_sessions(workflow, monkeypatch):
    w = workflow
    db = w["db"]
    factory = await sessions(w)
    monkeypatch.setattr(recovery, "get_session_factory", lambda: factory)
    settings = get_settings()
    admin_id = await db.scalar(
        select(User.id).where(User.email == settings.admin_email)
    )
    user = await db.get(User, admin_id)
    version = user.auth_version
    session = AuthSession(
        user_id=admin_id,
        token_hash=uuid.uuid4().hex * 2,
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )
    db.add(session)
    role_id = await db.scalar(select(Role.id).where(Role.code == "ADMIN"))
    permission_id = await db.scalar(
        select(Permission.id).where(Permission.code == "access.administer")
    )
    grant = await db.get(RolePermission, (role_id, permission_id))
    if grant is not None:
        await db.delete(grant)
    await db.commit()
    session_id = session.id
    before = await db.scalar(select(func.count()).select_from(AuditOutbox))

    await recovery.restore_admin(admin_id, restore_role_management=True)

    db.expire_all()
    assert (await db.get(AuthSession, session_id)).revoked_at is not None
    assert (await db.get(User, admin_id)).auth_version == version + 1
    assert await db.scalar(select(func.count()).select_from(AuditOutbox)) == before + 2
    [payload] = [
        item
        for item in await staged(w, "user", admin_id)
        if item["action"] == "ADMIN_ACCESS_RESTORED"
    ]
    assert payload["actor_snapshot"] == {"name": "Administrator recovery"}
    assert payload["changes"]["sessions_revoked"] >= 1
    assert payload["changes"]["password_changed"] is True
    [role] = [
        item
        for item in await staged(w, "role", role_id)
        if item["action"] == "ROLE_PERMISSIONS_UPDATED"
    ]
    assert role["changes"] == {"added": ["access.administer"]}
    notices = await db.scalars(
        select(EmailJob).where(
            EmailJob.recipient_user_id == admin_id,
            EmailJob.template_name == "ACCOUNT_NOTICE",
        )
    )
    assert [job.context["notice"] for job in notices] == ["PASSWORD_CHANGED"]


@pytest.mark.parametrize("path", ["/admin/notifications/stats", "/admin/emails"])
async def test_reads_add_no_event(workflow, path):
    w = workflow
    await w["db"].commit()
    count = select(func.count()).select_from(AuditOutbox)
    before = await w["db"].scalar(count)
    await flows.call(w, "GET", path)
    assert await w["db"].scalar(count) == before
