from tests.support import onboarding as fixture_support

pytestmark = fixture_support.pytestmark

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.modules.audit.models import AuditOutbox
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.files.models import File
from app.modules.locations.models import Location
from app.modules.onboarding.services.common import now
from app.modules.onboarding.services.email_verification import token_for
from app.modules.organizations.models import (
    OrganizationMembership,
    OrganizationType,
)
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User
from app.modules.volunteers.models import VolunteerConsentAction
from app.seeders.seed_organization_types import seed as seed_types
from tests.support.onboarding import (
    BASE,
    application,
    approve_coordinator,
    call,
    consent,
    member,
    organization,
    ready_document,
)


async def test_own_application_summaries_and_detail_are_separate(workflow):
    w = workflow
    org = await organization(w)
    submitted = await application(w, org["id"])
    area = await application(w, area=True)
    path = "/me/coordinator-applications"
    headers = w["headers"]["applicant"]

    page_ids = []
    for page in (1, 2):
        response = await w["client"].get(
            BASE + path, params={"page": page, "page_size": 1}, headers=headers
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["meta"]["total_items"] == 2
        assert len(result["data"]) == 1
        summary = result["data"][0]
        assert set(summary) == {
            "id",
            "application_type",
            "status",
            "submitted_at",
            "has_psea_certificate",
            "psea_status",
        }
        assert summary["has_psea_certificate"] is False
        page_ids.append(summary["id"])
    assert set(page_ids) == {submitted["id"], area["id"]}

    filtered = await call(
        w,
        "GET",
        path + "?status=PENDING&application_type=ORGANIZATION",
        as_user="applicant",
    )
    assert [row["id"] for row in filtered] == [submitted["id"]]
    assert await call(w, "GET", path, as_user="volunteer") == []

    detail_path = f"{path}/{submitted['id']}"
    detail = await call(w, "GET", detail_path, as_user="applicant")
    assert detail["reason"] == submitted["reason"]
    assert detail["supporting_file_id"] == submitted["supporting_file_id"]
    assert detail["actions"]
    await call(w, "GET", detail_path, as_user="volunteer", expected=404)


async def test_missing_organization_and_coordinator_are_separate_approvals(workflow):
    w = workflow
    req = await call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "registration_status": "NOT_REGISTERED",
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
        {
            "registration_status": "NOT_REGISTERED",
            "organization_name": "Historical Request",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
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
    body = {
        "registration_status": "NOT_REGISTERED",
        "organization_name": "Duplicate Request",
        "organization_type_id": w["type"],
        "location_id": w["area"],
    }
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
            "registration_status": "NOT_REGISTERED",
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
    await call(w, "DELETE", f"/admin/organizations/{org['id']}")
    await call(w, "POST", f"/admin/organizations/{org['id']}/activate", expected=404)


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
            "supporting_file_id": await ready_document(
                w, "applicant", "COORDINATOR_DOCUMENT"
            ),
        },
        as_user="applicant",
        expected=409,
    )
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/request-revision",
        {"comment": "Clarify your reason for applying"},
    )
    await call(
        w,
        "PATCH",
        f"/me/coordinator-applications/{row['id']}",
        {"reason": "I can organize and support local volunteering activities."},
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
    assert roles == {"CLUSTER_COORDINATOR"}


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


async def test_dzongkhag_coordinator_directory_is_read_only_and_local(workflow):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    child_location = await w["db"].scalar(
        select(Location.id)
        .where(Location.parent_id == uuid.UUID(w["area"]), Location.is_active.is_(True))
        .order_by(Location.id)
        .limit(1)
    )
    other_location = await w["db"].scalar(
        select(Location.id).where(Location.id == uuid.UUID(w["other_area"]))
    )
    assert child_location and other_location
    assignments = []
    for name, location in [
        ("Assigned Dzongkhag School", child_location),
        ("Outside Dzongkhag School", other_location),
    ]:
        org = await call(
            w,
            "POST",
            "/admin/organizations",
            {
                "name": name,
                "organization_type_id": w["type"],
                "location_id": str(location),
                "registration_status": "NOT_REGISTERED",
            },
            expected=201,
        )
        assignments.append(
            await call(
                w,
                "POST",
                f"/admin/organizations/{org['id']}/coordinators/{w['users']['other_applicant']}/assign",
                {},
            )
        )
    row = await application(w, area=True)
    await call(w, "POST", f"/admin/coordinator-applications/{row['id']}/approve", {})

    path = "/admin/coordinators/scoped"
    results = await call(w, "GET", path, as_user="applicant")
    assert [(r["id"], r["organization_name"]) for r in results] == [
        (assignments[0]["id"], "Assigned Dzongkhag School")
    ]
    assert set(results[0]) == {
        "id",
        "organization_name",
        "full_name",
        "started_at",
        "verified_volunteer_hours",
        "verified_coordinator_hours",
    }
    assert await call(w, "GET", f"{path}?search=Outside", as_user="applicant") == []
    await call(w, "GET", path, as_user="other_applicant", expected=403)
    await call(w, "GET", "/admin/coordinators", as_user="applicant", expected=403)
    await call(
        w,
        "GET",
        f"/admin/coordinators/{w['users']['other_applicant']}",
        as_user="applicant",
        expected=403,
    )
    area_assignment = await w["db"].scalar(
        select(ACA.id).where(ACA.user_id == w["users"]["applicant"])
    )
    await call(
        w,
        "POST",
        f"/admin/administrative-area-coordinator-assignments/{area_assignment}/deactivate",
    )
    await call(w, "GET", path, as_user="applicant", expected=403)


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
        {"version": membership["version"]},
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
    await assign_account_role(w["db"], w["users"]["applicant"], role)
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


async def test_ending_last_assignment_removes_only_assignment_granted_role(workflow):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    first_org = await organization(w)
    second_org = await organization(w, "Second assignment organization")
    user_id = w["users"]["applicant"]

    async def assign(org):
        return await call(
            w,
            "POST",
            f"/admin/organizations/{org['id']}/coordinators/{user_id}/assign",
            {},
        )

    first = await assign(first_org)
    second = await assign(second_org)
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    relation = await w["db"].get(UserRole, (user_id, role.id), populate_existing=True)
    assert relation.granted_by_assignment
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{first['id']}/deactivate",
    )
    assert (
        await w["db"].get(UserRole, (user_id, role.id), populate_existing=True)
        is not None
    )
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{second['id']}/deactivate",
    )
    assert (
        await w["db"].get(UserRole, (user_id, role.id), populate_existing=True) is None
    )
    assert await w["db"].get(OCA, uuid.UUID(first["id"])) is not None
    user_role = await w["db"].scalar(select(Role).where(Role.code == "USER"))
    assert await w["db"].get(UserRole, (user_id, user_role.id)) is not None


