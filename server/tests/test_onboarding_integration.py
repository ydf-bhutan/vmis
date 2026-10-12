"""Real migrated PostgreSQL/API workflows; storage is injected and each test rolls back."""

import uuid
from datetime import date, timedelta

import pytest
import pytest_asyncio
import test_files_integration as file_tests
from sqlalchemy import func, select

from app.core.config import get_settings
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.files.models import File, FileUploadSession
from app.modules.onboarding.models import AuditLog
from app.modules.onboarding.services.common import now
from app.modules.organizations.models import (
    OrganizationMembership,
    OrganizationType,
)
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerConsentAction
from app.seeders.onboarding_permissions import ONBOARDING_PERMISSIONS
from app.seeders.seed_organization_types import seed as seed_types
from app.seeders.seed_rbac import seed as seed_rbac

api = file_tests.api
files_api = file_tests.files_api
pytestmark = file_tests.pytestmark
PDF = file_tests.PDF
BASE = "/api/v1"


@pytest_asyncio.fixture
async def workflow(files_api, monkeypatch):
    client, db, storage, files, admin_header, vol_header, admin_id, vol_id = files_api
    for key, value in {
        "ADMIN_EMAIL": "workflow-seed@example.com",
        "ADMIN_USERNAME": "workflow-seed",
        "ADMIN_PASSWORD": "workflow-seed-password-123",
        "ADMIN_FIRST_NAME": "Workflow",
        "ADMIN_LAST_NAME": "Seed",
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    await seed_rbac(db)
    await seed_types(db)
    role = await db.scalar(select(Role).where(Role.code == "TEST_LOCATION_MANAGER"))
    for code in ONBOARDING_PERMISSIONS:
        perm = await db.scalar(select(Permission).where(Permission.code == code))
        db.add(RolePermission(role_id=role.id, permission_id=perm.id))
    volunteer_role = await db.scalar(select(Role).where(Role.code == "VOLUNTEER"))
    applicant_role = await db.scalar(select(Role).where(Role.code == "APPLICANT"))
    db.add(UserRole(user_id=vol_id, role_id=volunteer_role.id))
    for uid, label in [(vol_id, "Volunteer"), (admin_id, "Admin")]:
        user = await db.get(User, uid)
        user.email_verified_at = now()
        if await db.get(UserProfile, uid) is None:
            db.add(
                UserProfile(
                    user_id=uid,
                    first_name=label,
                    last_name="Test",
                    date_of_birth=date(2008, 10, 7),
                )
            )
    users = {}
    for label, role_obj in [
        ("applicant", applicant_role),
        ("other_applicant", applicant_role),
        ("other_volunteer", volunteer_role),
    ]:
        user = User(
            email=f"{label}@workflow.example.com",
            username=f"workflow-{label}",
            password_hash=file_tests.geography_tests.password_hash(),
            status=UserStatus.ACTIVE,
            email_verified_at=now(),
        )
        db.add(user)
        await db.flush()
        db.add(UserRole(user_id=user.id, role_id=role_obj.id))
        db.add(
            UserProfile(
                user_id=user.id,
                first_name=label,
                last_name="Test",
                date_of_birth=date(2008, 10, 7),
            )
        )
        users[label] = user.id
    await db.commit()
    settings = files.settings.model_copy(
        update={
            "app_env": "development",
            "email_verification_debug_tokens": True,
            "onboarding_require_verified_email_for_applications": True,
            "onboarding_consent_policy": "ALL",
            "organization_membership_requires_verification": True,
            "onboarding_allow_independent_volunteers": False,
            "onboarding_consent_fallback": "ADMIN",
            "onboarding_area_can_review_organizations": False,
            "onboarding_allow_multiple_coordinators": False,
        }
    )
    app.dependency_overrides[get_settings] = lambda: settings
    headers = {"admin": admin_header, "volunteer": vol_header}
    headers.update(
        {
            key: {"Authorization": "Bearer " + create_access_token(uid, settings)}
            for key, uid in users.items()
        }
    )
    typ = await db.scalar(
        select(OrganizationType).where(OrganizationType.code == "SCHOOL")
    )
    from app.modules.locations.models import Country, Location, LocationType

    area = await db.scalar(
        select(Location)
        .join(Country, Country.id == Location.country_id)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(
            Country.iso2 == "BT",
            LocationType.code == "DZONGKHAG",
            Location.name == "Thimphu",
        )
    )
    yield {
        "client": client,
        "db": db,
        "storage": storage,
        "files": files,
        "headers": headers,
        "users": {"admin": admin_id, "volunteer": vol_id, **users},
        "type": str(typ.id),
        "area": str(area.id),
        "settings": settings,
    }
    get_settings.cache_clear()


async def call(w, method, path, body=None, *, as_user="admin", expected=200):
    response = await w["client"].request(
        method, BASE + path, json=body, headers=w["headers"].get(as_user, {})
    )
    assert response.status_code == expected, response.text
    if expected >= 400:
        return response.json()
    assert response.json()["success"] is True
    return response.json()["data"]


async def organization(w, name="Workflow Organization"):
    return await call(
        w,
        "POST",
        "/admin/organizations",
        {"name": name, "organization_type_id": w["type"], "location_id": w["area"]},
        expected=201,
    )


async def application(
    w, org_id=None, *, as_user="applicant", request_id=None, area=False
):
    body = {
        "application_type": "ADMINISTRATIVE_AREA" if area else "ORGANIZATION",
        "reason": "Support VMIS",
    }
    body.update(
        {"administrative_area_id": w["area"]}
        if area
        else (
            {"organization_registration_request_id": request_id}
            if request_id
            else {"organization_id": org_id}
        )
    )
    return await call(
        w, "POST", "/coordinator-applications", body, as_user=as_user, expected=201
    )


async def approve_coordinator(w, org_id=None, *, as_user="applicant", area=False):
    row = await application(w, org_id, as_user=as_user, area=area)
    await call(w, "POST", f"/admin/coordinator-applications/{row['id']}/approve", {})
    return row


async def ready_document(w, as_user="volunteer", purpose="GUARDIAN_CONSENT"):
    uploaded = await call(
        w,
        "POST",
        "/files/uploads",
        {
            "filename": "test.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(PDF),
            "purpose": purpose,
        },
        as_user=as_user,
        expected=201,
    )
    session = await w["db"].get(
        FileUploadSession, uuid.UUID(uploaded["upload_session_id"])
    )
    w["storage"].put(
        "vmis-private",
        session.upload_object_key,
        PDF,
        "application/pdf",
        {"file-id": uploaded["file_id"]},
    )
    await call(
        w,
        "POST",
        f"/files/uploads/{uploaded['upload_session_id']}/complete",
        as_user=as_user,
    )
    return uploaded["file_id"]


async def member(w, org_id, *, as_user="volunteer"):
    row = await call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": org_id},
        as_user=as_user,
        expected=201,
    )
    await call(w, "POST", f"/coordinator/organization-memberships/{row['id']}/approve")
    return row


