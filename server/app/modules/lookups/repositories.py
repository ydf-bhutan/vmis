from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.lookups.models import (
    Country,
    Dzongkhag,
    Gewog,
    NamedLookupMixin,
    Organization,
    Village,
)
<<<<<<< HEAD


async def active_name_exists(
    session: AsyncSession, model: type[NamedLookupMixin], name: str
=======
from app.modules.resources.models import VolunteerTerm

LookupModel = type[NamedLookupMixin] | type[VolunteerTerm]


async def active_name_exists(
    session: AsyncSession, model: LookupModel, name: str
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
) -> bool:
    return bool(
        await session.scalar(
            select(
                exists().where(
                    func.lower(model.name) == name.strip().lower(),
                    model.is_active.is_(True),
                )
            )
        )
    )


async def validate_profile_lookups(
    session: AsyncSession,
    *,
    country: str,
<<<<<<< HEAD
=======
    volunteer_term: str,
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
    organization: str | None,
    dzongkhag: str,
    gewog: str,
    village: str,
) -> str | None:
    checks = (
        (Country, country, "Country does not exist or is inactive"),
<<<<<<< HEAD
=======
        (
            VolunteerTerm,
            volunteer_term,
            "Volunteer Term does not exist or is inactive",
        ),
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
        (Dzongkhag, dzongkhag, "Dzongkhag does not exist or is inactive"),
    )
    for model, name, message in checks:
        if not await active_name_exists(session, model, name):
            return message
    if organization and not await active_name_exists(
        session, Organization, organization
    ):
        return "Organization does not exist or is inactive"
    gewog_valid = await session.scalar(
        select(
            exists().where(
                func.lower(Gewog.name) == gewog.strip().lower(),
                Gewog.is_active.is_(True),
                Gewog.dzongkhag_id == Dzongkhag.id,
                func.lower(Dzongkhag.name) == dzongkhag.strip().lower(),
                Dzongkhag.is_active.is_(True),
            )
        )
    )
    if not gewog_valid:
        return "Gewog does not exist or does not belong to the selected Dzongkhag"
    village_valid = await session.scalar(
        select(
            exists().where(
                func.lower(Village.name) == village.strip().lower(),
                Village.is_active.is_(True),
                Village.gewog_id == Gewog.id,
                func.lower(Gewog.name) == gewog.strip().lower(),
                Gewog.is_active.is_(True),
            )
        )
    )
    if not village_valid:
        return "Village does not exist or does not belong to the selected Gewog"
    return None
