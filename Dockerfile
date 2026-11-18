FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN groupadd --gid 10001 jxuser && \
    useradd --uid 10001 --gid 10001 --create-home jxuser

COPY pyproject.toml alembic.ini ./
COPY research_engine ./research_engine
COPY apps/api ./apps/api
COPY apps/__init__.py ./apps/__init__.py
COPY migrations ./migrations
COPY configs ./configs

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir . && \
    mkdir -p /app/data/storage && \
    chown -R jxuser:jxuser /app

USER 10001:10001
EXPOSE 8000

CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
