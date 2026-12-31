import uuid

import pytest
from sqlalchemy import func, select

from app.modules.emails.services.reviewers import reviewers
from app.modules.onboarding.models import WorkflowEvent
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_volunteer_application_requires_review_and_grants_one_role(workflow):
    w = workflow
    applicant = w["users"]["applicant"]
    profile = await w["db"].get(UserProfile, applicant)
    profile.nationality_country_id = (
        await w["db"].get(UserProfile, w["users"]["volunteer"])
    ).nationality_country_id
    profile.cid_status = "NO_CID"
    await w["db"].commit()
    count = await w["db"].scalar(select(func.count()).select_from(User))
    queue = "/admin/volunteer-applications"
    await flows.call(w, "GET", queue, as_user="applicant", expected=403)
    for attempt in range(2):
        result = await flows.call(
            w, "POST", "/me/volunteer-registration", as_user="applicant"
        )
        assert result["application_status"] == "PENDING"
        assert result["volunteer_role"] is False
        pending = await flows.call(w, "GET", queue)
        assert len(pending) == 1
        path = f"{queue}/{pending[0]['id']}"
        detail = await flows.call(w, "GET", path)
        assert detail["account_role"] == "USER"
        decision = {"expected_profile_updated_at": detail["profile_updated_at"]}
        if attempt == 0:
            await flows.call(
                w,
                "POST",
                path + "/decision",
                {**decision, "status": "REJECTED"},
                expected=422,
            )
            rejected = await flows.call(
                w,
                "POST",
                path + "/decision",
                {
                    **decision,
                    "status": "REJECTED",
                    "comment": "Update the personal details.",
                },
            )
            assert rejected["account_role"] == "USER"
            owner = await flows.call(
                w, "GET", "/me/volunteer-eligibility", as_user="applicant"
            )
            assert owner["application_status"] == "REJECTED"
            assert owner["application_review_comment"] == "Update the personal details."
        else:
            await flows.call(
                w, "POST", "/me/volunteer-registration", as_user="applicant"
            )
            assert await flows.call(w, "GET", queue) == pending
            review_event = await w["db"].scalar(
                select(WorkflowEvent).where(
                    WorkflowEvent.topic == "volunteer_application.REVIEW_REQUIRED",
                    WorkflowEvent.payload["entity_id"].as_string() == pending[0]["id"],
                )
            )
            recipients = await reviewers(w["db"], review_event, w["settings"])
            assert w["users"]["admin"] in {user.id for user in recipients}
            assert applicant not in {user.id for user in recipients}
            await flows.call(
                w,
                "POST",
                path + "/decision",
                {**decision, "status": "APPROVED"},
                as_user="other_applicant",
                expected=403,
            )
            await flows.call(
                w,
                "POST",
                path + "/decision",
                {"expected_profile_updated_at": None, "status": "APPROVED"},
                expected=409,
            )
            for _ in range(2):
                approved = await flows.call(
                    w,
                    "POST",
                    path + "/decision",
                    {**decision, "status": "APPROVED"},
                )
                assert approved["status"] == "APPROVED"
                assert approved["account_role"] == "VOLUNTEER"
    assert await flows.call(w, "GET", queue) == []
    assert await w["db"].scalar(select(func.count()).select_from(User)) == count
    codes = set(
        await w["db"].scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == applicant)
        )
    )
    assert codes == {"VOLUNTEER"}
    identity = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    assert "registrations.create" in identity["permissions"]
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    organization = await flows.organization(w)
    appointment = await flows.call(
        w,
        "POST",
        f"/admin/organizations/{organization['id']}/coordinators/{applicant}/assign",
        {},
    )
    coordinator = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    assert coordinator["role_codes"] == ["CLUSTER_COORDINATOR"]
    assert "registrations.create" in coordinator["permissions"]
    await flows.call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{appointment['id']}/deactivate",
    )
    restored = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    assert restored["role_codes"] == ["VOLUNTEER"]
    volunteer_role = next(
        role
        for role in await flows.call(w, "GET", "/roles")
        if role["code"] == "VOLUNTEER"
    )
    await flows.call(
        w, "PUT", f"/roles/{volunteer_role['id']}/permissions", {"permission_ids": []}
    )
    identity = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    assert "registrations.create" not in identity["permissions"]


async def test_inactive_account_cannot_enroll_as_volunteer(workflow):
    w = workflow
    user = await w["db"].get(User, w["users"]["applicant"])
    user.status = UserStatus.DEACTIVATED
    await w["db"].commit()
    await flows.call(
        w, "POST", "/me/volunteer-registration", as_user="applicant", expected=401
    )
    assert user.volunteer_enrolled_at is None


async def test_profile_registration_fields_are_saved_and_status_is_protected(workflow):
    w = workflow
    profile = await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {
            "marital_status": "Single",
            "address_text": "QA address",
        },
        as_user="volunteer",
    )
    assert profile["marital_status"] == "Single"
    assert profile["address_text"] == "QA address"
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"status": "ACTIVE"},
        as_user="volunteer",
        expected=422,
    )


