import httpx
import pytest

from app.modules.assistant.services.runtime import _NoResponseCookies


@pytest.mark.asyncio
async def test_shared_provider_client_does_not_replay_response_cookies():
    cookies = []

    async def handle(request):
        cookies.append(request.headers.get("cookie"))
        return httpx.Response(
            200, headers={"set-cookie": "provider_session=private; Path=/"}
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), cookies=_NoResponseCookies()
    ) as client:
        await client.get("https://provider.example/one")
        await client.get("https://provider.example/two")
    assert cookies == [None, None]
