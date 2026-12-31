from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.locations.bhutan import (
    BHUTAN_JURISDICTION_CODES,
    BHUTAN_SUBDIVISION_CODES,
)
from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import Organization
from app.modules.skills.models import Skill
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import PaginationMeta


async def active_skills(
    search: str,
    session: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[Skill], PaginationMeta]:
    statement = select(Skill).where(Skill.is_active.is_(True))
    if term := search.strip():
        statement = statement.where(Skill.name.icontains(term, autoescape=True))
    rows, meta = await paginate_statement(
        session, statement.order_by(Skill.name, Skill.id), pagination
    )
    return rows, meta


async def active_name_exists(session: AsyncSession, model, name: str) -> bool:
    active = (
        model.status == "ACTIVE" if model is Organization else model.is_active.is_(True)
    )
    return bool(
        await session.scalar(
            select(
                exists().where(func.lower(model.name) == name.strip().lower(), active)
            )
        )
    )


def profile_location_statement(
    country: str, dzongkhag: str, gewog: str, chiwog: str | None
):
    district, block = aliased(Location), aliased(Location)
    district_type, block_type = aliased(LocationType), aliased(LocationType)
    if not chiwog:
        return (
            select(Location)
            .join(LocationType, Location.location_type_id == LocationType.id)
            .join(district, Location.parent_id == district.id)
            .join(district_type, district.location_type_id == district_type.id)
            .join(Country, Location.country_id == Country.id)
            .where(
                Country.is_active.is_(True),
                func.lower(Country.name) == country.strip().lower(),
                Location.is_active.is_(True),
                LocationType.is_active.is_(True),
                LocationType.code.in_(BHUTAN_JURISDICTION_CODES),
                func.lower(Location.name) == gewog.strip().lower(),
                district.is_active.is_(True),
                district_type.is_active.is_(True),
                district_type.code == "DZONGKHAG",
                func.lower(district.name) == dzongkhag.strip().lower(),
            )
        )
    statement = (
        select(Location)
        .join(LocationType, Location.location_type_id == LocationType.id)
        .join(block, Location.parent_id == block.id)
        .join(block_type, block.location_type_id == block_type.id)
        .join(district, block.parent_id == district.id)
        .join(district_type, district.location_type_id == district_type.id)
        .join(Country, Location.country_id == Country.id)
        .where(
            Country.is_active.is_(True),
            func.lower(Country.name) == country.strip().lower(),
            district.is_active.is_(True),
            district_type.is_active.is_(True),
            district_type.code == "DZONGKHAG",
            func.lower(district.name) == dzongkhag.strip().lower(),
            block.is_active.is_(True),
            block_type.is_active.is_(True),
            block_type.code.in_(BHUTAN_JURISDICTION_CODES),
            func.lower(block.name) == gewog.strip().lower(),
            Location.is_active.is_(True),
            LocationType.is_active.is_(True),
            LocationType.code.in_(BHUTAN_SUBDIVISION_CODES),
        )
    )
    if chiwog is not None:
        statement = statement.where(func.lower(Location.name) == chiwog.strip().lower())
    return statement


async def validate_profile_lookups(
    session: AsyncSession,
    *,
    country: str,
    organization: str | None,
    dzongkhag: str,
    gewog: str,
    chiwog: str | None = None,
) -> str | None:
    for model, name, label in [
        (Country, country, "Country"),
        (Location, dzongkhag, "Dzongkhag"),
    ]:
        if not await active_name_exists(session, model, name):
            return f"{label} does not exist or is inactive"
    if organization and not await active_name_exists(
        session, Organization, organization
    ):
        return "Organization does not exist or is inactive"
    district, district_type = aliased(Location), aliased(LocationType)
    block_valid = await session.scalar(
        select(
            exists(
                select(Location.id)
                .join(LocationType, Location.location_type_id == LocationType.id)
                .join(district, Location.parent_id == district.id)
                .join(district_type, district.location_type_id == district_type.id)
                .join(Country, Location.country_id == Country.id)
                .where(
                    Location.is_active.is_(True),
                    LocationType.is_active.is_(True),
                    LocationType.code.in_(BHUTAN_JURISDICTION_CODES),
                    func.lower(Location.name) == gewog.strip().lower(),
                    district.is_active.is_(True),
                    district_type.is_active.is_(True),
                    district_type.code == "DZONGKHAG",
                    func.lower(district.name) == dzongkhag.strip().lower(),
                    func.lower(Country.name) == country.strip().lower(),
                    Country.is_active.is_(True),
                )
            )
        )
    )
    if not block_valid:
        return "Gewog or Thromde does not exist or does not belong to the selected Dzongkhag"
    if chiwog and not await session.scalar(
        select(exists(profile_location_statement(country, dzongkhag, gewog, chiwog)))
    ):
        return "Chiwog or Demkhong does not exist or does not belong to the selected Gewog or Thromde"
    return None
