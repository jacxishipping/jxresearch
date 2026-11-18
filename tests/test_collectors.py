"""Tests for Firecrawl, GitHub, HTTP, RSS, and arXiv collectors using mocked HTTP transport."""

import base64

import httpx
import pytest

from research_engine.collectors.firecrawl_connector import FirecrawlConnector
from research_engine.collectors.github_connector import GitHubConnector
from research_engine.collectors.http_connector import DirectHTTPConnector
from research_engine.collectors.rss_connector import ArxivConnector, RSSConnector


async def test_firecrawl_connector_scrape(monkeypatch: pytest.MonkeyPatch) -> None:
    async def mock_post(self, url, **kwargs):  # type: ignore[no-untyped-def]
        return httpx.Response(
            200,
            json={
                "success": True,
                "data": {
                    "markdown": "# Tailwind CSS\nUtility-first CSS framework.",
                    "html": "<h1>Tailwind CSS</h1>",
                    "metadata": {"title": "Tailwind CSS Docs", "statusCode": 200},
                },
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    conn = FirecrawlConnector(api_key="fc-test-key")
    doc = await conn.fetch("https://tailwindcss.com/docs")
    assert doc is not None
    assert doc.title == "Tailwind CSS Docs"
    assert "Tailwind CSS" in (doc.markdown_content or "")


async def test_github_connector_fetch_repo_and_license(monkeypatch: pytest.MonkeyPatch) -> None:
    readme_b64 = base64.b64encode(b"# FastAPI\nModern Python web framework.").decode("ascii")

    async def mock_get(self, url, **kwargs):  # type: ignore[no-untyped-def]
        if url.endswith("/readme"):
            return httpx.Response(200, json={"content": readme_b64}, request=httpx.Request("GET", url))
        return httpx.Response(
            200,
            json={
                "full_name": "fastapi/fastapi",
                "description": "FastAPI framework",
                "stargazers_count": 80000,
                "forks_count": 7000,
                "language": "Python",
                "topics": ["python", "fastapi"],
                "license": {"spdx_id": "MIT"},
                "default_branch": "master",
                "archived": False,
            },
            headers={"etag": 'W/"123"'},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    conn = GitHubConnector(token="ghp_test")
    doc = await conn.fetch("https://github.com/fastapi/fastapi")
    assert doc is not None
    assert doc.license_hint == "MIT"
    assert "FastAPI" in (doc.markdown_content or "")


async def test_direct_http_and_rss_and_arxiv_connectors(monkeypatch: pytest.MonkeyPatch) -> None:
    async def mock_get(self, url, **kwargs):  # type: ignore[no-untyped-def]
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nAllow: /", request=httpx.Request("GET", url))
        if "rss.xml" in url:
            xml = """<?xml version="1.0"?><rss version="2.0"><channel><title>Eng Blog</title><item><title>Post 1</title><link>https://example.com/p1</link><summary>Hello</summary></item></channel></rss>"""
            return httpx.Response(200, text=xml, request=httpx.Request("GET", url))
        if "arxiv.org" in url:
            atom = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2501.0001</id><title>Test Paper</title><summary>Abstract</summary></entry></feed>"""
            return httpx.Response(200, text=atom, request=httpx.Request("GET", url))
        return httpx.Response(
            200,
            text="<html><head><title>React Learn</title></head><body><h1>Hooks</h1></body></html>",
            headers={"content-type": "text/html"},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)

    http_doc = await DirectHTTPConnector().fetch("https://react.dev/learn")
    assert http_doc is not None and http_doc.title == "React Learn"

    rss_doc = await RSSConnector().fetch("https://example.com/rss.xml")
    assert rss_doc is not None and "Eng Blog" in rss_doc.title

    arxiv_doc = await ArxivConnector().fetch("https://export.arxiv.org/api/query?search_query=all:llm")
    assert arxiv_doc is not None and arxiv_doc.license_hint == "CC-BY-4.0"