async def test_last_assignment_returns_independent_coordinator_to_user(workflow):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    user_id = w["users"]["applicant"]
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    await assign_account_role(w["db"], user_id, role)
    await w["db"].commit()
    org = await organization(w)
    assigned = await call(
        w, "POST", f"/admin/organizations/{org['id']}/coordinators/{user_id}/assign", {}
    )
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{assigned['id']}/deactivate",
    )
    relation = await w["db"].get(UserRole, (user_id, role.id), populate_existing=True)
    assert relation is None
    user_role = await w["db"].scalar(select(Role).where(Role.code == "USER"))
    assert await w["db"].get(UserRole, (user_id, user_role.id)) is not None


async def test_coordinator_type_can_change_only_after_ending_the_existing_appointment(
    workflow,
):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    user_id = w["users"]["applicant"]
    org = await organization(w)
    organization_assignment = await call(
        w, "POST", f"/admin/organizations/{org['id']}/coordinators/{user_id}/assign", {}
    )
    await call(
        w,
        "POST",
        f"/admin/administrative-areas/{w['area']}/coordinators/{user_id}/assign",
        {},
        expected=409,
    )
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{organization_assignment['id']}/deactivate",
    )
    area_assignment = await call(
        w,
        "POST",
        f"/admin/administrative-areas/{w['area']}/coordinators/{user_id}/assign",
        {},
    )
    await call(
        w,
        "POST",
        f"/admin/administrative-area-coordinator-assignments/{area_assignment['id']}/deactivate",
    )
    area_role = await w["db"].scalar(
        select(Role).where(Role.code == "DZONGKHAG_COORDINATOR")
    )
    org_role = await w["db"].scalar(
        select(Role).where(Role.code == "CLUSTER_COORDINATOR")
    )
    assert (
        await w["db"].get(UserRole, (user_id, area_role.id), populate_existing=True)
        is None
    )
    assert (
        await w["db"].get(UserRole, (user_id, org_role.id), populate_existing=True)
        is None
    )


