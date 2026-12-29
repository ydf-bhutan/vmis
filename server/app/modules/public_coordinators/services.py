import uuid

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.audit.capture import capture
from app.modules.files.constants import FileStatus
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import mark_requests_handled
from app.modules.onboarding.services.common import WorkflowActor, mutation
from app.modules.users.models import User

from . import repositories as repo
from .models import PublicCoordinatorEvent as Event
from .models import PublicCoordinatorProfile as Profile
from .models import PublicCoordinatorRevision as Revision
from .policy import MANAGE, READ, check_transition, check_version
from .schemas import (
    EventRead,
    ProfileRead,
    ProfileSummaryRead,
    PublicProfileRead,
    RevisionRead,
)


def authorize(actor: WorkflowActor, user_id: uuid.UUID, *, admin=False, write=False):
    if admin:
        actor.require(READ)
        if write:
            actor.require(MANAGE)
    elif actor.user_id != user_id:
        raise HTTPException(403, "You can only manage your own public profile")


def display_name(user: User) -> str | None:
    p = user.profile
    if p:
        value = " ".join(
            x.strip() for x in [p.first_name, p.last_name] if x and x.strip()
        )
        if value:
            return value
        if p.full_name and p.full_name.strip():
            return p.full_name.strip()
    return None


async def summaries(db, users):
    ids = [user.id for user in users]
    states = await repo.profile_states(db, ids)
    assignments = await repo.assignments_for_users(db, ids)
    result = []
    for user in users:
        if user.id not in states or not assignments[user.id]:
            continue
        version, visible, status = states[user.id]
        result.append(
            ProfileSummaryRead(
                id=user.id,
                name=display_name(user) or user.username,
                avatar_file_id=user.profile.profile_image_file_id
                if user.profile
                else None,
                assignments=assignments[user.id],
                version=version,
                visibility="PUBLISHED" if visible else "NOT_PUBLISHED",
                review_status=status,
            )
        )
    return result


async def require_user(db, user_id, *, lock=False):
    user = await repo.get_user(db, user_id, lock=lock)
    if user is None:
        raise HTTPException(404, "No eligible current coordinator appointment")
    return user


async def detail(db, actor, user_id, *, admin=False):
    authorize(actor, user_id, admin=admin)
    user = await require_user(db, user_id)
    profile = await db.get(Profile, user_id)
    draft = (
        await db.get(Revision, profile.draft_revision_id)
        if profile and profile.draft_revision_id
        else None
    )
    published = (
        await db.get(Revision, profile.published_revision_id)
        if profile and profile.published_revision_id
        else None
    )
    events = await db.scalars(
        select(Event)
        .where(Event.user_id == user_id)
        .order_by(Event.version.desc(), Event.id.desc())
        .limit(100)
    )
    visible = bool(
        await db.scalar(
            select(User.id)
            .outerjoin(Profile, Profile.user_id == User.id)
            .where(User.id == user_id, repo.eligible(), repo.publicly_listed())
        )
    )
    return ProfileRead(
        id=user_id,
        name=display_name(user) or user.username,
        avatar_file_id=user.profile.profile_image_file_id if user.profile else None,
        assignments=await repo.assignments(db, user_id),
        version=profile.version if profile else 0,
        visibility="PUBLISHED" if visible else "NOT_PUBLISHED",
        review_status=draft.status if draft else "DRAFT",
        draft=RevisionRead.model_validate(draft) if draft else None,
        published=RevisionRead.model_validate(published) if published else None,
        history=[EventRead.model_validate(e) for e in events],
    )


async def locked_profile(db, user_id, expected, *, create=False):
    # Same user-first lock order as appointment services. Serializes profile initialization,
    # edits, reviews and hide requests, including concurrent first saves.
    user = await require_user(db, user_id, lock=True)
    await require_user(db, user_id)
    profile = await db.scalar(
        select(Profile).where(Profile.user_id == user_id).with_for_update()
    )
    check_version(profile.version if profile else 0, expected)
    if profile is None:
        if not create:
            raise HTTPException(409, "Save a public profile first")
        profile = Profile(user_id=user_id, version=0, is_published=False)
        db.add(profile)
        await db.flush()
    return profile, user


AUDIT_ACTIONS = {
    "submit": "SUBMITTED",
    "publish": "PUBLISHED",
    "publish-direct": "PUBLISHED_DIRECTLY",
    "request-changes": "CHANGES_REQUESTED",
    "reject": "REJECTED",
    "hide": "UNPUBLISHED",
}


def audit_state(profile, revision):
    return {
        "status": revision.status if revision else None,
        "is_published": profile.is_published,
        "version": profile.version,
    }


