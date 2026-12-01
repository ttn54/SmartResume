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
        gemini_api_key_2="",
        gemini_api_key_3="",
        gemini_api_keys="",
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


@pytest.mark.asyncio
async def test_model_router_multi_key_round_robin_and_429_failover() -> None:
    from smartresume.ai.router import _RATE_LIMITED_UNTIL

    _RATE_LIMITED_UNTIL.clear()
    cfg = Settings(
        app_env="test",
        primary_llm_provider="gemini",
        gemini_api_key="key-one",
        gemini_api_key_2="key-two",
        gemini_api_key_3="key-three",
        gemini_api_keys="key-two, key-four",
        default_strong_model="gemini-3.5-flash",
    )
    assert cfg.all_gemini_api_keys == ["key-one", "key-two", "key-three", "key-four"]

    router = ModelRouter(cfg)
    used_pairs: list[tuple[str, str]] = []

    def _make_client(key_name: str):
        class _FakeModels:
            def generate_content(self, *, model: str, contents: str, config: object):
                used_pairs.append((key_name, model))
                # First attempted key returns 429; router must fail over to next key on the SAME model!
                if len(used_pairs) == 1:
                    raise RuntimeError("429 RESOURCE_EXHAUSTED")
                return SimpleNamespace(
                    text='{"score": 98, "summary": "Failover succeeded"}',
                    usage_metadata=SimpleNamespace(prompt_token_count=50, candidates_token_count=20),
                )

        return SimpleNamespace(models=_FakeModels())

    for k in cfg.all_gemini_api_keys:
        router._gemini_clients[k] = _make_client(k)

    parsed, meta = await router.generate_structured(
        system_prompt="Score",
        user_prompt="JD",
        response_model=_DummyOutput,
        tier="strong",
    )
    assert parsed.score == 98
    assert meta.model_name == "gemini-3.5-flash"
    assert len(used_pairs) == 2
    assert used_pairs[0][0] != used_pairs[1][0]
    assert used_pairs[0][1] == used_pairs[1][1] == "gemini-3.5-flash"
    _RATE_LIMITED_UNTIL.clear()
