from fastapi import Response

from app.modules.announcements.services.audience import in_audience
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


async def can_view(files: FileService, actor: FileActor, row) -> bool:
    return "announcements.read" in actor.permissions or await in_audience(
        files, actor, row
    )
