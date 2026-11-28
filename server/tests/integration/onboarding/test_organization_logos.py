"""Real database and injected private storage validate logo lifecycle and ownership."""

import uuid

from sqlalchemy import select

from app.modules.files.models import File, FileUploadSession
from app.modules.locations.models import Location
from app.modules.organizations.models import Organization
from tests.support import onboarding as flows
from tests.support.images import image_bytes

pytestmark = flows.pytestmark


async def upload(w, *, owner="applicant", content=None, expected=200, mime="image/png"):
    content = image_bytes() if content is None else content
    result = await flows.call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "logo.png" if mime == "image/png" else "logo.jpg",
            "content_type": mime,
            "size_bytes": len(content),
            "purpose": "ORGANIZATION_LOGO",
        },
        as_user=owner,
        expected=201,
    )
    assert result["upload_type"] == "SINGLE"
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(result["upload_session_id"])
    )
    w["storage"].put(
        w["files"].settings.s3_private_bucket,
        session.upload_object_key,
        content,
        mime,
        {"file-id": result["file_id"]},
    )
    await flows.call(
        w,
        "POST",
        f"/files/uploads/{session.id}/complete",
        as_user=owner,
        expected=expected,
    )
    return result["file_id"]


async def test_structured_address_logo_request_approval_and_access(workflow):
    w = workflow
    logo = await upload(w)
    file = await w["db"].get(File, uuid.UUID(logo))
    assert file.attributes["organization_logo_validated"] is True
    country = await w["db"].scalar(
        select(Location.country_id).where(Location.id == uuid.UUID(w["area"]))
    )
    body = {
        "registration_status": "NOT_REGISTERED",
        "organization_name": "Logo School",
        "organization_type_id": w["type"],
        "country_id": str(country),
        "location_id": w["area"],
        "logo_file_id": logo,
    }
    row = await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        body,
        as_user="applicant",
        expected=201,
    )
    assert row["logo_file_id"] == logo and "address_text" not in row
    assert not file.is_temporary
    await flows.call(
        w,
        "GET",
        f"/organization-registration-requests/{row['id']}/logo-url",
        as_user="other_volunteer",
        expected=403,
    )
    assert (
        await flows.call(
            w,
            "GET",
            f"/organization-registration-requests/{row['id']}/logo-url",
            as_user="applicant",
        )
    )["file_id"] == logo
    approved = await flows.call(
        w, "POST", f"/admin/organization-registration-requests/{row['id']}/approve", {}
    )
    org = await w["db"].get(
        Organization, uuid.UUID(approved["approved_organization_id"])
    )
    assert str(org.logo_file_id) == logo and str(org.location_id) == w["area"]
    assert (
        await flows.call(
            w, "GET", f"/organizations/{org.id}/logo-url", as_user="volunteer"
        )
    )["file_id"] == logo
    await flows.call(
        w, "GET", f"/organizations/{org.id}/logo-url", as_user="anonymous", expected=401
    )
    await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            **body,
            "organization_name": "Forbidden address",
            "address_text": "Duplicate textarea address",
        },
        as_user="applicant",
        expected=422,
    )


async def test_logo_limits_content_and_ownership(workflow):
    w = workflow
    for mime, name, size in (
        ("image/svg+xml", "logo.svg", 100),
        ("image/gif", "logo.gif", 100),
        ("image/png", "logo.png", 2 * 1024**2 + 1),
    ):
        await flows.call(
            w,
            "POST",
            "/files/uploads",
            {
                "filename": name,
                "content_type": mime,
                "size_bytes": size,
                "purpose": "ORGANIZATION_LOGO",
            },
            as_user="applicant",
            expected=413 if size > 2 * 1024**2 else 422,
        )
    await upload(w, content=b"\x89PNG\r\n\x1a\ninvalid", expected=422)
    await upload(w, content=image_bytes(size=(2049, 20)), expected=422)
    await upload(w, content=image_bytes(animated=True), expected=422)
    foreign = await upload(w, owner="other_volunteer")
    await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "registration_status": "NOT_REGISTERED",
            "organization_name": "Foreign logo school",
            "organization_type_id": w["type"],
            "logo_file_id": foreign,
        },
        as_user="applicant",
        expected=404,
    )
    wrong = await flows.ready_document(w, "applicant", "ORGANIZATION_DOCUMENT")
    await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "registration_status": "NOT_REGISTERED",
            "organization_name": "Wrong logo purpose",
            "organization_type_id": w["type"],
            "logo_file_id": wrong,
        },
        as_user="applicant",
        expected=422,
    )


