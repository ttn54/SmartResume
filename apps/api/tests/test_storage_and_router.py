"""Unit tests for LocalDiskStorage and ModelRouter fallback behavior."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from smartresume.ai.router import ModelRouter, _strip_json_fences
from smartresume.config import Settings
from smartresume.integrations.storage import LocalDiskStorage


class _DummyOutput(BaseModel):
    score: int
    summary: str


@pytest.mark.asyncio
async def test_local_disk_storage_roundtrip_and_traversal_guard(tmp_path: Path) -> None:
    storage = LocalDiskStorage(tmp_path / "r2")
    digest = await storage.put_bytes("users/u1/resume.pdf", b"%PDF-1.4 sample")
    assert len(digest) == 64

    loaded = await storage.get_bytes("users/u1/resume.pdf")
    assert loaded == b"%PDF-1.4 sample"

    url = await storage.presigned_download_url("users/u1/resume.pdf")
    assert url.startswith("file://")

    await storage.delete("users/u1/resume.pdf")
    with pytest.raises(FileNotFoundError):
        await storage.get_bytes("users/u1/resume.pdf")

    with pytest.raises(ValueError, match="traversal"):
        await storage.put_bytes("../../etc/passwd", b"nope")


def test_strip_json_fences() -> None:
    assert _strip_json_fences('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert _strip_json_fences('{"a": 1}') == '{"a": 1}'


@pytest.mark.asyncio
async def test_model_router_gemini_fallback_cascade() -> None:
    cfg = Settings(
        app_env="test",
        primary_llm_provider="gemini",
        gemini_api_key="fake-key",
        default_fast_model="gemini-2.5-flash-lite",
    )
    router = ModelRouter(cfg)

    calls: list[str] = []

    class _FakeModels:
        def generate_content(self, *, model: str, contents: str, config: object):
            calls.append(model)
            if len(calls) == 1:
                raise RuntimeError("503 overloaded")
            return SimpleNamespace(
                text='```json\n{"score": 94, "summary": "Strong backend fit"}\n```',
                usage_metadata=SimpleNamespace(prompt_token_count=120, candidates_token_count=30),
            )

    router._gemini_client = SimpleNamespace(models=_FakeModels())

    parsed, meta = await router.generate_structured(
        system_prompt="Score this candidate",
        user_prompt="Backend Python job",
        response_model=_DummyOutput,
        tier="fast",
    )
    assert parsed.score == 94
    assert parsed.summary == "Strong backend fit"
    assert len(calls) == 2
    assert meta.provider == "gemini"
    assert meta.model_name == calls[1]
    assert meta.prompt_tokens == 120
    assert meta.completion_tokens == 30
