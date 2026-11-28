from fastapi import Depends, HTTPException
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


def require_file_permission(permission_code: str):
    """Declare route access without replacing file ownership/domain authorization."""

    async def dependency(actor: FileActor = Depends(get_file_actor)) -> FileActor:
        actor.require(permission_code)
        return actor

    return dependency


def require_any_file_permission(*permission_codes: str):
    async def dependency(actor: FileActor = Depends(get_file_actor)) -> FileActor:
        if not actor.permissions.intersection(permission_codes):
            raise HTTPException(403, "Insufficient permissions")
        return actor

    return dependency
