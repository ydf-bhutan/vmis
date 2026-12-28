"""Portfolios are shared across programme roles, private, and account-isolated."""

import uuid

import pytest
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError

from app.modules.audit.ingestion import drain_batch
from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.locations.models import Country, Location
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import OrganizationMembership
from app.modules.permissions.models import Permission
from app.modules.qualifications.models.qualification import Qualification
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest.mark.parametrize("owner", ["volunteer", "applicant"])
async def test_personal_and_organization_steps_complete_without_programme_details(
    workflow, owner
):
    w = workflow
    body = {"personal": complete_body(w["country"])["personal"]}
    personal = await flows.call(w, "PUT", "/me/portfolio", body, as_user=owner)
    assert personal["participation"] is None
    assert personal["organization_setup"]["complete"]
    assert not personal["organization_setup"]["required"]
    organization = await flows.organization(w, "Profile organization step")
    before_roles = list(
        await w["db"].scalars(
            select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
        )
    )
    for _ in range(2):
        saved = await flows.call(
            w,
            "PUT",
            "/me/portfolio/organization",
            {"organization_id": organization["id"]},
            as_user=owner,
        )
        assert saved["membership"]["status"] == "PENDING"
        assert saved["organization_setup"]["complete"]
        assert saved["participation"] is None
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


async def test_profile_affiliation_reuses_active_secondary_and_preserves_policy(
    workflow,
):
    w = workflow
    organization = await flows.organization(w, "Existing secondary profile affiliation")
    organization_id = uuid.UUID(organization["id"])
    row = OrganizationMembership(
        user_id=w["users"]["applicant"],
        organization_id=organization_id,
        is_primary=False,
        status="ACTIVE",
    )
    w["db"].add(row)
    await w["db"].commit()
    row_id = row.id
    result = await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": str(organization_id)},
        as_user="applicant",
    )
    assert result["membership"]["status"] == "ACTIVE"
    rows = list(
        await w["db"].scalars(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == w["users"]["applicant"]
            )
        )
    )
    assert len(rows) == 1 and rows[0].id == row_id and rows[0].is_primary


async def test_pending_organization_request_counts_as_submitted_profile_information(
    workflow,
):
    w = workflow
    request = await flows.call(
        w,
        "POST",
        "/organization-registration-requests",
        {
            "organization_name": "Profile pending school",
            "registration_status": "NOT_REGISTERED",
            "organization_type_id": w["type"],
            "location_id": w["area"],
        },
        as_user="applicant",
        expected=201,
    )
    saved = await flows.call(w, "GET", "/me/portfolio", as_user="applicant")
    assert saved["organization_setup"]["complete"]
    assert saved["organization_setup"]["pending_request_id"] == request["id"]
    assert saved["membership"] is None
    assert saved["participation"] is None


async def test_profile_organization_honors_independent_and_verification_policies(
    workflow,
):
    w = workflow
    w["settings"].onboarding_allow_independent_volunteers = True
    view = await flows.call(w, "GET", "/me/portfolio", as_user="applicant")
    assert (
        view["organization_setup"]["complete"]
        and not view["organization_setup"]["required"]
    )
    w["settings"].organization_membership_requires_verification = False
    organization = await flows.organization(w, "Profile no-review-policy organization")
    saved = await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": organization["id"]},
        as_user="applicant",
    )
    assert saved["membership"]["status"] == "ACTIVE"
    assert not any(role["code"] == "VOLUNTEER" for role in saved["roles"])


async def test_profile_organization_rejects_foreign_owner_and_reviewer_fields(workflow):
    w = workflow
    organization = await flows.organization(w, "Profile organization permission test")
    for extra in [
        {"user_id": str(w["users"]["admin"])},
        {"status": "ACTIVE"},
        {"approved_by_user_id": str(w["users"]["admin"])},
    ]:
        await flows.call(
            w,
            "PUT",
            "/me/portfolio/organization",
            {"organization_id": organization["id"], **extra},
            as_user="applicant",
            expected=422,
        )
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": organization["id"]},
        as_user="anonymous",
        expected=401,
    )
    role_id = await w["db"].scalar(select(Role.id).where(Role.code == "USER"))
    permission_id = await w["db"].scalar(
        select(Permission.id).where(Permission.code == "account.self_service")
    )
    await w["db"].execute(
        delete(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id,
        )
    )
    await w["db"].commit()
    await flows.call(
        w,
        "PUT",
        "/me/portfolio/organization",
        {"organization_id": organization["id"]},
        as_user="applicant",
        expected=403,
    )