async def audit(db, actor, profile, revision, action, before, **details):
    """Record states and field names; profile text and feedback stay in the domain."""
    await capture(
        db,
        actor_user_id=actor.user_id,
        actor_roles=actor.roles,
        action=action,
        entity_type="public_coordinator_profile",
        entity_id=profile.user_id,
        changes={
            "before": before,
            "after": audit_state(profile, revision),
            **details,
        },
    )


def event(db, actor, profile, revision, action, feedback=None):
    db.add(
        Event(
            user_id=profile.user_id,
            revision_id=revision.id if revision else None,
            actor_user_id=actor.user_id,
            version=profile.version,
            action=action,
            feedback=feedback,
            snapshot={
                "version": profile.version,
                "is_published": profile.is_published,
                "published_revision_id": str(profile.published_revision_id)
                if profile.published_revision_id
                else None,
                "introduction": revision.introduction if revision else None,
                "portrait_file_id": str(revision.portrait_file_id)
                if revision and revision.portrait_file_id
                else None,
                "quote": revision.quote if revision else None,
            },
        )
    )


async def save(db, files, actor, user_id, data, *, admin=False):
    authorize(actor, user_id, admin=admin, write=True)
    async with mutation(db):
        profile, _ = await locked_profile(db, user_id, data.version, create=True)
        previous = (
            await db.get(Revision, profile.draft_revision_id)
            if profile.draft_revision_id
            else None
        )
        before = audit_state(profile, previous)
        # An existing attached portrait may be retained by an admin editing another
        # person's profile. A NEW portrait must belong to the acting uploader.
        if data.portrait_file_id:
            retained = previous and previous.portrait_file_id == data.portrait_file_id
            if not retained:
                await files.promote_file(
                    actor,
                    data.portrait_file_id,
                    allowed_purposes={"COORDINATOR_PUBLIC_PORTRAIT"},
                )
        profile.version += 1
        # A reviewer correcting a submitted profile keeps it awaiting review, so the
        # coordinator's submission is not silently withdrawn. The coordinator's own
        # edits always return the profile to a draft that needs a new submission.
        keep_pending = admin and previous is not None and previous.status == "PENDING"
        revision = Revision(
            user_id=user_id,
            number=profile.version,
            portrait_file_id=data.portrait_file_id,
            introduction=data.introduction,
            quote=data.quote or None,
            status="PENDING" if keep_pending else "DRAFT",
            created_by_user_id=actor.user_id,
        )
        db.add(revision)
        await db.flush()
        profile.draft_revision_id = revision.id
        event(db, actor, profile, revision, "SAVED")
        await audit(
            db,
            actor,
            profile,
            revision,
            "SAVED",
            before,
            changed_fields=[
                field
                for field in ("introduction", "portrait_file_id", "quote")
                if getattr(previous, field, None) != getattr(revision, field)
            ],
        )
    return await detail(db, actor, user_id, admin=admin)


async def portrait_ready(db, revision):
    from app.modules.files.models import File

    if not revision.portrait_file_id:
        return False
    file = await db.get(File, revision.portrait_file_id)
    return bool(
        file
        and file.status == FileStatus.READY
        and file.deleted_at is None
        and not file.is_temporary
        and file.purpose == "COORDINATOR_PUBLIC_PORTRAIT"
    )


