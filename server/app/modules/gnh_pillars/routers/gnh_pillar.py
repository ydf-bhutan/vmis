from app.modules.gnh_pillars.models import GnhPillar
from app.modules.gnh_pillars.schemas import GnhPillarCreate, GnhPillarRead
from app.shared.catalog_router import make_catalog_router

router = make_catalog_router(
    GnhPillar,
    path="gnh-pillars",
    label="GNH pillar",
    permission="gnh_pillars",
    create_schema=GnhPillarCreate,
    read_schema=GnhPillarRead,
)