def complete_body(country_id, **participation):
    return {
        "personal": {
            "first_name": "  Complete  ",
            "nationality_country_id": country_id,
            "cid_status": "NO_CID",
            "last_name": "Profile",
            "date_of_birth": "2000-01-01",
            "gender": "OTHER",
            "phone": "+975 17 234 567",
        },
        "participation": {
            "motivation": "Help my community",
            **participation,
        },
    }


@pytest.mark.parametrize("owner", ["volunteer", "applicant"])
async def test_complete_profile_saves_all_sections_without_changing_access(
    workflow, owner
):
    w = workflow
    qualification = Qualification(name="Complete profile qualification")
    w["db"].add(qualification)
    await w["db"].commit()
    qualification_id = qualification.id
    before = list(
        await w["db"].scalars(
            select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
        )
    )
    body = complete_body(
        w["country"],
        qualification_id=str(qualification_id),
        education_details="University studies",
    )
    result = await flows.call(w, "PUT", "/me/portfolio", body, as_user=owner)
    assert result["account"]["first_name"] == "Complete"
    assert result["profile"]["last_name"] == "Profile"
    assert result["profile"]["phone"] == "+97517234567"
    assert result["participation"]["qualification_id"] == str(qualification_id)
    assert result["participation"]["education_details"] == "University studies"
    assert (
        list(
            await w["db"].scalars(
                select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
            )
        )
        == before
    )
    # Repeating a save updates the same one-to-one programme record.
    repeated = await flows.call(w, "PUT", "/me/portfolio", body, as_user=owner)
    assert repeated["participation"]["id"] == result["participation"]["id"]
    assert (
        repeated["participation"]["created_at"] == result["participation"]["created_at"]
    )
    assert (
        await w["db"].scalar(
            select(func.count())
            .select_from(UserProfile)
            .where(
                UserProfile.user_id == w["users"][owner],
                UserProfile.programme_id.is_not(None),
            )
        )
        == 1
    )
    saved = await flows.call(w, "GET", "/me/portfolio", as_user=owner)
    assert saved["profile"]["date_of_birth"] == "2000-01-01"
    assert saved["participation"]["motivation"] == "Help my community"


