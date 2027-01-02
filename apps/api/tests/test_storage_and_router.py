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


@pytest.mark.asyncio
async def test_model_router_deepseek_uses_cheapest_flash_model_only() -> None:
    cfg = Settings(
        app_env="test",
        primary_llm_provider="deepseek",
        deepseek_api_key="sk-test-deepseek",
        deepseek_model="deepseek-flash",
        gemini_api_key="",
        gemini_api_key_2="",
        gemini_api_key_3="",
        gemini_api_keys="",
    )
    assert cfg.has_live_llm is True
    router = ModelRouter(cfg)
    assert router.select_model("fast") == "deepseek-flash"
    assert router.select_model("strong") == "deepseek-flash"

    called_models: list[str] = []

    class _FakeCompletions:
        async def create(self, *, model: str, **kwargs):
            called_models.append(model)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content='{"score": 91, "summary": "DeepSeek flash ok"}'))],
                usage=SimpleNamespace(prompt_tokens=80, completion_tokens=22),
            )

    router._deepseek_client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions()))

    parsed, meta = await router.generate_structured(
        system_prompt="Tailor",
        user_prompt="Backend JD",
        response_model=_DummyOutput,
        tier="strong",
    )
    assert parsed.score == 91
    assert meta.provider == "deepseek"
    assert meta.model_name == "deepseek-flash"
    assert called_models == ["deepseek-flash"]


@pytest.mark.asyncio
async def test_model_router_hybrid_deepseek_strong_and_gemini_fast() -> None:
    cfg = Settings(
        app_env="test",
        primary_llm_provider="deepseek",
        deepseek_api_key="sk-test-deepseek",
        deepseek_model="deepseek-flash",
        gemini_api_key="fake-gemini-key",
        gemini_api_key_2="",
        gemini_api_key_3="",
        gemini_api_keys="",
        default_fast_model="gemini-3.5-flash-lite",
    )
    router = ModelRouter(cfg)
    assert router.select_model("strong") == "deepseek-flash"
    assert router.select_model("fast") == "gemini-3.5-flash-lite"

    ds_calls: list[str] = []
    gem_calls: list[str] = []

    class _FakeCompletions:
        async def create(self, *, model: str, **kwargs):
            ds_calls.append(model)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content='{"score": 93, "summary": "DeepSeek strong"}'))],
                usage=SimpleNamespace(prompt_tokens=60, completion_tokens=20),
            )

    class _FakeGemModels:
        def generate_content(self, *, model: str, contents: str, config: object):
            gem_calls.append(model)
            return SimpleNamespace(
                text='{"score": 88, "summary": "Gemini fast"}',
                usage_metadata=SimpleNamespace(prompt_token_count=40, candidates_token_count=15),
            )

    router._deepseek_client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions()))
    router._gemini_client = SimpleNamespace(models=_FakeGemModels())

    # Strong tier (Resume Tailoring & Cover Letters) -> DeepSeek
    p_strong, m_strong = await router.generate_structured(
        system_prompt="Tailor", user_prompt="JD", response_model=_DummyOutput, tier="strong"
    )
    assert p_strong.score == 93
    assert m_strong.provider == "deepseek"
    assert ds_calls == ["deepseek-flash"]
    assert gem_calls == []

    # Fast tier (Interview, Inbox, CV parse, GitHub, Answer Library) -> Free Gemini
    p_fast, m_fast = await router.generate_structured(
        system_prompt="Interview", user_prompt="Answer", response_model=_DummyOutput, tier="fast"
    )
    assert p_fast.score == 88
    assert m_fast.provider == "gemini"
    assert gem_calls == ["gemini-3.5-flash-lite"]
    assert ds_calls == ["deepseek-flash"]


@pytest.mark.asyncio
async def test_model_router_shares_cooldown_state_via_redis() -> None:
    from smartresume.ai.router import _RATE_LIMITED_UNTIL

    _RATE_LIMITED_UNTIL.clear()
    store: dict[str, str] = {}

    class _FakeRedis:
        async def setex(self, key: str, ttl: int, val: str) -> None:
            assert ttl > 0
            store[key] = val

        async def mget(self, keys: list[str]) -> list[str | None]:
            return [store.get(k) for k in keys]

    cfg = Settings(
        app_env="test",
        primary_llm_provider="gemini",
        gemini_api_key="key-0",
        gemini_api_key_2="key-1",
        gemini_api_key_3="",
        gemini_api_keys="",
        deepseek_api_key="",
        default_fast_model="gemini-3.5-flash-lite",
    )
    fake_redis = _FakeRedis()

    # Worker 1 records a 429 cooldown on key 0 -> stored in Redis
    worker1 = ModelRouter(cfg)
    worker1._redis_override = fake_redis
    await worker1._async_record_gemini_error_cooldown(0, "gemini-3.5-flash-lite", "429 RESOURCE_EXHAUSTED")
    assert "sr:llm:cd:0:gemini-3.5-flash-lite" in store

    # Worker 2 (fresh process RAM) sees key 0 cooled down via Redis and picks key 1 first
    _RATE_LIMITED_UNTIL.clear()
    worker2 = ModelRouter(cfg)
    worker2._redis_override = fake_redis
    attempts = await worker2._async_iter_gemini_attempts(["gemini-3.5-flash-lite"])
    assert len(attempts) == 1
    assert attempts[0][0] == 1
    _RATE_LIMITED_UNTIL.clear()


@pytest.mark.asyncio
async def test_model_router_gemini_504_skips_slow_model_immediately() -> None:
    from smartresume.ai.router import _RATE_LIMITED_UNTIL

    _RATE_LIMITED_UNTIL.clear()
    cfg = Settings(
        app_env="test",
        primary_llm_provider="gemini",
        gemini_api_key="key-a",
        gemini_api_key_2="key-b",
        gemini_api_key_3="",
        gemini_api_keys="",
        deepseek_api_key="",
        default_strong_model="gemini-3.5-flash",
    )
    router = ModelRouter(cfg)
    attempted_models: list[str] = []

    def _make_client():
        class _FakeModels:
            def generate_content(self, *, model: str, contents: str, config: object):
                attempted_models.append(model)
                if model == "gemini-3.5-flash":
                    raise RuntimeError("504 DEADLINE_EXCEEDED")
                return SimpleNamespace(
                    text='{"score": 95, "summary": "Fast lite fallback"}',
                    usage_metadata=SimpleNamespace(prompt_token_count=40, candidates_token_count=15),
                )

        return SimpleNamespace(models=_FakeModels())

    for k in cfg.all_gemini_api_keys:
        router._gemini_clients[k] = _make_client()

    parsed, meta = await router.generate_structured(
        system_prompt="Score",
        user_prompt="JD",
        response_model=_DummyOutput,
        tier="strong",
    )
    assert parsed.score == 95
    assert attempted_models == ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
    assert meta.model_name == "gemini-3.5-flash-lite"
    _RATE_LIMITED_UNTIL.clear()
