import uuid
from dataclasses import replace
from datetime import date

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.files.models import File
from app.modules.files.services import FileService
from app.modules.locations.models import Country
from app.modules.onboarding.models import AuditLog
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    lock_users,
    mutation,
)
from app.modules.organizations.models import (
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.organizations.schemas import OrganizationRequestCreate
from app.modules.organizations.services.logos import attach_logo
from app.modules.organizations.services.memberships import apply_profile_affiliation
from app.modules.organizations.services.registration import apply_submission
from app.modules.portfolios.draft_schemas import (
    ProfileDraftData,
    ProfileDraftRead,
    ProfileDraftSave,
)
from app.modules.portfolios.models import (
    ProfileSetupDraft as Draft,
)
from app.modules.portfolios.models import (
    UserPortfolio,
)
from app.modules.portfolios.schemas import PortfolioRead, PortfolioSetupPersonal
from app.modules.portfolios.services import portfolio_view
from app.modules.qualifications.models.qualification import Qualification
from app.modules.users.models import User, UserProfile
from app.modules.volunteers import repositories as volunteer_repo
from app.modules.volunteers.models import VolunteerConsent
from app.modules.volunteers.schemas import (
    ConsentCreate,
    ConsentUpdate,
    PersonalProfileUpdate,
    VolunteerProfileUpdate,
)
from app.modules.volunteers.services import consents
from app.modules.volunteers.services.eligibility import age_on, requires_consent
from app.modules.volunteers.services.profiles import (
    apply_personal_update,
    apply_programme_update,
)
from app.modules.volunteers.services.registration import ensure_volunteer_access
from app.shared.dates import business_today
from app.shared.draft_limits import validate_draft_size


async def own(
    db: AsyncSession, actor: WorkflowActor, *, lock: bool = False
) -> Draft | None:
    actor.require("profile.read")
    statement = select(Draft).where(Draft.user_id == actor.user_id)
    return await db.scalar(statement.with_for_update() if lock else statement)


async def detail(db: AsyncSession, row: Draft) -> ProfileDraftRead:
    raw_data = dict(row.data)
    raw_personal = dict(raw_data.get("personal", {}))
    if "nationalityCountryId" not in raw_personal:
        identity = await db.get(UserProfile, row.user_id)
        raw_personal["nationalityCountryId"] = (
            str(identity.nationality_country_id)
            if identity and identity.nationality_country_id
            else ""
        )
        raw_personal["cidStatus"] = (
            identity.cid_status if identity and identity.cid_status else ""
        )
        raw_data["personal"] = raw_personal
    if "cid" not in raw_personal:
        profile = await db.get(UserProfile, row.user_id)
        raw_personal["cid"] = profile.cid if profile and profile.cid else ""
        raw_data["personal"] = raw_personal
    if "highestQualificationId" not in raw_personal:
        existing = (
            await db.execute(
                select(UserPortfolio.qualification_id, Qualification.name)
                .outerjoin(
                    Qualification,
                    Qualification.id == UserPortfolio.qualification_id,
                )
                .where(UserPortfolio.user_id == row.user_id)
            )
        ).first()
        raw_personal["highestQualificationId"] = (
            str(existing.qualification_id)
            if existing and existing.qualification_id
            else ""
        )
        raw_personal["highestQualificationName"] = (
            existing.name if existing and existing.name else ""
        )
        raw_data["personal"] = raw_personal
    draft_data = ProfileDraftData.model_validate(raw_data)
    logo = (
        await db.get(File, row.organization_logo_file_id)
        if row.organization_logo_file_id
        else None
    )
    file = (
        await db.get(File, row.supporting_file_id) if row.supporting_file_id else None
    )
    consent_file = (
        await db.get(File, row.consent_file_id) if row.consent_file_id else None
    )
    return ProfileDraftRead.model_validate(row).model_copy(
        update={
            "data": draft_data,
            "supporting_file_name": file.original_filename if file else None,
            "supporting_file_purpose": file.purpose if file else None,
            "organization_logo_file_name": logo.original_filename if logo else None,
            "consent_file_name": consent_file.original_filename
            if consent_file
            else None,
        }
    )


def audit(db: AsyncSession, actor: WorkflowActor, row: Draft, action: str) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor.user_id,
            entity_type="profile_setup_draft",
            entity_id=row.id,
            action=action,
            changes={"version": row.version, "step": row.step},
        )
    )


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
                    select(UserPortfolio.qualification_id, Qualification.name)
                    .outerjoin(
                        Qualification,
                        Qualification.id == UserPortfolio.qualification_id,
                    )
                    .where(UserPortfolio.user_id == actor.user_id)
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
                actor.require_volunteer_enrollment()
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
        audit(db, actor, row, "DRAFT_SAVED")
    return row


