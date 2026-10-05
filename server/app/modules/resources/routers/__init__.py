from app.modules.resources.routers.resource_categories import (
    router as resource_categories_router,
)
from app.modules.resources.routers.volunteer_terms import (
    router as volunteer_terms_router,
)

__all__ = ["resource_categories_router", "volunteer_terms_router"]
