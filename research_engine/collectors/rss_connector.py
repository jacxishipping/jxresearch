"""RSS/Atom and arXiv connectors for engineering blogs, release feeds, and research papers."""

from __future__ import annotations

import urllib.parse
from urllib.parse import urlparse

import feedparser
import httpx

from research_engine.collectors.base import BaseConnector, CollectedDocument, DiscoveredURL


class RSSConnector(BaseConnector):
    name = "rss"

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
        await self.rate_limiter.wait(urlparse(canonical).netloc, rpm=rpm)

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(canonical, headers={"User-Agent": self.user_agent})
            if resp.status_code == 304:
                return None
            resp.raise_for_status()

        parsed = feedparser.parse(resp.text)
        feed_title = parsed.feed.get("title", canonical)
        lines = [f"# {feed_title}\n"]
        for entry in parsed.entries[:25]:
            lines.append(f"## {entry.get('title', 'Untitled')}")
            if entry.get("link"):
                lines.append(f"Source: {entry.get('link')}")
            if entry.get("summary"):
                lines.append(str(entry.get("summary")))
            lines.append("")

        markdown = "\n".join(lines)
        return CollectedDocument(
            url=url,
            canonical_url=canonical,
            title=feed_title,
            raw_content=resp.content,
            markdown_content=markdown,
            content_type="application/xml",
            connector=self.name,
            http_status=resp.status_code,
            etag=resp.headers.get("etag"),
            last_modified=resp.headers.get("last-modified"),
            metadata={"entry_count": len(parsed.entries)},
        )

    async def discover(self, url: str, limit: int = 25) -> list[DiscoveredURL]:
        canonical = self.validate_url(url)
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(canonical, headers={"User-Agent": self.user_agent})
            resp.raise_for_status()
        parsed = feedparser.parse(resp.text)
        results: list[DiscoveredURL] = []
        for entry in parsed.entries[:limit]:
            link = entry.get("link")
            if link:
                try:
                    results.append(
                        DiscoveredURL(
                            url=self.validate_url(link),
                            title=entry.get("title", ""),
                            source_hint="rss_entry",
                        )
                    )
                except Exception:  # noqa: BLE001
                    continue
        return results


class ArxivConnector(BaseConnector):
    name = "arxiv"

    async def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        respect_robots: bool = True,
        rpm: int = 10,
    ) -> CollectedDocument | None:
        canonical = self.validate_url(url)
        await self.rate_limiter.wait("export.arxiv.org", rpm=rpm)

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(canonical, headers={"User-Agent": self.user_agent})
            resp.raise_for_status()

        parsed = feedparser.parse(resp.text)
        lines = ["# arXiv Research Feed\n"]
        for entry in parsed.entries[:20]:
            lines.append(f"## {entry.get('title', 'Untitled Paper')}")
            lines.append(f"URL: {entry.get('id', '')}")
            lines.append(entry.get("summary", "").strip())
            lines.append("")

        return CollectedDocument(
            url=url,
            canonical_url=canonical,
            title="arXiv Query Result",
            raw_content=resp.content,
            markdown_content="\n".join(lines),
            content_type="application/atom+xml",
            connector=self.name,
            http_status=resp.status_code,
            license_hint="CC-BY-4.0",
            metadata={"paper_count": len(parsed.entries)},
        )

    @staticmethod
    def build_search_url(query: str, max_results: int = 10) -> str:
        encoded = urllib.parse.quote_plus(query)
        return f"https://export.arxiv.org/api/query?search_query=all:{encoded}&start=0&max_results={max_results}"
