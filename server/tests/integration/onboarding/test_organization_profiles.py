"""Real migrated PostgreSQL, API authorization, evidence and approval persistence."""

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.modules.coordinators.models import CoordinatorApplicationDraft
from app.modules.portfolios.models import ProfileSetupDraft
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def test_registration_number_removal_migration_preserves_other_draft_data(
    workflow,
):
    w = workflow
    organization = await flows.organization(w, "Migration institution")
    profile = ProfileSetupDraft(
        user_id=w["users"]["applicant"],
        data={"organization": {"referenceNumber": "old", "organizationName": "Kept"}},
    )
    coordinator = CoordinatorApplicationDraft(
        applicant_user_id=w["users"]["applicant"],
        kind="cluster",
        data={"referenceNumber": "old", "organizationName": "Kept"},
    )
    w["db"].add_all([profile, coordinator])
    await w["db"].flush()
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261116_0096_remove_organization_registration_number.py"
    )
    spec = importlib.util.spec_from_file_location("registration_number_removal", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    def exercise(db):
        connection = db.connection()
        for table in ("organizations", "organization_registration_requests"):
            connection.execute(
                text(f"ALTER TABLE {table} ADD COLUMN registration_number varchar(100)")
            )
        connection.execute(
            text(
                "CREATE UNIQUE INDEX uq_organizations_registration ON organizations (lower(btrim(registration_number))) WHERE registration_number IS NOT NULL"
            )
        )
        connection.execute(
            text("UPDATE organizations SET registration_number='OLD-001' WHERE id=:id"),
            {"id": uuid.UUID(organization["id"])},
        )
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        assert (
            connection.execute(
                text(
                    "SELECT count(*) FROM information_schema.columns WHERE table_name IN ('organizations', 'organization_registration_requests') AND column_name = 'registration_number'"
                )
            ).scalar_one()
            == 0
        )
        assert connection.execute(
            text("SELECT data FROM profile_setup_drafts WHERE id=:id"),
            {"id": profile.id},
        ).scalar_one()["organization"] == {"organizationName": "Kept"}
        assert connection.execute(
            text("SELECT data FROM coordinator_application_drafts WHERE id=:id"),
            {"id": coordinator.id},
        ).scalar_one() == {"organizationName": "Kept"}
        assert (
            connection.execute(
                text("SELECT name FROM organizations WHERE id=:id"),
                {"id": uuid.UUID(organization["id"])},
            ).scalar_one()
            == "Migration institution"
        )

    await w["db"].run_sync(exercise)


async def test_drafts_preserve_full_length_unicode_vision_and_mission(workflow):
    w = workflow
    value = "\U0001f331" * 10000
    body = {
        "version": 0,
        "step": "organization",
        "data": {
            "personal": {},
            "organization": {
                "mode": "request",
                "organizationVision": value,
                "organizationMission": value,
            },
        },
    }
    await flows.call(w, "PUT", "/me/portfolio/draft", body, as_user="applicant")
    restored = await flows.call(w, "GET", "/me/portfolio/draft", as_user="applicant")
    assert restored["data"]["organization"]["organizationVision"] == value
    assert restored["data"]["organization"]["organizationMission"] == value


async def test_exempt_draft_omits_stale_registration_fields_and_blank_optional_details(
    workflow,
):
    w = workflow
    country = str(
        await w["db"].scalar(
            text("SELECT country_id FROM locations WHERE id=:id"),
            {"id": uuid.UUID(w["area"])},
        )
    )
    body = {
        "version": 0,
        "step": "organization",
        "data": {
            "personal": {
                "firstName": "Exempt",
                "nationalityCountryId": w["country"],
                "cidStatus": "NO_CID",
                "dateOfBirth": "2000-01-01",
                "gender": "Other",
                "phone": "+97517123456",
            },
            "organization": {
                "mode": "request",
                "organizationName": "Exempt draft institution",
                "organizationType": w["type"],
                "registrationStatus": "EXEMPT",
                "registrationExemptionReason": "Government institution",
                "organizationYearOfEstablishment": "   ",
                "organizationVision": "  ",
                "requestLocation": {
                    "country": country,
                    "countryCode": "BT",
                    "dzongkhag": w["area"],
                },
            },
        },
    }
    draft = await flows.call(w, "PUT", "/me/portfolio/draft", body, as_user="applicant")
    await flows.call(
        w,
        "POST",
        "/me/portfolio/draft/finish",
        {"version": draft["version"]},
        as_user="applicant",
    )
    request = (
        await flows.call(
            w, "GET", "/me/organization-registration-requests", as_user="applicant"
        )
    )[0]
    assert request["registration_status"] == "EXEMPT"
    assert request["registration_certificate_file_id"] is None
    assert "registration_number" not in request
    assert request["year_of_establishment"] is None
    assert request["vision"] is None


async def test_registered_request_approval_preserves_profile_and_private_certificate(
    workflow,
):
    w = workflow
    certificate = await flows.ready_document(
        w, "applicant", "ORGANIZATION_REGISTRATION_CERTIFICATE"
    )
    payload = {
        "organization_name": "Profile institution",
        "organization_type_id": w["type"],
        "location_id": w["area"],
        "registration_status": "REGISTERED",
        "registration_certificate_file_id": certificate,
        "year_of_establishment": 2000,
        "acronym": "PI",
        "website_url": "https://example.org/",
        "vision": "An inclusive community.",
        "mission": "Support young volunteers.",
    }
    proposal = await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        payload,
        as_user="applicant",
        expected=201,
    )
    path = f"/organization-registration-requests/{proposal['id']}/registration-certificate-url"
    await flows.call(w, "GET", path, as_user="other_applicant", expected=403)
    assert (await flows.call(w, "GET", path, as_user="applicant"))["download_url"]
    approved = await flows.call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{proposal['id']}/approve",
        {},
    )
    org_id = approved["approved_organization_id"]
    official = await flows.call(w, "GET", f"/admin/organizations/{org_id}")
    for key in (
        "year_of_establishment",
        "acronym",
        "website_url",
        "vision",
        "mission",
        "registration_status",
        "registration_certificate_file_id",
    ):
        assert official[key] == payload[key]
    public = await flows.call(w, "GET", f"/organizations/{org_id}", as_user="anonymous")
    assert public["acronym"] == "PI"
    assert public["vision"] == payload["vision"]
    directory = await flows.call(
        w, "GET", "/organizations?search=PI", as_user="anonymous"
    )
    assert [row["id"] for row in directory] == [org_id]
    assert "vision" not in directory[0] and "mission" not in directory[0]
    assert "registration_certificate_file_id" not in public
    assert "registration_exemption_reason" not in public
    await flows.call(
        w,
        "GET",
        f"/organizations/{org_id}/registration-certificate-url",
        as_user="applicant",
        expected=403,
    )
    assert (
        await flows.call(
            w, "GET", f"/organizations/{org_id}/registration-certificate-url"
        )
    )["download_url"]
    await flows.call(
        w,
        "PATCH",
        f"/admin/organizations/{org_id}",
        {"registration_certificate_file_id": None},
        expected=422,
    )
    retained = await flows.call(w, "GET", f"/admin/organizations/{org_id}")
    assert retained["registration_certificate_file_id"] == certificate


