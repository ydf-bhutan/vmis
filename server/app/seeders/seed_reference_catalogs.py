"""Insert the bundled VMIS reference catalog values without overwriting edits."""

import asyncio
import json
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.modules.audit.seeds import record_catalog_seed
from app.modules.event_types.models.event_type import EventType
from app.modules.focus_areas.models.focus_area import FocusArea
from app.modules.gnh_pillars.models.gnh_pillar import GnhPillar
from app.modules.organizations.models import OrganizationType
from app.modules.portfolio_records.models import AchievementCategory
from app.modules.qualifications.models.qualification import Qualification
from app.modules.resource_categories.models.resource_category import ResourceCategory
from app.modules.sdgs.models.sdg import Sdg
from app.modules.skills.models.skill import Skill

MODELS = {
    "sdgs": Sdg,
    "gnh_pillars": GnhPillar,
    "focus_areas": FocusArea,
    "qualifications": Qualification,
    "achievement_categories": AchievementCategory,
    "event_types": EventType,
    "organization_types": OrganizationType,
    "resource_categories": ResourceCategory,
    "skills": Skill,
}


async def seed(db: AsyncSession) -> None:
    data = json.loads(
        Path(__file__)
        .with_name("data")
        .joinpath("reference_catalogs.json")
        .read_text(encoding="utf-8")
    )
    created: dict[str, int] = {}
    for name, model in MODELS.items():
        if data[name]:
            inserted = await db.scalars(
                insert(model)
                .values(data[name])
                .on_conflict_do_nothing()
                .returning(model.__table__.c.id)
            )
            created[name] = len(inserted.all())
    await db.execute(
        text("""
        SELECT setval(
            pg_get_serial_sequence('sdgs', 'goal_number'),
            GREATEST((SELECT COALESCE(MAX(goal_number), 1) FROM sdgs),
                     (SELECT last_value FROM sdgs_goal_number_seq)),
            true
        )
    """)
    )
    await record_catalog_seed(db, created)
    await db.commit()


async def main() -> None:
    async with get_session_factory()() as db:
        await seed(db)
    print("Reference catalogs seeded.")


if __name__ == "__main__":
    asyncio.run(main())