async def consent(w, org_id=None, *, as_user="volunteer"):
    document = await ready_document(w, as_user)
    return await call(
        w,
        "POST",
        "/me/volunteer-consent",
        {
            "guardian_name": "Guardian",
            "guardian_relationship": "Parent",
            "guardian_phone": "12345678",
            "document_file_id": document,
            "organization_id": org_id,
        },
        as_user=as_user,
        expected=201,
    )


async def test_missing_organization_and_coordinator_are_separate_approvals(workflow):
    w = workflow
    req = await call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "organization_name": "New Youth Group",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
        as_user="applicant",
        expected=201,
    )
    app_row = await application(w, request_id=req["id"])
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{app_row['id']}/approve",
        {},
        expected=409,
    )
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/request-revision",
        {},
        expected=422,
    )
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/request-revision",
        {"comment": "Correct name"},
    )
    await call(
        w,
        "PATCH",
        f"/me/organization-registration-requests/{req['id']}",
        {"organization_name": "Corrected Youth Group"},
        as_user="applicant",
    )
    await call(
        w,
        "POST",
        f"/me/organization-registration-requests/{req['id']}/resubmit",
        as_user="applicant",
    )
    approved = await call(
        w, "POST", f"/admin/organization-registration-requests/{req['id']}/approve", {}
    )
    assert approved["approved_organization_id"]
    app_row = await call(
        w, "GET", f"/me/coordinator-applications/{app_row['id']}", as_user="applicant"
    )
    assert app_row["organization_id"] == approved["approved_organization_id"]
    assert (
        await w["db"].scalar(
            select(OCA.id).where(OCA.user_id == w["users"]["applicant"])
        )
        is None
    )
    await call(
        w, "POST", f"/admin/coordinator-applications/{app_row['id']}/approve", {}
    )
    assert await w["db"].scalar(
        select(OCA.id).where(OCA.user_id == w["users"]["applicant"])
    )
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{app_row['id']}/approve",
        {},
        expected=409,
    )
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/approve",
        {},
        expected=409,
    )
    assert await w["db"].scalar(
        select(UserRole.user_id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            UserRole.user_id == w["users"]["applicant"],
            Role.code == "CLUSTER_COORDINATOR",
        )
    )


