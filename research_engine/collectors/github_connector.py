"""GitHub REST and GraphQL connector for repository metadata, licenses, releases, and docs."""

from __future__ import annotations

import base64
import json
from urllib.parse import urlparse

import httpx

from research_engine.collectors.base import BaseConnector, CollectedDocument, DiscoveredURL


class GitHubConnector(BaseConnector):
    name = "github"

    def __init__(self, token: str = "", user_agent: str = "JXResearchEngine/1.0") -> None:
        super().__init__(user_agent=user_agent)
        self.token = token
        self.api_base = "https://api.github.com"

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": self.user_agent,
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token and not self.token.startswith("CHANGE_ME"):
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    @staticmethod
    def parse_owner_repo(url: str) -> tuple[str, str]:
        parsed = urlparse(url)
        parts = [p for p in parsed.path.strip("/").split("/") if p]
        if len(parts) < 2:
            raise ValueError(f"Expected GitHub repository URL, got: {url}")
        return parts[0], parts[1].removesuffix(".git")

    async def fetch(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        respect_robots: bool = True,
        rpm: int = 30,
    ) -> CollectedDocument | None:
        canonical = self.validate_url(url)
        owner, repo = self.parse_owner_repo(canonical)
        await self.rate_limiter.wait("api.github.com", rpm=rpm)

        async with httpx.AsyncClient(timeout=20.0) as client:
            repo_resp = await client.get(
                f"{self.api_base}/repos/{owner}/{repo}", headers=self._headers()
            )
            if repo_resp.status_code == 304:
                return None
            repo_resp.raise_for_status()
            repo_data = repo_resp.json()

            readme_text = ""
            readme_resp = await client.get(
                f"{self.api_base}/repos/{owner}/{repo}/readme", headers=self._headers()
            )
            if readme_resp.status_code == 200:
                encoded = readme_resp.json().get("content", "")
                if encoded:
                    readme_text = base64.b64decode(encoded).decode("utf-8", errors="replace")

        license_info = repo_data.get("license") or {}
        spdx_id = license_info.get("spdx_id")
        if spdx_id in (None, "NOASSERTION"):
            spdx_id = None

        summary_payload = {
            "full_name": repo_data.get("full_name"),
            "description": repo_data.get("description"),
            "stars": repo_data.get("stargazers_count"),
            "forks": repo_data.get("forks_count"),
            "language": repo_data.get("language"),
            "topics": repo_data.get("topics", []),
            "license_spdx": spdx_id,
            "default_branch": repo_data.get("default_branch"),
            "archived": repo_data.get("archived", False),
        }
        markdown = f"# {repo_data.get('full_name', owner + '/' + repo)}\n\n{readme_text}"

        return CollectedDocument(
            url=url,
            canonical_url=canonical,
            title=repo_data.get("full_name") or f"{owner}/{repo}",
            raw_content=json.dumps(summary_payload, indent=2).encode("utf-8"),
            markdown_content=markdown,
            content_type="application/json",
            connector=self.name,
            http_status=200,
            license_hint=spdx_id,
            etag=repo_resp.headers.get("etag"),
            metadata=summary_payload,
        )

    async def fetch_graphql_signals(self, owner: str, repo: str) -> dict:
        """Query GitHub GraphQL API for release tags and adoption signals."""
        if not self.token or self.token.startswith("CHANGE_ME"):
            return {}
        query = """
        query($owner: String!, $repo: String!) {
          repository(owner: $owner, name: $repo) {
            stargazerCount
            forkCount
            isArchived
            latestRelease { tagName publishedAt }
            licenseInfo { spdxId }
          }
        }
        """
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{self.api_base}/graphql",
                headers=self._headers(),
                json={"query": query, "variables": {"owner": owner, "repo": repo}},
            )
            resp.raise_for_status()
            return resp.json().get("data", {}).get("repository", {})

    async def discover(self, url: str, limit: int = 25) -> list[DiscoveredURL]:
        canonical = self.validate_url(url)
        owner, repo = self.parse_owner_repo(canonical)
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{self.api_base}/repos/{owner}/{repo}/releases",
                headers=self._headers(),
                params={"per_page": min(limit, 30)},
            )
            if resp.status_code != 200:
                return [DiscoveredURL(url=canonical, source_hint="github_repo")]
            releases = resp.json()
        return [
            DiscoveredURL(
                url=rel["html_url"],
                title=rel.get("name") or rel.get("tag_name", ""),
                source_hint="github_release",
            )
            for rel in releases[:limit]
            if rel.get("html_url")
        ] or [DiscoveredURL(url=canonical, source_hint="github_repo")]
