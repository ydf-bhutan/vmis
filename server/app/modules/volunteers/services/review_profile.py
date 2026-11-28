"""A safe profile projection; callers authorize the exact membership/consent first."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.locations.models import Country
from app.modules.locations.repositories.location_repository import ancestors
from app.modules.portfolios.models import UserPortfolio
from app.modules.users.models import User, UserProfile
from app.modules.volunteers.schemas import (
    PersonalProfileResponse,
    ReviewApplicant,
    VolunteerProfileResponse,
)
from app.modules.volunteers.services.eligibility import calculate


async def read_review_profile(
    db: AsyncSession, user_id: uuid.UUID | None, settings: Settings
) -> ReviewApplicant | None:
    user = await db.get(User, user_id) if user_id else None
    if user is None or user.deleted_at is not None:
        return None
    profile = await db.get(UserProfile, user.id)
    programme = await db.scalar(
        select(UserPortfolio).where(UserPortfolio.user_id == user.id)
    )
    country = (
        await db.get(Country, profile.country_id)
        if profile and profile.country_id
        else None
    )
    path = (
        await ancestors(db, profile.location_id)
        if profile and profile.location_id
        else []
    )
    return ReviewApplicant(
        avatar_file_id=profile.profile_image_file_id if profile else None,
        user_id=user.id,
        username=user.username,
        email=user.email,
        first_name=profile.first_name if profile else None,
        middle_name=profile.middle_name if profile else None,
        last_name=profile.last_name if profile else None,
        account_status=user.status.value,
        profile=PersonalProfileResponse.model_validate(profile) if profile else None,
        volunteering=VolunteerProfileResponse.model_validate(programme)
        if programme
        else None,
        eligibility=await calculate(db, settings, user.id),
        country_name=country.name if country else None,
        address_path=[node.name for node in path],
    )
