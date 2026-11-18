"""CLI entrypoint for seeding agents, taxonomy, initial sources, API keys, and 30-day campaign."""

from __future__ import annotations

import asyncio
import secrets

import typer
from sqlalchemy import select

from research_engine.agents.specialized import ensure_agents_seeded
from research_engine.collectors.registry import AUTHORITATIVE_SEED_SOURCES
from research_engine.core.config import get_settings, load_yaml_config
from research_engine.core.security import hash_api_key
from research_engine.core.storage import build_storage
from research_engine.db.models import Campaign, ServiceAPIKey, Technology
from research_engine.db.session import get_db_manager
from research_engine.orchestration.pipeline import ResearchPipelineRunner

app = typer.Typer(help="JX Research Engine management CLI")


async def _seed_all() -> dict[str, int]:
    db = get_db_manager()
    await db.init_schema()
    storage = build_storage()
    pipeline = ResearchPipelineRunner(storage=storage)
    taxonomy = load_yaml_config("taxonomy.yaml").get("domains", [])

    tech_count = 0
    source_count = 0

    async with db.session_factory() as session:
        agents = await ensure_agents_seeded(session)

        for domain in taxonomy:
            for tech_name in domain.get("seed_technologies", []):
                slug = tech_name.lower().replace(" ", "-").replace("/", "-")
                existing = (
                    await session.execute(select(Technology).where(Technology.slug == slug))
                ).scalar_one_or_none()
                if existing is None:
                    session.add(
                        Technology(
                            slug=slug,
                            name=tech_name,
                            domain_code=domain["code"],
                            category=domain["name"],
                            description=domain["description"],
                            status="active",
                        )
                    )
                    tech_count += 1

        for src_cfg in AUTHORITATIVE_SEED_SOURCES:
            await pipeline.register_source(
                session,
                name=src_cfg["name"],
                base_url=src_cfg["base_url"],
                connector_type=src_cfg["connector_type"],
                category=src_cfg["category"],
                trust_tier=src_cfg["trust_tier"],
                license_hint=src_cfg.get("license_hint"),
            )
            source_count += 1

        # Create default 30-day campaign draft if none exists
        existing_camp = (await session.execute(select(Campaign))).scalars().first()
        if existing_camp is None:
            defaults = load_yaml_config("campaign_defaults.yaml").get("default_campaign", {})
            session.add(
                Campaign(
                    name=defaults.get("name", "JXAI Foundation 30-Day Technology Research Campaign"),
                    description="Supervised 30-day autonomous technology research campaign across Domains A-P.",
                    status="draft",
                    duration_days=int(defaults.get("duration_days", 30)),
                    research_domains=[d["code"] for d in taxonomy],
                    enabled_agents=[a.slug for a in agents],
                    daily_crawl_budget=int(defaults.get("daily_crawl_budget_pages", 1500)),
                    model_budget_usd=float(defaults.get("daily_model_budget_usd", 25.0)) * 30,
                    token_limit=int(defaults.get("daily_token_limit", 2_000_000)) * 30,
                    concurrency_limit=int(defaults.get("max_concurrency", 8)),
                    approval_rules=defaults.get("approval_rules", {}),
                    dataset_settings=defaults.get("dataset_generation", {}),
                )
            )
        await session.commit()

    return {"agents": len(agents), "technologies_added": tech_count, "sources_checked": source_count}


@app.command()
def seed() -> None:
    """Seed 20 agents, Domains A-P taxonomy, authoritative sources, and initial 30-day campaign."""
    result = asyncio.run(_seed_all())
    typer.echo(f"Seed complete: {result}")


@app.command()
def create_admin_key(name: str = "bootstrap-admin") -> None:
    """Generate a hashed service API key for CLI/bootstrap admin usage."""

    async def _create() -> str:
        settings = get_settings()
        db = get_db_manager()
        await db.init_schema()
        raw = f"jxr_{secrets.token_urlsafe(32)}"
        digest = hash_api_key(raw, settings.api_key_pepper)
        async with db.session_factory() as session:
            session.add(
                ServiceAPIKey(
                    name=name,
                    key_prefix=raw[:12],
                    key_hash=digest,
                    role="admin",
                    owner_subject="cli-bootstrap",
                    is_active=True,
                )
            )
            await session.commit()
        return raw

    raw_key = asyncio.run(_create())
    typer.echo(f"Admin X-API-Key (save now, shown once): {raw_key}")


if __name__ == "__main__":
    app()
