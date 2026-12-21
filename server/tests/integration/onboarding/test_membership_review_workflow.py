import uuid

import pytest
from sqlalchemy import select

from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.emails.services.dispatch import reviewers
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.users.models import UserProfile
from app.modules.volunteers.services import consents
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_organization_lookup_returns_only_public_or_assigned_options(workflow):
    assigned = await flows.organization(workflow, "Lookup Alpha")
    other = await flows.organization(workflow, "Lookup Bravo")
    await flows.approve_coordinator(workflow, assigned["id"])

    staff_path = "/admin/organizations/options?search=Lookup"
    await flows.call(
        workflow, "GET", staff_path, as_user="other_applicant", expected=403
    )
    scoped = await flows.call(workflow, "GET", staff_path, as_user="applicant")
    assert scoped == [
        {"id": assigned["id"], "name": assigned["name"], "logo_file_id": None}
    ]
    admin = await flows.call(workflow, "GET", staff_path)
    assert {row["id"] for row in admin} == {assigned["id"], other["id"]}

    response = await workflow["client"].get(
        "/api/v1/organizations/options",
        params={"search": "Lookup", "page": 2, "page_size": 1},
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"] == [
        {"id": other["id"], "name": other["name"], "logo_file_id": None}
    ]
    assert response.json()["meta"]["total_items"] == 2


async def test_user_lookup_respects_live_area_scope_and_limits_fields(workflow):
    await flows.approve_coordinator(workflow, area=True)
    profile = await workflow["db"].get(
        UserProfile, workflow["users"]["other_volunteer"]
    )
    profile.location_id = uuid.UUID(workflow["area"])
    profile.country_id = uuid.UUID(workflow["country"])
    await workflow["db"].commit()

    path = "/lookups/users?status=ACTIVE&search=other_"
    await flows.call(workflow, "GET", path, as_user="other_applicant", expected=403)
    scoped = await flows.call(workflow, "GET", path, as_user="applicant")
    assert len(scoped) == 1
    assert scoped[0]["id"] == str(profile.user_id)
    assert set(scoped[0]) == {"id", "name"}

    admin = await flows.call(workflow, "GET", path + "&include_avatar=true")
    assert {row["id"] for row in admin} == {
        str(workflow["users"][key]) for key in ("other_volunteer", "other_applicant")
    }
    assert all(set(row) == {"id", "name", "avatar_file_id"} for row in admin)


async def pending(w, org_id, user="volunteer"):
    return await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": org_id},
        as_user=user,
    )


async def membership(w, user="volunteer"):
    return (
        await flows.call(
            w, "GET", "/me/organization-memberships?current=true", as_user=user
        )
    )[0]


async def test_pending_applicant_review_is_scoped_and_includes_consent(
    workflow, monkeypatch
):
    w = workflow
    first = await flows.organization(w)
    second = await flows.organization(w, "Other institution")
    await flows.approve_coordinator(w, first["id"])
    await pending(w, first["id"])
    row = await membership(w)
    consent = await flows.consent(w, first["id"])

    async def unexpected_consent_history(*args, **kwargs):
        pytest.fail("Membership review must not load consent history")

    with monkeypatch.context() as patch:
        patch.setattr(consents, "detail", unexpected_consent_history)
        detail = await flows.call(
            w,
            "GET",
            f"/coordinator/organization-memberships/{row['id']}",
            as_user="applicant",
        )
    assert detail["applicant"]["profile"]["phone"] == "+97517123456"
    assert detail["applicant"]["email"]
    assert detail["consent"]["id"] == consent["id"]
    assert set(detail["consent"]) == {
        "id",
        "status",
        "guardian_name",
        "guardian_relationship",
        "submitted_at",
        "reviewed_at",
    }
    assert detail["can_review"] is True
    consent_detail = await flows.call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{consent['id']}",
        as_user="applicant",
    )
    assert consent_detail["applicant"]["profile"]["phone"] == "+97517123456"
    assert consent_detail["organization_name"] == first["name"]
    assert consent_detail["related_membership_id"] == row["id"]
    assert [action["action"] for action in consent_detail["actions"]] == ["SUBMITTED"]

    assert "password_hash" not in str(detail)
    assert "permissions" not in detail["applicant"]
    await pending(w, second["id"], "other_applicant")
    other = await membership(w, "other_applicant")
    await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{other['id']}",
        as_user="applicant",
        expected=404,
    )
    listed = await flows.call(
        w,
        "GET",
        "/coordinator/organization-memberships?search=Volunteer",
        as_user="applicant",
    )
    assert [item["id"] for item in listed] == [row["id"]]
    await flows.call(
        w,
        "GET",
        f"/me/organization-memberships/{row['id']}",
        as_user="other_applicant",
        expected=404,
    )
    # Consent can be reviewed while affiliation is still pending, with a distinct decision.
    result = await flows.call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{consent['id']}/request-revision",
        {"comment": "<p>Please upload the <strong>signed page</strong>.</p>"},
        as_user="applicant",
    )
    assert result["review_comment"] == "Please upload the signed page."
    assert "<strong>" in result["review_comment_html"]
    assert (await membership(w))["status"] == "PENDING"


