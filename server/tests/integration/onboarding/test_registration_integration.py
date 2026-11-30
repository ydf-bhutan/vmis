import uuid

from sqlalchemy import func, select

from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_existing_applicant_can_self_register_volunteer_once(workflow):
    w = workflow
    count = await w["db"].scalar(select(func.count()).select_from(User))
    for _ in range(2):
        result = await flows.call(
            w, "POST", "/me/volunteer-registration", as_user="applicant"
        )
        assert result["volunteer_role"] is True
    assert await w["db"].scalar(select(func.count()).select_from(User)) == count
    codes = set(
        await w["db"].scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == w["users"]["applicant"])
        )
    )
    assert codes == {"USER"}
    assert (await w["db"].get(User, w["users"]["applicant"])).volunteer_enrolled_at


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


async def test_psea_document_upload_requires_coordinator_approval(workflow):
    w = workflow
    org = await flows.organization(w)
    own = await flows.ready_document(w, "applicant", "COORDINATOR_DOCUMENT")
    foreign = await flows.ready_document(w, "other_applicant", "COORDINATOR_DOCUMENT")
    payload = {
        "application_type": "ORGANIZATION",
        "organization_id": org["id"],
        "reason": "QA coordinator",
        "supporting_file_id": await flows.ready_document(
            w, "applicant", "COORDINATOR_DOCUMENT"
        ),
    }
    await flows.call(
        w,
        "POST",
        "/coordinator-applications",
        {**payload, "psea_certificate_file_id": own},
        as_user="applicant",
        expected=422,
    )
    result = await flows.call(
        w,
        "POST",
        "/coordinator-applications",
        payload,
        as_user="applicant",
        expected=201,
    )
    assert result["psea_certificate_file_id"] is None
    await flows.call(
        w,
        "POST",
        f"/me/coordinator-applications/{result['id']}/psea-certificate?file_id={own}",
        as_user="applicant",
        expected=409,
    )
    await flows.call(
        w,
        "POST",
        f"/admin/coordinator-applications/{result['id']}/approve",
        {"comment": "Approved for the document upload test"},
    )
    await flows.call(
        w,
        "POST",
        f"/me/coordinator-applications/{result['id']}/psea-certificate?file_id={foreign}",
        as_user="applicant",
        expected=404,
    )
    result = await flows.call(
        w,
        "POST",
        f"/me/coordinator-applications/{result['id']}/psea-certificate?file_id={own}",
        as_user="applicant",
        expected=200,
    )
    assert result["psea_certificate_file_id"] == own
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
        "membership_requires_verification",
        "coordinator_documents_required",
        "coordinator_email_verification_required",
    }
    assert options["consent_policy"] == "ALL"