async def act(db, actor, user_id, version, action, *, admin=False, feedback=None):
    authorize(actor, user_id, admin=admin, write=True)
    if action in {"publish", "request-changes", "reject", "publish-direct"}:
        actor.require(MANAGE)
        if not admin:
            raise HTTPException(403, "Admin review is required")
    async with mutation(db):
        profile, user = await locked_profile(db, user_id, version)
        revision = (
            await db.get(Revision, profile.draft_revision_id)
            if profile.draft_revision_id
            else None
        )
        if revision is None:
            raise HTTPException(409, "Save a public profile first")
        was_published = profile.is_published
        before = audit_state(profile, revision)
        if action == "publish-direct":
            # A permitted reviewer publishes the current draft without waiting for
            # a coordinator submission. The same content rules as review apply.
            if not display_name(user):
                raise HTTPException(
                    422, "A name in the coordinator's profile is required"
                )
            if not revision.introduction.strip() or not await portrait_ready(
                db, revision
            ):
                raise HTTPException(
                    422, "A public portrait and introduction are required"
                )
            if (
                profile.is_published
                and profile.published_revision_id == revision.id
                and revision.status == "APPROVED"
            ):
                raise HTTPException(409, "This version is already published")
            revision.status = "APPROVED"
            revision.feedback = None
            profile.published_revision_id = revision.id
            profile.is_published = True
        elif action == "hide":
            profile.is_published = False
            # Invalidate any outstanding submission so a stale approval cannot undo
            # a hide. A new submission and a fresh admin review are always required.
            if revision.status == "PENDING":
                revision.status = "DRAFT"
        else:
            if action in {"submit", "publish"} and not display_name(user):
                raise HTTPException(
                    422, "A name in the coordinator's profile is required"
                )
            check_transition(
                revision.status,
                action,
                revision.introduction,
                await portrait_ready(db, revision),
                feedback,
            )
            if action == "submit":
                if revision.status == "APPROVED":
                    # Preserve the approved published revision and its review state.
                    revision = Revision(
                        user_id=user_id,
                        number=profile.version + 1,
                        portrait_file_id=revision.portrait_file_id,
                        introduction=revision.introduction,
                        quote=revision.quote,
                        status="DRAFT",
                        created_by_user_id=actor.user_id,
                    )
                    db.add(revision)
                    await db.flush()
                    profile.draft_revision_id = revision.id
                revision.status = "PENDING"
                revision.feedback = None
            elif action == "publish":
                revision.status = "APPROVED"
                revision.feedback = feedback.strip() if feedback else None
                profile.published_revision_id = revision.id
                profile.is_published = True
            else:
                revision.status = (
                    "CHANGES_REQUESTED" if action == "request-changes" else "REJECTED"
                )
                revision.feedback = feedback.strip()
        profile.version += 1
        event(
            db,
            actor,
            profile,
            revision,
            "DIRECT_PUBLISH" if action == "publish-direct" else action.upper(),
            feedback.strip() if feedback else None,
        )
        await audit(db, actor, profile, revision, AUDIT_ACTIONS[action], before)
        await notify(
            db,
            actor,
            user,
            profile,
            action,
            feedback=revision.feedback,
            was_published=was_published,
        )
    return await detail(db, actor, user_id, admin=admin)


OWN_PROFILE_PATH = "/dashboard/my-public-coordinator-profile"
REVIEW_PATH = "/dashboard/coordinators/public-profiles"
DECISIONS = {
    "publish": (
        "Your public profile is live",
        (
            "Your coordinator profile was approved and now appears in the public "
            "directory on the website."
        ),
    ),
    "publish-direct": (
        "Your public profile is live",
        (
            "YDF published your coordinator profile in the public directory on the "
            "website."
        ),
    ),
    "request-changes": (
        "Changes requested on your public profile",
        "Update your coordinator profile and submit it again.",
    ),
    "reject": (
        "Public profile not approved",
        "Your latest coordinator profile changes were not approved.",
    ),
    "hide": (
        "Your public profile was unpublished",
        "Your coordinator profile no longer appears in the public directory.",
    ),
}


async def notify(db, actor, user, profile, action, *, feedback, was_published):
    """Tell reviewers about submissions and coordinators about decisions."""
    key = f"public-coordinator:{profile.user_id}:{profile.version}"
    if action == "submit":
        recipients = [
            reviewer
            for reviewer in await repo.reviewer_ids(db, MANAGE)
            if reviewer != actor.user_id
        ]
        if not recipients:
            return
        name = display_name(user) or "A coordinator"
        await NotificationService(db).send(
            NotificationSend(
                type="PUBLIC_COORDINATOR_PROFILE_SUBMITTED",
                category="WORKFLOW",
                title="Coordinator profile awaiting review",
                body=f"{name} submitted a public coordinator profile for review.",
                recipient_ids=recipients,
                action_path=f"{REVIEW_PATH}/{profile.user_id}?preview=1",
                idempotency_key=f"{key}:submitted",
            )
        )
        return
    if action in DECISIONS:
        # The profile may have changed version since it was submitted.
        await mark_requests_handled(
            db,
            [
                f"public-coordinator:{profile.user_id}:{version}:submitted"
                for version in range(1, profile.version + 1)
            ],
        )
    # Coordinators are not told about their own actions, or about hiding a
    # profile that was not public.
    if action not in DECISIONS or actor.user_id == profile.user_id:
        return
    if action == "hide" and not was_published:
        return
    title, body = DECISIONS[action]
    if feedback and action in {"request-changes", "reject"}:
        body = f"{body} Feedback: {feedback}"
    await NotificationService(db).send(
        NotificationSend(
            type=f"PUBLIC_COORDINATOR_PROFILE_{action.upper().replace('-', '_')}",
            category="WORKFLOW",
            title=title,
            body=body,
            recipient_ids=[profile.user_id],
            action_path=OWN_PROFILE_PATH,
            idempotency_key=f"{key}:{action}",
        )
    )


def public_read(name: str, profile, revision, assignments):
    return PublicProfileRead(
        id=profile.public_id,
        name=name,
        assignments=assignments,
        portrait_url=f"/api/v1/public/coordinators/{profile.public_id}/portrait?revision={revision.number}",
        introduction=revision.introduction,
        quote=revision.quote,
    )