async def test_changes_resubmit_version_history_and_visible_rejection(workflow):
    w = workflow
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await pending(w, org["id"])
    row = await membership(w)
    prefix = f"/coordinator/organization-memberships/{row['id']}"
    changed = await flows.call(
        w,
        "POST",
        prefix + "/request-revision",
        {
            "version": row["version"],
            "comment": "<p>Correct your <strong>education details</strong>.</p><script>alert(1)</script>",
        },
        as_user="applicant",
    )
    assert changed["status"] == "REVISION_REQUIRED"
    assert "script" not in changed["review_comment_html"]
    assert changed["review_comment"] == "Correct your education details."
    await flows.call(
        w,
        "POST",
        prefix + "/approve",
        {"version": row["version"]},
        as_user="applicant",
        expected=409,
    )
    updated = await flows.call(
        w,
        "POST",
        f"/me/organization-memberships/{row['id']}/resubmit",
        {"version": changed["version"]},
        as_user="volunteer",
    )
    assert updated["id"] == row["id"] and updated["status"] == "PENDING"
    await flows.call(
        w,
        "POST",
        prefix + "/approve",
        {"version": row["version"]},
        as_user="applicant",
        expected=409,
    )
    rejected = await flows.call(
        w,
        "POST",
        prefix + "/reject",
        {
            "version": updated["version"],
            "comment": "<p>This affiliation cannot be confirmed.</p>",
        },
        as_user="applicant",
    )
    assert rejected["status"] == "REJECTED"
    assert (await membership(w))["status"] == "REJECTED"
    detail = await flows.call(
        w, "GET", f"/me/organization-memberships/{row['id']}", as_user="volunteer"
    )
    assert [a["action"] for a in detail["actions"]] == [
        "SUBMITTED",
        "REVISION_REQUESTED",
        "RESUBMITTED",
        "REJECTED",
    ]
    assert detail["actions"][1]["comment"] == "Correct your education details."


async def test_policy_is_versioned_and_enforced_on_existing_requests_and_notifications(
    workflow,
):
    w = workflow
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await pending(w, org["id"])
    row = await membership(w)
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "organization_membership.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    assert [u.id for u in await reviewers(w["db"], event, w["settings"])] == [
        w["users"]["applicant"]
    ]
    initial = await flows.call(w, "GET", "/admin/onboarding-settings")
    payload = {
        key: initial[key]
        for key in [
            "version",
            "review_destination",
            "membership_requires_verification",
            "consent_policy",
            "consent_age_threshold",
        ]
    }
    payload.update(
        review_destination="ADMIN", consent_policy="UNDER_AGE", consent_age_threshold=16
    )
    saved = await flows.call(w, "PUT", "/admin/onboarding-settings", payload)
    assert saved["version"] == 1
    await flows.call(w, "PUT", "/admin/onboarding-settings", payload, expected=409)
    await flows.call(
        w, "GET", "/admin/onboarding-settings", as_user="applicant", expected=403
    )
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/approve",
        {"version": row["version"]},
        as_user="applicant",
        expected=403,
    )
    await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{row['id']}",
        as_user="applicant",
        expected=404,
    )
    assert (
        await flows.call(
            w, "GET", "/coordinator/organization-memberships", as_user="applicant"
        )
        == []
    )
    await w["db"].refresh(event)
    recipients = await reviewers(w["db"], event, w["settings"])
    assert w["users"]["applicant"] not in [u.id for u in recipients]
    assert w["users"]["admin"] in [u.id for u in recipients]
    public = await flows.call(w, "GET", "/onboarding/options")
    assert (
        public["consent_policy"] == "UNDER_AGE"
        and public["consent_age_threshold"] == 16
    )
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/approve",
        {"version": row["version"]},
    )