async def test_consent_scope_revision_eligibility_and_private_download(workflow):
    w = workflow
    org = await organization(w)
    other = await organization(w, "Other Organization")
    await approve_coordinator(w, org["id"])
    await approve_coordinator(w, other["id"], as_user="other_applicant")
    await member(w, org["id"])
    await member(w, other["id"], as_user="other_volunteer")
    row = await consent(w, org["id"])
    foreign = await consent(w, other["id"], as_user="other_volunteer")
    await call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{foreign['id']}",
        as_user="applicant",
        expected=403,
    )
    await call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{foreign['id']}/verify",
        {},
        as_user="applicant",
        expected=403,
    )
    listing = await call(
        w, "GET", "/coordinator/volunteer-consents", as_user="applicant"
    )
    assert len(listing) == 1 and "guardian_name" not in listing[0]
    await call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{row['id']}/document-url",
        as_user="applicant",
    )
    await call(
        w, "GET", f"/files/{row['document_file_id']}", as_user="applicant", expected=404
    )
    before = await call(w, "GET", "/me/volunteer-eligibility", as_user="volunteer")
    assert not before["eligible_for_participation"]
    await call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{row['id']}/request-revision",
        {},
        as_user="applicant",
        expected=422,
    )
    await call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{row['id']}/request-revision",
        {"comment": "Re-sign the document"},
        as_user="applicant",
    )
    replacement = await ready_document(w)
    await call(
        w,
        "PATCH",
        "/me/volunteer-consent",
        {"document_file_id": replacement},
        as_user="volunteer",
    )
    await call(w, "POST", "/me/volunteer-consent/resubmit", as_user="volunteer")
    result = await call(
        w,
        "POST",
        f"/coordinator/volunteer-consents/{row['id']}/verify",
        {},
        as_user="applicant",
    )
    assert result["status"] == "VERIFIED"
    await call(
        w,
        "PATCH",
        "/me/volunteer-consent",
        {"guardian_name": "Changed"},
        as_user="volunteer",
        expected=409,
    )
    after = await call(w, "GET", "/me/volunteer-eligibility", as_user="volunteer")
    assert after["eligible_for_participation"]
    assert (await call(w, "GET", "/auth/me", as_user="volunteer"))["status"] == "ACTIVE"
    actions = list(
        (
            await w["db"].scalars(
                select(VolunteerConsentAction).where(
                    VolunteerConsentAction.consent_id == uuid.UUID(row["id"])
                )
            )
        ).all()
    )
    assert {
        "SUBMITTED",
        "REVISION_REQUESTED",
        "UPDATED",
        "RESUBMITTED",
        "VERIFIED",
    } <= {a.action for a in actions}
    assert all(not ("guardian" in str(a.snapshot).lower()) for a in actions)


@pytest.mark.parametrize("target", ["REJECTED", "CANCELLED"])
async def test_closed_organization_requests_remain_historical(workflow, target):
    w = workflow
    req = await call(
        w,
        "POST",
        "/organization-registration-requests",
        {"organization_name": "Historical Request", "organization_type_id": w["type"]},
        as_user="applicant",
        expected=201,
    )
    if target == "REJECTED":
        await call(
            w,
            "POST",
            f"/admin/organization-registration-requests/{req['id']}/reject",
            {"comment": "Not an accepted organization"},
        )
    else:
        await call(
            w,
            "POST",
            f"/me/organization-registration-requests/{req['id']}/cancel",
            as_user="applicant",
        )
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/approve",
        {},
        expected=409,
    )
    saved = await call(
        w,
        "GET",
        f"/me/organization-registration-requests/{req['id']}",
        as_user="applicant",
    )
    assert saved["status"] == target and len(saved["actions"]) == 2


async def test_duplicate_proposal_and_owner_isolation(workflow):
    w = workflow
    body = {"organization_name": "Duplicate Request", "organization_type_id": w["type"]}
    req = await call(
        w,
        "POST",
        "/organization-registration-requests",
        body,
        as_user="applicant",
        expected=201,
    )
    await call(
        w,
        "POST",
        "/organization-registration-requests",
        body,
        as_user="applicant",
        expected=409,
    )
    await call(
        w,
        "GET",
        f"/me/organization-registration-requests/{req['id']}",
        as_user="other_applicant",
        expected=404,
    )
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/approve",
        {},
        as_user="applicant",
        expected=403,
    )
    await call(
        w,
        "PATCH",
        f"/me/organization-registration-requests/{req['id']}",
        {"organization_name": "Concurrent edit"},
        as_user="applicant",
        expected=409,
    )