def identifier(value: str, label: str) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(422, f"Choose a valid {label}") from None


async def finish(
    db: AsyncSession,
    actor: WorkflowActor,
    version: int,
    settings: Settings,
    files: FileService,
    *,
    join_volunteer: bool = False,
) -> PortfolioRead:
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await own(db, actor, lock=True)
        user = found(await db.get(User, actor.user_id), "User")
        if join_volunteer and not user.email_verified_at:
            raise HTTPException(403, "Verify your email before joining as a volunteer")
        if row is None:
            # Retrying a completed request must not create duplicate affiliations or proposals.
            view = await portfolio_view(db, user, actor, settings)
            if (
                view.profile
                and view.profile.first_name
                and view.profile.date_of_birth
                and view.profile.gender
                and view.profile.phone
                and view.organization_setup.complete
                and (not join_volunteer or view.eligibility.volunteer_role)
            ):
                return view
            raise HTTPException(409, "Save your profile draft before finishing")
        if row.version != version:
            raise HTTPException(
                409,
                "This draft changed in another session. Reload the saved draft before finishing.",
            )
        data = ProfileDraftData.model_validate(row.data)
        personal = data.personal
        org = data.organization
        consent_organization_id = None
        validation_section = "personal"
        try:
            validated = PortfolioSetupPersonal.model_validate(
                {
                    "first_name": personal.firstName,
                    "nationality_country_id": identifier(
                        personal.nationalityCountryId, "nationality country"
                    ),
                    "cid_status": personal.cidStatus or None,
                    "middle_name": personal.middleName.strip() or None,
                    "last_name": personal.lastName.strip() or None,
                    **(
                        {"cid": personal.cid.strip() or None}
                        if "cid" in row.data.get("personal", {})
                        else {}
                    ),
                    "date_of_birth": personal.dateOfBirth,
                    "gender": personal.gender.upper().replace(" ", "_"),
                    "phone": personal.phone,
                    "marital_status": personal.maritalStatus or None,
                    "country_id": identifier(
                        personal.country, "current-address country"
                    ),
                    "location_id": identifier(
                        personal.locationId, "current-address location"
                    ),
                    "address_text": personal.address.strip() or None,
                    "bio": personal.bio.strip() or None,
                }
            )
            await apply_personal_update(
                db,
                actor,
                PersonalProfileUpdate(**validated.model_dump(exclude_unset=True)),
            )
            qualification_id = identifier(
                personal.highestQualificationId, "qualification"
            )
            current_portfolio = await db.scalar(
                select(UserPortfolio).where(UserPortfolio.user_id == actor.user_id)
            )
            if qualification_id != (
                current_portfolio.qualification_id if current_portfolio else None
            ) and (qualification_id or current_portfolio):
                await apply_programme_update(
                    db,
                    actor,
                    VolunteerProfileUpdate.model_validate(
                        {"qualification_id": qualification_id}
                    ),
                )
            validation_section = "organization"
            if org.mode == "existing":
                organization_id = identifier(org.organizationId, "organization")
                if organization_id is not None:
                    current = await db.scalar(
                        select(OrganizationMembership)
                        .where(
                            OrganizationMembership.user_id == actor.user_id,
                            OrganizationMembership.status.in_(
                                ["ACTIVE", "PENDING", "REVISION_REQUIRED"]
                            ),
                        )
                        .order_by(
                            (OrganizationMembership.status == "ACTIVE").desc(),
                            OrganizationMembership.is_primary.desc(),
                            OrganizationMembership.created_at.desc(),
                            OrganizationMembership.id,
                        )
                        .limit(1)
                    )
                    if current is None or current.organization_id != organization_id:
                        await apply_profile_affiliation(
                            db,
                            actor,
                            settings,
                            organization_id,
                            org.applicationMessageHtml or None,
                        )
                consent_organization_id = organization_id
            elif org.mode == "request":
                location = org.requestLocation
                country_id = identifier(
                    location.country if location else "", "organization country"
                )
                if country_id is None:
                    raise HTTPException(422, "Select the new organization's country")
                country = await db.get(Country, country_id)
                if country is None or not country.is_active:
                    raise HTTPException(
                        422, "Selected organization country is unavailable"
                    )
                if country.iso2 == "BT" and (
                    location is None or not location.dzongkhag
                ):
                    raise HTTPException(422, "Select the new organization's Dzongkhag")
                proposal = OrganizationRequestCreate.model_validate(
                    {
                        "organization_name": org.organizationName,
                        "organization_type_id": identifier(
                            org.organizationType, "organization type"
                        ),
                        "country_id": country_id,
                        "location_id": identifier(
                            (location.chiwog or location.gewog or location.dzongkhag)
                            if location and country.iso2 == "BT"
                            else "",
                            "organization location",
                        ),
                        "logo_file_id": row.organization_logo_file_id,
                        "email": org.organizationEmail.strip() or None,
                        "phone": org.organizationPhone.strip() or None,
                        "year_of_establishment": int(
                            org.organizationYearOfEstablishment
                        )
                        if org.organizationYearOfEstablishment.strip().isdigit()
                        else org.organizationYearOfEstablishment.strip() or None,
                        "acronym": org.organizationAcronym.strip() or None,
                        "website_url": org.organizationWebsite.strip() or None,
                        "vision": org.organizationVision.strip() or None,
                        "mission": org.organizationMission.strip() or None,
                        "registration_status": org.registrationStatus,
                        "registration_exemption_reason": (
                            org.registrationExemptionReason.strip() or None
                        )
                        if org.registrationStatus == "EXEMPT"
                        else None,
                        "registration_certificate_file_id": row.supporting_file_id
                        if org.registrationStatus == "REGISTERED"
                        else None,
                    }
                )
                await apply_submission(db, actor, proposal, files)
            elif org.mode == "pending":
                request = (
                    await db.get(
                        OrganizationRegistrationRequest, row.organization_request_id
                    )
                    if row.organization_request_id
                    else None
                )
                if request is None or request.applicant_user_id != actor.user_id:
                    raise HTTPException(404, "Organization request not found")
                if request.status != "PENDING" or request.approved_organization_id:
                    raise HTTPException(
                        409,
                        "Your organization request changed. Choose the listed organization or update your organization details.",
                    )
            validation_section = "consent"
            if join_volunteer:
                if data.consent is None and requires_consent(
                    settings, age_on(validated.date_of_birth, business_today())
                ):
                    raise HTTPException(
                        422, "Provide guardian consent before joining as a volunteer"
                    )
                await ensure_volunteer_access(db, actor, actor.user_id)
                actor = replace(actor, volunteer_enrolled=True)
            await apply_draft_consent(
                db,
                actor,
                row,
                data,
                settings,
                files,
                validated.date_of_birth,
                consent_organization_id,
            )
        except ValidationError as error:
            raise HTTPException(
                422,
                [
                    {
                        "loc": ["body", validation_section, *issue["loc"]],
                        "msg": issue["msg"],
                        "type": issue["type"],
                    }
                    for issue in error.errors(
                        include_input=False, include_context=False, include_url=False
                    )
                ],
            ) from None
        audit(db, actor, row, "DRAFT_COMPLETED")
        await db.delete(row)
        await db.flush()
        result = await portfolio_view(db, user, actor, settings)
    return result


