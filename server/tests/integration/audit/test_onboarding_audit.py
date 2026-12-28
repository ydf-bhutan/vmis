"""Roles, coordinator and volunteer onboarding evidence through the audit worker."""

import uuid

import pytest
from sqlalchemy import select

from app.modules.audit.ingestion import drain_batch
from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role
from app.modules.users.models import UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def staged(w, entity_type, entity_id):
    return list(
        await w["db"].scalars(
            select(AuditOutbox.payload)
            .where(
                AuditOutbox.payload["entity_type"].astext == entity_type,
                AuditOutbox.payload["entity_id"].astext == str(entity_id),
            )
            .order_by(AuditOutbox.payload["created_at"].astext)
        )
    )


async def promoted(w, entity_type, entity_id):
    await w["db"].commit()
    await drain_batch(w["db"])
    return list(
        await w["db"].scalars(
            select(AuditLog)
            .where(
                AuditLog.entity_type == entity_type,
                AuditLog.entity_id == uuid.UUID(str(entity_id)),
            )
            .order_by(AuditLog.created_at)
        )
    )


async def permission_ids(w, *codes):
    rows = await w["db"].execute(
        select(Permission.code, Permission.id).where(Permission.code.in_(codes))
    )
    found = {code: str(identifier) for code, identifier in rows}
    return [found[code] for code in codes]


async def test_role_history_records_deltas_and_survives_deletion(workflow):
    w = workflow
    read, create = await permission_ids(
        w, "audit_logs.export", "audit_logs.retention.manage"
    )
    role = await flows.call(
        w,
        "POST",
        "/roles",
        {"name": "Audit reviewer", "permission_ids": [read]},
        expected=201,
    )
    path = f"/roles/{role['id']}"
    body = {
        "name": "Audit lead",
        "description": "Private role notes",
        "permission_ids": [create],
    }
    for _ in range(2):
        await flows.call(w, "PUT", path, body)
    for _ in range(2):
        await flows.call(
            w, "PUT", f"{path}/permissions", {"permission_ids": [read, create]}
        )
    for _ in range(2):
        await flows.call(w, "PATCH", f"{path}/status", {"is_active": False})
    await flows.call(w, "DELETE", path)

    logs = await promoted(w, "role", role["id"])
    assert [log.action for log in logs] == [
        "ROLE_CREATED",
        "ROLE_UPDATED",
        "ROLE_PERMISSIONS_UPDATED",
        "ROLE_STATUS_UPDATED",
        "ROLE_DELETED",
    ]
    _, updated, permissions, status, deleted = logs
    assert updated.changes == {
        "changed_fields": ["description", "name", "permissions"],
        "before": {"name": "Audit reviewer", "permissions": ["audit_logs.export"]},
        "after": {"name": "Audit lead", "permissions": ["audit_logs.retention.manage"]},
        "added": ["audit_logs.retention.manage"],
        "removed": ["audit_logs.export"],
    }
    assert permissions.changes == {"added": ["audit_logs.export"], "removed": []}
    assert status.changes == {
        "before": {"is_active": True},
        "after": {"is_active": False},
    }
    assert deleted.target_snapshot["name"] == "Audit lead"
    assert deleted.changes["before"]["permissions"] == [
        "audit_logs.export",
        "audit_logs.retention.manage",
    ]
    assert all(log.actor_user_id == w["users"]["admin"] for log in logs)
    assert "Private role notes" not in str([log.changes for log in logs])


async def test_role_change_rolls_back_when_evidence_cannot_be_staged(
    workflow, monkeypatch
):
    from app.modules.roles.services import roles

    w = workflow

    async def fail(*args, **kwargs):
        raise RuntimeError("Injected audit failure")

    monkeypatch.setattr(roles, "capture", fail)
    with pytest.raises(RuntimeError):
        await flows.call(
            w,
            "POST",
            "/roles",
            {
                "name": "Unrecorded role",
                "permission_ids": await permission_ids(w, "audit_logs.export"),
            },
        )
    await w["db"].rollback()
    assert (
        await w["db"].scalar(select(Role.id).where(Role.name == "Unrecorded role"))
        is None
    )


