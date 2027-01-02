import uuid

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.coordinators.services.scope import (
    managed_membership_scope,
    require_organization_scope,
)
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
    require_comment,
    require_submission_owner,
    transition,
)
from app.modules.organizations.models import MembershipAction
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.schemas.membership import MembershipCreate
from app.modules.organizations.services.organizations import active_organization
from app.modules.users.models import User, UserProfile, UserStatus
from app.shared.review_text import review_plain_text, review_reason


async def make_primary(db: AsyncSession, row: Membership) -> uuid.UUID | None:
    with db.no_autoflush:
        previous = await db.execute(
            update(Membership)
            .where(
                Membership.user_id == row.user_id,
                Membership.status == "ACTIVE",
                Membership.is_primary.is_(True),
                Membership.id != row.id,
            )
            .values(is_primary=False)
            .returning(Membership.id)
        )
    row.is_primary = True
    return previous.scalar_one_or_none()


def audit_state(row: Membership) -> dict[str, str | bool | int]:
    return {"status": row.status, "is_primary": row.is_primary, "version": row.version}


def audit_transition(
    row: Membership,
    before: dict[str, str | bool | int] | None,
    previous_primary: uuid.UUID | None = None,
) -> dict[str, object]:
    result: dict[str, object] = {"before": before, "after": audit_state(row)}
    if previous_primary:
        result["previous_primary_membership_id"] = str(previous_primary)
    return result


async def submit(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, data: MembershipCreate
) -> Membership:
    actor.require_volunteer_enrollment()
    async with mutation(db):
        return await apply_submission(db, actor, settings, data)


async def apply_submission(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, data: MembershipCreate
) -> Membership:
    """Caller authorizes the owner and owns the transaction; never grant roles."""
    await lock_users(db, actor.user_id)
    await active_organization(db, data.organization_id, lock=True)
    row = Membership(
        user_id=actor.user_id,
        organization_id=data.organization_id,
        is_primary=data.is_primary,
        application_message_html=data.application_message_html,
        status="PENDING"
        if settings.organization_membership_requires_verification
        else "ACTIVE",
    )
    previous_primary = None
    if row.status == "ACTIVE":
        if row.is_primary:
            previous_primary = await make_primary(db, row)
        row.joined_at = now()
    db.add(row)
    await db.flush()
    await record_action(db, actor, row, "SUBMITTED")
    await emit(
        db,
        actor,
        "organization_membership",
        row.id,
        "APPROVED" if row.status == "ACTIVE" else "SUBMITTED",
        recipient=actor.user_id,
        data={
            "status": row.status,
            "organization_id": str(row.organization_id),
            "automatic": row.status == "ACTIVE",
        },
        recorder=capture,
        audit_changes=audit_transition(row, None, previous_primary),
    )
    return row


async def declare_profile_affiliation(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    organization_id: uuid.UUID,
    application_message_html: str | None = None,
) -> Membership:
    async with mutation(db):
        return await apply_profile_affiliation(
            db, actor, settings, organization_id, application_message_html
        )


async def apply_profile_affiliation(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    organization_id: uuid.UUID,
    application_message_html: str | None = None,
) -> Membership:
    """Apply an owner affiliation inside the caller-owned transaction."""
    actor.require("profile.read")
    actor.require("profile.update")
    await lock_users(db, actor.user_id)
    await active_organization(db, organization_id, lock=True)
    row = await db.scalar(
        select(Membership)
        .where(
            Membership.user_id == actor.user_id,
            Membership.organization_id == organization_id,
            Membership.status.in_(["PENDING", "REVISION_REQUIRED", "ACTIVE"]),
        )
        .with_for_update()
    )
    if row is None:
        return await apply_submission(
            db,
            actor,
            settings,
            MembershipCreate(
                organization_id=organization_id,
                is_primary=True,
                application_message_html=application_message_html,
            ),
        )
    if not row.is_primary:
        if row.status != "ACTIVE":
            raise HTTPException(
                409,
                "This affiliation must be reviewed before it can become primary",
            )
        before = audit_state(row)
        previous_primary = await make_primary(db, row)
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "PRIMARY_CHANGED",
            recipient=actor.user_id,
            recorder=capture,
            audit_changes=audit_transition(row, before, previous_primary),
        )
    return row


async def record_action(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Membership,
    action: str,
    html: str | None = None,
) -> None:
    db.add(
        MembershipAction(
            membership_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=review_plain_text(html) if html else None,
            comment_html=html,
            created_at=now(),
        )
    )
    if action in {"SUBMITTED", "RESUBMITTED"} and row.status == "PENDING":
        db.add(
            WorkflowEvent(
                topic="organization_membership.REVIEW_REQUIRED",
                payload={
                    "entity_id": str(row.id),
                    "organization_id": str(row.organization_id),
                },
            )
        )


