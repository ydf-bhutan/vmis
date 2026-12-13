import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.locations.models import Country
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.repositories import current_consent
from app.modules.volunteers.repositories.applications import latest_application
from app.modules.volunteers.schemas import VolunteerEligibility
from app.shared.dates import business_today


def age_on(birth_date: date, today: date) -> int:
    return (
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day))
    )


def requires_consent(settings: Settings, age: int | None) -> bool:
    if settings.onboarding_consent_policy == "NONE":
        return False
    if settings.onboarding_consent_policy == "ALL":
        return True
    return age is None or age < settings.onboarding_consent_age_threshold


async def calculate(
    db: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    *,
    include_application: bool = False,
) -> VolunteerEligibility:
    from app.modules.onboarding.services.review_policy import effective_settings

    settings = await effective_settings(db, settings)
    user = await db.get(User, user_id)
    profile = await db.get(UserProfile, user_id)
    enrolled = bool(user and user.volunteer_enrolled_at)
    application = await latest_application(db, user_id) if include_application else None
    consent = await current_consent(db, user_id)
    membership = await db.scalar(
        select(OrganizationMembership)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.is_primary.is_(True),
            OrganizationMembership.status.in_(
                ["ACTIVE", "PENDING", "REVISION_REQUIRED"]
            ),
            Organization.status == "ACTIVE",
        )
        .order_by(
            (OrganizationMembership.status == "ACTIVE").desc(),
            OrganizationMembership.created_at.desc(),
            OrganizationMembership.id,
        )
    )
    age = (
        age_on(profile.date_of_birth, business_today())
        if profile and profile.date_of_birth
        else None
    )
    needed = bool(
        enrolled or (application and application.status == "PENDING")
    ) and requires_consent(settings, age)
    active = bool(user and user.status == UserStatus.ACTIVE)
    email = bool(user and user.email_verified_at)
    nationality = (
        await db.get(Country, profile.nationality_country_id)
        if profile and profile.nationality_country_id
        else None
    )
    complete = bool(
        profile
        and profile.first_name
        and profile.date_of_birth
        and profile.gender
        and profile.phone
        and nationality
        and nationality.is_active
        and (not nationality.is_bhutan or profile.cid_status in {"HAS_CID", "NO_CID"})
    )
    reasons = []
    for condition, reason in [
        (active, "ACCOUNT_NOT_ACTIVE"),
        (email, "EMAIL_NOT_VERIFIED"),
        (enrolled, "VOLUNTEER_ROLE_NOT_ASSIGNED"),
        (complete, "PROFILE_INCOMPLETE"),
    ]:
        if not condition:
            reasons.append(reason)
    if not settings.onboarding_allow_independent_volunteers and (
        membership is None or membership.status != "ACTIVE"
    ):
        reasons.append("ORGANIZATION_MEMBERSHIP_NOT_ACTIVE")
    if needed and (consent is None or consent.status != "VERIFIED"):
        reasons.append("PARENT_GUARDIAN_CONSENT_NOT_VERIFIED")
    return VolunteerEligibility(
        account_active=active,
        email_verified=email,
        volunteer_role=enrolled,
        profile_complete=complete,
        age=age,
        organization_membership_status=membership.status if membership else None,
        consent_required=needed,
        consent_status=consent.status if consent else None,
        eligible_for_participation=not reasons,
        blocking_reasons=reasons,
        application_status=application.status if application else None,
        application_review_comment=application.review_comment
        if application and application.status == "REJECTED"
        else None,
    )
