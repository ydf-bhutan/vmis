"""Real migrated PostgreSQL/API workflows; storage is injected and each test rolls back."""

import uuid
from datetime import date

import pytest_asyncio
from sqlalchemy import select

from app.core.config import get_settings
from app.main import app
from app.modules.auth.services.security import create_access_token
from app.modules.files.models import FileUploadSession
from app.modules.onboarding.services.common import now
from app.modules.organizations.models import (
    OrganizationType,
)
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.seeders.seed_organization_types import seed as seed_types
from app.seeders.seed_rbac import seed as seed_rbac
from tests.support import files as file_tests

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
    admin_role = await db.scalar(select(Role).where(Role.code == "ADMIN"))
    user_role = await db.scalar(select(Role).where(Role.code == "USER"))
    volunteer_role = await db.scalar(select(Role).where(Role.code == "VOLUNTEER"))
    await assign_account_role(db, admin_id, admin_role)
    await assign_account_role(db, vol_id, volunteer_role)
    for uid, label in [(vol_id, "Volunteer"), (admin_id, "Admin")]:
        user = await db.get(User, uid)
        user.email_verified_at = now()
        if uid == vol_id:
            user.volunteer_enrolled_at = now()
        if await db.get(UserProfile, uid) is None:
            db.add(
                UserProfile(
                    user_id=uid,
                    first_name=label,
                    last_name="Test",
                    date_of_birth=date(2008, 10, 7),
                    gender="OTHER",
                    phone="+97517123456",
                )
            )
    users = {}
    for label in ("applicant", "other_applicant", "other_volunteer"):
        user = User(
            email=f"{label}@workflow.example.com",
            username=f"workflow-{label}",
            password_hash=file_tests.geography_tests.password_hash(),
            status=UserStatus.ACTIVE,
            email_verified_at=now(),
            volunteer_enrolled_at=now() if label == "other_volunteer" else None,
        )
        db.add(user)
        await db.flush()
        role = volunteer_role if label == "other_volunteer" else user_role
        db.add(UserRole(user_id=user.id, role_id=role.id))
        db.add(
            UserProfile(
                user_id=user.id,
                first_name=label,
                last_name="Test",
                date_of_birth=date(2008, 10, 7),
                gender="OTHER",
                phone="+97517123456",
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
            "onboarding_allow_public_registration": True,
            "onboarding_allow_independent_volunteers": False,
            "onboarding_consent_fallback": "ADMIN",
            "onboarding_area_can_review_organizations": False,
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
            Country.is_bhutan.is_(True),
            LocationType.code == "DZONGKHAG",
            Location.name == "Thimphu",
        )
    )
    profile = await db.get(UserProfile, vol_id)
    profile.nationality_country_id = area.country_id
    profile.cid_status = "NO_CID"
    await db.commit()
    yield {
        "client": client,
        "db": db,
        "storage": storage,
        "files": files,
        "headers": headers,
        "users": {"admin": admin_id, "volunteer": vol_id, **users},
        "type": str(typ.id),
        "country": str(area.country_id),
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


async def set_permission(w, role_code, code, allowed):
    """Tick or untick one permission for a role, as the role editor would."""
    from app.modules.permissions.models import Permission
    from app.modules.roles.models import RolePermission

    db = w["db"]
    role = await db.scalar(select(Role.id).where(Role.code == role_code))
    permission = await db.scalar(select(Permission.id).where(Permission.code == code))
    grant = await db.get(RolePermission, (role, permission))
    if allowed and grant is None:
        db.add(RolePermission(role_id=role, permission_id=permission))
    elif grant is not None and not allowed:
        await db.delete(grant)
    await db.commit()


async def use_verification_session(w, as_user="applicant"):
    from app.modules.auth.services.verification_session import (
        create_verification_session,
    )

    user = await w["db"].get(User, w["users"][as_user])
    w["headers"][as_user] = {
        "Authorization": "Bearer " + create_verification_session(user, w["settings"])
    }


async def organization(w, name="Workflow Organization"):
    return await call(
        w,
        "POST",
        "/admin/organizations",
        {
            "name": name,
            "organization_type_id": w["type"],
            "location_id": w["area"],
            "registration_status": "NOT_REGISTERED",
        },
        expected=201,
    )


async def application(
    w, org_id=None, *, as_user="applicant", request_id=None, area=False
):
    body = {
        "application_type": "ADMINISTRATIVE_AREA" if area else "ORGANIZATION",
        "reason": "Support VMIS",
        "supporting_file_id": await ready_document(w, as_user, "COORDINATOR_DOCUMENT"),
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
    submitted = await call(
        w,
        "PUT",
        f"/me/coordinator-applications/{row['id']}/psea-certificate",
        {
            "psea_certificate_file_id": await ready_document(
                w, as_user, "COORDINATOR_DOCUMENT"
            )
        },
        as_user=as_user,
    )
    await call(
        w,
        "POST",
        f"/admin/coordinator-applications/{row['id']}/psea-certificate/approve",
        {"version": submitted["psea_version"]},
    )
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


async def member(w, org_id, *, as_user="volunteer", approve=True):
    row = await call(
        w,
        "POST",
        "/me/organization-memberships",
        {"organization_id": org_id},
        as_user=as_user,
        expected=201,
    )
    if not approve:
        return row
    await call(
        w,
        "POST",
        f"/coordinator/organization-memberships/{row['id']}/approve",
        {"version": row["version"]},
    )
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
            "guardian_phone": "+97517123456",
            "document_file_id": document,
            "organization_id": org_id,
        },
        as_user=as_user,
        expected=201,
    )