async def test_admin_fallback_and_ended_assignment_removes_scope(workflow):
    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    row = await membership(w)
    event = await w["db"].scalar(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "organization_membership.REVIEW_REQUIRED",
            WorkflowEvent.payload["entity_id"].astext == row["id"],
        )
    )
    assert w["users"]["admin"] in [
        u.id for u in await reviewers(w["db"], event, w["settings"])
    ]
    await flows.approve_coordinator(w, org["id"])
    assignment = await w["db"].scalar(
        select(OCA).where(OCA.user_id == w["users"]["applicant"])
    )
    assignment.is_active = False
    assignment.ended_at = now()
    await w["db"].commit()
    await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{row['id']}",
        as_user="applicant",
        expected=404,
    )
    assert w["users"]["applicant"] not in [
        u.id for u in await reviewers(w["db"], event, w["settings"])
    ]


@pytest.mark.parametrize(
    "reason",
    [
        "<p><br></p>",
        "<script>hidden</script>",
        "<p>\u200b</p>",
        "x" * 2001,
        "<b>" * 4001,
    ],
)
async def test_review_reason_validation_is_authoritative(workflow, reason):
    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    row = await membership(w)
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/reject",
        {"version": row["version"], "comment": reason},
        expected=422,
    )
    assert (await membership(w))["status"] == "PENDING"


async def test_admin_policy_applies_to_new_affiliations_and_service_eligibility(
    workflow,
):
    from app.modules.audit.models import AuditOutbox
    from app.modules.volunteers.services.eligibility import calculate

    w = workflow
    initial = await flows.call(w, "GET", "/admin/onboarding-settings")
    fields = {
        key: initial[key]
        for key in [
            "version",
            "review_destination",
            "membership_requires_verification",
            "consent_policy",
            "consent_age_threshold",
        ]
    }
    fields.update(membership_requires_verification=False, consent_policy="NONE")
    await flows.call(
        w,
        "PUT",
        "/admin/onboarding-settings",
        fields,
        as_user="applicant",
        expected=403,
    )
    await flows.call(
        w,
        "PUT",
        "/admin/onboarding-settings",
        {**fields, "consent_age_threshold": 0},
        expected=422,
    )
    await flows.call(
        w,
        "PUT",
        "/admin/onboarding-settings",
        {**fields, "jwt_secret_key": "unexpected"},
        expected=422,
    )
    await flows.call(w, "PUT", "/admin/onboarding-settings", fields)
    org = await flows.organization(w)
    await pending(w, org["id"])
    row = await membership(w)
    assert row["status"] == "ACTIVE"
    audited = await w["db"].scalar(
        select(AuditOutbox.payload).where(
            AuditOutbox.payload["entity_id"].astext == row["id"]
        )
    )
    assert audited["action"] == "APPROVED" and audited["changes"]["automatic"] is True
    # Event registration and other services invoke calculate directly with environment settings.
    result = await calculate(w["db"], w["settings"], w["users"]["volunteer"])
    assert (
        result.consent_required is False
        and result.organization_membership_status == "ACTIVE"
    )
    assert (
        await w["db"].scalar(
            select(WorkflowEvent.id).where(
                WorkflowEvent.topic == "organization_membership.REVIEW_REQUIRED",
                WorkflowEvent.payload["entity_id"].astext == row["id"],
            )
        )
        is None
    )


async def test_reviewer_cannot_accept_their_own_request(workflow):
    w = workflow
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await pending(w, org["id"], "applicant")
    row = await membership(w, "applicant")
    detail = await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{row['id']}",
        as_user="applicant",
    )
    assert detail["can_review"] is False
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/approve",
        {"version": row["version"]},
        as_user="applicant",
        expected=403,
    )
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/approve",
        {},
        expected=422,
    )


async def test_consent_decisions_check_the_document_snapshot(workflow):
    w = workflow
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await pending(w, org["id"])
    consent = await flows.consent(w, org["id"])
    old = consent["updated_at"]
    await flows.call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{consent['id']}/request-revision",
        {"comment": "<p>Correct the guardian name.</p>", "expected_updated_at": old},
        as_user="applicant",
    )
    await flows.call(
        w,
        "PATCH",
        "/me/volunteer-consent",
        {"guardian_name": "Correct guardian name"},
        as_user="volunteer",
    )
    updated = await flows.call(
        w, "POST", "/me/volunteer-consent/resubmit", as_user="volunteer"
    )
    assert updated["updated_at"] != old
    await flows.call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{consent['id']}/verify",
        {"expected_updated_at": old},
        as_user="applicant",
        expected=409,
    )
    verified = await flows.call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{consent['id']}/verify",
        {"expected_updated_at": updated["updated_at"]},
        as_user="applicant",
    )
    assert verified["status"] == "VERIFIED"


