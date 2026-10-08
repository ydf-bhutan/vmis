"""Explicitly isolated browser test API; never import this module in the main API."""

import os
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import register_models
from app.db.session import get_db, get_session_factory
from app.main import app
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.files.models import File
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services import FileService
from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
    OrganizationType,
)
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile
from app.modules.volunteers.models import VolunteerConsent, VolunteerProfile
from app.seeders.seed_organization_types import seed as seed_types
from app.seeders.seed_rbac import seed as seed_rbac

settings = get_settings()
url = make_url(settings.database_url)
if (
    os.environ.get("REGISTRATION_BROWSER_VALIDATION") != "true"
    or url.host not in {"localhost", "127.0.0.1"}
    or not any(word in (url.database or "") for word in ["test", "validation"])
):
    raise RuntimeError(
        "Browser validation requires explicit opt-in and a local disposable database"
    )
if settings.email_enabled or settings.storage_enabled:
    raise RuntimeError("Live SMTP and storage must be disabled for browser validation")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from fake_object_storage import FakeObjectStorage

storage = FakeObjectStorage()
configured = settings.model_copy(
    update={
        "s3_private_bucket": "vmis-private",
        "multipart_part_size_bytes": 5 * 1024 * 1024,
        "multipart_upload_threshold_bytes": 6 * 1024 * 1024,
    }
)
prefix = os.environ["REGISTRATION_QA_PREFIX"]
metadata = {}


def files(db: AsyncSession = Depends(get_db)):
    return FileService(db, configured, storage)


app.dependency_overrides[get_file_service] = files


@app.put("/__validation/storage/{bucket}/{key:path}", include_in_schema=False)
async def storage_put(bucket: str, key: str, request: Request):
    if bucket != "vmis-private":
        raise HTTPException(400)
    data = await request.body()
    query = request.query_params
    if "uploadId" in query:
        storage.parts[query["uploadId"]][int(query["partNumber"])] = data
        from fake_object_storage import Stored

        etag = Stored(data, "", {}).etag
    else:
        file_id = request.headers.get("x-amz-meta-file-id", "")
        storage.put(
            bucket,
            key,
            data,
            request.headers.get("content-type", "application/pdf"),
            {"file-id": file_id},
        )
        etag = storage.objects[(bucket, key)].etag
    return Response(
        status_code=200, headers={"ETag": etag, "Access-Control-Expose-Headers": "ETag"}
    )


@app.get("/__validation/info", include_in_schema=False)
async def info():
    return metadata


@app.get("/__validation/state/{username}", include_in_schema=False)
async def state(username: str, db: AsyncSession = Depends(get_db)):
    if not username.startswith(prefix):
        raise HTTPException(403)
    user = await db.scalar(select(User).where(User.username == username))
    if not user:
        raise HTTPException(404)
    profile = await db.get(UserProfile, user.id)
    volunteer = await db.scalar(
        select(VolunteerProfile).where(VolunteerProfile.user_id == user.id)
    )
    roles = list(
        await db.scalars(
            select(Role.code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id)
        )
    )
    applications = list(
        await db.scalars(
            select(CoordinatorApplication).where(
                CoordinatorApplication.applicant_user_id == user.id
            )
        )
    )
    membership = list(
        await db.scalars(
            select(OrganizationMembership).where(
                OrganizationMembership.user_id == user.id
            )
        )
    )
    consent = list(
        await db.scalars(
            select(VolunteerConsent).where(
                VolunteerConsent.volunteer_user_id == user.id
            )
        )
    )
    proposals = list(
        await db.scalars(
            select(OrganizationRegistrationRequest).where(
                OrganizationRegistrationRequest.applicant_user_id == user.id
            )
        )
    )
    return {
        "user_id": str(user.id),
        "roles": roles,
        "first_name": profile.first_name,
        "middle_name": profile.middle_name,
        "last_name": profile.last_name,
        "email_verified": user.email_verified_at is not None,
        "qualification": profile.qualification,
        "marital_status": profile.marital_status,
        "address": profile.address_text,
        "volunteer_term": volunteer.volunteer_term if volunteer else None,
        "motivation": volunteer.motivation if volunteer else None,
        "applications": [
            {
                "id": str(row.id),
                "status": row.status,
                "type": row.application_type,
                "organization_id": str(row.organization_id)
                if row.organization_id
                else None,
                "request_id": str(row.organization_registration_request_id)
                if row.organization_registration_request_id
                else None,
                "supporting_file_id": str(row.supporting_file_id)
                if row.supporting_file_id
                else None,
                "psea_file_id": str(row.psea_certificate_file_id)
                if row.psea_certificate_file_id
                else None,
            }
            for row in applications
        ],
        "memberships": [
            {"id": str(row.id), "status": row.status} for row in membership
        ],
        "consents": [
            {
                "status": row.status,
                "guardian_name": row.guardian_name,
                "document_file_id": str(row.document_file_id),
            }
            for row in consent
        ],
        "organization_requests": [
            {"id": str(row.id), "status": row.status} for row in proposals
        ],
        "files": [
            {
                "id": str(row.id),
                "temporary": row.is_temporary,
                "purpose": row.purpose,
                "status": row.status,
            }
            for row in await db.scalars(
                select(File).where(File.uploaded_by_user_id == user.id)
            )
        ],
    }


