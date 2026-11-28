"""Incomplete setup is private; only final submission changes programme records."""

import copy
import uuid

import pytest
from sqlalchemy import func, select

from app.modules.files.models import File
from app.modules.locations.models import Location
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import (
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.portfolios.models import ProfileSetupDraft
from app.modules.roles.models import UserRole
from app.modules.users.models import UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark
BASE = "/me/portfolio/draft"


def payload(workflow, organization_id=""):
    return {
        "version": 0,
        "step": "personal",
        "data": {
            "personal": {
                "firstName": "Draft",
                "lastName": "Owner",
                "nationalityCountryId": workflow["country"],
                "cidStatus": "NO_CID",
                "dateOfBirth": "2000-01-01",
                "gender": "Other",
                "phone": "+97517123456",
            },
            "organization": {
                "mode": "existing",
                "organizationId": organization_id,
                "organizationName": "Selected organization",
            },
        },
    }


@pytest.mark.parametrize("mode", ["independent", "existing"])
async def test_finish_without_organization_preserves_participation_policy(
    workflow, mode
):
    w = workflow
    w["settings"].onboarding_allow_independent_volunteers = False
    w["settings"].onboarding_consent_policy = "NONE"
    body = payload(w)
    body["data"]["organization"] = {"mode": mode, "organizationId": ""}
    draft = await flows.call(w, "PUT", BASE, body, as_user="volunteer")
    result = await flows.call(
        w, "POST", BASE + "/finish", {"version": draft["version"]}, as_user="volunteer"
    )
    assert result["organization_setup"]["complete"] is True
    assert result["organization_setup"]["required"] is False
    assert result["membership"] is None
    assert (
        "ORGANIZATION_MEMBERSHIP_NOT_ACTIVE"
        in result["eligibility"]["blocking_reasons"]
    )
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(OrganizationMembership)
            .where(OrganizationMembership.user_id == w["users"]["volunteer"])
        )
        == 0
    )


async def test_finish_preserves_existing_secondary_affiliation(workflow):
    w = workflow
    organization = await flows.organization(w, "Existing secondary affiliation")
    membership = OrganizationMembership(
        user_id=w["users"]["applicant"],
        organization_id=uuid.UUID(organization["id"]),
        status="ACTIVE",
        is_primary=False,
    )
    w["db"].add(membership)
    await w["db"].commit()
    view = await flows.call(w, "GET", "/me/portfolio", as_user="applicant")
    assert view["membership"]["organization_id"] == organization["id"]
    draft = await flows.call(
        w, "PUT", BASE, payload(w, organization["id"]), as_user="applicant"
    )
    await flows.call(
        w, "POST", BASE + "/finish", {"version": draft["version"]}, as_user="applicant"
    )
    await w["db"].refresh(membership)
    assert membership.is_primary is False
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(OrganizationMembership)
            .where(OrganizationMembership.user_id == w["users"]["applicant"])
        )
        == 1
    )


async def test_incomplete_draft_resumes_privately_without_changing_the_profile_or_notifying(
    workflow,
):
    w = workflow
    owner = w["users"]["applicant"]
    before = (
        await w["db"].execute(
            select(UserProfile.first_name, UserProfile.phone).where(
                UserProfile.user_id == owner
            )
        )
    ).one()
    events = await w["db"].scalar(select(func.count()).select_from(WorkflowEvent))
    body = payload(w)
    body["data"]["personal"] = {"firstName": "In progress", "phone": "12"}
    body["data"]["organization"] = {
        "mode": "request",
        "organizationName": "Unfinished school",
    }
    saved = await flows.call(w, "PUT", BASE, body, as_user="applicant")
    assert saved["version"] == 1
    assert saved["data"]["personal"]["phone"] == "12"
    assert saved["data"]["personal"]["dateOfBirth"] == ""
    assert (await flows.call(w, "GET", BASE, as_user="applicant"))["data"] == saved[
        "data"
    ]
    assert await flows.call(w, "GET", BASE, as_user="other_volunteer") is None
    assert (
        await w["db"].execute(
            select(UserProfile.first_name, UserProfile.phone).where(
                UserProfile.user_id == owner
            )
        )
    ).one() == before
    assert (
        await w["db"].scalar(select(func.count()).select_from(WorkflowEvent)) == events
    )
    assert (
        await w["db"].scalar(
            select(func.count()).select_from(OrganizationRegistrationRequest)
        )
        == 0
    )
    assert (
        await w["db"].scalar(select(func.count()).select_from(OrganizationMembership))
        == 0
    )


