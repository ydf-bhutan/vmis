import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.modules.audit.seeds import record_catalog_seed
from app.modules.organizations.models import OrganizationType

TYPES = {
    "SCHOOL": "School",
    "COLLEGE_UNIVERSITY": "College / University",
    "YOUTH_GROUP": "Youth Group",
    "CSO_NGO": "CSO / NGO",
    "COMMUNITY_GROUP": "Community Group",
    "OTHER": "Other",
}


async def seed(db: AsyncSession) -> int:
    created = 0
    for code, name in TYPES.items():
        if (
            await db.scalar(
                select(OrganizationType.id).where(OrganizationType.code == code)
            )
            is None
        ):
            db.add(OrganizationType(code=code, name=name))
            created += 1
    await record_catalog_seed(db, {"organization_types": created})
    await db.commit()
    return created


async def main() -> None:
    async with get_session_factory()() as db:
        print("Organization types created:", await seed(db))


if __name__ == "__main__":
    asyncio.run(main())
