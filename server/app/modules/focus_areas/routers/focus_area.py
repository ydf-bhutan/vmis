from app.modules.focus_areas.models import FocusArea
from app.modules.focus_areas.schemas import FocusAreaCreate, FocusAreaRead
from app.shared.catalog_router import make_catalog_router

router = make_catalog_router(
    FocusArea,
    path="focus-areas",
    label="Focus area",
    permission="focus_areas",
    create_schema=FocusAreaCreate,
    read_schema=FocusAreaRead,
)