async def test_draft_versions_prevent_overwrite_and_ambiguous_save_retries_are_safe(
    workflow,
):
    w = workflow
    body = payload(w)
    first = await flows.call(w, "PUT", BASE, body, as_user="applicant")
    repeated = await flows.call(w, "PUT", BASE, body, as_user="applicant")
    assert repeated["version"] == first["version"] == 1
    stale = copy.deepcopy(body)
    stale["data"]["personal"]["firstName"] = "Stale edit"
    await flows.call(w, "PUT", BASE, stale, as_user="applicant", expected=409)
    current = {**body, "version": 1, "step": "organization"}
    second = await flows.call(w, "PUT", BASE, current, as_user="applicant")
    assert second["version"] == 2 and second["step"] == "organization"
    assert (
        await w["db"].scalar(select(func.count()).select_from(ProfileSetupDraft)) == 1
    )
    await flows.call(
        w, "DELETE", BASE, {"version": 1}, as_user="applicant", expected=409
    )
    response = await w["client"].request(
        "DELETE",
        "/api/v1" + BASE,
        json={"version": 2},
        headers=w["headers"]["applicant"],
    )
    assert response.status_code == 204
    assert await flows.call(w, "GET", BASE, as_user="applicant") is None


async def test_draft_rejects_credentials_privilege_fields_and_foreign_request_references(
    workflow,
):
    w = workflow
    for key in ("password", "email", "username", "roles", "user_id", "status"):
        body = payload(w)
        body["data"]["personal"][key] = "never stored"
        await flows.call(w, "PUT", BASE, body, as_user="applicant", expected=422)
    body = payload(w)
    body["user_id"] = str(w["users"]["admin"])
    await flows.call(w, "PUT", BASE, body, as_user="applicant", expected=422)
    body = payload(w)
    body["data"]["personal"]["phoneCountry"] = "ZZ"
    await flows.call(w, "PUT", BASE, body, as_user="applicant", expected=422)
    await flows.call(
        w,
        "PUT",
        BASE,
        {**payload(w), "organization_request_id": str(uuid.uuid4())},
        as_user="applicant",
        expected=404,
    )
    await flows.call(w, "GET", BASE, as_user="anonymous", expected=401)
    assert await flows.call(w, "GET", BASE, as_user="applicant") is None


@pytest.mark.parametrize("owner", ["applicant", "volunteer"])
async def test_finishing_draft_commits_core_details_and_affiliation_and_consumes_draft(
    workflow, owner
):
    w = workflow
    organization = await flows.organization(w, "Draft completion organization")
    before_roles = list(
        await w["db"].scalars(
            select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
        )
    )
    draft = await flows.call(
        w, "PUT", BASE, payload(w, organization["id"]), as_user=owner
    )
    saved = await flows.call(
        w, "POST", BASE + "/finish", {"version": draft["version"]}, as_user=owner
    )
    assert saved["account"]["first_name"] == "Draft"
    assert saved["membership"]["organization_id"] == organization["id"]
    assert saved["membership"]["status"] == "PENDING"
    assert saved["participation"] is None
    assert await flows.call(w, "GET", BASE, as_user=owner) is None
    await flows.call(
        w, "POST", BASE + "/finish", {"version": draft["version"]}, as_user=owner
    )
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(OrganizationMembership)
            .where(OrganizationMembership.user_id == w["users"][owner])
        )
        == 1
    )
    assert (
        list(
            await w["db"].scalars(
                select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
            )
        )
        == before_roles
    )


async def test_final_validation_or_missing_organization_rolls_back_every_canonical_change(
    workflow,
):
    w = workflow
    owner = w["users"]["applicant"]
    original = (
        await w["db"].execute(
            select(UserProfile.first_name, UserProfile.phone).where(
                UserProfile.user_id == owner
            )
        )
    ).one()
    draft = await flows.call(
        w, "PUT", BASE, payload(w, str(uuid.uuid4())), as_user="applicant"
    )
    events = await w["db"].scalar(select(func.count()).select_from(WorkflowEvent))
    await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": draft["version"]},
        as_user="applicant",
        expected=404,
    )
    assert (
        await w["db"].execute(
            select(UserProfile.first_name, UserProfile.phone).where(
                UserProfile.user_id == owner
            )
        )
    ).one() == original
    assert (
        await w["db"].scalar(select(func.count()).select_from(WorkflowEvent)) == events
    )
    retained = await flows.call(w, "GET", BASE, as_user="applicant")
    assert retained["version"] == 1
    invalid = payload(w)
    invalid["version"] = 1
    invalid["data"]["personal"]["phone"] = "12"
    await flows.call(w, "PUT", BASE, invalid, as_user="applicant")
    await flows.call(
        w, "POST", BASE + "/finish", {"version": 2}, as_user="applicant", expected=422
    )
    assert (await flows.call(w, "GET", BASE, as_user="applicant"))["data"]["personal"][
        "phone"
    ] == "12"


