import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import mutation
from app.modules.public_coordinators.models import PublicCoordinatorProfile as Profile
from app.modules.public_coordinators.models import PublicCoordinatorRevision as Revision
from app.modules.public_coordinators.repositories import public_coordinators as repo
from app.modules.users.models import User


async def portrait_download(
    profile_id: uuid.UUID,
    revision: int | None,
    db: AsyncSession,
    files: FileService,
) -> DownloadResponse:
    async with mutation(db):
        # Publication/eligibility are checked again for the image, never just for the JSON.
        public_user = (
            select(User.id)
            .join(Profile, Profile.user_id == User.id)
            .where(
                Profile.public_id == profile_id, repo.eligible(), repo.publicly_listed()
            )
        )
        user_id = await db.scalar(public_user.with_for_update(of=User))
        if user_id is None or await db.scalar(public_user) is None:
            raise HTTPException(404, "Public portrait not found")
        profile = await db.get(Profile, user_id)
        if profile is None or profile.published_revision_id is None:
            raise HTTPException(404, "Public portrait not found")
        published = await db.get(Revision, profile.published_revision_id)
        if (
            published is None
            or published.portrait_file_id is None
            or (revision is not None and published.number != revision)
        ):
            raise HTTPException(404, "Public portrait not found")

        async def authorized(file):
            return (
                file.id == published.portrait_file_id
                and file.purpose == "COORDINATOR_PUBLIC_PORTRAIT"
                and file.deleted_at is None
            )

        download = await files.create_domain_download_url(
            published.portrait_file_id, actor=None, authorize=authorized, preview=True
        )
    return download
