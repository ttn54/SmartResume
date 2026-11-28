"""Async SQLAlchemy engine and session lifecycle management."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from smartresume.config import Settings, settings


class DatabaseManager:
    """Owns the async SQLAlchemy engine and session factory."""

    def __init__(self, cfg: Settings) -> None:
        self.cfg = cfg
        engine_kwargs: dict[str, object] = {"echo": cfg.db_echo}
        if cfg.is_postgres:
            engine_kwargs.update(
                {
                    "pool_size": 20,
                    "max_overflow": 40,
                    "pool_pre_ping": True,
                    "connect_args": {"timeout": 10, "command_timeout": 30},
                }
            )
        self.engine: AsyncEngine = create_async_engine(cfg.database_url, **engine_kwargs)
        self.session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    async def ping(self) -> bool:
        async with self.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True

    async def dispose(self) -> None:
        await self.engine.dispose()


_db_manager: DatabaseManager | None = None


def init_db_manager(cfg: Settings | None = None) -> DatabaseManager:
    global _db_manager
    _db_manager = DatabaseManager(cfg or settings)
    return _db_manager


def get_db_manager() -> DatabaseManager:
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager(settings)
    return _db_manager


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a scoped AsyncSession."""
    manager = get_db_manager()
    async with manager.session_factory() as session:
        yield session