async def test_complete_profile_rolls_back_all_sections_and_events_on_catalog_failure(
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
    audit_count = await w["db"].scalar(select(func.count()).select_from(AuditOutbox))
    event_count = await w["db"].scalar(select(func.count()).select_from(WorkflowEvent))
    await flows.call(
        w,
        "PUT",
        "/me/portfolio",
        complete_body(w["country"], qualification_id=str(uuid.uuid4())),
        as_user="applicant",
        expected=422,
    )
    assert (
        await w["db"].execute(
            select(UserProfile.first_name, UserProfile.phone).where(
                UserProfile.user_id == owner
            )
        )
    ).one() == original
    assert (
        await w["db"].scalar(
            select(UserProfile.programme_id).where(UserProfile.user_id == owner)
        )
        is None
    )
    assert (
        await w["db"].scalar(select(func.count()).select_from(AuditOutbox))
        == audit_count
    )
    assert (
        await w["db"].scalar(select(func.count()).select_from(WorkflowEvent))
        == event_count
    )


async def test_complete_profile_requires_owner_permissions_and_rejects_privilege_fields(
    workflow,
):
    w = workflow
    for section, key, value in [
        ("personal", "username", "changed-user"),
        ("personal", "user_id", str(w["users"]["admin"])),
        ("participation", "status", "APPROVED"),
        ("participation", "roles", ["ADMIN"]),
        ("personal", "phone", "123"),
        ("personal", "first_name", "   "),
    ]:
        body = complete_body(w["country"])
        body[section][key] = value
        await flows.call(
            w, "PUT", "/me/portfolio", body, as_user="applicant", expected=422
        )
    body = complete_body(w["country"])
    del body["personal"]["date_of_birth"]
    await flows.call(w, "PUT", "/me/portfolio", body, as_user="applicant", expected=422)
    await flows.call(
        w,
        "PUT",
        "/me/portfolio",
        complete_body(w["country"]),
        as_user="anonymous",
        expected=401,
    )
    role_id = await w["db"].scalar(select(Role.id).where(Role.code == "USER"))
    permission_id = await w["db"].scalar(
        select(Permission.id).where(Permission.code == "account.self_service")
    )
    await w["db"].execute(
        delete(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id,
        )
    )
    await w["db"].commit()
    await flows.call(
        w,
        "PUT",
        "/me/portfolio",
        complete_body(w["country"]),
        as_user="applicant",
        expected=403,
    )


async def test_current_address_hierarchy_and_phone_persist_with_country_integrity(
    workflow,
):
    w = workflow
    area = await w["db"].get(Location, uuid.UUID(w["area"]))
    country = await w["db"].get(Country, area.country_id)
    india = await w["db"].scalar(select(Country).where(Country.name == "India"))
    india_id = india.id
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/personal",
        {
            "country_id": str(country.id),
            "location_id": str(area.id),
            "phone": "+91 98765 43210",
        },
        as_user="volunteer",
    )
    result = await flows.call(w, "GET", "/me/portfolio", as_user="volunteer")
    assert result["country"]["is_bhutan"] is True
    assert result["location_path"][-1]["id"] == str(area.id)
    assert result["profile"]["phone"] == "+919876543210"
    # The persisted columns explicitly represent current address geography.
    stored = (
        await w["db"].execute(
            text(
                "SELECT current_country_id, current_location_id, phone FROM user_profiles WHERE user_id=:id"
            ),
            {"id": w["users"]["volunteer"]},
        )
    ).one()
    assert stored == (country.id, area.id, "+919876543210")
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/personal",
        {
            "country_id": str(india_id),
            "location_id": str(area.id),
        },
        as_user="volunteer",
        expected=422,
    )
    with pytest.raises(IntegrityError, match="fk_user_profiles_location_country"):
        async with w["db"].begin_nested():
            await w["db"].execute(
                update(UserProfile)
                .where(UserProfile.user_id == w["users"]["volunteer"])
                .values(country_id=india_id)
            )
    # Changing country removes the old country's hierarchy, without requiring text.
    result = await flows.call(
        w,
        "PATCH",
        "/me/portfolio/personal",
        {
            "country_id": str(india_id),
        },
        as_user="volunteer",
    )
    assert result["country_id"] == str(india_id)
    assert result["location_id"] is None


@pytest.mark.parametrize("owner", ["volunteer", "applicant"])
async def test_owners_persist_canonical_programme_fields_without_gaining_roles(
    workflow, owner
):
    w = workflow
    qualification = Qualification(name="Portfolio test qualification")
    w["db"].add(qualification)
    await w["db"].commit()
    before = list(
        await w["db"].scalars(
            select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
        )
    )
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/participation",
        {
            "qualification_id": str(qualification.id),
            "motivation": "Serve my community",
        },
        as_user=owner,
    )
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/personal",
        {"address_text": "Portfolio-only address"},
        as_user=owner,
    )
    result = await flows.call(
        w, "GET", "/me/portfolio?user_id=" + str(w["users"]["admin"]), as_user=owner
    )
    assert result["account"]["id"] == str(w["users"][owner])
    assert result["participation"]["qualification_id"] == str(qualification.id)
    assert result["participation"]["qualification"] == qualification.name
    assert result["profile"]["address_text"] == "Portfolio-only address"
    assert (
        list(
            await w["db"].scalars(
                select(UserRole.role_id).where(UserRole.user_id == w["users"][owner])
            )
        )
        == before
    )
    account = await flows.call(w, "GET", "/me/account", as_user=owner)
    assert not {
        "profile",
        "membership",
        "volunteer_profile",
        "participation",
    }.intersection(account)
    assert "Serve my community" not in str(account)
    response = await w["client"].get(
        "/api/v1/me/portfolio", headers=w["headers"][owner]
    )
    assert response.headers["cache-control"] == "no-store"


