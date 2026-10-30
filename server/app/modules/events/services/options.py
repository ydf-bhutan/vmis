from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.repositories.options import active_options
from app.modules.events.schemas.event import EventEditorOptions


async def editor_options(db: AsyncSession) -> EventEditorOptions:
    values = await active_options(db)
    if any(len(rows) > 1000 for rows in values.values()):
        raise HTTPException(
            409, "An event catalog exceeds the editor limit; contact an administrator"
        )
    return EventEditorOptions.model_validate(values)