async def test_role_revocation_failure_rolls_back_assignment_end(workflow, monkeypatch):
    from app.modules.coordinators.services import assignments

    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    user_id = w["users"]["applicant"]
    org = await organization(w)
    assigned = await call(
        w, "POST", f"/admin/organizations/{org['id']}/coordinators/{user_id}/assign", {}
    )
    original = assignments.emit

    async def fail(db, actor, kind, identifier, action, **kwargs):
        if kind == "user_role" and action == "ROLE_REVOKED":
            raise RuntimeError("Injected audit failure")
        return await original(db, actor, kind, identifier, action, **kwargs)

    monkeypatch.setattr(assignments, "emit", fail)
    with pytest.raises(RuntimeError):
        await call(
            w,
            "POST",
            f"/admin/organization-coordinator-assignments/{assigned['id']}/deactivate",
        )
    stored = await w["db"].get(OCA, uuid.UUID(assigned["id"]), populate_existing=True)
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    assert stored.is_active
    assert (
        await w["db"].get(UserRole, (user_id, role.id), populate_existing=True)
        is not None
    )


async def test_application_approval_rolls_back_role_assignment_and_audit(
    workflow, monkeypatch
):
    from app.modules.coordinators.services import assignments

    w = workflow
    org = await organization(w)
    row = await application(w, org["id"])
    audit_before = await w["db"].scalar(select(func.count()).select_from(AuditOutbox))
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
        await w["db"].scalar(select(func.count()).select_from(AuditOutbox))
        == audit_before
    )