async def apply_draft_consent(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Draft,
    data: ProfileDraftData,
    settings: Settings,
    files: FileService,
    birth_date: date,
    organization_id: uuid.UUID | None,
) -> None:
    """Share the profile transaction; never commit affiliation before consent validation."""
    guardian = data.consent
    # Preserve older draft clients' personal/organization-only completion contract.
    if guardian is None:
        return
    provided = bool(
        row.consent_file_id
        or guardian.guardianName
        or guardian.guardianPhone
        or guardian.guardianRelationship
        or guardian.guardianEmail
        or guardian.currentConsentId
    )
    if not actor.volunteer_enrolled:
        if provided:
            raise HTTPException(403, "Guardian consent requires Volunteer access")
        return
    current = await volunteer_repo.current_consent(db, actor.user_id)
    if (current.id if current else None) != guardian.currentConsentId or (
        current.updated_at if current else None
    ) != guardian.currentConsentUpdatedAt:
        raise HTTPException(
            409,
            "Your consent changed. Reload the saved draft to review its current status before finishing.",
        )
    if current and current.status in {"PENDING", "VERIFIED"}:
        return
    needed = requires_consent(settings, age_on(birth_date, business_today()))
    if not needed:
        return
    document = row.consent_file_id or (
        current.document_file_id
        if current and current.status == "REVISION_REQUIRED"
        else None
    )
    if document is None:
        raise HTTPException(
            422, "Upload the signed guardian consent form before finishing your profile"
        )
    validated = ConsentCreate.model_validate(
        {
            "guardian_name": guardian.guardianName,
            "guardian_relationship": guardian.guardianRelationship,
            "guardian_phone": guardian.guardianPhone,
            "guardian_email": guardian.guardianEmail.strip() or None,
            "document_file_id": document,
            "organization_id": organization_id,
        }
    )
    if current and current.status == "REVISION_REQUIRED":
        await consents.apply_edit(
            db,
            actor,
            ConsentUpdate.model_validate(
                validated.model_dump(exclude={"organization_id"})
            ),
            files,
        )
        await consents.apply_resubmit(db, actor)
    else:
        await consents.apply_submit(db, actor, validated, files)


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
        audit(db, actor, row, "DRAFT_DISCARDED")
        await db.delete(row)
