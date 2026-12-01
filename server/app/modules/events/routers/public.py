"""Public details of published opportunities open to all volunteers."""

from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.modules.events.schemas.event import PublicEventDetail, PublicEventSummary
from app.modules.events.services import public_events
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services import FileService
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/public/events", tags=["public-events"])


@router.get("", response_model=PaginatedApiResponse[PublicEventSummary])
async def list_public_events(
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    files: FileService = Depends(get_file_service),
) -> PaginatedApiResponse[PublicEventSummary]:
    response.headers["Cache-Control"] = "no-store"
    rows, meta = await public_events.upcoming(files, pagination)
    return PaginatedApiResponse(data=rows, meta=meta)


@router.get("/{event_id}", response_model=ApiResponse[PublicEventDetail])
async def get_public_event(
    event_id: UUID, response: Response, files: FileService = Depends(get_file_service)
):
    response.headers["Cache-Control"] = "no-store"
    return {"data": await public_events.detail(files, event_id)}
