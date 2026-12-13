from sqlalchemy.ext.asyncio import AsyncSession

from app.core.read_cache import CacheSlot, ReadCache, cached_read
from app.modules.locations.repositories import network_repository as repo
from app.modules.locations.schemas.network import NetworkSnapshot

NETWORK_MAP = CacheSlot("network", "map", ttl=60, max_bytes=512 * 1024)


async def snapshot(db: AsyncSession, cache: ReadCache | None) -> NetworkSnapshot:
    async def load() -> NetworkSnapshot:
        overview, districts = await repo.overview(db)
        return NetworkSnapshot(overview=overview, districts=districts)

    return await cached_read(cache, db, NETWORK_MAP, NetworkSnapshot, load)
