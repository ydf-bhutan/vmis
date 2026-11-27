"""Public summaries of upcoming opportunities open to all volunteers."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events import repositories
from app.modules.events.schemas.event import PublicEventSummary
from app.shared import PaginatedApiResponse, PaginationParams, pagination_params

router = APIRouter(prefix="/api/v1/public/events", tags=["public-events"])


@router.get("", response_model=PaginatedApiResponse[PublicEventSummary])
async def list_public_events(
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
) -> PaginatedApiResponse[PublicEventSummary]:
    response.headers["Cache-Control"] = "no-store"
    rows, meta = await repositories.public_upcoming_events(
        db, pagination, now=datetime.now(UTC)
    )
    return PaginatedApiResponse(
        data=[PublicEventSummary.model_validate(row) for row in rows], meta=meta
    )
