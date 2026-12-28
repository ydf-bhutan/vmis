"""Render certificates with Chromium on a subprocess-capable event loop."""

import asyncio
import sys

from playwright.async_api import Browser, async_playwright

RENDER_TIMEOUT_SECONDS = 25


async def render_certificate_pdf(document: str, *, landscape: bool) -> bytes:
    """Render one document. Raises if Chromium fails."""
    result = (await render_certificate_pdfs([document], landscape=landscape))[0]
    if isinstance(result, BaseException):
        raise result
    return result


async def render_certificate_pdfs(
    documents: list[str], *, landscape: bool = True
) -> list[bytes | BaseException]:
    """Render several documents with one browser; failures are returned per item."""
    if not documents:
        return []
    # Uvicorn's Windows reload process uses a SelectorEventLoop, which cannot
    # launch the Playwright driver subprocess. Give Playwright its own Proactor
    # loop without changing the API server's event loop or reload behaviour.
    if sys.platform == "win32" and not isinstance(
        asyncio.get_running_loop(), asyncio.ProactorEventLoop
    ):
        return await asyncio.to_thread(_render_on_proactor_loop, documents, landscape)
    return await _render_with_chromium(documents, landscape)


def _render_on_proactor_loop(
    documents: list[str], landscape: bool
) -> list[bytes | BaseException]:
    if sys.platform == "win32":
        with asyncio.Runner(loop_factory=asyncio.ProactorEventLoop) as runner:
            return runner.run(_render_with_chromium(documents, landscape))
    raise RuntimeError("The Proactor event loop is only available on Windows")


async def _render_one(browser: Browser, document: str, landscape: bool) -> bytes:
    page = await browser.new_page(java_script_enabled=False)
    try:
        # Certificates contain only escaped text and validated inline assets.
        # Rendering must never contact remote URLs from submitted content.
        await page.route("**/*", lambda route: route.abort())
        await page.set_content(document, wait_until="load")
        pdf = await page.pdf(
            format="A4",
            landscape=landscape,
            print_background=True,
            prefer_css_page_size=True,
            margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
        )
    finally:
        await page.close()
    if not pdf.startswith(b"%PDF-"):
        raise ValueError("Invalid certificate PDF output")
    return pdf


async def _render_with_chromium(
    documents: list[str], landscape: bool
) -> list[bytes | BaseException]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        results: list[bytes | BaseException] = []
        try:
            for document in documents:
                try:
                    results.append(
                        await asyncio.wait_for(
                            _render_one(browser, document, landscape),
                            timeout=RENDER_TIMEOUT_SECONDS,
                        )
                    )
                except Exception as error:  # noqa: BLE001 - reported per certificate
                    results.append(error)
        finally:
            await browser.close()
        return results
