"""Connector registry and authoritative initial seed sources."""

from __future__ import annotations

from research_engine.collectors.base import BaseConnector
from research_engine.collectors.firecrawl_connector import FirecrawlConnector
from research_engine.collectors.github_connector import GitHubConnector
from research_engine.collectors.http_connector import DirectHTTPConnector
from research_engine.collectors.playwright_connector import PlaywrightConnector
from research_engine.collectors.rss_connector import ArxivConnector, RSSConnector
from research_engine.core.config import Settings, get_settings


def build_connectors(settings: Settings | None = None) -> dict[str, BaseConnector]:
    cfg = settings or get_settings()
    return {
        "http": DirectHTTPConnector(user_agent=cfg.user_agent),
        "firecrawl": FirecrawlConnector(api_key=cfg.firecrawl_api_key, user_agent=cfg.user_agent),
        "github": GitHubConnector(token=cfg.github_token, user_agent=cfg.user_agent),
        "rss": RSSConnector(user_agent=cfg.user_agent),
        "arxiv": ArxivConnector(user_agent=cfg.user_agent),
        "playwright": PlaywrightConnector(enabled=cfg.playwright_enabled, user_agent=cfg.user_agent),
    }


AUTHORITATIVE_SEED_SOURCES: list[dict] = [
    {
        "name": "React Official Documentation",
        "base_url": "https://react.dev/learn",
        "connector_type": "http",
        "category": "frontend_docs",
        "trust_tier": "authoritative",
        "license_hint": "CC-BY-4.0",
    },
    {
        "name": "Next.js Official Documentation",
        "base_url": "https://nextjs.org/docs",
        "connector_type": "http",
        "category": "frontend_docs",
        "trust_tier": "authoritative",
        "license_hint": "MIT",
    },
    {
        "name": "Angular Documentation",
        "base_url": "https://angular.dev/overview",
        "connector_type": "http",
        "category": "frontend_docs",
        "trust_tier": "authoritative",
        "license_hint": "MIT",
    },
    {
        "name": "Vue.js Documentation",
        "base_url": "https://vuejs.org/guide/introduction.html",
        "connector_type": "http",
        "category": "frontend_docs",
        "trust_tier": "authoritative",
        "license_hint": "MIT",
    },
    {
        "name": "Tailwind CSS Documentation",
        "base_url": "https://tailwindcss.com/docs",
        "connector_type": "http",
        "category": "design_systems",
        "trust_tier": "authoritative",
        "license_hint": "MIT",
    },
    {
        "name": "Material Design 3 Guidelines",
        "base_url": "https://m3.material.io",
        "connector_type": "http",
        "category": "design_systems",
        "trust_tier": "authoritative",
        "license_hint": "Apache-2.0",
    },
    {
        "name": "Apple Human Interface Guidelines",
        "base_url": "https://developer.apple.com/design/human-interface-guidelines",
        "connector_type": "http",
        "category": "design_systems",
        "trust_tier": "authoritative",
        "license_hint": "Proprietary",
    },
    {
        "name": "Microsoft Fluent 2 Design System",
        "base_url": "https://fluent2.microsoft.design",
        "connector_type": "http",
        "category": "design_systems",
        "trust_tier": "authoritative",
        "license_hint": "MIT",
    },
    {
        "name": "IBM Carbon Design System",
        "base_url": "https://carbondesignsystem.com",
        "connector_type": "http",
        "category": "design_systems",
        "trust_tier": "authoritative",
        "license_hint": "Apache-2.0",
    },
    {
        "name": "W3C WCAG 2.2 Specification",
        "base_url": "https://www.w3.org/TR/WCAG22",
        "connector_type": "http",
        "category": "web_standards",
        "trust_tier": "authoritative",
        "license_hint": "CC-BY-4.0",
    },
    {
        "name": "FastAPI Official GitHub",
        "base_url": "https://github.com/fastapi/fastapi",
        "connector_type": "github",
        "category": "backend_repo",
        "trust_tier": "authoritative",
        "license_hint": "MIT",
    },
    {
        "name": "PostgreSQL Documentation",
        "base_url": "https://www.postgresql.org/docs/current",
        "connector_type": "http",
        "category": "database_docs",
        "trust_tier": "authoritative",
        "license_hint": "PostgreSQL",
    },
    {
        "name": "arXiv cs.SE & cs.AI Recent Papers",
        "base_url": "https://export.arxiv.org/api/query?search_query=cat:cs.SE+OR+cat:cs.AI&max_results=10",
        "connector_type": "arxiv",
        "category": "scientific_papers",
        "trust_tier": "authoritative",
        "license_hint": "CC-BY-4.0",
    },
]
