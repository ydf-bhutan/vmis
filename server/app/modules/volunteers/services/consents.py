import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.coordinators.services.scope import (
    consent_scope,
    membership_scope,
    require_consent_scope,
)
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    changes,
    emit,
    found,
    lock_users,
    mutation,
    now,
    require_comment,
    require_submission_owner,
    transition,
)
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.organizations.repositories import memberships as memberships_repo
from app.modules.organizations.repositories import organizations as organizations_repo
from app.modules.organizations.services.organizations import active_organization
from app.modules.users.models import User, UserProfile
from app.modules.volunteers.models import VolunteerConsent as Consent
from app.modules.volunteers.models import VolunteerConsentAction as Action
from app.modules.volunteers.repositories import consents as repo
from app.modules.volunteers.repositories.applications import latest_application
from app.modules.volunteers.schemas.consent import (
    ConsentActionRead,
    ConsentCreate,
    ConsentResponse,
    ConsentSummary,
    ConsentUpdate,
)
from app.modules.volunteers.services.eligibility import holds_staff_participation
from app.shared.review_text import review_plain_text, review_reason


async def require_consent_submission_access(
    db: AsyncSession, actor: WorkflowActor
) -> None:
    if not actor.volunteer_enrolled and not await holds_staff_participation(
        db, actor.user_id
    ):
        application = await latest_application(db, actor.user_id)
        if application is None or application.status != "PENDING":
            raise HTTPException(
                403, "Submit a volunteer application before submitting consent"
            )


async def owned_current(
    db: AsyncSession, actor: WorkflowActor, *, lock: bool = False
) -> Consent:
    row = found(await repo.current_consent(db, actor.user_id), "Volunteer consent")
    if lock:
        row = found(
            await organizations_repo.get(db, Consent, row.id, lock=True),
            "Volunteer consent",
        )
    return row


async def detail(db: AsyncSession, row: Consent) -> ConsentResponse:
    actions = await db.scalars(
        select(Action)
        .where(Action.consent_id == row.id)
        .order_by(Action.created_at, Action.id)
    )
    summary = (await summary_page(db, [row]))[0]
    return ConsentResponse.model_validate(row).model_copy(
        update={
            "actions": [ConsentActionRead.model_validate(a) for a in actions],
            "volunteer_name": summary.volunteer_name,
            "volunteer_email": summary.volunteer_email,
            "organization_name": summary.organization_name,
            "avatar_file_id": summary.avatar_file_id,
        }
    )


async def summary_page(db: AsyncSession, rows: list[Consent]) -> list[ConsentSummary]:
    labels = (
        await db.execute(
            select(
                Consent.id,
                User.username,
                UserProfile.first_name,
                UserProfile.last_name,
                Organization.name,
                UserProfile.profile_image_file_id,
                User.email,
            )
            .outerjoin(
                User,
                and_(User.id == Consent.volunteer_user_id, User.deleted_at.is_(None)),
            )
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .outerjoin(Organization, Organization.id == Consent.organization_id)
            .where(Consent.id.in_([row.id for row in rows]))
        )
    ).all()
    names = {
        identifier: (
            " ".join(part for part in [first, last] if part)
            or username
            or "Unavailable applicant",
            organization,
            avatar_file_id,
            email,
        )
        for identifier, username, first, last, organization, avatar_file_id, email in labels
    }
    return [
        ConsentSummary.model_validate(row).model_copy(
            update={
                "volunteer_name": names[row.id][0],
                "organization_name": names[row.id][1],
                "avatar_file_id": names[row.id][2],
                "volunteer_email": names[row.id][3],
            }
        )
        for row in rows
    ]