async def test_exempt_government_record_needs_a_reason_and_no_certificate(workflow):
    w = workflow
    body = {
        "name": "Government institution",
        "organization_type_id": w["type"],
        "registration_status": "EXEMPT",
    }
    await flows.call(w, "POST", "/admin/organizations", body, expected=422)
    body["registration_exemption_reason"] = (
        "Government public institution established by statute."
    )
    org = await flows.call(w, "POST", "/admin/organizations", body, expected=201)
    assert org["registration_certificate_file_id"] is None
    assert org["registration_exemption_reason"] == body["registration_exemption_reason"]
    # Database constraints also reject invalid declarations when HTTP validation is bypassed.
    async with w["db"].begin_nested():
        with pytest.raises(IntegrityError):
            async with w["db"].begin_nested():
                await w["db"].execute(
                    text(
                        "UPDATE organizations SET registration_status='REGISTERED',registration_exemption_reason=NULL WHERE id=:id"
                    ),
                    {"id": uuid.UUID(org["id"])},
                )


async def test_profile_draft_restores_and_submits_new_organization_details(workflow):
    w = workflow
    country = str(
        await w["db"].scalar(
            text("SELECT country_id FROM locations WHERE id=:id"),
            {"id": uuid.UUID(w["area"])},
        )
    )
    certificate = await flows.ready_document(
        w, "applicant", "ORGANIZATION_REGISTRATION_CERTIFICATE"
    )
    org = {
        "mode": "request",
        "organizationName": "Draft profile institution",
        "organizationType": w["type"],
        "organizationYearOfEstablishment": "1999",
        "organizationAcronym": "DPI",
        "organizationWebsite": "https://example.org/",
        "organizationVision": "Vision from draft",
        "organizationMission": "Mission from draft",
        "registrationStatus": "REGISTERED",
        "requestLocation": {
            "country": country,
            "countryCode": "BT",
            "dzongkhag": w["area"],
        },
    }
    body = {
        "version": 0,
        "step": "organization",
        "supporting_file_id": certificate,
        "data": {
            "personal": {
                "firstName": "Profile",
                "nationalityCountryId": w["country"],
                "cidStatus": "NO_CID",
                "lastName": "Applicant",
                "dateOfBirth": "2000-01-01",
                "gender": "Other",
                "phone": "+97517123456",
            },
            "organization": org,
        },
    }
    draft = await flows.call(w, "PUT", "/me/portfolio/draft", body, as_user="applicant")
    restored = await flows.call(w, "GET", "/me/portfolio/draft", as_user="applicant")
    assert (
        restored["data"]["organization"]["organizationMission"]
        == org["organizationMission"]
    )
    await flows.call(
        w,
        "POST",
        "/me/portfolio/draft/finish",
        {"version": draft["version"]},
        as_user="applicant",
    )
    rows = await flows.call(
        w, "GET", "/me/organization-registration-requests", as_user="applicant"
    )
    request = rows[0]
    assert request["year_of_establishment"] == 1999
    assert request["acronym"] == "DPI"
    assert request["mission"] == org["organizationMission"]
    assert request["registration_certificate_file_id"] == certificate