async def test_portfolio_rejects_privilege_and_identity_fields(workflow):
    for path, body in [
        ("personal", {"first_name": "Another name"}),
        ("personal", {"user_id": str(uuid.uuid4())}),
        ("participation", {"status": "APPROVED"}),
        ("participation", {"qualification_id": str(uuid.uuid4())}),
        ("participation", {"skills": ["a"] * 51}),
    ]:
        # Missing catalog references produce a safe validation error.
        await flows.call(
            workflow,
            "PATCH",
            "/me/portfolio/" + path,
            body,
            as_user="applicant",
            expected=422,
        )


async def test_directory_permissions_and_scope_are_required(workflow):
    w = workflow
    target = str(w["users"]["volunteer"])
    account_reader = Role(
        code="PORTFOLIO_TEST_ACCOUNT_READER", name="Portfolio account reader"
    )
    w["db"].add(account_reader)
    await w["db"].flush()
    permission = await w["db"].scalar(
        select(Permission).where(Permission.code == "accounts.view")
    )
    w["db"].add_all(
        [
            RolePermission(role_id=account_reader.id, permission_id=permission.id),
        ]
    )
    await w["db"].commit()
    await assign_account_role(w["db"], w["users"]["other_volunteer"], account_reader)
    await w["db"].commit()
    # Account administration rights alone do not reveal programme records.
    account = await flows.call(w, "GET", f"/users/{target}", as_user="other_volunteer")
    assert "qualification" not in account and "motivation" not in account
    await flows.call(
        w,
        "GET",
        f"/admin/volunteers/{target}/portfolio",
        as_user="other_volunteer",
        expected=403,
    )
    await flows.call(
        w,
        "GET",
        f"/admin/coordinators/{target}/portfolio",
        as_user="other_volunteer",
        expected=403,
    )
    await flows.call(w, "GET", f"/admin/volunteers/{target}/portfolio", as_user="admin")
    await flows.call(
        w,
        "GET",
        f"/admin/coordinators/{target}/portfolio",
        as_user="admin",
        expected=404,
    )
    # A scoped role without a live assignment must not retain directory access.
    role = await w["db"].scalar(select(Role).where(Role.code == "CLUSTER_COORDINATOR"))
    await assign_account_role(w["db"], w["users"]["applicant"], role)
    await w["db"].commit()
    await flows.call(
        w,
        "GET",
        f"/coordinator/volunteers/{target}/portfolio",
        as_user="applicant",
        expected=404,
    )
    await flows.call(w, "GET", "/me/portfolio", as_user="anonymous", expected=401)


async def test_portfolio_unique_per_user(workflow):
    w = workflow
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/participation",
        {"motivation": "First"},
        as_user="applicant",
    )
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/participation",
        {"motivation": "Second"},
        as_user="applicant",
    )
    rows = list(
        await w["db"].scalars(
            select(UserProfile).where(UserProfile.user_id == w["users"]["applicant"])
        )
    )
    assert len(rows) == 1 and rows[0].motivation == "Second"
    assert rows[0].programme_id is not None


async def test_coordinator_uses_portfolio_and_cannot_submit_incomplete_details(
    workflow,
):
    w = workflow
    org = await flows.organization(w)
    profile = await w["db"].get(UserProfile, w["users"]["applicant"])
    profile.phone = None
    await w["db"].commit()
    body = {
        "application_type": "ORGANIZATION",
        "organization_id": org["id"],
        "reason": "Support the community",
    }
    await flows.call(
        w, "POST", "/coordinator-applications", body, as_user="applicant", expected=422
    )
    await flows.call(
        w,
        "PATCH",
        "/me/portfolio/personal",
        {"phone": "+97517123456"},
        as_user="applicant",
    )
    await flows.approve_coordinator(w, org["id"])
    result = await flows.call(w, "GET", "/me/portfolio", as_user="applicant")
    assert result["organization_assignments"][0]["scope_name"] == org["name"]
    assert result["organization_assignments"][0]["is_current"]