async def test_duplicate_canonical_organization_requires_explicit_resolution(workflow):
    w = workflow
    req = await call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "organization_name": "Resolved Duplicate",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
        as_user="applicant",
        expected=201,
    )
    official = await organization(w, "Resolved Duplicate")
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/approve",
        {},
        expected=409,
    )
    resolved = await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{req['id']}/approve",
        {"existing_organization_id": official["id"]},
    )
    assert resolved["approved_organization_id"] == official["id"]


async def test_public_organization_filters_and_lifecycle(workflow):
    w = workflow
    org = await organization(w)
    rows = await call(
        w,
        "GET",
        f"/organizations?search=Workflow&organization_type_id={w['type']}&location_id={w['area']}",
    )
    assert [r["id"] for r in rows] == [org["id"]]
    assert "approved_by_user_id" not in rows[0]
    await call(
        w, "PATCH", f"/admin/organizations/{org['id']}", {"name": "Updated Workflow"}
    )
    await call(w, "POST", f"/admin/organizations/{org['id']}/suspend")
    assert org["id"] not in {
        row["id"] for row in await call(w, "GET", "/organizations")
    }
    await call(w, "GET", f"/organizations/{org['id']}", expected=404)
    await call(w, "POST", f"/admin/organizations/{org['id']}/activate")
    await call(w, "POST", f"/admin/organizations/{org['id']}/archive")
    await call(w, "POST", f"/admin/organizations/{org['id']}/activate", expected=409)


@pytest.mark.parametrize("action", ["approve", "request-revision", "reject"])
async def test_review_permission_required_for_applications(workflow, action):
    w = workflow
    org = await organization(w)
    row = await application(w, org["id"])
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/{action}",
        {"comment": "Test"},
        as_user="volunteer",
        expected=403,
    )


async def test_application_revision_rejection_cancellation_and_duplicates(workflow):
    w = workflow
    org = await organization(w)
    row = await application(w, org["id"])
    await call(
        w,
        "POST",
        "/coordinator-applications",
        {
            "application_type": "ORGANIZATION",
            "organization_id": org["id"],
            "reason": "Duplicate",
        },
        as_user="applicant",
        expected=409,
    )
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/request-revision",
        {"comment": "Provide experience"},
    )
    await call(
        w,
        "PATCH",
        f"/me/coordinator-applications/{row['id']}",
        {"experience": "Community work"},
        as_user="applicant",
    )
    await call(
        w,
        "POST",
        f"/me/coordinator-applications/{row['id']}/resubmit",
        as_user="applicant",
    )
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/reject",
        {"comment": "Not selected"},
    )
    another = await application(w, org["id"])
    await call(
        w,
        "POST",
        f"/me/coordinator-applications/{another['id']}/cancel",
        as_user="applicant",
    )
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{another['id']}/approve",
        {},
        expected=409,
    )
    assert (
        await call(
            w, "GET", f"/me/coordinator-applications/{row['id']}", as_user="applicant"
        )
    )["status"] == "REJECTED"


async def test_existing_volunteer_becomes_coordinator_without_new_account(workflow):
    w = workflow
    org = await organization(w)
    before = await w["db"].scalar(select(func.count()).select_from(User))
    await approve_coordinator(w, org["id"], as_user="volunteer")
    assert await w["db"].scalar(select(func.count()).select_from(User)) == before
    roles = set(
        (
            await w["db"].scalars(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == w["users"]["volunteer"])
            )
        ).all()
    )
    assert {"VOLUNTEER", "CLUSTER_COORDINATOR"} <= roles


async def test_dzongkhag_application_rejects_other_geography_and_grants_scope(workflow):
    w = workflow
    invalid = str(uuid.uuid4())
    await call(
        w,
        "POST",
        "/coordinator-applications",
        {
            "application_type": "ADMINISTRATIVE_AREA",
            "administrative_area_id": invalid,
            "reason": "Test",
        },
        as_user="applicant",
        expected=422,
    )
    row = await approve_coordinator(w, area=True)
    assignment = await w["db"].scalar(
        select(ACA).where(ACA.user_id == w["users"]["applicant"])
    )
    assert str(assignment.administrative_area_id) == w[
        "area"
    ] and assignment.source_application_id == uuid.UUID(row["id"])
    await call(
        w,
        "POST",
        f"/admin/administrative-area-coordinator-assignments/{assignment.id}/deactivate",
    )
    assert not assignment.is_active and assignment.ended_at