async def test_profile_draft_saves_and_finishes_with_a_logo(workflow):
    w = workflow
    logo = await upload(w)
    country = await w["db"].scalar(
        select(Location.country_id).where(Location.id == uuid.UUID(w["area"]))
    )
    body = {
        "version": 0,
        "step": "organization",
        "organization_logo_file_id": logo,
        "data": {
            "personal": {
                "firstName": "Logo",
                "nationalityCountryId": w["country"],
                "cidStatus": "NO_CID",
                "dateOfBirth": "2000-01-01",
                "gender": "Other",
                "phone": "+97517123456",
            },
            "organization": {
                "registrationStatus": "NOT_REGISTERED",
                "mode": "request",
                "organizationName": "Draft Logo School",
                "organizationType": w["type"],
                "organizationLogoFileId": logo,
                "requestLocation": {
                    "country": str(country),
                    "countryCode": "BT",
                    "dzongkhag": w["area"],
                },
            },
        },
    }
    saved = await flows.call(w, "PUT", "/me/portfolio/draft", body, as_user="applicant")
    assert (
        saved["organization_logo_file_id"] == logo
        and saved["organization_logo_file_name"] == "logo.png"
    )
    assert (await flows.call(w, "GET", "/me/portfolio/draft", as_user="applicant"))[
        "data"
    ]["organization"]["organizationLogoFileId"] == logo
    result = await flows.call(
        w,
        "POST",
        "/me/portfolio/draft/finish",
        {"version": saved["version"]},
        as_user="applicant",
    )
    request_id = result["organization_setup"]["pending_request_id"]
    assert (
        await flows.call(
            w,
            "GET",
            f"/me/organization-registration-requests/{request_id}",
            as_user="applicant",
        )
    )["logo_file_id"] == logo


async def test_admin_logo_create_replace_remove_preserves_identity(workflow):
    w = workflow
    first = await upload(w, owner="admin")
    row = await flows.call(
        w,
        "POST",
        "/admin/organizations",
        {
            "name": "Admin Logo School",
            "registration_status": "NOT_REGISTERED",
            "organization_type_id": w["type"],
            "location_id": w["area"],
            "logo_file_id": first,
        },
        expected=201,
    )
    second = await upload(w, owner="admin")
    row = await flows.call(
        w, "PATCH", f"/admin/organizations/{row['id']}", {"logo_file_id": second}
    )
    assert row["logo_file_id"] == second
    row = await flows.call(
        w, "PATCH", f"/admin/organizations/{row['id']}", {"logo_file_id": None}
    )
    assert row["logo_file_id"] is None and row["name"] == "Admin Logo School"


async def test_coordinator_draft_retains_verified_logo_and_rejects_reference_mismatch(
    workflow,
):
    w = workflow
    logo = await upload(w, mime="image/jpeg", content=image_bytes("JPEG"))
    draft = await flows.call(
        w, "POST", "/me/coordinator-application-drafts/cluster", as_user="applicant"
    )
    body = {
        "version": draft["version"],
        "step": "scope",
        "request_organization": True,
        "organization_logo_file_id": logo,
        "data": {
            "organizationName": "Draft logo school",
            "organizationLogoFileId": logo,
        },
    }
    saved = await flows.call(
        w,
        "PUT",
        f"/me/coordinator-application-drafts/{draft['id']}",
        body,
        as_user="applicant",
    )
    assert (
        saved["organization_logo_file_id"] == logo
        and saved["file_names"]["organization_logo_file_id"] == "logo.jpg"
    )
    resumed = await flows.call(
        w, "POST", "/me/coordinator-application-drafts/cluster", as_user="applicant"
    )
    assert resumed["data"]["organizationLogoFileId"] == logo
    await flows.call(
        w,
        "PUT",
        f"/me/coordinator-application-drafts/{draft['id']}",
        {**body, "version": saved["version"], "organization_logo_file_id": None},
        as_user="applicant",
        expected=422,
    )
