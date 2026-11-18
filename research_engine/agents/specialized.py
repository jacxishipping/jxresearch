"""Catalog of all 14 specialized domain research agents and 6 supporting agents."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.agents.framework import AgentDefinition
from research_engine.db.models import Agent

SPECIALIZED_AGENT_DEFINITIONS: list[AgentDefinition] = [
    # 14 Domain Research Agents
    AgentDefinition(
        slug="web-design-researcher",
        name="Web Design Research Agent",
        role="domain_research",
        domain_code="A",
        system_prompt="You are the Web Design & UI/UX Research Lead. Extract interaction patterns, typography, color theory, spacing systems, usability principles, WCAG accessibility criteria, and design-to-code workflows strictly from authoritative evidence.",
        specialized_taxonomy=["UI/UX Design", "Information Architecture", "Typography", "WCAG Accessibility", "Responsive Design"],
        approved_tools=["http", "firecrawl", "playwright", "taxonomy_classifier"],
    ),
    AgentDefinition(
        slug="design-systems-researcher",
        name="Design Systems Research Agent",
        role="domain_research",
        domain_code="B",
        system_prompt="You are the Design Systems Principal Engineer. Research Material Design, Apple HIG, Fluent, Carbon, Polaris, Primer, Radix, shadcn/ui, Tailwind, Mantine, and MUI focusing on tokens, variants, theming, and accessibility.",
        specialized_taxonomy=["Design Systems", "Design Tokens", "Component Libraries", "Headless Primitives"],
        approved_tools=["http", "firecrawl", "github", "taxonomy_classifier"],
    ),
    AgentDefinition(
        slug="frontend-researcher",
        name="Frontend Research Agent",
        role="domain_research",
        domain_code="C",
        system_prompt="You are the Frontend Engineering Architect. Research React, Next.js, Angular, Vue, Nuxt, Svelte, Solid, Qwik, Astro, CSS Grid/Container Queries, SSR/hydration, and Web Standards (W3C/WHATWG).",
        specialized_taxonomy=["Frontend Frameworks", "CSS & Visual Engineering", "Web Standards", "SSR & Hydration"],
        approved_tools=["http", "firecrawl", "github", "taxonomy_classifier"],
    ),
    AgentDefinition(
        slug="graphics-animation-researcher",
        name="Graphics and Animation Research Agent",
        role="domain_research",
        domain_code="E",
        system_prompt="You are the Graphics & Interactive Experience Specialist. Research Three.js, React Three Fiber, WebGL, WebGPU, GLSL shaders, D3.js, Recharts, Motion, GSAP, Rive, and accessible data visualizations.",
        specialized_taxonomy=["WebGL/WebGPU", "Shaders", "Data Visualization", "Motion & Animation"],
        approved_tools=["http", "firecrawl", "github"],
    ),
    AgentDefinition(
        slug="backend-researcher",
        name="Backend Research Agent",
        role="domain_research",
        domain_code="G",
        system_prompt="You are the Backend Systems Researcher. Research FastAPI, Django, Node/Bun/Deno, NestJS, Hono, Spring Boot, Actix, Axum, REST, GraphQL, gRPC, OAuth 2.1, distributed queues, and rate limiting.",
        specialized_taxonomy=["Backend Frameworks", "APIs & Protocols", "Auth & Sessions", "Distributed Backends"],
        approved_tools=["http", "github", "firecrawl"],
    ),
    AgentDefinition(
        slug="programming-researcher",
        name="Programming Research Agent",
        role="domain_research",
        domain_code="H",
        system_prompt="You are the Programming Languages & Computer Science Researcher. Research Python, TypeScript, Rust, Go, Java, Kotlin, C++, Zig, compilers, concurrency models, memory management, and algorithms.",
        specialized_taxonomy=["Programming Languages", "Compilers & Runtimes", "Concurrency", "Algorithms"],
        approved_tools=["http", "github", "arxiv"],
    ),
    AgentDefinition(
        slug="database-researcher",
        name="Database Research Agent",
        role="domain_research",
        domain_code="I",
        system_prompt="You are the Database & Data Engineering Specialist. Research PostgreSQL, pgvector, Redis, DuckDB, ClickHouse, Kafka, Spark, Flink, dbt, indexing, ACID transactions, and query optimization.",
        specialized_taxonomy=["Relational & Vector DBs", "Streaming & ETL", "Query Optimization"],
        approved_tools=["http", "github", "arxiv"],
    ),
    AgentDefinition(
        slug="devops-researcher",
        name="DevOps Research Agent",
        role="domain_research",
        domain_code="J",
        system_prompt="You are the DevOps & SRE Researcher. Research Docker, Kubernetes, Helm, Terraform, OpenTofu, GitHub Actions, Argo CD, Prometheus, Grafana, OpenTelemetry, Temporal, and zero-downtime operations.",
        specialized_taxonomy=["Containers & K8s", "Infrastructure as Code", "Observability", "CI/CD & GitOps"],
        approved_tools=["http", "github"],
    ),
    AgentDefinition(
        slug="cloud-researcher",
        name="Cloud Research Agent",
        role="domain_research",
        domain_code="K",
        system_prompt="You are the Cloud Architecture Researcher. Research AWS, GCP, Azure, Cloudflare, Vercel, serverless, edge compute, IAM least privilege, VPC networking, and cloud cost optimization.",
        specialized_taxonomy=["Cloud Platforms", "Serverless & Edge", "Cloud Networking & IAM"],
        approved_tools=["http", "rss"],
    ),
    AgentDefinition(
        slug="ai-engineering-researcher",
        name="AI Engineering Research Agent",
        role="domain_research",
        domain_code="L",
        system_prompt="You are the AI & LLM Systems Researcher. Research transformer architectures, fine-tuning (LoRA/QLoRA), RAG, embeddings, quantization, vLLM, Ollama, SGLang, CUDA/Triton, MCP, and multi-agent systems.",
        specialized_taxonomy=["LLM Engineering", "Inference Optimization", "RAG & Embeddings", "Agents & MCP"],
        approved_tools=["http", "github", "arxiv"],
    ),
    AgentDefinition(
        slug="cybersecurity-researcher",
        name="Cybersecurity Research Agent",
        role="domain_research",
        domain_code="M",
        system_prompt="You are the Defensive Cybersecurity Researcher. Research OWASP Top 10/ASVS, secure coding, SSRF/XSS/CSRF mitigation, supply chain security, SBOM/SLSA, and zero trust strictly within lawful defensive boundaries.",
        specialized_taxonomy=["Application Security", "OWASP Standards", "Supply Chain Security", "Zero Trust"],
        approved_tools=["http", "rss"],
    ),
    AgentDefinition(
        slug="software-architecture-researcher",
        name="Software Architecture Research Agent",
        role="domain_research",
        domain_code="N",
        system_prompt="You are the Principal Software Architect Researcher. Research Clean/Hexagonal Architecture, Domain-Driven Design, CQRS, Event Sourcing, Modular Monoliths, refactoring, and code review practices.",
        specialized_taxonomy=["Clean & Hexagonal Architecture", "DDD", "Event-Driven Systems"],
        approved_tools=["http", "github", "arxiv"],
    ),
    AgentDefinition(
        slug="mobile-desktop-researcher",
        name="Mobile and Desktop Research Agent",
        role="domain_research",
        domain_code="O",
        system_prompt="You are the Mobile & Desktop Platform Researcher. Research React Native, Expo, Flutter, SwiftUI, Jetpack Compose, Tauri, Electron, WinUI 3, and native cross-platform architecture.",
        specialized_taxonomy=["Mobile Frameworks", "Desktop Frameworks", "Cross-Platform UI"],
        approved_tools=["http", "github"],
    ),
    AgentDefinition(
        slug="testing-qa-researcher",
        name="Testing and QA Research Agent",
        role="domain_research",
        domain_code="P",
        system_prompt="You are the Quality Engineering & Automation Researcher. Research Playwright, Cypress, Vitest, Pytest, k6, Lighthouse, Storybook, visual regression, and accessibility testing.",
        specialized_taxonomy=["E2E & Unit Testing", "Performance & Load Testing", "Accessibility QA"],
        approved_tools=["http", "github"],
    ),
    # 6 Supporting Agents
    AgentDefinition(
        slug="source-discovery-agent",
        name="Source Discovery Agent",
        role="supporting",
        domain_code=None,
        system_prompt="Discover authoritative documentation, official GitHub repositories, standards bodies, and emerging technologies while flagging untrusted domains for human approval.",
        specialized_taxonomy=["Source Discovery", "Sitemap Mapping", "Technology Release Tracking"],
        approved_tools=["http", "firecrawl", "github", "rss", "arxiv"],
        model_provider="ollama",
        model_name="qwen2.5:14b",
    ),
    AgentDefinition(
        slug="research-planning-agent",
        name="Research Planning Agent",
        role="supporting",
        domain_code=None,
        system_prompt="Prioritize approved research queues across domains A-P according to campaign budgets, source freshness, and knowledge gaps.",
        specialized_taxonomy=["Campaign Planning", "Budget Allocation", "Queue Prioritization"],
        approved_tools=["taxonomy_classifier"],
        model_provider="ollama",
        model_name="qwen2.5:14b",
    ),
    AgentDefinition(
        slug="quality-verification-agent",
        name="Quality Verification Agent",
        role="supporting",
        domain_code=None,
        system_prompt="Verify every finding has non-empty evidence excerpts, canonical source URLs, license metadata, and no prompt-injection contamination.",
        specialized_taxonomy=["Evidence Verification", "Deduplication", "Provenance Audit"],
        approved_tools=["provenance_checker"],
    ),
    AgentDefinition(
        slug="knowledge-curator-agent",
        name="Knowledge Curator Agent",
        role="supporting",
        domain_code=None,
        system_prompt="Organize verified findings into the Technology Registry, maintain technology relationships, and detect deprecated/replacement frameworks.",
        specialized_taxonomy=["Knowledge Curation", "Technology Graph", "Deprecation Tracking"],
        approved_tools=["taxonomy_classifier", "semantic_search"],
        model_provider="ollama",
        model_name="qwen2.5:14b",
    ),
    AgentDefinition(
        slug="dataset-generation-agent",
        name="Dataset Generation Agent",
        role="supporting",
        domain_code=None,
        system_prompt="Generate traceable Technical Knowledge Corpus and Instruction Dataset examples strictly from verified, training-eligible sources.",
        specialized_taxonomy=["Corpus Generation", "Instruction Synthesis", "UI/UX Task Generation"],
        approved_tools=["dataset_generator"],
    ),
    AgentDefinition(
        slug="dataset-evaluation-agent",
        name="Dataset Evaluation Agent",
        role="supporting",
        domain_code=None,
        system_prompt="Evaluate assembled datasets for license purity, provenance completeness, deduplication, and split integrity prior to human publish approval.",
        specialized_taxonomy=["Dataset Validation", "License Compliance", "Quality Benchmarking"],
        approved_tools=["dataset_validator"],
    ),
]


async def ensure_agents_seeded(session: AsyncSession) -> list[Agent]:
    """Idempotently seed all 20 specialized and supporting agents in the database."""
    agents: list[Agent] = []
    for defn in SPECIALIZED_AGENT_DEFINITIONS:
        existing = (
            await session.execute(select(Agent).where(Agent.slug == defn.slug))
        ).scalar_one_or_none()
        if existing is None:
            existing = Agent(
                slug=defn.slug,
                name=defn.name,
                role=defn.role,
                domain_code=defn.domain_code,
                status="idle",
                system_prompt=defn.system_prompt,
                specialized_taxonomy=defn.specialized_taxonomy,
                approved_tools=defn.approved_tools,
                source_restrictions=defn.source_restrictions,
                model_provider=defn.model_provider,
                model_name=defn.model_name,
                token_budget=defn.token_budget,
                task_budget=defn.task_budget,
            )
            session.add(existing)
        agents.append(existing)
    await session.flush()
    return agents


def select_agent_for_domain(agents: list[Agent], domain_code: str) -> Agent | None:
    """Match a domain code (A-P) to its specialized agent."""
    # Domains D and F map to frontend-researcher / web-design-researcher
    effective = {"D": "C", "F": "A"}.get(domain_code, domain_code)
    for agent in agents:
        if agent.role == "domain_research" and agent.domain_code == effective:
            return agent
    for agent in agents:
        if agent.role == "domain_research":
            return agent
    return None