async def test_migration_preserves_legacy_registration_numbers_and_supporting_files(
    workflow,
):
    w = workflow
    org = await flows.organization(w, "Historical institution")
    old_document = await flows.ready_document(w, "applicant", "ORGANIZATION_DOCUMENT")
    path = (
        Path(__file__).resolve().parents[3]
        / "alembic/versions/20261101_0063_organization_profiles.py"
    )
    spec = importlib.util.spec_from_file_location("organization_profile_revision", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    request_id = uuid.uuid4()

    def exercise(db):
        connection = db.connection()
        # Reconstruct the old schema strictly inside the rolled-back disposable fixture.
        fields = (
            "year_of_establishment",
            "acronym",
            "website_url",
            "vision",
            "mission",
            "registration_status",
            "registration_exemption_reason",
            "registration_certificate_file_id",
        )
        for table in ("organizations", "organization_registration_requests"):
            for field in fields:
                connection.execute(
                    text(f"ALTER TABLE {table} DROP COLUMN {field} CASCADE")
                )
        connection.execute(
            text(
                "ALTER TABLE organizations ADD COLUMN registration_number varchar(100)"
            )
        )
        connection.execute(
            text(
                "ALTER TABLE organization_registration_requests ADD COLUMN registration_number varchar(100)"
            )
        )
        connection.execute(
            text(
                "UPDATE organizations SET registration_number='HISTORICAL-001' WHERE id=:id"
            ),
            {"id": uuid.UUID(org["id"])},
        )
        connection.execute(
            text(
                "INSERT INTO organization_registration_requests (id,applicant_user_id,organization_name,organization_type_id,supporting_file_id) VALUES (:id,:owner,'Historical proposal',:type,:file)"
            ),
            {
                "id": request_id,
                "owner": w["users"]["applicant"],
                "type": uuid.UUID(w["type"]),
                "file": uuid.UUID(old_document),
            },
        )
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        official = connection.execute(
            text(
                "SELECT registration_number,registration_status,registration_certificate_file_id FROM organizations WHERE id=:id"
            ),
            {"id": uuid.UUID(org["id"])},
        ).one()
        proposal = connection.execute(
            text(
                "SELECT supporting_file_id,registration_status,registration_certificate_file_id FROM organization_registration_requests WHERE id=:id"
            ),
            {"id": request_id},
        ).one()
        assert tuple(official) == ("HISTORICAL-001", None, None)
        assert tuple(proposal) == (uuid.UUID(old_document), None, None)

    await w["db"].run_sync(exercise)