async def history(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Consent,
    action: str,
    comment: str | None = None,
    previous: str | None = None,
    comment_html: str | None = None,
    changed_fields: list[str] | None = None,
) -> None:
    db.add(
        Action(
            consent_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=comment,
            comment_html=comment_html,
            document_file_id=row.document_file_id,
            snapshot={
                "status": row.status,
                "organization_id": str(row.organization_id)
                if row.organization_id
                else None,
            },
            created_at=now(),
        )
    )
    await emit(
        db,
        actor,
        "volunteer_consent",
        row.id,
        action,
        recipient=row.volunteer_user_id,
        data={"from": previous, "to": row.status},
        # Field names only; guardian details stay in the consent record.
        audit_changes=None
        if changed_fields is None
        else {"changed_fields": changed_fields},
        recorder=capture,
    )
    if action in {"SUBMITTED", "RESUBMITTED"}:
        from app.modules.onboarding.models import WorkflowEvent

        db.add(
            WorkflowEvent(
                topic="volunteer_consent.REVIEW_REQUIRED",
                payload={
                    "entity_id": str(row.id),
                    "organization_id": str(row.organization_id)
                    if row.organization_id
                    else None,
                },
            )
        )


async def submit(
    db: AsyncSession, actor: WorkflowActor, data: ConsentCreate, files: FileService
) -> Consent:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        return await apply_submit(db, actor, data, files)


async def apply_submit(
    db: AsyncSession, actor: WorkflowActor, data: ConsentCreate, files: FileService
) -> Consent:
    """Caller owns the transaction and locks the owner before applying consent."""
    await require_consent_submission_access(db, actor)
    current = await repo.current_consent(db, actor.user_id)
    if current and current.status != "REJECTED":
        raise HTTPException(
            409, "A current consent already exists; use its revision workflow"
        )
    membership = await memberships_repo.primary_membership(db, actor.user_id)
    org_id = data.organization_id or (
        membership.organization_id if membership else None
    )
    if org_id:
        member = await db.scalar(
            select(OrganizationMembership.id).where(
                OrganizationMembership.user_id == actor.user_id,
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.status.in_(
                    ["PENDING", "ACTIVE", "REVISION_REQUIRED"]
                ),
                OrganizationMembership.is_primary.is_(True),
            )
        )
        if member is None:
            raise HTTPException(
                403, "Consent organization must match an owned primary affiliation"
            )
        await active_organization(db, org_id, lock=True)
    await files.promote_file(
        actor, data.document_file_id, allowed_purposes={"GUARDIAN_CONSENT"}
    )
    values = data.model_dump()
    values["organization_id"] = org_id
    if values["guardian_email"]:
        values["guardian_email"] = str(values["guardian_email"])
    row = Consent(**values, volunteer_user_id=actor.user_id, submitted_at=now())
    db.add(row)
    await db.flush()
    await history(db, actor, row, "SUBMITTED")
    return row


async def edit(
    db: AsyncSession, actor: WorkflowActor, data: ConsentUpdate, files: FileService
) -> Consent:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        return await apply_edit(db, actor, data, files)


async def apply_edit(
    db: AsyncSession, actor: WorkflowActor, data: ConsentUpdate, files: FileService
) -> Consent:
    """Caller owns the transaction and locks the owner before applying consent."""
    await require_consent_submission_access(db, actor)
    row = await owned_current(db, actor, lock=True)
    if row.status != "REVISION_REQUIRED":
        raise HTTPException(409, "Only revision-required consent may be edited")
    values = data.model_dump(exclude_unset=True)
    if values.get("guardian_email"):
        values["guardian_email"] = str(values["guardian_email"])
    await history(
        db,
        actor,
        row,
        "UPDATED",
        changed_fields=sorted(
            key for key, value in values.items() if getattr(row, key) != value
        ),
    )
    if data.document_file_id:
        await files.promote_file(
            actor, data.document_file_id, allowed_purposes={"GUARDIAN_CONSENT"}
        )
    changes(row, values)
    row.updated_at = now()
    return row


async def resubmit(db: AsyncSession, actor: WorkflowActor) -> Consent:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        return await apply_resubmit(db, actor)


async def apply_resubmit(db: AsyncSession, actor: WorkflowActor) -> Consent:
    """Caller owns the transaction and locks the owner before applying consent."""
    await require_consent_submission_access(db, actor)
    row = await owned_current(db, actor, lock=True)
    previous = transition(row, "PENDING", allowed={"REVISION_REQUIRED"})
    row.submitted_at = now()
    row.reviewed_by_user_id = row.reviewed_at = row.review_comment = None
    row.review_comment_html = None
    row.updated_at = now()
    await history(db, actor, row, "RESUBMITTED", previous=previous)
    return row