async def test_saved_documents_are_owned_and_ready_and_retained_with_submitted_proposals(
    workflow,
):
    w = workflow
    own_file = await flows.ready_document(
        w, "applicant", "ORGANIZATION_REGISTRATION_CERTIFICATE"
    )
    foreign = await flows.ready_document(
        w, "other_volunteer", "ORGANIZATION_REGISTRATION_CERTIFICATE"
    )
    body = payload(w)
    body["supporting_file_id"] = foreign
    await flows.call(w, "PUT", BASE, body, as_user="applicant", expected=404)
    body["supporting_file_id"] = own_file
    body["data"]["organization"] = {
        "mode": "request",
        "organizationName": "Saved draft school",
        "registrationStatus": "REGISTERED",
        "organizationType": w["type"],
        "requestLocation": {
            "country": str(
                await w["db"].scalar(
                    select(Location.country_id).where(
                        Location.id == uuid.UUID(w["area"])
                    )
                )
            ),
            "countryCode": "BT",
            "dzongkhag": w["area"],
        },
    }
    draft = await flows.call(w, "PUT", BASE, body, as_user="applicant")
    assert draft["supporting_file_name"] == "test.pdf"
    file = await w["db"].get(File, uuid.UUID(own_file), populate_existing=True)
    assert not file.is_temporary and file.expires_at is None
    saved = await flows.call(
        w, "POST", BASE + "/finish", {"version": draft["version"]}, as_user="applicant"
    )
    assert saved["organization_setup"]["pending_request_id"]
    request = await w["db"].get(
        OrganizationRegistrationRequest,
        uuid.UUID(saved["organization_setup"]["pending_request_id"]),
    )
    assert str(request.registration_certificate_file_id) == own_file
    assert (
        str(request.country_id)
        == body["data"]["organization"]["requestLocation"]["country"]
    )
    assert str(request.location_id) == w["area"]
    await flows.call(
        w, "POST", BASE + "/finish", {"version": draft["version"]}, as_user="applicant"
    )
    assert (
        await w["db"].scalar(
            select(func.count()).select_from(OrganizationRegistrationRequest)
        )
        == 1
    )


async def test_profile_organization_draft_rejects_removed_geography(workflow):
    for key in ("country", "countryCode", "dzongkhag", "gewog", "chiwog"):
        body = payload(workflow)
        body["data"]["organization"][key] = "legacy filter"
        await flows.call(workflow, "PUT", BASE, body, as_user="applicant", expected=422)
    body = payload(workflow)
    body["data"]["personal"]["country"] = ""  # Personal address remains supported.
    saved = await flows.call(workflow, "PUT", BASE, body, as_user="applicant")
    assert "country" in saved["data"]["personal"]
    assert not {"country", "countryCode", "dzongkhag", "gewog", "chiwog"}.intersection(
        saved["data"]["organization"]
    )
    body["version"] = saved["version"]
    body["data"]["organization"]["requestLocation"] = {"country": "in progress"}
    await flows.call(workflow, "PUT", BASE, body, as_user="applicant", expected=422)
    body["data"]["organization"]["mode"] = "request"
    saved = await flows.call(workflow, "PUT", BASE, body, as_user="applicant")
    assert saved["data"]["organization"]["requestLocation"]["country"] == "in progress"


async def test_request_finish_requires_organization_location_and_uses_the_real_country(
    workflow,
):
    w = workflow
    body = payload(w)
    body["data"]["organization"] = {
        "registrationStatus": "NOT_REGISTERED",
        "mode": "request",
        "organizationName": "Location required school",
        "organizationType": w["type"],
    }
    await flows.call(w, "PUT", BASE, body, as_user="applicant")
    await flows.call(
        w, "POST", BASE + "/finish", {"version": 1}, as_user="applicant", expected=422
    )
    country = await w["db"].scalar(
        select(Location.country_id).where(Location.id == uuid.UUID(w["area"]))
    )
    body["version"] = 1
    body["data"]["organization"]["requestLocation"] = {
        "country": str(country),
        "countryCode": "IN",
    }
    await flows.call(w, "PUT", BASE, body, as_user="applicant")
    # Forged client countryCode cannot bypass Bhutan's required district.
    await flows.call(
        w, "POST", BASE + "/finish", {"version": 2}, as_user="applicant", expected=422
    )
    assert (await flows.call(w, "GET", BASE, as_user="applicant"))["version"] == 2


@pytest.mark.parametrize("section", ["personal", "organization"])
async def test_finish_errors_identify_section_and_retain_the_correctable_draft(
    workflow, section
):
    w = workflow
    body = payload(w)
    if section == "personal":
        body["data"]["personal"]["phone"] = "12"
    else:
        country = str(
            await w["db"].scalar(
                select(Location.country_id).where(Location.id == uuid.UUID(w["area"]))
            )
        )
        body["data"]["organization"] = {
            "mode": "request",
            "organizationName": "Validation institution",
            "organizationType": w["type"],
            "registrationStatus": "NOT_REGISTERED",
            "organizationPhone": "12",
            "requestLocation": {
                "country": country,
                "countryCode": "BT",
                "dzongkhag": w["area"],
            },
        }
    draft = await flows.call(w, "PUT", BASE, body, as_user="applicant")
    error = await flows.call(
        w,
        "POST",
        BASE + "/finish",
        {"version": draft["version"]},
        as_user="applicant",
        expected=422,
    )
    assert ["body", section, "phone"] in [issue["loc"] for issue in error["detail"]]
    assert all("input" not in issue and "ctx" not in issue for issue in error["detail"])
    retained = await flows.call(w, "GET", BASE, as_user="applicant")
    assert retained["version"] == draft["version"]
    assert (
        retained["data"][section][
            "phone" if section == "personal" else "organizationPhone"
        ]
        == "12"
    )
