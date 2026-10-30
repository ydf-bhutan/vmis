"""Minimal active references for event editors; no catalog management data."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_types.models import EventType
from app.modules.focus_areas.models import FocusArea
from app.modules.gnh_pillars.models import GnhPillar
from app.modules.sdgs.models import Sdg
from app.modules.skills.models import Skill


async def active_options(db: AsyncSession) -> dict[str, list[dict]]:
    catalogs: dict[str, type[EventType | Skill | FocusArea | Sdg | GnhPillar]] = {
        "event_types": EventType,
        "skills": Skill,
        "focus_areas": FocusArea,
        "sdgs": Sdg,
        "gnh_pillars": GnhPillar,
    }
    result = {}
    for name, model in catalogs.items():
        rows = await db.execute(
            select(model.id, model.name)
            .where(model.is_active.is_(True))
            .order_by(model.name, model.id)
            .limit(1001)
        )
        result[name] = [dict(row) for row in rows.mappings()]
    return result
