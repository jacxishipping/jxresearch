"""Async SQLAlchemy engine and session management."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from research_engine.core.config import Settings, get_settings
from research_engine.db.base import Base


def create_engine_from_settings(settings: Settings | None = None) -> AsyncEngine:
    cfg = settings or get_settings()
    if cfg.database_url.startswith("sqlite"):
        db_file = cfg.database_url.split("///")[-1]
        if db_file and db_file != ":memory:":
            Path(db_file).parent.mkdir(parents=True, exist_ok=True)
    return create_async_engine(
        cfg.database_url,
        echo=False,
        pool_pre_ping=True,
    )


class DatabaseManager:
    """Holds async engine and sessionmaker for DI and testing."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.engine = create_engine_from_settings(self.settings)
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def init_schema(self) -> None:
        async with self.engine.begin() as conn:
            if self.settings.is_postgres:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.run_sync(Base.metadata.create_all)

    async def health_check(self) -> bool:
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    async def close(self) -> None:
        await self.engine.dispose()


_db_manager: DatabaseManager | None = None


def get_db_manager() -> DatabaseManager:
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


async def get_db_session() -> AsyncIterator[AsyncSession]:
    manager = get_db_manager()
    async with manager.session_factory() as session:
        yield session
