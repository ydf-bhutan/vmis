from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events.schemas import EventSubmissionPolicy
from app.modules.events.schemas.draft import EventEditorOptions
from app.modules.events.schemas.settings import EventSettingsRead, EventSettingsUpdate
from app.modules.events.services import event_policies as event_policies_service
from app.modules.events.services import settings as event_settings
from app.modules.events.services.options import editor_options
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import require_any_file_permission
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("/options", response_model=ApiResponse[EventEditorOptions])
async def options(
    _: FileActor = Depends(
        require_any_file_permission("events.read", "events.create", "events.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventEditorOptions]:
    return ApiResponse(data=await editor_options(session))


@router.get("/submission-policy", response_model=ApiResponse[EventSubmissionPolicy])
async def event_submission_policy(
    response: Response,
    actor: FileActor = Depends(
        require_any_file_permission("events.create", "events.update", "events.publish")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSubmissionPolicy]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event submission policy retrieved successfully",
        data=await event_policies_service.get_submission_policy(session, actor.user_id),
    )


@router.get("/settings", response_model=ApiResponse[EventSettingsRead])
async def get_event_settings(
    response: Response,
    _actor: User = Depends(require_permission("events.settings.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSettingsRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event settings retrieved successfully",
        data=await event_settings.read_event_settings(session),
    )


@router.put("/settings", response_model=ApiResponse[EventSettingsRead])
async def update_event_settings(
    data: EventSettingsUpdate,
    response: Response,
    actor: User = Depends(require_permission("events.settings.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSettingsRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event settings saved",
        data=await event_settings.update_event_settings(session, actor.id, data),
    )
