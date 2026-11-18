# Setup Documentation

## Prerequisites
- Python 3.12+
- Node.js 22+ (for Next.js dashboard)
- Docker & Docker Compose (for PostgreSQL + pgvector, Redis, MinIO, Temporal, Ollama, Prometheus, Grafana)

## Backend Setup
```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
python -m alembic upgrade head
python -m research_engine.cli seed
python -m research_engine.cli create-admin-key
uvicorn apps.api.main:app --reload --port 8000
```

## Temporal Worker
```bash
python -m research_engine.orchestration.worker
```

## Dashboard Setup
```bash
cd apps/dashboard
npm install
npm run dev
```