async def test_coordinator_application_and_appointment_history(workflow):
    w = workflow
    applicant = w["users"]["applicant"]
    org = await flows.organization(w, "Audited school")
    row = await flows.application(w, org["id"])
    own = f"/me/coordinator-applications/{row['id']}"
    admin = f"/admin/coordinator-applications/{row['id']}"
    await flows.call(
        w, "POST", f"{admin}/request-revision", {"comment": "Private reviewer note"}
    )
    await flows.call(
        w,
        "PATCH",
        own,
        {"reason": "Private motivation", "designation": "Teacher"},
        as_user="applicant",
    )
    await flows.call(w, "POST", f"{own}/resubmit", as_user="applicant")
    await flows.call(w, "POST", f"{admin}/approve", {})
    submitted = await flows.call(
        w,
        "PUT",
        f"{own}/psea-certificate",
        {
            "psea_certificate_file_id": await flows.ready_document(
                w, "applicant", "COORDINATOR_DOCUMENT"
            )
        },
        as_user="applicant",
    )
    await flows.call(
        w,
        "POST",
        f"{admin}/psea-certificate/approve",
        {"version": submitted["psea_version"]},
    )

    events = await staged(w, "coordinator_application", row["id"])
    assert [event["action"] for event in events] == [
        "SUBMITTED",
        "REVISION_REQUESTED",
        "UPDATED",
        "RESUBMITTED",
        "APPROVED",
        "PSEA_SUBMITTED",
        "PSEA_APPROVED",
    ]
    assert events[2]["changes"]["changed_fields"] == ["designation", "reason"]
    approved = events[4]
    assert approved["changes"]["from"] == "PENDING"
    assert approved["changes"]["to"] == "APPROVED"
    assert approved["changes"]["psea_required"] is True
    assert events[6]["changes"]["psea_version"] == submitted["psea_version"]
    for event in events:
        assert event["target_snapshot"]["name"] == "applicant Test"
        assert event["target_snapshot"]["organization_name"] == "Audited school"
        assert "Private" not in str(event)

    # The appointment and the role change it causes share the approval's request ID.
    [grant] = await staged(w, "user_role", applicant)
    assert grant["action"] == "ROLE_GRANTED"
    assert grant["changes"] == {"from": "USER", "role": "CLUSTER_COORDINATOR"}
    assert grant["target_snapshot"]["name"] == "applicant Test"
    assert grant["target_snapshot"]["email"] == "applicant@workflow.example.com"
    [appointed] = list(
        await w["db"].scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_type"].astext == "coordinator_assignment"
            )
        )
    )
    assert appointed["target_snapshot"] == {
        "name": "applicant Test",
        "user_id": str(applicant),
        "organization_id": org["id"],
        "organization_name": "Audited school",
    }
    assert appointed["changes"]["source"] == "APPLICATION"
    assert (
        appointed["correlation_id"]
        == grant["correlation_id"]
        == approved["correlation_id"]
    )


async def test_replacing_and_ending_an_appointment_explains_each_transition(workflow):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    first, second = w["users"]["applicant"], w["users"]["other_applicant"]
    base = f"/admin/administrative-areas/{w['area']}/coordinators"
    original = await flows.call(w, "POST", f"{base}/{first}/assign", {})
    root = "/admin/administrative-area-coordinator-assignments"
    replacement = await flows.call(
        w, "POST", f"{root}/{original['id']}/replace", {"user_id": str(second)}
    )
    await flows.call(w, "POST", f"{root}/{replacement['id']}/deactivate")

    old = await promoted(w, "coordinator_assignment", original["id"])
    new = await promoted(w, "coordinator_assignment", replacement["id"])
    assert [log.action for log in old] == ["ASSIGNED", "DEACTIVATED"]
    assert [log.action for log in new] == ["ASSIGNED", "DEACTIVATED"]
    assert old[1].reason_code == "COORDINATOR_REPLACED"
    assert new[1].reason_code is None
    assert old[1].changes["before"] == {"is_active": True}
    assert old[1].changes["after"] == {"is_active": False}
    assert old[1].correlation_id == new[0].correlation_id
    assert {log.target_snapshot["name"] for log in old} == {"applicant Test"}
    assert {log.target_snapshot["name"] for log in new} == {"other_applicant Test"}
    assert old[0].target_snapshot["administrative_area_name"] == "Thimphu"

    for user_id in (first, second):
        granted, revoked = await promoted(w, "user_role", user_id)
        assert granted.action == "ROLE_GRANTED"
        assert revoked.action == "ROLE_REVOKED"
        assert revoked.reason_code == "LAST_ASSIGNMENT_ENDED"
        assert revoked.changes == {
            "role": "DZONGKHAG_COORDINATOR",
            "restored_role": "USER",
        }


async def test_coordinator_draft_history_names_the_applicant(workflow):
    w = workflow
    root = "/me/coordinator-application-drafts"
    for _ in range(2):
        draft = await flows.call(w, "POST", f"{root}/cluster", as_user="applicant")
    await flows.call(
        w,
        "DELETE",
        f"{root}/{draft['id']}?version={draft['version']}",
        as_user="applicant",
    )
    logs = await promoted(w, "coordinator_application_draft", draft["id"])
    assert [log.action for log in logs] == ["DRAFT_STARTED", "DRAFT_DISCARDED"]
    assert all(log.target_snapshot["name"] == "applicant Test" for log in logs)


