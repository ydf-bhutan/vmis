import uuid
from datetime import timedelta

import test_onboarding_integration as flows
from sqlalchemy import func, select

from app.modules.onboarding.services.common import now
from app.modules.volunteer_terms.models import VolunteerTerm
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User

api = flows.api
files_api = flows.files_api
workflow = flows.workflow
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
    assert codes == {"APPLICANT", "VOLUNTEER"}


async def test_self_registration_does_not_revive_expired_volunteer_role(workflow):
    w = workflow
    role_id = await w["db"].scalar(select(Role.id).where(Role.code == "VOLUNTEER"))
    relation = await w["db"].get(UserRole, (w["users"]["volunteer"], role_id))
    relation.expires_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    await flows.call(
        w, "POST", "/me/volunteer-registration", as_user="volunteer", expected=403
    )


async def test_profile_registration_fields_are_saved_and_status_is_protected(workflow):
    w = workflow
    profile = await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {
            "marital_status": "Single",
            "qualification": "Higher secondary education",
            "address_text": "QA address",
        },
        as_user="volunteer",
    )
    assert profile["qualification"] == "Higher secondary education"
    assert profile["address_text"] == "QA address"
    term = VolunteerTerm(name="Managed registration test term", duration_years=1)
    w["db"].add(term)
    await w["db"].commit()
    volunteer = await flows.call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"volunteer_term_id": str(term.id)},
        as_user="volunteer",
    )
    assert volunteer["volunteer_term"] == term.name
    assert volunteer["volunteer_term_id"] == str(term.id)
    await flows.call(
        w,
        "PATCH",
        "/me/profile",
        {"status": "ACTIVE"},
        as_user="volunteer",
        expected=422,
    )


async def test_psea_document_is_owned_promoted_and_privately_downloadable(workflow):
    w = workflow
    org = await flows.organization(w)
    own = await flows.ready_document(w, "applicant", "COORDINATOR_DOCUMENT")
    foreign = await flows.ready_document(w, "other_applicant", "COORDINATOR_DOCUMENT")
    payload = {
        "application_type": "ORGANIZATION",
        "organization_id": org["id"],
        "reason": "QA coordinator",
        "psea_certificate_file_id": foreign,
    }
    await flows.call(
        w,
        "POST",
        "/coordinator-applications",
        payload,
        as_user="applicant",
        expected=404,
    )
    payload["psea_certificate_file_id"] = own
    result = await flows.call(
        w,
        "POST",
        "/coordinator-applications",
        payload,
        as_user="applicant",
        expected=201,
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
