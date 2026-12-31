"""Own-account image attachment, retirement and private display access."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.audit.services.capture import capture
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation, now
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.schemas.avatar import AvatarRead, AvatarUpdate


async def update_avatar(
    service: FileService, actor: WorkflowActor, data: AvatarUpdate | None
) -> AvatarRead:
    actor.require("profile.update")
    db = service.db
    async with mutation(db):
        # Match the account deletion lock order, and serialize replacements/creation.
        user = await db.scalar(
            select(User)
            .where(User.id == actor.user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if user is None or user.deleted_at or user.status != UserStatus.ACTIVE:
            raise HTTPException(401, "Account is unavailable")
        profile = await db.get(UserProfile, actor.user_id, populate_existing=True)
        old_id = profile.profile_image_file_id if profile else None
        next_id = data.file_id if data else None
        if next_id == old_id:
            return AvatarRead(avatar_file_id=old_id)
        if data:
            file = await service.promote_file(
                actor, data.file_id, allowed_purposes={"USER_AVATAR"}
            )
            if (
                file.detected_mime_type not in {"image/jpeg", "image/png"}
                or not file.attributes
                or file.attributes.get("avatar_validated") is not True
            ):
                raise HTTPException(422, "This file is not a verified avatar image")
        if profile is None:
            profile = UserProfile(user_id=actor.user_id)
            db.add(profile)
        profile.profile_image_file_id = next_id
        await db.flush()
        if old_id:
            old = await db.scalar(
                select(File)
                .where(File.id == old_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            if (
                old
                and old.purpose == "USER_AVATAR"
                and old.uploaded_by_user_id == actor.user_id
            ):
                old.status = FileStatus.DELETED
                old.deleted_at = old.deleted_at or now()
                # Retired avatars have no domain reference; the normal worker reclaims them.
                old.is_temporary = True
                old.expires_at = now()
        await emit(
            db,
            actor,
            "user",
            actor.user_id,
            "AVATAR_UPDATED" if data else "AVATAR_REMOVED",
            data={
                "previous_file_id": str(old_id) if old_id else None,
                "avatar_file_id": str(next_id) if next_id else None,
            },
            recorder=capture,
        )
    return AvatarRead(avatar_file_id=next_id)


async def avatar_download(
    service: FileService, actor: WorkflowActor, *, user_id: uuid.UUID | None = None
) -> DownloadResponse | None:
    """A supplied user_id must first be authorized through its owning domain record."""
    owner_id = user_id if user_id is not None else actor.user_id
    user = await service.db.get(User, owner_id)
    if user is None or user.deleted_at is not None:
        return None
    profile = await service.db.get(UserProfile, owner_id)
    if not profile or not profile.profile_image_file_id:
        return None

    async def authorize(file: File) -> bool:
        return (
            file.id == profile.profile_image_file_id
            and file.uploaded_by_user_id == owner_id
            and file.purpose == "USER_AVATAR"
            and not file.is_temporary
        )

    async with mutation(service.db):
        return await service.create_domain_download_url(
            profile.profile_image_file_id, actor=actor, authorize=authorize
        )
