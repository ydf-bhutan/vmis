"""Verify historical Organization / Institution evidence through the audit API."""

import json
import uuid

from sqlalchemy import delete, select

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.ingestion import drain_batch
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import (
    OrganizationRegistrationRequest,
    OrganizationRequestAction,
)
from app.modules.users.models import User, UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def events(workflow, target_id: str):
    records = await flows.call(
        workflow, "GET", f"/admin/audit-logs?target_id={target_id}"
    )
    assert len({record["action"] for record in records}) == len(records)
    return {record["action"]: record for record in records}


async def test_proposal_keeps_each_event_time_name_and_scope(workflow):
    w = workflow
    db = w["db"]
    request = await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "registration_status": "NOT_REGISTERED",
            "organization_name": "Original proposal",
            "organization_type_id": w["type"],
            "location_id": w["area"],
            "email": "private-contact@audit.example.com",
        },
        as_user="applicant",
        expected=201,
    )
    request_id = request["id"]
    admin_path = f"/admin/organization-registration-requests/{request_id}"
    owner_path = f"/me/organization-registration-requests/{request_id}"
    await flows.call(
        w,
        "POST",
        admin_path + "/request-revision",
        {"comment": "Private review reason"},
    )
    await flows.call(
        w,
        "PATCH",
        owner_path,
        {"organization_name": "Revised proposal"},
        as_user="applicant",
    )
    await flows.call(w, "POST", owner_path + "/resubmit", as_user="applicant")
    await flows.call(
        w, "POST", admin_path + "/approve", {}, as_user="other_applicant", expected=403
    )
    approved = await flows.call(w, "POST", admin_path + "/approve", {})
    await flows.call(w, "POST", admin_path + "/approve", {}, expected=409)

    assert await events(w, request_id) == {}
    staged = (
        await db.scalars(
            select(AuditOutbox).where(
                AuditOutbox.payload["entity_id"].astext == request_id
            )
        )
    ).all()
    assert len(staged) == 5
    payload = json.dumps([entry.payload for entry in staged])
    assert "Private review reason" not in payload
    assert "private-contact@audit.example.com" not in payload
    notification = await db.scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "organization_request.APPROVED",
            WorkflowEvent.payload["entity_id"].astext == request_id,
        )
    )
    assert (
        notification.payload["approved_organization_id"]
        == approved["approved_organization_id"]
    )
    assert "after" not in notification.payload

    # Change the account and physically remove the request before the worker drains.
    applicant_id = w["users"]["applicant"]
    actor = await db.get(User, applicant_id)
    previous_email = actor.email
    actor.email = "renamed-applicant@audit.example.com"
    profile = await db.get(UserProfile, applicant_id)
    profile.full_name = "Renamed applicant"
    # The application protects proposals with retained review history. Remove the
    # dependent synthetic rows here to exercise the audit store's independence.
    await db.execute(
        delete(OrganizationRequestAction).where(
            OrganizationRequestAction.request_id == uuid.UUID(request_id)
        )
    )
    await db.execute(
        delete(OrganizationRegistrationRequest).where(
            OrganizationRegistrationRequest.id == uuid.UUID(request_id)
        )
    )
    legacy = AuditLog(
        action="LEGACY",
        entity_type="organization_request",
        entity_id=uuid.UUID(request_id),
        changes={},
    )
    db.add(legacy)
    await db.commit()
    await drain_batch(db)

    recorded = await events(w, request_id)
    assert set(recorded) == {
        "LEGACY",
        "SUBMITTED",
        "REVISION_REQUESTED",
        "UPDATED",
        "RESUBMITTED",
        "APPROVED",
    }
    first = recorded["SUBMITTED"]
    detail = await flows.call(w, "GET", f"/admin/audit-logs/{first['id']}")
    await flows.call(
        w, "GET", f"/admin/audit-logs/{first['id']}", as_user="applicant", expected=403
    )
    assert detail["target"]["name"] == "Original proposal"
    assert detail["target"]["source_unavailable"] is True
    assert detail["target"]["scope"]["location_name"] == "Thimphu"
    assert detail["target"]["scope"]["organization_type_id"] == w["type"]
    assert detail["actor"]["name"] == "applicant Test"
    assert detail["actor"]["email"] == previous_email
    edited = recorded["UPDATED"]
    assert edited["target"]["name"] == "Revised proposal"
    assert edited["changes"]["before"] == {"name": "Original proposal"}
    assert edited["changes"]["after"] == {"name": "Revised proposal"}
    assert (
        recorded["APPROVED"]["changes"]["approved_organization_id"]
        == approved["approved_organization_id"]
    )
    assert recorded["LEGACY"]["target"]["name"] == "Unavailable"
    created = (await events(w, approved["approved_organization_id"]))[
        "CREATED_FROM_REQUEST"
    ]
    assert created["changes"]["request_id"] == request_id