async def reviewer_detail(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, identifier: uuid.UUID
) -> Consent:
    row = found(await organizations_repo.get(db, Consent, identifier), "Consent")
    permission = (
        "volunteers.consents.read_all"
        if "volunteers.consents.read_all" in actor.permissions
        else "volunteers.consents.read_scoped"
    )
    await require_consent_scope(db, actor, settings, identifier, permission)
    await require_submission_owner(db, row.volunteer_user_id, "Consent")
    return row


async def review(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    target: str,
    comment: str | None,
    expected_updated_at: datetime | None = None,
) -> Consent:
    permission = {
        "VERIFIED": "volunteers.consents.verify",
        "REVISION_REQUIRED": "volunteers.consents.request_revision",
        "REJECTED": "volunteers.consents.reject",
    }[target]
    existing = found(await organizations_repo.get(db, Consent, identifier), "Consent")
    uid = existing.volunteer_user_id
    async with mutation(db):
        await lock_users(db, actor.user_id, uid)
        row = found(
            await organizations_repo.get(db, Consent, identifier, lock=True), "Consent"
        )
        if row.volunteer_user_id == actor.user_id:
            raise HTTPException(403, "Another reviewer must review your consent")
        await require_consent_scope(db, actor, settings, identifier, permission)
        await require_submission_owner(db, row.volunteer_user_id, "Consent")
        if expected_updated_at is not None and expected_updated_at != row.updated_at:
            raise HTTPException(
                409,
                "This consent changed. Reload it and review the current document before deciding.",
            )
        require_comment(target, comment)
        html = review_reason(comment) if comment else None
        plain = review_plain_text(html) if html else None
        previous = transition(row, target, allowed={"PENDING"})
        row.reviewed_by_user_id, row.reviewed_at, row.review_comment = (
            actor.user_id,
            now(),
            plain,
        )
        row.review_comment_html = html
        row.updated_at = now()
        await history(
            db,
            actor,
            row,
            {
                "VERIFIED": "VERIFIED",
                "REVISION_REQUIRED": "REVISION_REQUESTED",
                "REJECTED": "REJECTED",
            }[target],
            plain,
            previous,
            comment_html=html,
        )
    return row


async def reviewer_view(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, identifier: uuid.UUID
) -> ConsentResponse:
    from app.modules.volunteers.services.review_profile import read_review_profile

    row = await reviewer_detail(db, actor, settings, identifier)
    result = await detail(db, row)
    result.applicant = await read_review_profile(db, row.volunteer_user_id, settings)
    result.can_review = await can_review_consent(db, actor, settings, row)
    # Consent access alone must never disclose a membership or widen its scope.
    # Prefer a current affiliation, then retain access to the latest history for
    # this exact user/organization after a rejection or withdrawal.
    if (
        row.volunteer_user_id is not None
        and row.organization_id is not None
        and "organizations.memberships.read_scoped" in actor.permissions
    ):
        result.related_membership_id = await db.scalar(
            select(OrganizationMembership.id)
            .where(
                OrganizationMembership.user_id == row.volunteer_user_id,
                OrganizationMembership.organization_id == row.organization_id,
                membership_scope(actor, settings),
            )
            .order_by(
                OrganizationMembership.status.in_(
                    ["ACTIVE", "PENDING", "REVISION_REQUIRED"]
                ).desc(),
                OrganizationMembership.created_at.desc(),
                OrganizationMembership.id,
            )
            .limit(1)
        )
    return result


async def can_review_consent(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, row: Consent
) -> bool:
    if (
        row.status != "PENDING"
        or row.volunteer_user_id == actor.user_id
        or not actor.permissions.intersection(
            {
                "volunteers.consents.verify",
                "volunteers.consents.reject",
                "volunteers.consents.request_revision",
            }
        )
    ):
        return False
    return (
        await db.scalar(
            select(Consent.id).where(
                Consent.id == row.id, consent_scope(actor, settings, review=True)
            )
        )
        is not None
    )
