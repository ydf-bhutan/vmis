"""Turning a finished draft into a profile."""

import uuid
from datetime import date

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.files.services import FileService
from app.modules.locations.models import Country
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
from app.modules.organizations.schemas.registration import OrganizationRequestCreate
from app.modules.organizations.services.memberships import apply_profile_affiliation
from app.modules.organizations.services.registration import apply_submission
from app.modules.portfolios.models import ProfileSetupDraft as Draft
from app.modules.portfolios.schemas.drafts import ProfileDraftData
from app.modules.portfolios.schemas.portfolio import (
    PortfolioRead,
    PortfolioSetupPersonal,
)
from app.modules.portfolios.services.draft_views import audit, identifier, own
from app.modules.portfolios.services.portfolios import portfolio_view
from app.modules.users.models import User
from app.modules.volunteers.repositories import consents as volunteer_repo
from app.modules.volunteers.schemas.consent import ConsentCreate, ConsentUpdate
from app.modules.volunteers.schemas.profile import (
    PersonalProfileUpdate,
    VolunteerProfileUpdate,
)
from app.modules.volunteers.services import consents
from app.modules.volunteers.services.eligibility import age_on, requires_consent
from app.modules.volunteers.services.profiles import (
    apply_personal_update,
    apply_programme_update,
)
from app.modules.volunteers.services.registration import (
    apply_submission as apply_volunteer_application,
)
from app.shared.dates import business_today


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
                and (
                    not join_volunteer
                    or view.eligibility.volunteer_role
                    or view.eligibility.application_status == "PENDING"
                )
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
                        personal.nationalityCountryId, "country of nationality"
                    ),
                    "cid_status": personal.cidStatus or None,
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
            profile = await apply_personal_update(
                db,
                actor,
                PersonalProfileUpdate(**validated.model_dump(exclude_unset=True)),
            )
            qualification_id = identifier(
                personal.highestQualificationId, "qualification"
            )
            if qualification_id != profile.qualification_id:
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
                if country.is_bhutan and (location is None or not location.dzongkhag):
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
                            if location and country.is_bhutan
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
                await apply_volunteer_application(db, actor, user, settings)
            await apply_draft_consent(
                db,
                actor,
                row,
                data,
                settings,
                files,
                validated.date_of_birth,
                consent_organization_id,
                applying=join_volunteer,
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
        await audit(db, actor, row, "DRAFT_COMPLETED")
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
    *,
    applying: bool = False,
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
    if not actor.volunteer_enrolled and not applying:
        if not provided:
            return
        await consents.require_consent_submission_access(db, actor)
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
