import runpy

import pytest
from httpx import ASGITransport, AsyncClient

from app import main
from app.core import config
from tests.unit.test_production_settings import production_settings

DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("app_env", "status"), [("development", 200), ("production", 404)]
)
async def test_api_docs_are_only_served_outside_production(
    monkeypatch, app_env, status
):
    settings = production_settings(app_env=app_env)
    monkeypatch.setattr(config, "get_settings", lambda: settings)
    # Build a separate app so the shared one keeps its test settings.
    application = runpy.run_path(main.__file__)["app"]

    async with AsyncClient(
        transport=ASGITransport(app=application), base_url="https://api.example.org"
    ) as client:
        statuses = {path: (await client.get(path)).status_code for path in DOCS_PATHS}
    assert statuses == dict.fromkeys(DOCS_PATHS, status)