async def test_email_verification_is_one_time_and_does_not_grant_coordinator(workflow):
    w = workflow
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    await fixture_support.use_verification_session(w)
    challenge = await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    assert (
        "development_token" not in challenge
        and challenge["delivery_status"] == "QUEUED"
    )
    await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {"verification_id": challenge["verification_id"], "code": "invalid"},
        as_user="applicant",
        expected=422,
    )
    confirmed = await call(
        w,
        "POST",
        "/auth/email-verification/confirm",
        {
            "verification_id": challenge["verification_id"],
            "code": token_for(uuid.UUID(challenge["verification_id"]), w["settings"]),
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
            "code": token_for(uuid.UUID(challenge["verification_id"]), w["settings"]),
        },
        as_user="applicant",
        expected=401,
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
    assert codes == {"USER"}


async def test_new_workflow_seeders_are_idempotent(workflow):
    w = workflow
    before = await w["db"].scalar(select(func.count()).select_from(OrganizationType))
    assert await seed_types(w["db"]) == 0
    assert (
        await w["db"].scalar(select(func.count()).select_from(OrganizationType))
        == before
        == 6
    )
    assert {
        "ADMIN",
        "USER",
        "VOLUNTEER",
        "CLUSTER_COORDINATOR",
        "DZONGKHAG_COORDINATOR",
    } == set(
        await w["db"].scalars(select(Role.code).where(Role.is_system_role.is_(True)))
    )


@pytest.mark.parametrize(
    "path,method,body",
    [
        (
            "/organization-registration-requests",
            "POST",
            {
                "registration_status": "NOT_REGISTERED",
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
    filtered = await call(
        w,
        "GET",
        f"/coordinator/volunteers?organization_id={org['id']}",
        as_user="applicant",
    )
    assert [r["user_id"] for r in filtered] == [str(w["users"]["volunteer"])]
    await call(
        w,
        "GET",
        f"/coordinator/volunteers?organization_id={other['id']}",
        as_user="applicant",
        expected=404,
    )
    global_filtered = await call(
        w, "GET", f"/admin/volunteers?organization_id={other['id']}"
    )
    assert [r["user_id"] for r in global_filtered] == [
        str(w["users"]["other_volunteer"])
    ]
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
    assert {row["user_id"] for row in await call(w, "GET", "/admin/volunteers")} == {
        str(w["users"][name]) for name in ("volunteer", "other_volunteer")
    }


async def test_area_consent_fallback_only_when_enabled_and_cluster_absent(workflow):
    w = workflow
    org = await organization(w)
    await approve_coordinator(w, area=True)
    await member(w, org["id"])
    row = await consent(w, org["id"])
    path = f"/coordinator/volunteer-consents/{row['id']}"
    await call(w, "GET", path, as_user="applicant", expected=403)
    policy = await call(w, "GET", "/admin/onboarding-settings")
    policy.pop("updated_at")
    policy["consent_fallback"] = "ADMIN_AND_AREA"
    await call(w, "PUT", "/admin/onboarding-settings", policy)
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
        w, "POST", "/coordinator-applications", body, as_user="applicant", expected=401
    )
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = now()
    await w["db"].commit()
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
            "guardian_phone": "+97517123456",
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
        {"motivation": " First aid "},
        as_user="volunteer",
    )
    assert details["motivation"] == "First aid"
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
        {"motivation": "test"},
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


async def test_own_organizations_combines_membership_and_live_assignment(workflow):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    first = await organization(w, "First school")
    second = await organization(w, "Second school")
    await member(w, first["id"], as_user="volunteer")
    assignments = []
    for org in (first, second):
        assignments.append(
            await call(
                w,
                "POST",
                f"/admin/organizations/{org['id']}/coordinators/{w['users']['volunteer']}/assign",
                {},
            )
        )
    rows = await call(
        w, "GET", "/me/organizations?page=1&page_size=1", as_user="volunteer"
    )
    assert len(rows) == 1
    assert rows[0]["organization_id"] == first["id"]
    assert rows[0]["membership"] is not None
    assert rows[0]["coordinator"] is True
    second_page = await call(
        w, "GET", "/me/organizations?page=2&page_size=1", as_user="volunteer"
    )
    assert second_page[0]["organization_id"] == second["id"]
    assert second_page[0]["membership"] is None
    filtered = await call(
        w, "GET", "/me/organizations?status=ACTIVE", as_user="volunteer"
    )
    assert [row["organization_id"] for row in filtered] == [first["id"]]
    assert await call(w, "GET", "/me/organizations", as_user="other_applicant") == []
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{assignments[0]['id']}/deactivate",
        {},
    )
    rows = await call(w, "GET", "/me/organizations", as_user="volunteer")
    first_row = next(row for row in rows if row["organization_id"] == first["id"])
    assert first_row["membership"] is not None
    assert first_row["coordinator"] is False
    assert first_row["can_manage"] is False
    await call(
        w,
        "POST",
        f"/admin/organization-coordinator-assignments/{assignments[1]['id']}/deactivate",
        {},
    )
    area_assignment = await call(
        w,
        "POST",
        f"/admin/administrative-areas/{w['area']}/coordinators/{w['users']['volunteer']}/assign",
        {},
    )
    areas = await call(w, "GET", "/me/coordinator-areas", as_user="volunteer")
    assert [area["id"] for area in areas] == [w["area"]]
    assert (
        await call(w, "GET", "/me/coordinator-areas", as_user="other_applicant") == []
    )
    await call(
        w,
        "POST",
        f"/admin/administrative-area-coordinator-assignments/{area_assignment['id']}/deactivate",
        {},
    )
    assert await call(w, "GET", "/me/coordinator-areas", as_user="volunteer") == []


async def test_one_coordinator_per_target_and_one_person_can_coordinate_multiple(
    workflow,
):
    w = workflow
    w["settings"].onboarding_allow_manual_coordinator_assignment = True
    first = await organization(w)
    second = await organization(w, "Another Organization")
    user = w["users"]["applicant"]
    other = w["users"]["other_applicant"]
    for org in (first, second):
        await call(
            w,
            "POST",
            f"/admin/organizations/{org['id']}/coordinators/{user}/assign",
            {},
        )
    await call(
        w,
        "POST",
        f"/admin/organizations/{first['id']}/coordinators/{other}/assign",
        {},
        expected=409,
    )
    await call(
        w,
        "POST",
        f"/admin/administrative-areas/{w['area']}/coordinators/{other}/assign",
        {},
    )
    await call(
        w,
        "POST",
        f"/admin/administrative-areas/{w['area']}/coordinators/{user}/assign",
        {},
        expected=409,
    )
    rows = list(
        await w["db"].scalars(
            select(OCA).where(OCA.user_id == user, OCA.is_active.is_(True))
        )
    )
    assert len(rows) == 2

    # Exercise the database constraints independently of the assignment service.
    from datetime import UTC, datetime

    from sqlalchemy.exc import IntegrityError

    from app.modules.coordinators.models.area_assignment import (
        AdministrativeAreaCoordinatorAssignment,
    )

    for assignment in (
        OCA(
            user_id=other,
            organization_id=uuid.UUID(first["id"]),
            started_at=datetime.now(UTC),
        ),
        AdministrativeAreaCoordinatorAssignment(
            user_id=user,
            administrative_area_id=w["area"],
            started_at=datetime.now(UTC),
        ),
    ):
        with pytest.raises(IntegrityError):
            async with w["db"].begin_nested():
                w["db"].add(assignment)
                await w["db"].flush()


async def test_file_promotion_and_consent_rollback_together(workflow, monkeypatch):
    from app.modules.volunteers.services import consents

    w = workflow
    document = await ready_document(w)

    async def fail(*args, **kwargs):
        raise RuntimeError("Injected audit failure")

    monkeypatch.setattr(consents, "emit", fail)
    from app.modules.onboarding.services.common import WorkflowActor
    from app.modules.volunteers.schemas.consent import ConsentCreate

    actor = WorkflowActor(
        w["users"]["volunteer"],
        frozenset({"files.view_own"}),
        frozenset({"USER"}),
        True,
        volunteer_enrolled=True,
    )
    with pytest.raises(RuntimeError, match="Injected audit failure"):
        await consents.submit(
            w["db"],
            actor,
            ConsentCreate(
                guardian_name="Test",
                guardian_relationship="Parent",
                guardian_phone="+97517123456",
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
            "registration_status": "NOT_REGISTERED",
            "organization_name": "Area-reviewed school",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
        as_user="other_applicant",
        expected=201,
    )
    path = f"/admin/organization-registration-requests/{request['id']}/approve"
    await call(w, "POST", path, {}, as_user="applicant", expected=403)
    policy = await call(w, "GET", "/admin/onboarding-settings")
    policy.pop("updated_at")
    policy["area_can_review_organizations"] = True
    await call(w, "PUT", "/admin/onboarding-settings", policy)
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
        {
            "registration_status": "NOT_REGISTERED",
            "organization_name": "School elsewhere",
            "organization_type_id": w["type"],
            "location_id": w["other_area"],
        },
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
        {"version": membership["version"], "comment": "Please confirm affiliation"},
    )
    retained = await w["db"].get(OrganizationMembership, uuid.UUID(membership["id"]))
    assert retained.status == "REJECTED"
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


async def test_replace_assignment_is_atomic_and_obeys_saved_policy(workflow):
    w = workflow
    org = await organization(w)
    policy = await call(w, "GET", "/admin/onboarding-settings")
    payload = {
        key: policy[key]
        for key in (
            "version",
            "review_destination",
            "membership_requires_verification",
            "consent_policy",
            "consent_age_threshold",
        )
    }
    payload.update(
        allow_manual_coordinator_assignment=True,
        allow_independent_volunteers=True,
        require_verified_email_for_applications=False,
        area_can_review_organizations=True,
        consent_fallback="ADMIN_AND_AREA",
    )
    saved = await call(w, "PUT", "/admin/onboarding-settings", payload)
    assert saved["allow_manual_coordinator_assignment"] is True
    reloaded = await call(w, "GET", "/admin/onboarding-settings")
    for key in (
        "allow_independent_volunteers",
        "require_verified_email_for_applications",
        "area_can_review_organizations",
        "consent_fallback",
    ):
        assert reloaded[key] == payload[key]
    options = await call(w, "GET", "/onboarding/options")
    assert options["allow_independent_volunteers"] is True
    assert options["coordinator_email_verification_required"] is False
    assert options["area_can_review_organizations"] is True
    path = f"/admin/organizations/{org['id']}/coordinators/{w['users']['applicant']}/assign"
    original = await call(w, "POST", path, {})
    replacement_path = (
        f"/admin/organization-coordinator-assignments/{original['id']}/replace"
    )
    await call(
        w, "POST", replacement_path, {"user_id": str(uuid.uuid4())}, expected=404
    )
    old = await w["db"].get(OCA, uuid.UUID(original["id"]), populate_existing=True)
    assert old.is_active
    replacement = await call(
        w, "POST", replacement_path, {"user_id": str(w["users"]["other_applicant"])}
    )
    assert replacement["user_id"] == str(w["users"]["other_applicant"])
    assert replacement["is_active"]
    assert "is_primary" not in replacement
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    assert (
        await w["db"].get(
            UserRole, (w["users"]["applicant"], role.id), populate_existing=True
        )
        is None
    )
    assert (
        await w["db"].get(
            UserRole, (w["users"]["other_applicant"], role.id), populate_existing=True
        )
        is not None
    )
    second_path = f"/admin/organizations/{org['id']}/coordinators/{w['users']['volunteer']}/assign"
    await call(w, "POST", second_path, {}, expected=409)
    old = await w["db"].get(OCA, uuid.UUID(original["id"]), populate_existing=True)
    assert not old.is_active and old.ended_at is not None
    await call(
        w,
        "POST",
        replacement_path,
        {"user_id": str(w["users"]["volunteer"])},
        expected=409,
    )


async def test_email_challenge_owner_expiry_and_cooldown(workflow):
    from app.modules.onboarding.models import EmailVerification

    w = workflow
    user = await w["db"].get(User, w["users"]["applicant"])
    user.email_verified_at = None
    await w["db"].commit()
    await fixture_support.use_verification_session(w)
    challenge = await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    assert challenge["delivery_status"] == "QUEUED"
    await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant", expected=429
    )
    body = {
        "verification_id": challenge["verification_id"],
        "code": token_for(uuid.UUID(challenge["verification_id"]), w["settings"]),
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
    await fixture_support.use_verification_session(w)
    challenge = await call(
        w, "POST", "/auth/email-verification/request", as_user="applicant"
    )
    assert (
        "development_token" not in challenge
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