async def review(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    target: str,
    comment: str | None,
    version: int,
) -> Membership:
    if target not in {"ACTIVE", "REJECTED", "REVISION_REQUIRED"}:
        raise HTTPException(422, "Invalid membership decision")
    row = found(await repo.get(db, Membership, identifier), "Membership")
    async with mutation(db):
        await lock_users(db, row.user_id, actor.user_id)
        row = found(await repo.get(db, Membership, identifier, lock=True), "Membership")
        if row.user_id == actor.user_id:
            raise HTTPException(
                403, "Another reviewer must review your organization affiliation"
            )
        await require_organization_scope(
            db, actor, row.organization_id, "organizations.memberships.review", settings
        )
        await require_submission_owner(db, row.user_id, "Membership")
        if row.version != version:
            raise HTTPException(
                409, "This request changed. Reload it before reviewing."
            )
        await active_organization(db, row.organization_id, lock=True)
        require_comment(target, comment)
        html = review_reason(comment) if comment else None
        before = audit_state(row)
        previous = transition(row, target, allowed={"PENDING"})
        row.reviewed_at, row.review_comment = (
            now(),
            review_plain_text(html) if html else None,
        )
        row.review_comment_html = html
        row.version += 1
        previous_primary = None
        if target == "ACTIVE":
            user = await db.get(User, row.user_id) if row.user_id else None
            if (
                user is None
                or user.deleted_at is not None
                or user.status != UserStatus.ACTIVE
            ):
                raise HTTPException(
                    409, "Only an active applicant account can be accepted"
                )
            if row.is_primary:
                previous_primary = await make_primary(db, row)
            row.joined_at, row.approved_by_user_id = now(), actor.user_id
        elif target == "REJECTED":
            row.left_at, row.is_primary = now(), False
        action = {
            "ACTIVE": "APPROVED",
            "REJECTED": "REJECTED",
            "REVISION_REQUIRED": "REVISION_REQUESTED",
        }[target]
        await record_action(db, actor, row, action, html)
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            action,
            recipient=row.user_id,
            data={
                "from": previous,
                "to": row.status,
                "organization_id": str(row.organization_id),
            },
            recorder=capture,
            audit_changes=audit_transition(row, before, previous_primary),
        )
    return row


async def remove_member(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    comment: str,
    version: int,
) -> Membership:
    actor.require("organizations.memberships.review")
    existing = found(await repo.get(db, Membership, identifier), "Membership")
    async with mutation(db):
        await lock_users(db, existing.user_id, actor.user_id)
        row = found(await repo.get(db, Membership, identifier, lock=True), "Membership")
        if row.user_id == actor.user_id:
            raise HTTPException(403, "You cannot remove your own membership")
        if (
            await db.scalar(
                select(Membership.id).where(
                    Membership.id == identifier, managed_membership_scope(actor)
                )
            )
            is None
        ):
            raise HTTPException(404, "Membership not found")
        await require_submission_owner(db, row.user_id, "Membership")
        if row.version != version:
            raise HTTPException(
                409, "This membership changed. Reload it before removing the member."
            )
        organization = await active_organization(db, row.organization_id, lock=True)
        require_comment("REMOVED", comment)
        html = review_reason(comment)
        before = audit_state(row)
        previous = transition(row, "REMOVED", allowed={"ACTIVE"})
        row.left_at, row.is_primary = now(), False
        row.version += 1
        await record_action(db, actor, row, "REMOVED", html)
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "REMOVED",
            recipient=row.user_id,
            data={
                "from": previous,
                "to": "REMOVED",
                "organization_id": str(row.organization_id),
            },
            recorder=capture,
            audit_changes=audit_transition(row, before),
        )
        assert row.user_id is not None  # Checked by require_submission_owner.
        # The reviewer's reason stays out: it may hold private details.
        await NotificationService(db).send(
            NotificationSend(
                type="MEMBERSHIP_REMOVED",
                category="WORKFLOW",
                title="Your affiliation has ended",
                body=f"You are no longer a member of {organization.name}.",
                recipient_ids=[row.user_id],
                action_path="/dashboard/my-organizations",
                idempotency_key=f"membership-removed:{row.id}:{row.version}",
            )
        )
    return row


async def resubmit(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, version: int
) -> Membership:
    actor.require("profile.read")
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = found(await repo.get(db, Membership, identifier, lock=True), "Membership")
        if row.user_id != actor.user_id:
            raise HTTPException(404, "Membership not found")
        if row.version != version:
            raise HTTPException(
                409, "This request changed. Reload it before resubmitting."
            )
        await active_organization(db, row.organization_id, lock=True)
        profile = await db.get(UserProfile, actor.user_id)
        if not profile or not profile.first_name or not profile.date_of_birth:
            raise HTTPException(
                422, "Complete your personal profile before resubmitting"
            )
        before = audit_state(row)
        previous = transition(row, "PENDING", allowed={"REVISION_REQUIRED"})
        row.version += 1
        row.reviewed_at = row.review_comment = row.review_comment_html = None
        await record_action(db, actor, row, "RESUBMITTED")
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "RESUBMITTED",
            recipient=actor.user_id,
            data={"from": previous, "to": row.status},
            recorder=capture,
            audit_changes=audit_transition(row, before),
        )
    return row


async def owner_action(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, primary: bool
) -> Membership:
    actor.require("profile.read")
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = found(await repo.get(db, Membership, identifier, lock=True), "Membership")
        if row.user_id != actor.user_id:
            raise HTTPException(404, "Membership not found")
        before = audit_state(row)
        previous_primary = None
        if primary:
            if row.status != "ACTIVE":
                raise HTTPException(409, "Only an active membership can be primary")
            previous_primary = await make_primary(db, row)
        else:
            transition(row, "LEFT", allowed={"ACTIVE", "PENDING", "REVISION_REQUIRED"})
            row.left_at, row.is_primary = now(), False
        row.version += 1
        await record_action(
            db,
            actor,
            row,
            "PRIMARY_CHANGED"
            if primary
            else "WITHDRAWN"
            if row.joined_at is None
            else "LEFT",
        )
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "PRIMARY_CHANGED" if primary else "LEFT",
            recipient=actor.user_id,
            recorder=capture,
            audit_changes=audit_transition(row, before, previous_primary),
        )
    return row
