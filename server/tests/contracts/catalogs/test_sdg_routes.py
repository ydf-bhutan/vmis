from app.db.base import Base
from app.main import app
from app.modules.sdgs.models import Sdg as SDG


def test_sdg_routes_and_model_are_registered() -> None:
    paths = app.openapi()["paths"]
    assert {"get", "post"} <= set(paths["/api/v1/sdgs"])
    assert {"get", "put", "delete"} <= set(paths["/api/v1/sdgs/{record_id}"])
    assert "patch" in paths["/api/v1/sdgs/{record_id}/status"]
    assert Base.metadata.tables["sdgs"] is SDG.__table__
