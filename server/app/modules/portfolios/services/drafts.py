from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    lock_users,
    mutation,
)
from app.modules.organizations.models import OrganizationRegistrationRequest
from app.modules.organizations.services.logos import attach_logo
from app.modules.portfolios.models import ProfileSetupDraft as Draft
from app.modules.portfolios.schemas.drafts import ProfileDraftSave
from app.modules.portfolios.services.draft_views import audit, identifier, own
from app.modules.qualifications.models.qualification import Qualification
from app.modules.users.models import UserProfile
from app.modules.volunteers.models import VolunteerConsent
from app.modules.volunteers.services import consents
from app.shared.draft_limits import validate_draft_size


async def save(
    db: AsyncSession, actor: WorkflowActor, data: ProfileDraftSave, files: FileService
) -> Draft:
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await own(db, actor, lock=True)
        values = data.data.model_dump(exclude_none=True, mode="json")
        personal = values["personal"]
        if "cid" not in data.data.personal.model_fields_set:
            profile = await db.get(UserProfile, actor.user_id)
            personal["cid"] = profile.cid if profile and profile.cid else ""
        if "highestQualificationId" not in data.data.personal.model_fields_set:
            existing = (
                await db.execute(
                    select(UserProfile.qualification_id, Qualification.name)
                    .outerjoin(
                        Qualification,
                        Qualification.id == UserProfile.qualification_id,
                    )
                    .where(UserProfile.user_id == actor.user_id)
                )
            ).first()
            personal["highestQualificationId"] = (
                str(existing.qualification_id)
                if existing and existing.qualification_id
                else ""
            )
        qualification_id = identifier(
            personal.get("highestQualificationId", ""), "qualification"
        )
        qualification = (
            await db.get(Qualification, qualification_id) if qualification_id else None
        )
        if qualification_id and qualification is None:
            raise HTTPException(422, "Selected qualification is unavailable")
        personal["highestQualificationName"] = (
            qualification.name if qualification else ""
        )
        if row is not None and data.version != row.version:
            # Recover an ambiguous successful save without overwriting a newer edit.
            if (
                row.version == data.version + 1
                and row.data == values
                and row.step == data.step
                and row.organization_request_id == data.organization_request_id
                and row.supporting_file_id == data.supporting_file_id
                and row.organization_logo_file_id == data.organization_logo_file_id
                and row.consent_file_id == data.consent_file_id
            ):
                return row
            raise HTTPException(
                409,
                "This draft changed in another session. Reload the saved draft before saving again.",
            )
        if row is None and data.version != 0:
            raise HTTPException(
                409,
                "This draft was finished or removed in another session. Reload before saving again.",
            )
        if data.organization_request_id:
            request = await db.get(
                OrganizationRegistrationRequest, data.organization_request_id
            )
            if request is None or request.applicant_user_id != actor.user_id:
                raise HTTPException(404, "Organization request not found")
        if (
            str(data.organization_logo_file_id or "")
            != data.data.organization.organizationLogoFileId
        ):
            raise HTTPException(422, "Organization logo reference does not match draft")
        await attach_logo(files, actor, data.organization_logo_file_id)
        if data.supporting_file_id and data.data.organization.registrationStatus in {
            "NOT_REGISTERED",
            "EXEMPT",
        }:
            raise HTTPException(
                422,
                "A registration certificate is only needed for registered Organizations / Institutions",
            )
        if data.supporting_file_id:
            await files.promote_file(
                actor,
                data.supporting_file_id,
                allowed_purposes={
                    "ORGANIZATION_DOCUMENT",
                    "ORGANIZATION_REGISTRATION_CERTIFICATE",
                },
            )
        if data.data.consent and data.data.consent.currentConsentId:
            current = await db.get(VolunteerConsent, data.data.consent.currentConsentId)
            if current is None or current.volunteer_user_id != actor.user_id:
                raise HTTPException(404, "Consent not found")
        if data.consent_file_id:
            if not data.join_volunteer:
                await consents.require_consent_submission_access(db, actor)
            if data.data.consent is None:
                raise HTTPException(
                    422, "Include guardian details with the consent document"
                )
            await files.promote_file(
                actor, data.consent_file_id, allowed_purposes={"GUARDIAN_CONSENT"}
            )
        if row is None:
            row = Draft(user_id=actor.user_id, version=0)
            db.add(row)
        validate_draft_size(values)
        row.data = values
        row.step = data.step
        row.organization_request_id = data.organization_request_id
        row.supporting_file_id = data.supporting_file_id
        row.organization_logo_file_id = data.organization_logo_file_id
        row.consent_file_id = data.consent_file_id
        row.version += 1
        await db.flush()
        await audit(db, actor, row, "DRAFT_SAVED")
    return row


async def discard(db: AsyncSession, actor: WorkflowActor, version: int) -> None:
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = found(await own(db, actor, lock=True), "Profile draft")
        if row.version != version:
            raise HTTPException(
                409,
                "This draft changed in another session. Reload it before discarding.",
            )
        await audit(db, actor, row, "DRAFT_DISCARDED")
        await db.delete(row)
