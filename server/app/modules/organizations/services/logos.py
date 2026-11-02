"""Owned verified logos use the shared private upload and download service."""

import uuid

from fastapi import HTTPException

from app.modules.files.services import FileService
from app.modules.onboarding.services.common import WorkflowActor


async def attach_logo(
    files: FileService, actor: WorkflowActor, identifier: uuid.UUID | None
) -> None:
    if identifier is None:
        return
    file = await files.promote_file(
        actor, identifier, allowed_purposes={"ORGANIZATION_LOGO"}
    )
    attrs = file.attributes or {}
    if (
        not file.size_bytes
        or file.size_bytes > 2 * 1024**2
        or file.detected_mime_type not in {"image/png", "image/jpeg"}
        or attrs.get("organization_logo_validated") is not True
    ):
        raise HTTPException(
            422,
            "Choose a verified JPEG or PNG organization logo up to 2 MB and 2048 by 2048 pixels",
        )