async def test_decision_history_and_outbox_roll_back_together(workflow, monkeypatch):
    from app.modules.audit.ingestion import drain_batch
    from app.modules.audit.models import AuditLog, AuditOutbox
    from app.modules.organizations.services import memberships as service

    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    row = await membership(w)

    real_capture = service.capture

    async def fail(db, **fields):
        await real_capture(db, **fields)
        await db.flush()
        raise RuntimeError("Injected outbox failure")

    monkeypatch.setattr(service, "capture", fail)
    with pytest.raises(RuntimeError, match="Injected outbox failure"):
        await flows.call(
            w,
            "POST",
            f"/coordinator/organization-memberships/{row['id']}/approve",
            {"version": row["version"]},
        )
    detail = await flows.call(
        w, "GET", f"/me/organization-memberships/{row['id']}", as_user="volunteer"
    )
    assert detail["status"] == "PENDING" and detail["version"] == row["version"]
    assert [entry["action"] for entry in detail["actions"]] == ["SUBMITTED"]
    db = w["db"]
    staged_actions = await db.scalars(
        select(AuditOutbox.payload["action"].astext).where(
            AuditOutbox.payload["entity_id"].astext == row["id"]
        )
    )
    assert staged_actions.all() == ["SUBMITTED"]
    await db.commit()
    await drain_batch(db)
    actions = await db.scalars(
        select(AuditLog.action).where(AuditLog.entity_id == uuid.UUID(row["id"]))
    )
    assert actions.all() == ["SUBMITTED"]


@pytest.mark.parametrize(
    "membership_access", ["allowed", "no_permission", "out_of_scope"]
)
async def test_consent_membership_context_requires_its_own_permission_and_scope(
    workflow, membership_access
):
    from app.modules.onboarding.services.common import WorkflowActor
    from app.modules.volunteers.services.consents import reviewer_view

    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    member = await membership(w)
    consent = await flows.consent(w, org["id"])
    permissions = {"volunteers.consents.read_all"}
    if membership_access != "no_permission":
        permissions.add("organizations.memberships.read_scoped")
    if membership_access != "out_of_scope":
        permissions.add("organizations.memberships.manage")
    actor = WorkflowActor(
        w["users"]["admin"], frozenset(permissions), frozenset(), True
    )
    result = await reviewer_view(
        w["db"], actor, w["settings"], uuid.UUID(consent["id"])
    )
    expected = uuid.UUID(member["id"]) if membership_access == "allowed" else None
    assert result.related_membership_id == expected


async def test_consent_context_retains_rejected_membership_history(workflow):
    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    member = await membership(w)
    consent = await flows.consent(w, org["id"])
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{member['id']}/reject",
        {"version": member["version"], "comment": "Incorrect affiliation."},
    )
    detail = await flows.call(w, "GET", f"/admin/volunteer-consents/{consent['id']}")
    assert detail["related_membership_id"] == member["id"]
    # A new current request for the same affiliation takes precedence over history.
    await flows.call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": org["id"], "is_primary": True},
        as_user="volunteer",
        expected=201,
    )
    current = await membership(w)
    detail = await flows.call(w, "GET", f"/admin/volunteer-consents/{consent['id']}")
    assert current["id"] != member["id"]
    assert detail["related_membership_id"] == current["id"]


async def test_consent_context_never_selects_another_users_or_organizations_membership(
    workflow,
):
    from app.modules.volunteers.models import VolunteerConsent

    w = workflow
    org = await flows.organization(w)
    other = await flows.organization(w, "Other consent organization")
    await pending(w, org["id"])
    await pending(w, other["id"], "other_volunteer")
    consent = await flows.consent(w, org["id"])
    stored = await w["db"].get(VolunteerConsent, uuid.UUID(consent["id"]))
    stored.organization_id = uuid.UUID(other["id"])
    await w["db"].commit()
    detail = await flows.call(w, "GET", f"/admin/volunteer-consents/{consent['id']}")
    assert detail["related_membership_id"] is None
    stored.organization_id = None
    await w["db"].commit()
    detail = await flows.call(w, "GET", f"/admin/volunteer-consents/{consent['id']}")
    assert detail["related_membership_id"] is None