@pytest.mark.parametrize(
    ("area", "reject"), [(False, False), (True, False), (True, True)]
)
async def test_psea_document_is_owned_promoted_and_privately_downloadable(
    workflow, area, reject
):
    w = workflow
    own = await flows.ready_document(w, "applicant", "COORDINATOR_DOCUMENT")
    foreign = await flows.ready_document(w, "other_applicant", "COORDINATOR_DOCUMENT")
    payload = {
        "application_type": "ADMINISTRATIVE_AREA" if area else "ORGANIZATION",
        "reason": "QA coordinator",
        "supporting_file_id": await flows.ready_document(
            w, "applicant", "COORDINATOR_DOCUMENT"
        ),
    }
    if area:
        payload["administrative_area_id"] = w["area"]
    else:
        payload["organization_id"] = (await flows.organization(w))["id"]
    result = await flows.call(
        w,
        "POST",
        "/coordinator-applications",
        payload,
        as_user="applicant",
        expected=201,
    )
    assert result["psea_certificate_file_id"] is None
    path = f"/me/coordinator-applications/{result['id']}/psea-certificate"
    certificate = {"psea_certificate_file_id": own}
    await flows.call(w, "PUT", path, certificate, as_user="applicant", expected=409)
    await flows.call(
        w, "POST", f"/admin/coordinator-applications/{result['id']}/approve", {}
    )
    admin_path = "/admin/coordinator-applications"
    pending = await flows.call(w, "GET", admin_path + "?review_status=PENDING")
    assert result["id"] in {item["id"] for item in pending}
    awaiting = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    assert awaiting["role_codes"] == ["USER"]
    assert "volunteers.read_scoped" in awaiting["permissions"]
    assert "events.create" not in awaiting["permissions"]
    await flows.call(w, "GET", "/coordinator/volunteers", as_user="applicant")
    await flows.call(
        w, "PUT", path, certificate, as_user="other_applicant", expected=404
    )
    await flows.call(
        w,
        "PUT",
        path,
        {"psea_certificate_file_id": foreign},
        as_user="applicant",
        expected=404,
    )
    result = await flows.call(w, "PUT", path, certificate, as_user="applicant")
    assert result["psea_certificate_file_id"] == own
    assert result["psea_status"] == "PENDING"
    pending = await flows.call(w, "GET", admin_path + "?review_status=PENDING")
    approved_rows = await flows.call(w, "GET", admin_path + "?review_status=APPROVED")
    assert result["id"] in {item["id"] for item in pending}
    assert result["id"] not in {item["id"] for item in approved_rows}
    still_pending = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    assert "events.create" not in still_pending["permissions"]
    review_path = f"/admin/coordinator-applications/{result['id']}/psea-certificate"
    version = result["psea_version"]
    await flows.call(
        w,
        "POST",
        review_path + "/approve",
        {"version": version},
        as_user="applicant",
        expected=403,
    )
    retried = await flows.call(w, "PUT", path, certificate, as_user="applicant")
    assert [a["action"] for a in retried["actions"]].count("PSEA_SUBMITTED") == 1
    if reject:
        rejected = await flows.call(
            w,
            "POST",
            review_path + "/reject",
            {"version": version, "comment": "This is not a valid certificate."},
        )
        assert rejected["psea_status"] == "REJECTED"
        assert rejected["status"] == "APPROVED"
        assert (
            "events.create"
            not in (await flows.call(w, "GET", "/auth/me", as_user="applicant"))[
                "permissions"
            ]
        )
        await flows.call(w, "PUT", path, certificate, as_user="applicant", expected=409)
    else:
        revised = await flows.call(
            w,
            "POST",
            review_path + "/request-revision",
            {"version": version, "comment": "Please upload a legible copy."},
        )
        assert revised["psea_status"] == "REVISION_REQUIRED"
        assert revised["psea_review_comment"] == "Please upload a legible copy."
        own = await flows.ready_document(w, "applicant", "COORDINATOR_DOCUMENT")
        result = await flows.call(
            w, "PUT", path, {"psea_certificate_file_id": own}, as_user="applicant"
        )
        await flows.call(
            w, "POST", review_path + "/approve", {"version": version}, expected=409
        )
        approved = await flows.call(
            w, "POST", review_path + "/approve", {"version": result["psea_version"]}
        )
        assert approved["psea_status"] == "APPROVED"
    enabled = await flows.call(w, "GET", "/auth/me", as_user="applicant")
    expected_role = (
        "USER"
        if reject
        else ("DZONGKHAG_COORDINATOR" if area else "CLUSTER_COORDINATOR")
    )
    assert enabled["role_codes"] == [expected_role]
    portfolio = await flows.call(w, "GET", "/me/portfolio", as_user="applicant")
    assert [role["code"] for role in portfolio["roles"]] == [expected_role]
    await flows.call(w, "GET", "/coordinator/volunteers", as_user="applicant")
    url = f"/coordinator-applications/{result['id']}/supporting-document-url?document_kind=psea"
    assert (await flows.call(w, "GET", url, as_user="applicant"))["file_id"] == own
    await flows.call(w, "GET", url, as_user="other_applicant", expected=403)
    from app.modules.files.models import File

    assert (await w["db"].get(File, uuid.UUID(own))).is_temporary is False


async def test_public_registration_options_do_not_expose_private_settings(workflow):
    options = await flows.call(
        workflow, "GET", "/onboarding/options", as_user="anonymous"
    )
    assert set(options) == {
        "consent_policy",
        "consent_age_threshold",
        "allow_independent_volunteers",
        "allow_public_registration",
        "membership_requires_verification",
        "coordinator_documents_required",
        "coordinator_email_verification_required",
        "area_can_review_organizations",
    }
    assert options["consent_policy"] == "ALL"
