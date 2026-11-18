# JX Research Engine

Autonomous Technology Research, Knowledge Intelligence & AI Training Data Platform for **JXAI**.

## Architecture
- **Backend API (`apps/api`)**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, OIDC/OAuth2 + hashed Service API Keys with RBAC.
- **Dashboard (`apps/dashboard`)**: Next.js 15 App Router, React 19, TypeScript, Tailwind CSS, TanStack Query, Zustand, Recharts, light/dark modes, 17 navigation views.
- **Orchestration (`research_engine/orchestration`)**: Temporal durable workflows + LangGraph stateful agent execution with persistent checkpoints.
- **Hybrid AI Router (`research_engine/intelligence`)**: Google Gemini API (cloud reasoning/synthesis) + Ollama / vLLM (local classification/extraction/fallback), 768-dim embeddings.
- **Collection (`research_engine/collectors`)**: Firecrawl, GitHub REST & GraphQL, Direct HTTP/Sitemaps, RSS/Atom, arXiv, and SSRF-guarded Playwright.
- **Data & Storage**: PostgreSQL + `pgvector`, Redis, AWS S3 (with local storage fallback).
- **Infrastructure (`infrastructure/`)**: Docker Compose stack + AWS `us-east-2` Terraform (dev, staging, prod).

## Quickstart (Local Development)
1. Copy `.env.example` to `.env` and populate secrets.
2. Start dependencies and services: `docker compose up -d --build` (or run Python API locally with SQLite fallback).
3. Run migrations & seed 20 agents, Domains A–P taxonomy, and authoritative sources:
   - `python -m alembic upgrade head`
   - `python -m research_engine.cli seed`
   - `python -m research_engine.cli create-admin-key`
4. Run automated tests: `pytest -v`.

See [docs/setup.md](docs/setup.md), [docs/deployment.md](docs/deployment.md), [docs/security.md](docs/security.md), [docs/agents.md](docs/agents.md), and [docs/dataset-format.md](docs/dataset-format.md).
