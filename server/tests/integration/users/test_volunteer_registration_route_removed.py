import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_volunteer_account_registration_route_is_removed():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://localhost"
    ) as client:
        response = await client.post("/api/v1/volunteers/register", json={})
    assert response.status_code == 404
