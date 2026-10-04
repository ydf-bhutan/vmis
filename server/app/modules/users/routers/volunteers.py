from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.users.schemas import VolunteerRead, VolunteerRegister
from app.modules.users.services.volunteers import register_volunteer
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/volunteers", tags=["volunteers"])


@router.post(
    "/register",
    response_model=ApiResponse[VolunteerRead],
    status_code=status.HTTP_201_CREATED,
)
async def register(
    data: VolunteerRegister, session: AsyncSession = Depends(get_db)
) -> ApiResponse[VolunteerRead]:
    volunteer = await register_volunteer(session, data)
    return ApiResponse[VolunteerRead](
        message="Volunteer registered successfully", data=volunteer
    )
