import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, lock_users
from app.modules.testimonials import repositories as repo
from app.modules.testimonials.models import Testimonial, TestimonialStatusEvent
from app.modules.testimonials.schemas import (
    PublicTestimonialRead,
    StaffTestimonialCreate,
    TestimonialCreate,
    TestimonialRead,
    TestimonialStatus,
    TestimonialStatusEventRead,
    TestimonialSummary,
)
from app.modules.users.models import User

SUBMITTER_ROLES = {
    "VOLUNTEER",
    "CLUSTER_COORDINATOR",
    "DZONGKHAG_COORDINATOR",
}


def require_permission(actor: WorkflowActor, permission: str) -> None:
    if permission not in actor.permissions:
        raise HTTPException(403, f"Insufficient permissions: requires {permission}")


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "Testimonial data conflicts with an existing record"
        ) from exc
    except BaseException:
        await db.rollback()
        raise


async def audit(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Testimonial,
    action: str,
    changes: dict[str, Any],
) -> None:
    """Stage one event. The story, lessons and author details stay out."""
    await capture(
        db,
        actor_user_id=actor.user_id,
        actor_roles=actor.roles,
        action=action,
        entity_type="testimonial",
        entity_id=row.id,
        changes=changes,
    )


async def request_review(db: AsyncSession, row: Testimonial) -> None:
    """Moderators hear about it with their other review requests."""
    db.add(
        WorkflowEvent(
            topic="testimonial.REVIEW_REQUIRED", payload={"entity_id": str(row.id)}
        )
    )
    await db.flush()


DECISIONS = {
    TestimonialStatus.PUBLISHED: (
        "Your testimonial was published",
        "Thank you for sharing your story. It can now appear on the YDF website.",
    ),
    TestimonialStatus.REJECTED: (
        "Your testimonial was not published",
        "Thank you for sharing your story. After review, it will not appear on the YDF website.",
    ),
    TestimonialStatus.UNPUBLISHED: (
        "Your testimonial was taken down",
        "Your story no longer appears on the YDF website.",
    ),
}


async def tell_author(
    db: AsyncSession, actor: WorkflowActor, row: Testimonial, event_id: uuid.UUID
) -> None:
    # Stories added by staff have no account to tell.
    if row.submitter_user_id is None or row.submitter_user_id == actor.user_id:
        return
    status = TestimonialStatus(row.status)
    title, body = DECISIONS[status]
    await NotificationService(db).send(
        NotificationSend(
            type=f"TESTIMONIAL_{status.value}",
            category="WORKFLOW",
            title=title,
            body=body,
            recipient_ids=[row.submitter_user_id],
            action_path=f"/dashboard/testimonials/mine/{row.id}",
            idempotency_key=f"testimonial:{event_id}",
        )
    )


def display_name(user: User | None) -> str | None:
    if user is None:
        return None
    profile = user.profile
    if profile:
        parts = [
            profile.first_name,
            profile.last_name,
        ]
        joined = " ".join(part.strip() for part in parts if part and part.strip())
        if joined:
            return joined
        if profile.full_name and profile.full_name.strip():
            return profile.full_name.strip()
    return user.username


def role_codes(user: User) -> set[str]:
    stamp = datetime.now(UTC)
    codes = set()
    for user_role in user.roles:
        role = user_role.role
        if (
            role
            and role.is_active
            and (user_role.expires_at is None or user_role.expires_at > stamp)
        ):
            codes.add(role.code)
    if user.volunteer_enrolled_at is not None:
        codes.add("VOLUNTEER")
    return codes


def user_type(user: User) -> str:
    labels = {
        "DZONGKHAG_COORDINATOR": "Dzongkhag Coordinator",
        "CLUSTER_COORDINATOR": "Cluster Coordinator",
        "VOLUNTEER": "Volunteer",
    }
    codes = role_codes(user)
    for code, label in labels.items():
        if code in codes:
            return label
    return "User"