async def test_membership_primary_and_scope_verification(workflow):
    w = workflow
    first = await organization(w)
    second = await organization(w, "Second Affiliation")
    await approve_coordinator(w, first["id"])
    membership = await call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": first["id"]},
        as_user="volunteer",
        expected=201,
    )
    assert membership["status"] == "PENDING"
    await call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{membership['id']}/approve",
        as_user="applicant",
    )
    another = await member(w, second["id"])
    primaries = list(
        (
            await w["db"].scalars(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == w["users"]["volunteer"],
                    OrganizationMembership.status == "ACTIVE",
                    OrganizationMembership.is_primary.is_(True),
                )
            )
        ).all()
    )
    assert len(primaries) == 1 and str(primaries[0].id) == another["id"]
    await call(
        w,
        "POST",
        f"/me/organization-memberships/{membership['id']}/make-primary",
        as_user="volunteer",
    )
    await call(
        w,
        "POST",
        f"/me/organization-memberships/{membership['id']}/leave",
        as_user="volunteer",
    )


async def test_coordinator_role_without_assignment_has_no_scope(workflow):
    w = workflow
    org = await organization(w)
    await member(w, org["id"])
    row = await consent(w, org["id"])
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    w["db"].add(UserRole(user_id=w["users"]["applicant"], role_id=role.id))
    await w["db"].commit()
    assert (
        await call(w, "GET", "/coordinator/volunteer-consents", as_user="applicant")
        == []
    )
    await call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{row['id']}",
        as_user="applicant",
        expected=403,
    )


async def test_deactivated_assignment_loses_consent_authority(workflow):
    w = workflow
    org = await organization(w)
    await approve_coordinator(w, org["id"])
    await member(w, org["id"])
    row = await consent(w, org["id"])
    assignment = await w["db"].scalar(
        select(OCA).where(OCA.user_id == w["users"]["applicant"])
    )
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{assignment.id}/deactivate",
    )
    await call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{row['id']}",
        as_user="applicant",
        expected=403,
    )


async def test_application_approval_rolls_back_role_assignment_and_audit(
    workflow, monkeypatch
):
    from app.modules.coordinators.services import assignments

    w = workflow
    org = await organization(w)
    row = await application(w, org["id"])
    audit_before = await w["db"].scalar(select(func.count()).select_from(AuditLog))
    original = assignments.emit

    async def fail(db, actor, kind, *args, **kwargs):
        if kind == "user_role":
            raise RuntimeError("Injected audit failure")
        return await original(db, actor, kind, *args, **kwargs)

    monkeypatch.setattr(assignments, "emit", fail)
    with pytest.raises(RuntimeError):
        await call(
            w, "POST", f"/admin/coordinator-applications/{row['id']}/approve", {}
        )
    stored = await w["db"].get(CoordinatorApplication, uuid.UUID(row["id"]))
    assert stored.status == "PENDING"
    assert (
        await w["db"].scalar(
            select(OCA.id).where(OCA.user_id == w["users"]["applicant"])
        )
        is None
    )
    assert (
        await w["db"].scalar(select(func.count()).select_from(AuditLog)) == audit_before
    )


async def test_email_verification_is_one_time_and_does_not_grant_coordinator(workflow):
    w = workflow
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    challenge = await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    assert challenge["development_token"] and challenge["delivery_status"] == "QUEUED"
    await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {"verification_id": challenge["verification_id"], "token": "x" * 64},
        as_user="applicant",
        expected=400,
    )
    confirmed = await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {
            "verification_id": challenge["verification_id"],
            "token": challenge["development_token"],
        },
        as_user="applicant",
    )
    assert confirmed["email_verified"]
    await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {
            "verification_id": challenge["verification_id"],
            "token": challenge["development_token"],
        },
        as_user="applicant",
        expected=400,
    )
    assert (
        await w["db"].scalar(
            select(OCA.id).where(OCA.user_id == w["users"]["applicant"])
        )
        is None
    )


async def test_basic_applicant_registration_never_assigns_volunteer_or_coordinator(
    workflow,
):
    w = workflow
    body = {
        "email": "new-applicant@workflow.example.com",
        "username": "new-applicant",
        "password": "new-applicant-password-123",
        "first_name": "New",
        "last_name": "Applicant",
    }
    row = await call(
        w, "POST", "/auth/register", body, as_user="anonymous", expected=201
    )
    await call(w, "POST", "/auth/register", body, as_user="anonymous", expected=409)
    codes = set(
        (
            await w["db"].scalars(
                select(Role.code)
                .join(UserRole, UserRole.role_id == Role.id)
                .where(UserRole.user_id == uuid.UUID(row["id"]))
            )
        ).all()
    )
    assert codes == {"APPLICANT"}