async def test_admin_account_contract_cannot_edit_programme_data(workflow):
    w = workflow
    target = str(w["users"]["volunteer"])
    account = await flows.call(w, "GET", f"/users/{target}")
    assert not {
        "phone",
        "date_of_birth",
        "qualification",
        "volunteer_term",
        "organization",
        "motivation",
    }.intersection(account)
    identity = {
        "email": account["email"],
        "first_name": "Updated",
        "last_name": "Identity",
    }
    for key, value in [
        ("qualification", "Degree"),
        ("organization", "Unreviewed organization"),
        ("volunteer_term", "1 year"),
        ("motivation", "Secret motivation"),
    ]:
        await flows.call(
            w, "PUT", f"/users/{target}", {**identity, key: value}, expected=422
        )
    updated = await flows.call(w, "PUT", f"/users/{target}", identity)
    assert updated["full_name"] == "Updated Identity"
    assert updated["roles"] == account["roles"]


async def test_administrator_reads_and_edits_any_profile(workflow):
    w = workflow
    db = w["db"]
    target = w["users"]["applicant"]
    path = f"/admin/users/{target}/portfolio"
    own = (await flows.call(w, "GET", "/me/portfolio", as_user="admin"))["profile"]
    personal = complete_body(w["country"])["personal"]
    changes = {key: personal[key] for key in ("date_of_birth", "gender", "phone")}
    saved = await flows.call(
        w,
        "PATCH",
        path,
        {
            "personal": {
                **changes,
                "nationality_country_id": w["country"],
                "cid_status": "HAS_CID",
                "cid": "11223344556",
            },
            "participation": {"education_details": "Class 12"},
        },
    )
    assert saved["account"]["id"] == str(target)
    assert saved["profile"]["cid"] == "11223344556"
    assert saved["participation"]["education_details"] == "Class 12"
    reread = await flows.call(w, "GET", path)
    assert reread["profile"] == saved["profile"]
    # The administrator's own profile is untouched; the audit names the editor.
    assert (await flows.call(w, "GET", "/me/portfolio", as_user="admin"))[
        "profile"
    ] == own
    await db.commit()
    await drain_batch(db)
    audit = await db.scalar(
        select(AuditLog).where(
            AuditLog.entity_type == "user_profile", AuditLog.entity_id == target
        )
    )
    assert audit.actor_user_id == w["users"]["admin"]
    assert "11223344556" not in str(audit.changes)
    # A failed section rolls back the whole save.
    await flows.call(
        w,
        "PATCH",
        path,
        {
            "personal": {"marital_status": "Married"},
            "participation": {"qualification_id": str(uuid.uuid4())},
        },
        expected=422,
    )
    assert (await flows.call(w, "GET", path))["profile"]["marital_status"] is None
    detail = await flows.call(w, "GET", f"/users/{target}")
    assert detail["can_manage_profile"] is True


async def test_private_profile_requires_the_administrator_role(workflow):
    w = workflow
    db = w["db"]
    target = w["users"]["applicant"]
    path = f"/admin/users/{target}/portfolio"
    await flows.call(w, "GET", path, as_user="volunteer", expected=403)
    role = Role(code="ACCOUNT_STAFF", name="Account staff")
    db.add(role)
    await db.flush()
    for permission_id in await db.scalars(
        select(Permission.id).where(
            Permission.code.in_(("accounts.view", "accounts.manage"))
        )
    ):
        db.add(RolePermission(role_id=role.id, permission_id=permission_id))
    await assign_account_role(db, w["users"]["volunteer"], role)
    await db.commit()
    detail = await flows.call(w, "GET", f"/users/{target}", as_user="volunteer")
    assert detail["can_manage_profile"] is False
    await flows.call(w, "GET", path, as_user="volunteer", expected=403)
    await flows.call(
        w,
        "PATCH",
        path,
        {"personal": {"marital_status": "Single"}},
        as_user="volunteer",
        expected=403,
    )
    await flows.call(w, "GET", f"/admin/users/{uuid.uuid4()}/portfolio", expected=404)
