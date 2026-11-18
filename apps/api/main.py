"""FastAPI application factory with CORS, rate limiting, Prometheus /metrics, and OpenAPI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

from apps.api.routes import router as v1_router
from research_engine.core.cache import InMemoryCache
from research_engine.core.config import Settings, get_settings
from research_engine.core.logging import configure_logging
from research_engine.db.session import get_db_manager


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window per-IP rate limiter for API endpoints."""

    def __init__(self, app, max_requests_per_minute: int = 240) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.max_rpm = max_requests_per_minute
        self.cache = InMemoryCache()

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        if request.url.path in ("/api/v1/system/health", "/metrics"):
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        count = await self.cache.incr(f"rl:{client_ip}", ttl_seconds=60)
        if count > self.max_rpm:
            return Response(status_code=429, content="Rate limit exceeded")
        return await call_next(request)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):  # type: ignore[no-untyped-def]
        await get_db_manager().init_schema()
        yield

    app = FastAPI(
        title="JX Research Engine API",
        version="1.0.0",
        description="Autonomous Technology Research, Knowledge Intelligence & AI Training Data Platform",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware, max_requests_per_minute=240)

    app.include_router(v1_router)

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