async def test_consent_history_excludes_guardian_details(workflow):
    w = workflow
    row = await flows.consent(w)
    review = f"/coordinator/volunteer-consents/{row['id']}"
    await flows.call(
        w, "POST", f"{review}/request-revision", {"comment": "Private reviewer note"}
    )
    await flows.call(
        w,
        "PATCH",
        "/me/volunteer-consent",
        {
            "guardian_name": "Secret Guardian",
            "guardian_email": "secret.guardian@example.com",
            "guardian_relationship": "Parent",
        },
        as_user="volunteer",
    )
    await flows.call(w, "POST", "/me/volunteer-consent/resubmit", as_user="volunteer")
    await flows.call(w, "POST", f"{review}/verify", {})
    events = await staged(w, "volunteer_consent", row["id"])
    assert [(event["action"], event["changes"].get("to")) for event in events] == [
        ("SUBMITTED", "PENDING"),
        ("REVISION_REQUESTED", "REVISION_REQUIRED"),
        ("UPDATED", "REVISION_REQUIRED"),
        ("RESUBMITTED", "PENDING"),
        ("VERIFIED", "VERIFIED"),
    ]
    # The unchanged relationship is not reported as an edit.
    assert events[2]["changes"]["changed_fields"] == ["guardian_email", "guardian_name"]
    for event in events:
        assert event["target_snapshot"]["name"] == "Volunteer Test"
        for private in ("Secret Guardian", "secret.guardian", "+97517", "Private"):
            assert private not in str(event)


async def test_volunteer_application_decisions_and_role_grant(workflow):
    w = workflow
    applicant = w["users"]["applicant"]
    profile = await w["db"].get(UserProfile, applicant)
    profile.nationality_country_id = uuid.UUID(w["country"])
    profile.cid_status = "NO_CID"
    await w["db"].commit()
    queue = "/admin/volunteer-applications"
    applications = []
    for status in ("REJECTED", "APPROVED"):
        await flows.call(w, "POST", "/me/volunteer-registration", as_user="applicant")
        [pending] = await flows.call(w, "GET", queue)
        detail = await flows.call(w, "GET", f"{queue}/{pending['id']}")
        decision = {
            "status": status,
            "expected_profile_updated_at": detail["profile_updated_at"],
            "comment": "Private decision note",
        }
        for _ in range(2):
            await flows.call(w, "POST", f"{queue}/{pending['id']}/decision", decision)
        applications.append(pending["id"])
    rejected = await staged(w, "volunteer_application", applications[0])
    approved = await staged(w, "volunteer_application", applications[1])
    assert [event["action"] for event in rejected] == ["SUBMITTED", "REJECTED"]
    assert [event["action"] for event in approved] == ["SUBMITTED", "APPROVED"]
    assert rejected[0]["changes"] == {"from": None, "to": "PENDING"}
    assert approved[0]["changes"] == {"from": "REJECTED", "to": "PENDING"}
    [grant] = await staged(w, "user_role", applicant)
    assert grant["changes"] == {"from": "USER", "role": "VOLUNTEER"}
    assert grant["correlation_id"] == approved[1]["correlation_id"]
    for event in rejected + approved:
        assert event["target_snapshot"]["name"] == "applicant Test"
        assert "Private decision note" not in str(event)


async def test_programme_profile_ignores_unchanged_saves(workflow):
    w = workflow
    for _ in range(2):
        await flows.call(
            w,
            "PATCH",
            "/me/volunteer-profile",
            {"education_details": "Private education details"},
            as_user="volunteer",
        )
    programme_id = await w["db"].scalar(
        select(UserProfile.programme_id).where(
            UserProfile.user_id == w["users"]["volunteer"]
        )
    )
    [event] = await staged(w, "volunteer_profile", programme_id)
    assert event["changes"] == {"fields": ["education_details"]}
    assert event["target_snapshot"] == {"name": "Volunteer Test"}


async def test_onboarding_settings_record_values_and_version(workflow):
    w = workflow
    path = "/admin/onboarding-settings"
    policy = await flows.call(w, "GET", path)
    policy.pop("updated_at")
    enabled = policy["allow_independent_volunteers"]
    body = {**policy, "allow_independent_volunteers": not enabled}
    saved = await flows.call(w, "PUT", path, body)
    await flows.call(w, "PUT", path, body, expected=409)
    [event] = await staged(w, "onboarding_policy", uuid.UUID(int=1))
    assert event["target_snapshot"]["name"] == "Onboarding Settings"
    changes = event["changes"]
    assert "allow_independent_volunteers" in changes["changed_fields"]
    assert changes["before"]["allow_independent_volunteers"] is enabled
    assert changes["after"]["allow_independent_volunteers"] is not enabled
    assert changes["version"] == saved["version"]
