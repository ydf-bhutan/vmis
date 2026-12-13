"""Consent stays private in drafts and joins final profile submission atomically."""

import uuid

from sqlalchemy import func, select

from app.modules.files.models import File
from app.modules.locations.models import Location
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import OrganizationMembership
from app.modules.users.models import UserProfile
from app.modules.volunteers.models import VolunteerConsent
from tests.integration.onboarding.test_profile_setup_drafts import BASE, payload
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


def guardian(current=None):
    return {
        "guardianName": "Sonam Dorji",
        "guardianRelationship": "Parent",
        "guardianPhone": "+97517123456",
        "guardianPhoneCountry": "BT",
        "guardianEmail": "sonam@example.com",
        "currentConsentId": current["id"] if current else None,
        "currentConsentUpdatedAt": current["updated_at"] if current else None,
    }


async def prepared(w):
    org = await flows.organization(w)
    body = payload(w, org["id"])
    body["step"] = "consent"
    body["data"]["consent"] = guardian()
    return org, body


async def test_saved_consent_is_owned_private_and_resumes_without_submission(workflow):
    w = workflow
    _org, body = await prepared(w)
    foreign = await flows.ready_document(w, "other_volunteer")
    body["consent_file_id"] = foreign
    await flows.call(w, "PUT", BASE, body, as_user="volunteer", expected=404)
    wrong = await flows.ready_document(w, "volunteer", "ORGANIZATION_DOCUMENT")
    body["consent_file_id"] = wrong
    await flows.call(w, "PUT", BASE, body, as_user="volunteer", expected=422)
    own = await flows.ready_document(w)
    body["consent_file_id"] = own
    body["data"]["consent"]["guardianPhone"] = "12"
    count = await w["db"].scalar(select(func.count()).select_from(WorkflowEvent))
    saved = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    assert saved["step"] == "consent" and saved["consent_file_name"] == "test.pdf"
    assert saved["data"]["consent"]["guardianPhone"] == "12"
    assert (await flows.call(w, "GET", BASE, as_user="volunteer"))[
        "consent_file_id"
    ] == own
    assert await flows.call(w, "GET", BASE, as_user="other_volunteer") is None
    retained = await w["db"].get(File, uuid.UUID(own), populate_existing=True)
    assert retained.is_temporary is False and retained.expires_at is None
    assert await w["db"].scalar(select(func.count()).select_from(VolunteerConsent)) == 0
    assert (
        await w["db"].scalar(select(func.count()).select_from(OrganizationMembership))
        == 0
    )
    assert (
        await w["db"].scalar(select(func.count()).select_from(WorkflowEvent)) == count
    )


async def test_finish_submits_consent_with_membership_once(workflow):
    w = workflow
    org, body = await prepared(w)
    document = await flows.ready_document(w)
    body["consent_file_id"] = document
    saved = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    result = await flows.call(
        w, "POST", BASE + "/finish", {"version": saved["version"]}, as_user="volunteer"
    )
    assert result["eligibility"]["consent_status"] == "PENDING"
    current = await flows.call(w, "GET", "/me/volunteer-consent", as_user="volunteer")
    assert (
        current["organization_id"] == org["id"]
        and current["document_file_id"] == document
    )
    assert current["guardian_name"] == "Sonam Dorji"
    assert [a["action"] for a in current["actions"]] == ["SUBMITTED"]
    await flows.call(
        w, "POST", BASE + "/finish", {"version": saved["version"]}, as_user="volunteer"
    )
    assert await w["db"].scalar(select(func.count()).select_from(VolunteerConsent)) == 1
    assert await flows.call(w, "GET", BASE, as_user="volunteer") is None


async def test_invalid_consent_rolls_back_profile_membership_and_notifications(
    workflow,
):
    w = workflow
    _org, body = await prepared(w)
    original = await w["db"].scalar(
        select(UserProfile.first_name).where(
            UserProfile.user_id == w["users"]["volunteer"]
        )
    )
    body["consent_file_id"] = await flows.ready_document(w)
    body["data"]["consent"]["guardianPhone"] = "12"
    saved = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    count = await w["db"].scalar(select(func.count()).select_from(WorkflowEvent))
    await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": saved["version"]},
        as_user="volunteer",
        expected=422,
    )
    assert (
        await w["db"].scalar(
            select(UserProfile.first_name).where(
                UserProfile.user_id == w["users"]["volunteer"]
            )
        )
        == original
    )
    assert (
        await w["db"].scalar(select(func.count()).select_from(OrganizationMembership))
        == 0
    )
    assert await w["db"].scalar(select(func.count()).select_from(VolunteerConsent)) == 0
    assert (
        await w["db"].scalar(select(func.count()).select_from(WorkflowEvent)) == count
    )
    assert (await flows.call(w, "GET", BASE, as_user="volunteer"))[
        "consent_file_id"
    ] == body["consent_file_id"]


