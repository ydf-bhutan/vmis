import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.schemas import EventRegistrationRead
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


async def attach_participant_avatar_url(
    session: AsyncSession,
    participant: EventRegistrationRead,
    file_actor: FileActor,
    files: FileService,
) -> None:
    participant.avatar_url = await participant_avatar_url(
        session,
        participant.volunteer_user_id,
        participant.avatar_file_id,
        file_actor,
        files,
    )


async def participant_avatar_url(
    session: AsyncSession,
    volunteer_user_id: uuid.UUID,
    avatar_file_id: uuid.UUID | None,
    file_actor: FileActor,
    files: FileService,
) -> str | None:
    if avatar_file_id is None:
        return None
    avatar_file = await session.get(File, avatar_file_id)
    if (
        avatar_file is None
        or avatar_file.uploaded_by_user_id != volunteer_user_id
        or avatar_file.purpose != "USER_AVATAR"
        or avatar_file.is_temporary
        or avatar_file.deleted_at is not None
    ):
        return None

    async def authorize(file: File) -> bool:
        return (
            file.id == avatar_file_id
            and file.uploaded_by_user_id == volunteer_user_id
            and file.purpose == "USER_AVATAR"
            and not file.is_temporary
            and file.deleted_at is None
        )

    download = await files.create_domain_download_url(
        avatar_file_id, actor=file_actor, authorize=authorize
    )
    return download.download_url