async def test_consent_preview_is_inline_scoped_and_download_stays_attachment(
    workflow, monkeypatch
):
    from unittest.mock import AsyncMock
    from urllib.parse import parse_qs, urlsplit

    from app.integrations.object_storage.s3 import S3ObjectStorageBackend
    from tests.support.storage import config

    w = workflow
    org = await flows.organization(w)
    await flows.approve_coordinator(w, org["id"])
    await pending(w, org["id"])
    consent = await flows.consent(w, org["id"])
    # Keep object I/O isolated, but use the production adapter and real SDK signer.
    # A permissive storage fake previously hid its rejection of application/pdf.
    presigner = S3ObjectStorageBackend(
        config(
            storage_enabled=True,
            s3_internal_endpoint_url="http://internal.test:9000",
            s3_public_endpoint_url="https://storage.test",
            s3_private_bucket="vmis-private",
            s3_access_key_id="application-test-key",
            s3_secret_access_key="application-test-secret",
        )
    )
    spy = AsyncMock(wraps=presigner.generate_presigned_get_url)
    monkeypatch.setattr(w["storage"], "generate_presigned_get_url", spy)
    path = f"/coordinator/volunteer-consents/{consent['id']}/document-url"
    try:
        for route in [path, path.replace("/coordinator/", "/admin/")]:
            preview = await flows.call(
                w, "GET", route + "?preview=true", as_user="applicant"
            )
            signed = parse_qs(urlsplit(preview["download_url"]).query)
            assert signed["response-content-type"] == ["application/pdf"]
            assert signed["response-content-disposition"][0].startswith("inline;")
            assert signed["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]
        assert spy.call_args.kwargs["response_content_type"] == "application/pdf"
        download = await flows.call(w, "GET", path, as_user="applicant")
        signed = parse_qs(urlsplit(download["download_url"]).query)
        assert signed["response-content-type"] == ["application/octet-stream"]
        assert signed["response-content-disposition"][0].startswith("attachment;")
        spy.reset_mock()
        await flows.call(
            w, "GET", path + "?preview=true", as_user="other_applicant", expected=403
        )
        spy.assert_not_called()
    finally:
        await presigner.close()


@pytest.mark.parametrize(
    "mime,purpose",
    [
        ("text/html", "GUARDIAN_CONSENT"),
        ("image/svg+xml", "GUARDIAN_CONSENT"),
        ("application/pdf", "ORGANIZATION_DOCUMENT"),
    ],
)
async def test_consent_preview_refuses_active_content_and_other_file_purposes(
    workflow, mime, purpose
):
    from app.modules.files.models import File

    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    consent = await flows.consent(w, org["id"])
    file = await w["db"].get(File, uuid.UUID(consent["document_file_id"]))
    file.detected_mime_type = mime
    file.purpose = purpose
    await w["db"].commit()
    await flows.call(
        w,
        "GET",
        f"/admin/volunteer-consents/{consent['id']}/document-url?preview=true",
        expected=422,
    )


async def test_review_queues_are_newest_first_across_pages(workflow):
    from datetime import timedelta

    from app.modules.organizations.models import OrganizationMembership
    from app.modules.volunteers.models import VolunteerConsent

    w = workflow
    org = await flows.organization(w)
    await pending(w, org["id"])
    first = await membership(w)
    first_consent = await flows.consent(w, org["id"])
    await pending(w, org["id"], "other_volunteer")
    second = await membership(w, "other_volunteer")
    second_consent = await flows.consent(w, org["id"], as_user="other_volunteer")
    old = await w["db"].get(OrganizationMembership, uuid.UUID(first["id"]))
    old.created_at = now() - timedelta(days=1)
    old_consent = await w["db"].get(VolunteerConsent, uuid.UUID(first_consent["id"]))
    old_consent.submitted_at = now() - timedelta(days=1)
    await w["db"].commit()
    for path, expected in [
        ("/coordinator/organization-memberships", [second["id"], first["id"]]),
        ("/admin/volunteer-consents", [second_consent["id"], first_consent["id"]]),
    ]:
        pages = [
            await flows.call(w, "GET", f"{path}?page={page}&page_size=1")
            for page in (1, 2)
        ]
        assert [items[0]["id"] for items in pages] == expected


async def test_dzongkhag_membership_review_uses_live_area_scope(workflow):
    w = workflow
    assigned = await flows.organization(w)
    outside = await flows.organization(w, "Unlocated institution")
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{outside['id']}",
        {"location_id": None, "country_id": None},
    )
    await flows.approve_coordinator(w, area=True)
    await pending(w, assigned["id"])
    inside = await membership(w)
    await pending(w, outside["id"], user="other_volunteer")
    other = await membership(w, user="other_volunteer")
    detail = await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{inside['id']}",
        as_user="applicant",
    )
    assert detail["can_review"]
    await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{other['id']}",
        as_user="applicant",
        expected=404,
    )
    from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment

    assignment = await w["db"].scalar(
        select(AdministrativeAreaCoordinatorAssignment).where(
            AdministrativeAreaCoordinatorAssignment.user_id == w["users"]["applicant"]
        )
    )
    await flows.call(
        w,
        "POST",
        f"/admin/administrative-area-coordinator-assignments/{assignment.id}/deactivate",
    )
    await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{inside['id']}",
        as_user="applicant",
        expected=403,
    )