async def prepare():
    register_models()
    async with get_session_factory()() as db:
        await seed_rbac(db)
        await seed_types(db)
        district = await db.scalar(
            select(Location)
            .join(LocationType, LocationType.id == Location.location_type_id)
            .join(Country, Country.id == Location.country_id)
            .where(
                LocationType.code == "DZONGKHAG",
                Country.iso2 == "BT",
                Location.name == "Thimphu",
            )
        )
        school = await db.scalar(
            select(OrganizationType).where(OrganizationType.code == "SCHOOL")
        )
        row = Organization(
            name=f"Registration QA school {prefix}",
            organization_type_id=school.id,
            location_id=district.id,
            country_id=district.country_id,
            status="ACTIVE",
        )
        db.add(row)
        await db.commit()
        metadata.update(
            prefix=prefix,
            organization_id=str(row.id),
            organization_name=row.name,
            district_id=str(district.id),
            district_name=district.name,
            organization_type_id=str(school.id),
        )


async def cleanup():
    # Explicitly disposable test data only; no application deletion API is added.
    from app.modules.auth.models import AuthSession
    from app.modules.coordinators.models import (
        AdministrativeAreaCoordinatorAssignment,
        CoordinatorApplicationAction,
        OrganizationCoordinatorAssignment,
    )
    from app.modules.emails.models import EmailJob
    from app.modules.files.models import FileUploadSession
    from app.modules.onboarding.models import AuditLog, EmailVerification, WorkflowEvent
    from app.modules.organizations.models import OrganizationRequestAction
    from app.modules.volunteers.models import VolunteerConsentAction

    async with get_session_factory()() as db:
        user_ids = list(
            await db.scalars(select(User.id).where(User.username.startswith(prefix)))
        )
        app_ids = list(
            await db.scalars(
                select(CoordinatorApplication.id).where(
                    CoordinatorApplication.applicant_user_id.in_(user_ids)
                )
            )
        )
        consent_ids = list(
            await db.scalars(
                select(VolunteerConsent.id).where(
                    VolunteerConsent.volunteer_user_id.in_(user_ids)
                )
            )
        )
        proposal_ids = list(
            await db.scalars(
                select(OrganizationRegistrationRequest.id).where(
                    OrganizationRegistrationRequest.applicant_user_id.in_(user_ids)
                )
            )
        )
        member_ids = list(
            await db.scalars(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id.in_(user_ids)
                )
            )
        )
        file_ids = list(
            await db.scalars(
                select(File.id).where(File.uploaded_by_user_id.in_(user_ids))
            )
        )
        entity_ids = [
            str(i) for i in user_ids + app_ids + consent_ids + proposal_ids + member_ids
        ]
        event_ids = list(
            await db.scalars(
                select(WorkflowEvent.id).where(
                    (WorkflowEvent.recipient_user_id.in_(user_ids))
                    | (WorkflowEvent.payload["entity_id"].astext.in_(entity_ids))
                )
            )
        )
        for model, condition in [
            (EmailJob, EmailJob.workflow_event_id.in_(event_ids)),
            (WorkflowEvent, WorkflowEvent.id.in_(event_ids)),
            (AuditLog, AuditLog.actor_user_id.in_(user_ids)),
            (
                VolunteerConsentAction,
                VolunteerConsentAction.consent_id.in_(consent_ids),
            ),
            (
                CoordinatorApplicationAction,
                CoordinatorApplicationAction.application_id.in_(app_ids),
            ),
            (
                OrganizationRequestAction,
                OrganizationRequestAction.request_id.in_(proposal_ids),
            ),
            (
                OrganizationCoordinatorAssignment,
                OrganizationCoordinatorAssignment.user_id.in_(user_ids),
            ),
            (
                AdministrativeAreaCoordinatorAssignment,
                AdministrativeAreaCoordinatorAssignment.user_id.in_(user_ids),
            ),
            (VolunteerConsent, VolunteerConsent.id.in_(consent_ids)),
            (OrganizationMembership, OrganizationMembership.user_id.in_(user_ids)),
            (CoordinatorApplication, CoordinatorApplication.id.in_(app_ids)),
            (
                OrganizationRegistrationRequest,
                OrganizationRegistrationRequest.id.in_(proposal_ids),
            ),
            (VolunteerProfile, VolunteerProfile.user_id.in_(user_ids)),
            (FileUploadSession, FileUploadSession.file_id.in_(file_ids)),
            (File, File.id.in_(file_ids)),
            (EmailVerification, EmailVerification.user_id.in_(user_ids)),
            (AuthSession, AuthSession.user_id.in_(user_ids)),
            (UserRole, UserRole.user_id.in_(user_ids)),
            (UserProfile, UserProfile.user_id.in_(user_ids)),
            (User, User.id.in_(user_ids)),
            (Organization, Organization.id == uuid.UUID(metadata["organization_id"])),
        ]:
            await db.execute(delete(model).where(condition))
        await db.commit()


original_lifespan = app.router.lifespan_context


@asynccontextmanager
async def validation_lifespan(application):
    await prepare()
    try:
        async with original_lifespan(application):
            yield
    finally:
        await cleanup()


app.router.lifespan_context = validation_lifespan
