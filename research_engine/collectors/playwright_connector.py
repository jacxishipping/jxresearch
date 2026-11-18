"""Playwright browser connector with SSRF request interception and isolation controls."""

from __future__ import annotations

from urllib.parse import urlparse

from research_engine.collectors.base import BaseConnector, CollectedDocument
from research_engine.core.exceptions import ProviderUnavailableError, SecurityViolationError


class PlaywrightConnector(BaseConnector):
    name = "playwright"

    def __init__(self, enabled: bool = False, user_agent: str = "JXResearchEngine/1.0") -> None:
        super().__init__(user_agent=user_agent)
        self.enabled = enabled

    async def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        respect_robots: bool = True,
        rpm: int = 10,
    ) -> CollectedDocument | None:
        if not self.enabled:
            raise ProviderUnavailableError("PLAYWRIGHT_ENABLED is false")

        canonical = self.validate_url(url)
        await self.rate_limiter.wait(urlparse(canonical).netloc, rpm=rpm)

        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
            context = await browser.new_context(user_agent=self.user_agent, java_script_enabled=True)

            async def _route_guard(route) -> None:  # type: ignore[no-untyped-def]
                try:
                    self.validate_url(route.request.url)
                    await route.continue_()
                except SecurityViolationError:
                    await route.abort()

            await context.route("**/*", _route_guard)
            page = await context.new_page()
            resp = await page.goto(canonical, wait_until="domcontentloaded", timeout=25000)
            title = await page.title()
            html = await page.content()
            status = resp.status if resp else 200
            await browser.close()

        return CollectedDocument(
            url=url,
            canonical_url=canonical,
            title=title or canonical,
            raw_content=html.encode("utf-8"),
            content_type="text/html",
            connector=self.name,
            http_status=status,
        )