@pytest.mark.parametrize("area", [False, True])
async def test_coordinator_manages_only_assigned_organization_and_members(
    workflow, area
):
    w = workflow
    inside = await flows.organization(w)
    outside = await flows.organization(w, "Outside coordinator area")
    if area:
        from app.modules.locations.models import Location, LocationType

        root = await w["db"].get(Location, uuid.UUID(w["area"]))
        gewog_type = await w["db"].scalar(
            select(LocationType).where(
                LocationType.country_id == root.country_id, LocationType.code == "GEWOG"
            )
        )
        child = Location(
            country_id=root.country_id,
            location_type_id=gewog_type.id,
            parent_id=root.id,
            name="Synthetic Gewog",
        )
        w["db"].add(child)
        await w["db"].commit()
        await flows.call(
            w,
            "PATCH",
            f"/admin/organizations/{inside['id']}",
            {"location_id": str(child.id)},
        )
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{outside['id']}",
        {"location_id": None, "country_id": None},
    )
    await flows.approve_coordinator(w, inside["id"] if not area else None, area=area)
    rows = await flows.call(w, "GET", "/admin/organizations", as_user="applicant")
    assert inside["id"] in {row["id"] for row in rows}
    assert outside["id"] not in {row["id"] for row in rows}
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{inside['id']}",
        {"email": "team@example.com"},
        as_user="applicant",
    )
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{outside['id']}",
        {"email": "team@example.com"},
        as_user="applicant",
        expected=404,
    )
    if area:
        await flows.call(
            w,
            "PATCH",
            f"/admin/organizations/{inside['id']}",
            {"location_id": None, "country_id": None},
            as_user="applicant",
            expected=403,
        )
    outsider = await flows.member(w, outside["id"], as_user="other_volunteer")
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{outsider['id']}/remove",
        {"version": 2, "comment": "Outside scope"},
        as_user="applicant",
        expected=404,
    )
    member = await flows.member(w, inside["id"])
    w["settings"].onboarding_review_destination = "ADMIN"
    detail = await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{member['id']}",
        as_user="applicant",
    )
    assert detail["can_remove"]
    await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{member['id']}/remove",
        {"version": detail["version"] - 1, "comment": "No longer a member"},
        as_user="applicant",
        expected=409,
    )
    removed = await flows.call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{member['id']}/remove",
        {"version": detail["version"], "comment": "No longer a member"},
        as_user="applicant",
    )
    assert removed["status"] == "REMOVED"
    history = await flows.call(
        w,
        "GET",
        f"/coordinator/organization-memberships/{member['id']}",
        as_user="applicant",
    )
    assert history["status"] == "REMOVED"
    model = (
        __import__(
            "app.modules.coordinators.models",
            fromlist=["AdministrativeAreaCoordinatorAssignment"],
        ).AdministrativeAreaCoordinatorAssignment
        if area
        else OCA
    )
    assignment = await w["db"].scalar(
        select(model).where(
            model.user_id == w["users"]["applicant"], model.is_active.is_(True)
        )
    )
    prefix = "administrative-area" if area else "organization"
    await flows.call(
        w, "POST", f"/admin/{prefix}-coordinator-assignments/{assignment.id}/deactivate"
    )
    await flows.call(
        w,
        "GET",
        f"/admin/organizations/{inside['id']}",
        as_user="applicant",
        expected=403,
    )
