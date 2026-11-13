import uuid

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.files.constants import FileStatus
from app.modules.onboarding.services.common import WorkflowActor, mutation
from app.modules.users.models import User

from . import repositories as repo
from .models import PublicCoordinatorEvent as Event
from .models import PublicCoordinatorProfile as Profile
from .models import PublicCoordinatorRevision as Revision
from .policy import MANAGE, READ, check_transition, check_version
from .schemas import EventRead, ProfileRead, PublicProfileRead, RevisionRead


def authorize(actor: WorkflowActor, user_id: uuid.UUID, *, admin=False, write=False):
    if admin:
        actor.require(READ)
        if write:
            actor.require(MANAGE)
    elif actor.user_id != user_id:
        raise HTTPException(403, "You can only manage your own public profile")


def name(user: User) -> str:
    p = user.profile
    if p:
        value = " ".join(
            x.strip()
            for x in [p.first_name, p.middle_name, p.last_name]
            if x and x.strip()
        )
        if value:
            return value
        if p.full_name and p.full_name.strip():
            return p.full_name.strip()
    return user.username


async def require_user(db, user_id, *, lock=False):
    user = await repo.get_user(db, user_id, lock=lock)
    if user is None:
        raise HTTPException(404, "No eligible current coordinator appointment")
    return user


async def detail(db, actor, user_id, *, admin=False, history=True):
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
    events = (
        list(
            await db.scalars(
                select(Event)
                .where(Event.user_id == user_id)
                .order_by(Event.version.desc(), Event.id.desc())
                .limit(100)
            )
        )
        if history
        else []
    )
    visible = bool(
        await db.scalar(
            select(User.id)
            .outerjoin(Profile, Profile.user_id == User.id)
            .where(User.id == user_id, repo.eligible(), repo.published())
        )
    )
    return ProfileRead(
        id=user_id,
        name=name(user),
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
    await require_user(db, user_id, lock=True)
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
    return profile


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
        profile = await locked_profile(db, user_id, data.version, create=True)
        previous = (
            await db.get(Revision, profile.draft_revision_id)
            if profile.draft_revision_id
            else None
        )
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
        revision = Revision(
            user_id=user_id,
            number=profile.version,
            portrait_file_id=data.portrait_file_id,
            introduction=data.introduction,
            quote=data.quote or None,
            status="DRAFT",
            created_by_user_id=actor.user_id,
        )
        db.add(revision)
        await db.flush()
        profile.draft_revision_id = revision.id
        event(db, actor, profile, revision, "SAVED")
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
    if action in {"publish", "request-changes", "reject"}:
        actor.require(MANAGE)
        if not admin:
            raise HTTPException(403, "Admin review is required")
    async with mutation(db):
        profile = await locked_profile(db, user_id, version)
        revision = (
            await db.get(Revision, profile.draft_revision_id)
            if profile.draft_revision_id
            else None
        )
        if revision is None:
            raise HTTPException(409, "Save a public profile first")
        if action == "hide":
            profile.is_published = False
            # Invalidate any outstanding submission so a stale approval cannot undo
            # a hide. A new submission and a fresh admin review are always required.
            if revision.status == "PENDING":
                revision.status = "DRAFT"
        else:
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
            action.upper(),
            feedback.strip() if feedback else None,
        )
    return await detail(db, actor, user_id, admin=admin)


async def public_read(db, user):
    profile = await db.get(Profile, user.id)
    revision = await db.get(Revision, profile.published_revision_id)
    return PublicProfileRead(
        id=profile.public_id,
        name=name(user),
        assignments=await repo.assignments(db, user.id),
        portrait_url=f"/api/v1/public/coordinators/{profile.public_id}/portrait",
        introduction=revision.introduction,
        quote=revision.quote,
    )
