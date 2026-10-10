from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.permissions.repositories.permissions import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User


async def get_file_actor(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> FileActor:
    return FileActor(user.id, frozenset(await get_user_permission_codes(db, user.id)))


def get_file_service(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)
) -> FileService:
    return FileService(db, settings)
