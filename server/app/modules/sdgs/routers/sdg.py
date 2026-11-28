from app.modules.sdgs.models import Sdg
from app.modules.sdgs.schemas import SdgCreate, SdgRead
from app.shared.catalog_router import make_catalog_router

router = make_catalog_router(
    Sdg,
    path="sdgs",
    label="SDG",
    permission="sdgs",
    create_schema=SdgCreate,
    read_schema=SdgRead,
)
