"""Synthetic credentials and HTTP helpers for database-backed auth workflows."""

import httpx

from app.modules.users.models import User

PASSWORD = "synthetic-old-password-123"
NEW_PASSWORD = " synthetic-new-password-456 "


async def sign_in(
    client: httpx.AsyncClient, user: User, password: str = PASSWORD
) -> httpx.Response:
    response = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response


def bearer(response: httpx.Response) -> dict[str, str]:
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}
