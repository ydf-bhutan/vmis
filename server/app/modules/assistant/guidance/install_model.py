"""Download the embedding model into the private Ollama service of a deployment."""

import asyncio

import httpx

from app.core.config import Settings, get_settings
from app.modules.assistant.guidance.embeddings import MODEL, embedding_url


async def install(client: httpx.AsyncClient, settings: Settings) -> bool:
    """False when the model was already there. Never touches another Ollama."""
    if not settings.vimo_guidance_private_network:
        raise ValueError("Installing the model requires the private Ollama service")
    base = embedding_url(settings)
    found = await client.post(f"{base}/api/show", json={"model": MODEL}, timeout=10)
    if found.status_code != 404:
        found.raise_for_status()
        return False
    response = await client.post(
        f"{base}/api/pull",
        json={"model": MODEL, "stream": False},
        timeout=httpx.Timeout(1_200, connect=10),
    )
    response.raise_for_status()
    if response.json().get("status") != "success":
        raise RuntimeError("Ollama did not finish installing the embedding model")
    return True


async def main() -> None:
    async with httpx.AsyncClient(follow_redirects=False) as client:
        installed = await install(client, get_settings())
    print("Installed the embedding model." if installed else "Already installed.")


if __name__ == "__main__":
    asyncio.run(main())
