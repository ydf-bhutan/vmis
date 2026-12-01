import uuid

from fastapi import HTTPException
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.services.scope import (
    managed_membership_scope,
    membership_scope,
)
from app.modules.onboarding.services.common import WorkflowActor, found
from app.modules.organizations.models import MembershipAction, Organization
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.organizations.schemas import MembershipResponse
from app.modules.organizations.schemas.membership_review import (
    MembershipActionRead,
    MembershipConsentSummary,
    MembershipReviewDetail,
    MembershipSummary,
    OwnerMembershipDetail,
)
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import undeleted_user_exists
from app.modules.volunteers.repositories import current_consent
from app.modules.volunteers.services import consents
from app.modules.volunteers.services.review_profile import read_review_profile


async def summaries(
    db: AsyncSession, rows: list[Membership]
) -> list[MembershipSummary]:
    metadata = (
        await db.execute(
            select(
                Membership.id,
                Organization.name,
                User.username,
                User.email,
                UserProfile.first_name,
                UserProfile.middle_name,
                UserProfile.last_name,
                UserProfile.profile_image_file_id,
            )
            .join(Organization, Organization.id == Membership.organization_id)
            .outerjoin(
                User, and_(User.id == Membership.user_id, User.deleted_at.is_(None))
            )
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(Membership.id.in_([row.id for row in rows]))
        )
    ).all()
    labels = {row[0]: row[1:] for row in metadata}
    result = []
    for row in rows:
        organization, username, email, first, middle, last, avatar_file_id = labels[
            row.id
        ]
        result.append(
            MembershipSummary(
                **MembershipResponse.model_validate(row).model_dump(),
                organization_name=organization,
                applicant_name=" ".join(part for part in [first, middle, last] if part)
                or username
                or "Unavailable applicant",
                applicant_email=email,
                avatar_file_id=avatar_file_id,
            )
        )
    return result


async def actions(
    db: AsyncSession, identifier: uuid.UUID
) -> list[MembershipActionRead]:
    rows = await db.scalars(
        select(MembershipAction)
        .where(MembershipAction.membership_id == identifier)
        .order_by(MembershipAction.created_at, MembershipAction.id)
    )
    return [MembershipActionRead.model_validate(row) for row in rows]


async def owner_detail(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID
) -> OwnerMembershipDetail:
    actor.require("profile.read")
    row = found(
        await db.scalar(
            select(Membership).where(
                Membership.id == identifier, Membership.user_id == actor.user_id
            )
        ),
        "Membership",
    )
    name = await db.scalar(
        select(Organization.name).where(Organization.id == row.organization_id)
    )
    return OwnerMembershipDetail(
        **MembershipResponse.model_validate(row).model_dump(),
        organization_name=found(name, "Organization"),
        application_message_html=row.application_message_html,
        actions=await actions(db, row.id),
    )


async def reviewer_record(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, identifier: uuid.UUID
) -> Membership:
    actor.require("organizations.memberships.read_scoped")
    return found(
        await db.scalar(
            select(Membership).where(
                Membership.id == identifier,
                undeleted_user_exists(Membership.user_id),
                or_(
                    membership_scope(actor, settings, read_only=True),
                    and_(
                        Membership.status.in_(
                            ["ACTIVE", "INACTIVE", "LEFT", "REMOVED"]
                        ),
                        managed_membership_scope(actor, read_only=True),
                    ),
                ),
            )
        ),
        "Membership",
    )


async def reviewer_detail(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, identifier: uuid.UUID
) -> MembershipReviewDetail:
    row = await reviewer_record(db, actor, settings, identifier)
    summary = (await summaries(db, [row]))[0]
    applicant = await read_review_profile(db, row.user_id, settings)
    consent = None
    needed = applicant.eligibility.consent_required if applicant else False
    if applicant:
        current = await current_consent(db, applicant.user_id)
        # A membership never grants access to a document for another affiliation.
        if current and (
            current.organization_id == row.organization_id
            or current.organization_id is None
        ):
            try:
                authorized_consent = await consents.reviewer_detail(
                    db, actor, settings, current.id
                )
            except HTTPException as error:
                if error.status_code not in {403, 404}:
                    raise
            else:
                consent = MembershipConsentSummary.model_validate(authorized_consent)
    return MembershipReviewDetail(
        **summary.model_dump(),
        application_message_html=row.application_message_html,
        applicant=applicant,
        consent=consent,
        consent_required=needed,
        can_remove=bool(
            row.status == "ACTIVE"
            and row.user_id != actor.user_id
            and "organizations.memberships.review" in actor.permissions
        ),
        can_review=bool(
            applicant
            and applicant.account_status == "ACTIVE"
            and applicant.user_id != actor.user_id
            and row.status == "PENDING"
            and "organizations.memberships.review" in actor.permissions
        ),
        actions=await actions(db, row.id),
    )
