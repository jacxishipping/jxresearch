"""Firecrawl API v1 connector for documentation scraping and sitemap discovery."""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

from research_engine.collectors.base import BaseConnector, CollectedDocument, DiscoveredURL
from research_engine.core.exceptions import ProviderUnavailableError


class FirecrawlConnector(BaseConnector):
    name = "firecrawl"

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.firecrawl.dev/v1",
        user_agent: str = "JXResearchEngine/1.0",
    ) -> None:
        super().__init__(user_agent=user_agent)
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("CHANGE_ME"))

    async def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        respect_robots: bool = True,
        rpm: int = 20,
    ) -> CollectedDocument | None:
        if not self.is_configured():
            raise ProviderUnavailableError("FIRECRAWL_API_KEY is not configured")

        canonical = self.validate_url(url)
        await self.rate_limiter.wait(urlparse(canonical).netloc, rpm=rpm)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {"url": canonical, "formats": ["markdown", "html"]}

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(f"{self.base_url}/scrape", json=payload, headers=headers)
            resp.raise_for_status()
            body = resp.json()

        data = body.get("data", {})
        markdown = data.get("markdown", "")
        html = data.get("html", "") or markdown
        metadata = data.get("metadata", {})
        title = metadata.get("title") or canonical

        return CollectedDocument(
            url=url,
            canonical_url=canonical,
            title=title,
            raw_content=html.encode("utf-8"),
            markdown_content=markdown,
            content_type="text/html" if data.get("html") else "text/markdown",
            connector=self.name,
            http_status=int(metadata.get("statusCode", 200)),
            metadata=metadata,
        )

    async def discover(self, url: str, limit: int = 25) -> list[DiscoveredURL]:
        if not self.is_configured():
            return [DiscoveredURL(url=self.validate_url(url), source_hint="unconfigured_fallback")]

        canonical = self.validate_url(url)
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{self.base_url}/map",
                json={"url": canonical, "limit": limit},
                headers=headers,
            )
            resp.raise_for_status()
            links = resp.json().get("links", [])

        results: list[DiscoveredURL] = []
        for link in links[:limit]:
            try:
                results.append(DiscoveredURL(url=self.validate_url(link), source_hint="firecrawl_map"))
            except Exception:  # noqa: BLE001
                continue
        return results
