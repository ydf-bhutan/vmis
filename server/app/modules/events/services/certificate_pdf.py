"""Render a certificate with Chromium on a subprocess-capable event loop."""

import asyncio
import sys

from playwright.async_api import async_playwright


async def render_certificate_pdf(document: str, *, landscape: bool) -> bytes:
    # Uvicorn's Windows reload process uses a SelectorEventLoop, which cannot
    # launch the Playwright driver subprocess. Give Playwright its own Proactor
    # loop without changing the API server's event loop or reload behaviour.
    if sys.platform == "win32" and not isinstance(
        asyncio.get_running_loop(), asyncio.ProactorEventLoop
    ):
        return await asyncio.to_thread(_render_on_proactor_loop, document, landscape)
    return await _render_with_chromium(document, landscape)


def _render_on_proactor_loop(document: str, landscape: bool) -> bytes:
    with asyncio.Runner(loop_factory=asyncio.ProactorEventLoop) as runner:
        return runner.run(_render_with_chromium(document, landscape))


async def _render_with_chromium(document: str, landscape: bool) -> bytes:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            page = await browser.new_page(java_script_enabled=False)
            # Certificates contain only escaped text and validated inline assets.
            # Rendering must never contact remote URLs from submitted content.
            await page.route("**/*", lambda route: route.abort())
            await page.set_content(document, wait_until="load")
            await page.add_style_tag(
                content=(
                    "@page { size: A4 "
                    + ("landscape" if landscape else "portrait")
                    + "; margin: 0; }"
                )
            )
            await page.evaluate("document.fonts.ready")
            return await page.pdf(
                format="A4",
                landscape=landscape,
                print_background=True,
                prefer_css_page_size=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            )
        finally:
            await browser.close()