async def test_new_workflow_seeders_are_idempotent(workflow):
    w = workflow
    before = await w["db"].scalar(select(func.count()).select_from(OrganizationType))
    assert await seed_types(w["db"]) == 0
    assert (
        await w["db"].scalar(select(func.count()).select_from(OrganizationType))
        == before
        == 6
    )
    assert {"APPLICANT", "CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"} <= set(
        (await w["db"].scalars(select(Role.code))).all()
    )
    assert (
        await w["db"].scalar(select(Role.id).where(Role.code == "COORDINATOR")) != None
    )


@pytest.mark.parametrize(
    "path,method,body",
    [
        (
            "/organization-registration-requests",
            "POST",
            {
                "organization_name": "Anonymous",
                "organization_type_id": "11111111-1111-4111-8111-111111111111",
            },
        ),
        (
            "/coordinator-applications",
            "POST",
            {
                "application_type": "ORGANIZATION",
                "organization_id": "11111111-1111-4111-8111-111111111111",
                "reason": "test",
            },
        ),
        ("/me/volunteer-consent", "GET", None),
        ("/admin/coordinator-applications", "GET", None),
    ],
)
async def test_protected_endpoints_require_authentication(workflow, path, method, body):
    await call(workflow, method, path, body, as_user="anonymous", expected=401)


async def test_volunteer_directory_is_scoped_without_guardian_data(workflow):
    w = workflow
    org = await organization(w)
    other = await organization(w, "Unrelated school")
    await approve_coordinator(w, org["id"])
    await member(w, org["id"])
    await member(w, other["id"], as_user="other_volunteer")
    rows = await call(w, "GET", "/coordinator/volunteers", as_user="applicant")
    assert [r["user_id"] for r in rows] == [str(w["users"]["volunteer"])]
    assert "guardian_name" not in rows[0] and "email" not in rows[0]
    detail = await call(
        w,
        "GET",
        f"/coordinator/volunteers/{w['users']['volunteer']}",
        as_user="applicant",
    )
    assert detail["profile"]["first_name"] == "Volunteer"
    await call(
        w,
        "GET",
        f"/coordinator/volunteers/{w['users']['other_volunteer']}",
        as_user="applicant",
        expected=403,
    )
    assert len(await call(w, "GET", "/admin/volunteers")) == 2


async def test_area_consent_fallback_only_when_enabled_and_cluster_absent(workflow):
    w = workflow
    org = await organization(w)
    await approve_coordinator(w, area=True)
    await member(w, org["id"])
    row = await consent(w, org["id"])
    path = f"/coordinator/volunteer-consents/{row['id']}"
    await call(w, "GET", path, as_user="applicant", expected=403)
    w["settings"].onboarding_consent_fallback = "ADMIN_AND_AREA"
    assert (await call(w, "GET", path, as_user="applicant"))["id"] == row["id"]
    await approve_coordinator(w, org["id"], as_user="other_applicant")
    await call(w, "POST", path + "/verify", {}, as_user="applicant", expected=403)
    await call(w, "POST", path + "/verify", {}, as_user="other_applicant")


async def test_expired_role_or_future_assignment_cannot_review_consent(workflow):
    w = workflow
    org = await organization(w)
    await approve_coordinator(w, org["id"])
    await member(w, org["id"])
    row = await consent(w, org["id"])
    assignment = await w["db"].scalar(
        select(OCA).where(OCA.user_id == w["users"]["applicant"])
    )
    assignment.started_at = now() + timedelta(days=1)
    await w["db"].commit()
    await call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{row['id']}",
        as_user="applicant",
        expected=403,
    )
    assignment = await w["db"].scalar(
        select(OCA).where(OCA.user_id == w["users"]["applicant"])
    )
    assignment.started_at = now() - timedelta(days=1)
    role_id = await w["db"].scalar(
        select(Role.id).where(Role.code == "CLUSTER_COORDINATOR")
    )
    relation = await w["db"].get(UserRole, (w["users"]["applicant"], role_id))
    relation.expires_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    await call(
        w,
        "GET",
        f"/coordinator/volunteer-consents/{row['id']}",
        as_user="applicant",
        expected=403,
    )


