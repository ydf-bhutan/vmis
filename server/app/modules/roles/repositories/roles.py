from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.roles.models import Role


async def get_volunteer_role(session: AsyncSession) -> Role:
    role = await session.scalar(
        select(Role).where(Role.code == "VOLUNTEER", Role.is_active.is_(True))
    )
    if role is None:
        raise RuntimeError("VOLUNTEER role is not seeded; run the RBAC seeder")
    return role
