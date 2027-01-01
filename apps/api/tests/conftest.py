"""Shared pytest fixtures for SmartResume API tests (in-memory SQLite, zero network)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from smartresume.api.deps import get_app_settings
from smartresume.config import Settings
from smartresume.db.base import Base
from smartresume.db.session import DatabaseManager, get_db_session, init_db_manager
from smartresume.main import create_app


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_smartresume.db"
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_file}",
        storage_backend="local",
        local_storage_dir=str(tmp_path / "storage"),
        jwt_secret_key="test-secret-key-at-least-32-bytes-long-for-hs256",
        jwt_refresh_grace_seconds=0,
        cookie_secure=False,
        gemini_api_key="",
        gemini_api_key_2="",
        gemini_api_key_3="",
        gemini_api_keys="",
        deepseek_api_key="",
        openai_api_key="",
        openrouter_api_key="",
        stripe_secret_key="",
        stripe_webhook_secret="",
        resend_api_key="",
        smtp_host="",
    )


@pytest.fixture
async def db_manager(test_settings: Settings) -> AsyncGenerator[DatabaseManager, None]:
    manager = init_db_manager(test_settings)
    async with manager.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield manager
    await manager.dispose()


@pytest.fixture
async def client(
    test_settings: Settings,
    db_manager: DatabaseManager,
) -> AsyncGenerator[AsyncClient, None]:
    app = create_app(test_settings)
    app.dependency_overrides[get_app_settings] = lambda: test_settings

    async def _override_session():
        async with db_manager.session_factory() as session:
            yield session

    app.dependency_overrides[get_db_session] = _override_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