async def test_unverified_applicant_and_required_document_are_policy_gates(workflow):
    w = workflow
    org = await organization(w)
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    body = {
        "application_type": "ORGANIZATION",
        "organization_id": org["id"],
        "reason": "test",
    }
    await call(
        w, "POST", "/coordinator-applications", body, as_user="applicant", expected=403
    )
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = now()
    await w["db"].commit()
    w["settings"].onboarding_require_coordinator_documents = True
    await call(
        w, "POST", "/coordinator-applications", body, as_user="applicant", expected=422
    )
    body["supporting_file_id"] = await ready_document(
        w, "applicant", "COORDINATOR_DOCUMENT"
    )
    await call(
        w, "POST", "/coordinator-applications", body, as_user="applicant", expected=201
    )


@pytest.mark.parametrize(
    "purpose,owner,expected",
    [
        ("GENERAL_PRIVATE_DOCUMENT", "volunteer", 422),
        ("GUARDIAN_CONSENT", "other_volunteer", 404),
    ],
)
async def test_consent_rejects_wrong_purpose_and_foreign_file(
    workflow, purpose, owner, expected
):
    w = workflow
    doc = await ready_document(w, owner, purpose)
    await call(
        w,
        "POST",
        "/me/volunteer-consent",
        {
            "guardian_name": "Test",
            "guardian_relationship": "Parent",
            "guardian_phone": "123",
            "document_file_id": doc,
        },
        as_user="volunteer",
        expected=expected,
    )
    assert (await w["db"].get(File, uuid.UUID(doc))).is_temporary


async def test_profile_and_independent_membership_policies(workflow):
    w = workflow
    w["settings"].onboarding_allow_independent_volunteers = True
    w["settings"].onboarding_consent_policy = "NONE"
    assert (await call(w, "GET", "/me/volunteer-eligibility", as_user="volunteer"))[
        "eligible_for_participation"
    ]
    await call(
        w,
        "PATCH",
        "/me/profile",
        {"date_of_birth": "2007-10-07", "location_id": w["area"]},
        as_user="volunteer",
    )
    details = await call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"skills": [" First aid "], "interests": ["Nature"]},
        as_user="volunteer",
    )
    assert details["skills"] == ["First aid"]
    await call(
        w,
        "PATCH",
        "/me/profile",
        {"status": "ACTIVE"},
        as_user="volunteer",
        expected=422,
    )
    await call(
        w,
        "PATCH",
        "/me/volunteer-profile",
        {"skills": ["test"]},
        as_user="applicant",
        expected=403,
    )
    w["settings"].organization_membership_requires_verification = False
    org = await organization(w)
    membership = await call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": org["id"]},
        as_user="volunteer",
        expected=201,
    )
    assert membership["status"] == "ACTIVE"


async def test_multiple_coordinator_policy_keeps_one_primary(workflow):
    w = workflow
    org = await organization(w)
    await approve_coordinator(w, org["id"])
    second = await application(w, org["id"], as_user="other_applicant")
    path = f"/admin/coordinator-applications/{second['id']}/approve"
    await call(w, "POST", path, {}, expected=409)
    w["settings"].onboarding_allow_multiple_coordinators = True
    await call(w, "POST", path, {})
    rows = list(
        await w["db"].scalars(
            select(OCA).where(OCA.organization_id == uuid.UUID(org["id"]))
        )
    )
    assert len(rows) == 2 and sum(r.is_primary for r in rows) == 1


async def test_file_promotion_and_consent_rollback_together(workflow, monkeypatch):
    from app.modules.volunteers.services import consents

    w = workflow
    document = await ready_document(w)

    async def fail(*args, **kwargs):
        raise RuntimeError("Injected audit failure")

    monkeypatch.setattr(consents, "emit", fail)
    from app.modules.onboarding.services.common import WorkflowActor
    from app.modules.volunteers.schemas import ConsentCreate

    actor = WorkflowActor(
        w["users"]["volunteer"],
        frozenset({"files.view_own"}),
        frozenset({"VOLUNTEER"}),
        True,
    )
    with pytest.raises(RuntimeError, match="Injected audit failure"):
        await consents.submit(
            w["db"],
            actor,
            ConsentCreate(
                guardian_name="Test",
                guardian_relationship="Parent",
                guardian_phone="123",
                document_file_id=document,
            ),
            w["files"],
        )
    assert (await w["db"].get(File, uuid.UUID(document))).is_temporary
    from app.modules.volunteers.models import VolunteerConsent

    assert (
        await w["db"].scalar(
            select(VolunteerConsent.id).where(
                VolunteerConsent.volunteer_user_id == w["users"]["volunteer"]
            )
        )
        is None
    )


