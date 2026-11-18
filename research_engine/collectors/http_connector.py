"""Direct HTTP and sitemap connector with SSRF protection, robots.txt, and conditional GET."""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from research_engine.collectors.base import (
    BaseConnector,
    CollectedDocument,
    DiscoveredURL,
    check_robots_allowed,
)
from research_engine.core.exceptions import SecurityViolationError


class DirectHTTPConnector(BaseConnector):
    name = "http"

    def __init__(self, user_agent: str = "JXResearchEngine/1.0", timeout_seconds: float = 20.0) -> None:
        super().__init__(user_agent=user_agent)
        self.timeout_seconds = timeout_seconds

    async def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        respect_robots: bool = True,
        rpm: int = 20,
    ) -> CollectedDocument | None:
        canonical = self.validate_url(url)
        domain = urlparse(canonical).netloc
        await self.rate_limiter.wait(domain, rpm=rpm)

        headers = {"User-Agent": self.user_agent}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified

        async with httpx.AsyncClient(timeout=self.timeout_seconds, follow_redirects=False) as client:
            if respect_robots and not await check_robots_allowed(canonical, self.user_agent, client):
                raise SecurityViolationError(f"Blocked by robots.txt policy: {canonical}")

            resp = await client.get(canonical, headers=headers)
            if resp.status_code == 304:
                return None
            if 300 <= resp.status_code < 400 and "location" in resp.headers:
                resolved_location = urljoin(canonical, resp.headers["location"])
                redirect_target = self.validate_url(resolved_location)
                resp = await client.get(redirect_target, headers=headers)
                canonical = redirect_target
            resp.raise_for_status()

        content_type = resp.headers.get("content-type", "text/html").split(";")[0].strip()
        title = ""
        if "html" in content_type:
            soup = BeautifulSoup(resp.text, "lxml")
            if soup.title and soup.title.string:
                title = soup.title.string.strip()

        return CollectedDocument(
            url=url,
            canonical_url=canonical,
            title=title or canonical,
            raw_content=resp.content,
            content_type=content_type,
            connector=self.name,
            http_status=resp.status_code,
            etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"),
        )

    async def discover(self, url: str, limit: int = 25) -> list[DiscoveredURL]:
        canonical = self.validate_url(url)
        parsed = urlparse(canonical)
        sitemap_url = f"{parsed.scheme}://{parsed.netloc}/sitemap.xml"
        discovered: list[DiscoveredURL] = []
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(sitemap_url, headers={"User-Agent": self.user_agent})
                if resp.status_code == 200 and "<urlset" in resp.text:
                    soup = BeautifulSoup(resp.text, "xml")
                    for loc in soup.find_all("loc"):
                        if loc.string:
                            try:
                                safe_url = self.validate_url(loc.string.strip())
                                discovered.append(DiscoveredURL(url=safe_url, source_hint="sitemap"))
                                if len(discovered) >= limit:
                                    break
                            except SecurityViolationError:
                                continue
        except Exception:  # noqa: BLE001
            pass

        return discovered or [DiscoveredURL(url=canonical, source_hint="root")]