async def test_revision_reuses_evidence_and_rejects_a_stale_consent_snapshot(workflow):
    w = workflow
    org, body = await prepared(w)
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": org["id"]},
        as_user="volunteer",
    )
    current = await flows.consent(w, org["id"])
    current = await flows.call(
        w,
        "POST",
        f"/admin/volunteer-consents/{current['id']}/request-revision",
        {"comment": "Correct the guardian name."},
    )
    body["data"]["consent"] = guardian(current)
    saved = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    await flows.call(
        w,
        "PATCH",
        "/me/volunteer-consent",
        {"guardian_name": "Changed elsewhere"},
        as_user="volunteer",
    )
    await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": saved["version"]},
        as_user="volunteer",
        expected=409,
    )
    latest = await flows.call(w, "GET", "/me/volunteer-consent", as_user="volunteer")
    body["data"]["consent"] = guardian(latest)
    body["version"] = saved["version"]
    updated = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": updated["version"]},
        as_user="volunteer",
    )
    result = await flows.call(w, "GET", "/me/volunteer-consent", as_user="volunteer")
    assert result["id"] == current["id"] and result["status"] == "PENDING"
    assert result["document_file_id"] == current["document_file_id"]
    assert result["actions"][-1]["action"] == "RESUBMITTED"


async def test_nonrequired_consent_does_not_block_finish(workflow):
    w = workflow
    from app.modules.onboarding.models.review_policy import ReviewPolicy

    w["db"].add(
        ReviewPolicy(
            id=1,
            version=1,
            review_destination="ADMIN",
            membership_requires_verification=True,
            consent_policy="NONE",
            consent_age_threshold=18,
        )
    )
    await w["db"].commit()
    _org, body = await prepared(w)
    body["data"]["consent"] = {}
    saved = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    result = await flows.call(
        w, "POST", BASE + "/finish", {"version": saved["version"]}, as_user="volunteer"
    )
    assert result["eligibility"]["consent_required"] is False
    assert await w["db"].scalar(select(func.count()).select_from(VolunteerConsent)) == 0


async def test_join_volunteer_submits_for_review_only_after_valid_final_submission(
    workflow,
):
    w = workflow
    _org, body = await prepared(w)
    area = await w["db"].get(Location, uuid.UUID(w["area"]))
    body["data"]["personal"].update(
        nationalityCountryId=str(area.country_id), cidStatus="NO_CID"
    )
    body["join_volunteer"] = True
    owner = "applicant"
    saved = await flows.call(w, "PUT", BASE, body, as_user=owner)
    status = await flows.call(w, "GET", "/me/onboarding-status", as_user=owner)
    assert not status["volunteer"]["volunteer_role"]
    assert status["volunteer"]["application_status"] is None
    await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": saved["version"], "join_volunteer": True},
        as_user=owner,
        expected=422,
    )
    status = await flows.call(w, "GET", "/me/onboarding-status", as_user=owner)
    assert not status["volunteer"]["volunteer_role"]
    assert status["volunteer"]["application_status"] is None
    body["version"] = saved["version"]
    body["consent_file_id"] = await flows.ready_document(w, owner)
    saved = await flows.call(w, "PUT", BASE, body, as_user=owner)
    result = await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": saved["version"], "join_volunteer": True},
        as_user=owner,
    )
    assert not result["eligibility"]["volunteer_role"]
    assert result["eligibility"]["application_status"] == "PENDING"
    assert {role["code"] for role in result["roles"]} == {"USER"}
    assert result["eligibility"]["consent_status"] == "PENDING"
    assert not result["eligibility"]["eligible_for_participation"]
    repeated = await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": saved["version"], "join_volunteer": True},
        as_user=owner,
    )
    assert repeated["eligibility"]["application_status"] == "PENDING"
    assert len(await flows.call(w, "GET", "/admin/volunteer-applications")) == 1