async def retrieve(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    row = await repo.get(db, identifier, lock=lock)
    if row is None:
        raise HTTPException(404, "Testimonial not found")
    return row


async def retrieve_own(db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID):
    require_permission(actor, "testimonials.read_own")
    row = await retrieve(db, identifier)
    if row.submitter_user_id != actor.user_id or row.deleted_at is not None:
        raise HTTPException(404, "Testimonial not found")
    return row


def ensure_submitter(actor: WorkflowActor) -> None:
    require_permission(actor, "testimonials.create_own")
    if not (actor.volunteer_enrolled or actor.roles & SUBMITTER_ROLES):
        raise HTTPException(
            403, "Only volunteers and coordinators can submit testimonials"
        )


async def create(db: AsyncSession, actor: WorkflowActor, data: TestimonialCreate):
    ensure_submitter(actor)
    async with write(db):
        row = Testimonial(
            submitter_user_id=actor.user_id,
            title=data.title,
            experience_description=data.experience_description,
            lessons_learned=data.lessons_learned,
            status="PENDING",
        )
        db.add(row)
        await db.flush()
        db.add(
            TestimonialStatusEvent(
                testimonial_id=row.id,
                actor_user_id=actor.user_id,
                from_status=None,
                to_status="PENDING",
            )
        )
        await audit(db, actor, row, "testimonial_submitted", {"status": row.status})
        await request_review(db, row)
        identifier = row.id
    return await retrieve(db, identifier)


async def create_on_behalf(
    db: AsyncSession, actor: WorkflowActor, data: StaffTestimonialCreate
):
    """Add a story collected from someone, optionally publishing it at once.

    The author has no account behind the story, so the person adding it
    confirms the author agreed to public use; that confirmation is stored with
    the row and in the audit log.
    """
    require_permission(actor, "testimonials.create")
    if data.publish:
        require_permission(actor, "testimonials.publish")
    status = "PUBLISHED" if data.publish else "PENDING"
    async with write(db):
        stamp = datetime.now(UTC)
        row = Testimonial(
            submitter_user_id=None,
            author_name=data.author_name,
            author_role=data.author_role,
            created_by_user_id=actor.user_id,
            consent_confirmed_at=stamp,
            title=data.title,
            experience_description=data.quote,
            lessons_learned=None,
            status=status,
        )
        if data.publish:
            row.status_changed_by_user_id = actor.user_id
            row.status_changed_at = stamp
            row.published_at = stamp
        db.add(row)
        await db.flush()
        db.add(
            TestimonialStatusEvent(
                testimonial_id=row.id,
                actor_user_id=actor.user_id,
                from_status=None,
                to_status=status,
            )
        )
        await audit(
            db,
            actor,
            row,
            "testimonial_added",
            {"status": status, "consent_confirmed": True},
        )
        if not data.publish:
            await request_review(db, row)
        identifier = row.id
    return await retrieve(db, identifier)


async def remove(db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID) -> None:
    require_permission(actor, "testimonials.delete_own")
    async with write(db):
        row = await retrieve(db, identifier, lock=True)
        if row.submitter_user_id != actor.user_id:
            raise HTTPException(404, "Testimonial not found")
        if row.deleted_at is not None:
            return
        row.deleted_at = datetime.now(UTC)
        row.deleted_by_user_id = actor.user_id
        await audit(db, actor, row, "testimonial_deleted", {"status": row.status})
        await mark_review_handled(db, "testimonial", row.id)


async def withdraw(db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID):
    require_permission(actor, "testimonials.withdraw_own")
    async with write(db):
        row = await retrieve(db, identifier, lock=True)
        if row.submitter_user_id != actor.user_id or row.deleted_at is not None:
            raise HTTPException(404, "Testimonial not found")
        if row.status == "WITHDRAWN":
            raise HTTPException(409, "Testimonial is already withdrawn")
        previous = row.status
        row.status = "WITHDRAWN"
        row.status_changed_by_user_id = actor.user_id
        row.status_changed_at = datetime.now(UTC)
        db.add(
            TestimonialStatusEvent(
                testimonial_id=row.id,
                actor_user_id=actor.user_id,
                from_status=previous,
                to_status="WITHDRAWN",
            )
        )
        await audit(
            db,
            actor,
            row,
            "testimonial_withdrawn",
            {"from": previous, "to": row.status},
        )
        await mark_review_handled(db, "testimonial", row.id)
    return await retrieve(db, identifier)


async def change_status(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    target: TestimonialStatus,
):
    permission = {
        TestimonialStatus.PUBLISHED: "testimonials.publish",
        TestimonialStatus.REJECTED: "testimonials.reject",
        TestimonialStatus.UNPUBLISHED: "testimonials.unpublish",
    }[target]
    require_permission(actor, permission)
    async with write(db):
        existing = await retrieve(db, identifier)
        await lock_users(db, actor.user_id, existing.submitter_user_id)
        row = await retrieve(db, identifier, lock=True)
        previous = row.status
        if row.deleted_at is not None:
            raise HTTPException(409, "Deleted testimonials cannot be moderated")
        if previous == "WITHDRAWN":
            raise HTTPException(409, "Withdrawn testimonials cannot be moderated")
        if previous == target.value:
            raise HTTPException(409, f"Testimonial is already {target.value.lower()}")
        if target is TestimonialStatus.UNPUBLISHED and previous != "PUBLISHED":
            raise HTTPException(409, "Only published testimonials can be unpublished")
        if target is TestimonialStatus.REJECTED and previous == "PUBLISHED":
            raise HTTPException(409, "Unpublish the testimonial before rejecting it")
        stamp = datetime.now(UTC)
        row.status = target.value
        row.status_changed_by_user_id = actor.user_id
        row.status_changed_at = stamp
        if target is TestimonialStatus.PUBLISHED and row.published_at is None:
            row.published_at = stamp
        change = TestimonialStatusEvent(
            id=uuid.uuid4(),
            testimonial_id=row.id,
            actor_user_id=actor.user_id,
            from_status=previous,
            to_status=target.value,
        )
        db.add(change)
        await audit(
            db,
            actor,
            row,
            f"testimonial_{target.value.lower()}",
            {"from": previous, "to": row.status},
        )
        await mark_review_handled(db, "testimonial", row.id)
        await tell_author(db, actor, row, change.id)
    return await retrieve(db, identifier)


def event_read(event: TestimonialStatusEvent) -> TestimonialStatusEventRead:
    return TestimonialStatusEventRead(
        id=event.id,
        actor_user_id=event.actor_user_id,
        actor_name=display_name(event.actor),
        from_status=TestimonialStatus(event.from_status) if event.from_status else None,
        to_status=TestimonialStatus(event.to_status),
        created_at=event.created_at,
    )


def author(row: Testimonial) -> tuple[str, str]:
    """The name and role shown for a story, from its account or as entered."""
    if row.submitter is None:
        return row.author_name or "Y-VIA volunteer", row.author_role or "Volunteer"
    return display_name(row.submitter) or "Unknown user", user_type(row.submitter)


def summary(row: Testimonial) -> TestimonialSummary:
    name, role = author(row)
    return TestimonialSummary(
        id=row.id,
        source="SUBMITTED" if row.submitter_user_id else "ADDED",
        submitter_user_id=row.submitter_user_id,
        submitter_name=name,
        submitter_email=row.submitter.email if row.submitter else None,
        user_type=role,
        title=row.title,
        status=TestimonialStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
        published_at=row.published_at,
        deleted_at=row.deleted_at,
    )


def public_read(row: Testimonial) -> PublicTestimonialRead:
    name, role = author(row)
    if row.submitter is not None and not display_name(row.submitter):
        name = "Y-VIA volunteer"
    return PublicTestimonialRead(
        id=row.id, quote=row.experience_description, name=name, role=role
    )


def read(row: Testimonial) -> TestimonialRead:
    base = summary(row).model_dump()
    return TestimonialRead(
        **base,
        experience_description=row.experience_description,
        lessons_learned=row.lessons_learned,
        added_by_name=display_name(row.created_by),
        consent_confirmed_at=row.consent_confirmed_at,
        status_changed_by_user_id=row.status_changed_by_user_id,
        status_changed_by_name=display_name(row.status_changed_by),
        status_changed_at=row.status_changed_at,
        status_events=[event_read(event) for event in row.status_events],
    )
