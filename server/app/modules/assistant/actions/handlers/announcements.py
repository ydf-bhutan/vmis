"""Save a Vimo-drafted announcement as an unpublished draft for review."""

from html import escape

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.modules.announcements.schemas.announcement import AnnouncementCreate
from app.modules.announcements.services import announcements as announcement_service
from app.modules.assistant.actions.base import (
    ActionHandler,
    ActionOutcome,
    ActionPreview,
)
from app.modules.assistant.tools.common import clip
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


class AnnouncementDraftArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(
        min_length=10,
        max_length=6000,
        description="Plain text. Separate paragraphs with a blank line.",
    )


def as_html(body: str) -> str:
    paragraphs = [part.strip() for part in body.split("\n\n") if part.strip()]
    return "".join(
        "<p>" + "<br>".join(escape(line) for line in part.splitlines()) + "</p>"
        for part in paragraphs
    )


class CreateAnnouncementDraft(ActionHandler[AnnouncementDraftArguments]):
    kind = "announcement.create_draft"
    tool_name = "request_announcement_draft"
    description = (
        "Offer to save an announcement the user asked you to write as an unpublished "
        "draft. Choosing the audience and publishing happen in the announcement editor."
    )
    arguments = AnnouncementDraftArguments
    permissions = frozenset({"announcements.create"})

    async def prepare(self, db, actor, arguments):
        return ActionPreview(
            title="Save announcement draft",
            summary="It stays unpublished until you review it, choose the audience "
            "and publish it in the editor.",
            confirm_label="Save draft",
            details=[
                ("Title", arguments.title),
                ("Content", clip(arguments.body, 600) or ""),
            ],
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        row = await announcement_service.create(
            FileService(db, settings),
            FileActor(actor.user_id, actor.permissions),
            AnnouncementCreate(
                title=arguments.title, content=as_html(arguments.body), action="DRAFT"
            ),
        )
        return ActionOutcome(
            "Draft saved. Review the audience before publishing.",
            f"/dashboard/announcements/{row.id}/edit",
            "Open draft",
        )