async def test_member_review_and_primary_replacement_keep_historical_scope(workflow):
    w = workflow
    original = await flows.organization(w, "Original affiliation")
    replacement = await flows.organization(w, "New affiliation")
    rejected_org = await flows.organization(w, "Rejected affiliation")
    first = await flows.member(w, original["id"])
    second = await flows.member(w, replacement["id"])
    rejected = await flows.call(
        w,
        "POST",
        "/me/organization-memberships",
        {
            "organization_id": rejected_org["id"],
            "application_message_html": "<p>Private application text</p>",
        },
        as_user="volunteer",
        expected=201,
    )
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{rejected['id']}/reject",
        {"version": rejected["version"], "comment": "Private member review text"},
    )
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{replacement['id']}",
        {"name": "Renamed affiliation"},
    )
    await drain_batch(w["db"])

    membership = await events(w, second["id"])
    assert set(membership) == {"SUBMITTED", "APPROVED"}
    approved = membership["APPROVED"]
    assert approved["action"] == "APPROVED"
    assert approved["changes"]["before"]["status"] == "PENDING"
    assert approved["changes"]["after"]["status"] == "ACTIVE"
    assert approved["changes"]["previous_primary_membership_id"] == first["id"]
    assert approved["target"]["name"] == "Volunteer Test"
    assert approved["target"]["scope"]["organization_name"] == "New affiliation"
    rejected_events = await events(w, rejected["id"])
    decision = rejected_events["REJECTED"]
    assert decision["outcome"] == "succeeded"
    assert decision["changes"]["after"]["status"] == "REJECTED"
    assert "Private" not in json.dumps(rejected_events)


async def test_organization_and_type_lifecycle_remain_readable_after_deletion(workflow):
    w = workflow
    kind = await flows.call(
        w,
        "POST",
        "/admin/organization-types",
        {"code": "AUDIT_TYPE_TEST", "name": "Original type"},
        expected=201,
    )
    org = await flows.call(
        w,
        "POST",
        "/admin/organizations",
        {
            "name": "Original organization",
            "organization_type_id": kind["id"],
            "location_id": w["area"],
            "registration_status": "NOT_REGISTERED",
        },
        expected=201,
    )
    org_path = f"/admin/organizations/{org['id']}"
    kind_path = f"/admin/organization-types/{kind['id']}"
    await flows.call(w, "PATCH", kind_path, {"name": "Renamed type"})
    await flows.call(w, "PATCH", org_path, {"name": "Renamed organization"})
    await flows.call(w, "POST", org_path + "/suspend")
    await flows.call(w, "POST", org_path + "/activate")
    await flows.call(w, "DELETE", org_path)
    await flows.call(w, "POST", kind_path + "/deactivate")
    await flows.call(w, "POST", kind_path + "/activate")
    await flows.call(w, "DELETE", kind_path)
    await drain_batch(w["db"])

    org_records = await events(w, org["id"])
    assert set(org_records) == {"CREATED", "UPDATED", "SUSPENDED", "ACTIVE", "DELETED"}
    assert org_records["CREATED"]["target"]["name"] == "Original organization"
    assert (
        org_records["CREATED"]["target"]["scope"]["organization_type_name"]
        == "Original type"
    )
    assert org_records["UPDATED"]["changes"]["before"] == {
        "name": "Original organization"
    }
    assert org_records["SUSPENDED"]["changes"] == {"from": "ACTIVE", "to": "SUSPENDED"}
    deletion = await flows.call(
        w, "GET", f"/admin/audit-logs/{org_records['DELETED']['id']}"
    )
    assert deletion["target"]["source_unavailable"] is True
    assert deletion["target"]["name"] == "Renamed organization"
    assert deletion["changes"]["before"]["status"] == "ACTIVE"
    kind_records = await events(w, kind["id"])
    assert set(kind_records) == {
        "CREATED",
        "UPDATED",
        "DEACTIVATED",
        "ACTIVATED",
        "DELETED",
    }
    assert kind_records["UPDATED"]["changes"]["after"] == {"name": "Renamed type"}
    assert kind_records["DELETED"]["changes"]["before"]["code"] == "AUDIT_TYPE_TEST"
