"""Base collector abstractions, robots.txt guard, rate limiting, and provenance dataclasses."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from research_engine.core.security import compute_sha256, validate_public_url


@dataclass
class CollectedDocument:
    url: str
    canonical_url: str
    title: str
    raw_content: bytes
    content_type: str
    connector: str
    http_status: int = 200
    markdown_content: str | None = None
    license_hint: str | None = None
    etag: str | None = None
    last_modified: str | None = None
    retrieved_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    metadata: dict = field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        return compute_sha256(self.raw_content)


@dataclass
class DiscoveredURL:
    url: str
    title: str = ""
    source_hint: str = ""


class DomainRateLimiter:
    """Async per-domain token/interval rate limiter."""

    def __init__(self) -> None:
        self._last_request: dict[str, float] = {}
        self._lock = asyncio.Lock()

    async def wait(self, domain: str, rpm: int = 20) -> None:
        interval = 60.0 / max(1, rpm)
        async with self._lock:
            now = time.monotonic()
            last = self._last_request.get(domain, 0.0)
            delay = interval - (now - last)
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request[domain] = time.monotonic()


async def check_robots_allowed(
    url: str,
    user_agent: str,
    client: httpx.AsyncClient,
) -> bool:
    """Fetch and evaluate robots.txt respectfully; allow if robots.txt is 404."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        resp = await client.get(robots_url, timeout=5.0)
        if resp.status_code in (404, 410):
            return True
        if resp.status_code >= 400:
            return False
        rp = RobotFileParser()
        rp.parse(resp.text.splitlines())
        return rp.can_fetch(user_agent, url)
    except httpx.HTTPError:
        return False


class BaseConnector(ABC):
    name: str

    def __init__(self, user_agent: str = "JXResearchEngine/1.0", rate_limiter: DomainRateLimiter | None = None) -> None:
        self.user_agent = user_agent
        self.rate_limiter = rate_limiter or DomainRateLimiter()

    def validate_url(self, url: str) -> str:
        return validate_public_url(url)

    @abstractmethod
    async def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        respect_robots: bool = True,
        rpm: int = 20,
    ) -> CollectedDocument | None:
        """Fetch a single resource; return None on 304 Not Modified."""

    async def discover(self, url: str, limit: int = 25) -> list[DiscoveredURL]:
        """Discover child URLs (e.g. sitemap, RSS, repo tree)."""
        return [DiscoveredURL(url=self.validate_url(url))]