async def test_area_proposal_delegation_remains_explicit_and_scoped(workflow):
    w = workflow
    await approve_coordinator(w, area=True)
    request = await call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "organization_name": "Area-reviewed school",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
        as_user="other_applicant",
        expected=201,
    )
    path = f"/admin/organization-registration-requests/{request['id']}/approve"
    await call(w, "POST", path, {}, as_user="applicant", expected=403)
    w["settings"].onboarding_area_can_review_organizations = True
    assert any(
        r["id"] == request["id"]
        for r in await call(
            w, "GET", "/admin/organization-registration-requests", as_user="applicant"
        )
    )
    await call(w, "POST", path, {}, as_user="applicant")
    request = await call(
        w,
        "POST",
        "/organization-registration-requests",
        {"organization_name": "No area school", "organization_type_id": w["type"]},
        as_user="other_applicant",
        expected=201,
    )
    await call(
        w,
        "POST",
        f"/admin/organization-registration-requests/{request['id']}/approve",
        {},
        as_user="applicant",
        expected=403,
    )


async def test_rejected_consent_and_affiliation_remain_historical(workflow):
    w = workflow
    org = await organization(w)
    membership = await call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": org["id"]},
        as_user="volunteer",
        expected=201,
    )
    await call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{membership['id']}/reject",
        {"comment": "Please confirm affiliation"},
    )
    retained = await w["db"].get(OrganizationMembership, uuid.UUID(membership["id"]))
    assert retained.status == "REMOVED"
    first = await consent(w)
    await call(
        w,
        "POST",
        f"/admin/volunteer-consents/{first['id']}/reject",
        {"comment": "Wrong consent form"},
    )
    second = await consent(w)
    assert second["id"] != first["id"]
    from app.modules.volunteers.models import VolunteerConsent

    assert (
        await w["db"].get(VolunteerConsent, uuid.UUID(first["id"]))
    ).status == "REJECTED"
    assert (await call(w, "GET", "/me/volunteer-consent", as_user="volunteer"))[
        "id"
    ] == second["id"]


async def test_manual_appointment_requires_explicit_policy(workflow):
    w = workflow
    org = await organization(w)
    path = f"/admin/organizations/{org['id']}/coordinators/{w['users']['applicant']}/assign"
    await call(w, "POST", path, {}, expected=403)
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    assigned = await call(w, "POST", path, {})
    assert (
        assigned["source"] == "ADMIN_MANUAL"
        and assigned["source_application_id"] is None
    )
    await call(w, "POST", path, {}, expected=409)


async def test_email_challenge_owner_expiry_and_cooldown(workflow):
    from app.modules.onboarding.models import EmailVerification

    w = workflow
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    challenge = await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    assert challenge["delivery_status"] == "QUEUED"
    await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant", expected=429
    )
    body = {
        "verification_id": challenge["verification_id"],
        "token": challenge["development_token"],
    }
    await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        body,
        as_user="other_applicant",
        expected=400,
    )
    record = await w["db"].get(
        EmailVerification, uuid.UUID(challenge["verification_id"])
    )
    record.created_at = now() - timedelta(days=1)
    record.expires_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        body,
        as_user="applicant",
        expected=400,
    )
    assert (await w["db"].get(User, w["users"]["applicant"])).email_verified_at is None


async def test_default_verification_response_never_returns_a_token(workflow):
    w = workflow
    w["settings"].email_verification_debug_tokens = False
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    challenge = await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    assert (
        challenge["development_token"] is None
        and challenge["delivery_status"] == "QUEUED"
    )
    from app.modules.onboarding.models import WorkflowEvent

    events = await w["db"].scalars(
        select(WorkflowEvent).where(
            WorkflowEvent.topic == "email.VERIFICATION_REQUESTED"
        )
    )
    for event in events:
        assert set(event.payload) == {"verification_id", "user_id"}
        assert event.delivered_at is None


@pytest.mark.parametrize(
    "path",
    [
        "/admin/organization-registration-requests",
        "/admin/coordinator-applications",
        "/coordinator/volunteer-consents",
    ],
)
async def test_submission_filters_require_timezone(workflow, path):
    await call(
        workflow, "GET", path + "?submitted_from=2026-10-06T00:00:00", expected=422
    )
    assert (
        await call(workflow, "GET", path + "?submitted_from=2026-10-06T00:00:00Z") == []
    )
