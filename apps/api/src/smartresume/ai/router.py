"""Unified multi-provider LLM & embedding router with structured outputs and fallback cascade."""

from __future__ import annotations

import asyncio
import base64
import itertools
import re
import time
from dataclasses import dataclass
from typing import Literal, TypeVar

import structlog
from pydantic import BaseModel

from smartresume.config import Settings, settings

logger = structlog.get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

_GEMINI_FALLBACK_CASCADE = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
    "gemma-4-31b-it",
)

# Process-wide cooldown keyed by (key_idx, model_name) backed by Redis when available (local RAM fallback)
_RATE_LIMITED_UNTIL: dict[tuple[int, str], float] = {}
_ROUTER_REDIS_CLIENTS: dict[str, object] = {}
_GEMINI_RR_COUNTER = itertools.count()
_TOTAL_CASCADE_BUDGET_SECONDS = 60.0
_MAX_CASCADE_ATTEMPTS = 4
_SINGLE_ATTEMPT_TIMEOUT_SECONDS = 35.0


async def close_router_redis() -> None:
    """Close pooled router Redis clients cleanly on application shutdown."""
    clients = list(_ROUTER_REDIS_CLIENTS.values())
    _ROUTER_REDIS_CLIENTS.clear()
    for client in clients:
        try:
            await client.aclose()  # type: ignore[attr-defined]
        except Exception:
            pass


def _get_router_redis(redis_url: str):
    client = _ROUTER_REDIS_CLIENTS.get(redis_url)
    if client is None:
        import redis.asyncio as aioredis

        client = aioredis.from_url(
            redis_url,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
            decode_responses=True,
        )
        _ROUTER_REDIS_CLIENTS[redis_url] = client
    return client


def _cooldown_ttl_for_error(err_str: str) -> int:
    if "404" in err_str or "NOT_FOUND" in err_str:
        return 3600
    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
        return 45
    if "504" in err_str or "DEADLINE_EXCEEDED" in err_str:
        return 60
    if "503" in err_str or "UNAVAILABLE" in err_str:
        return 30
    return 0


@dataclass(frozen=True)
class LLMCallMetadata:
    provider: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int


def _strip_json_fences(raw: str) -> str:
    cleaned = re.sub(r"^```(?:json)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    return re.sub(r"\s*```$", "", cleaned.strip())


class ModelRouter:
    """Routes structured generation and embeddings across Gemini and OpenAI."""

    def __init__(self, cfg: Settings | None = None) -> None:
        self.cfg = cfg or settings
        self._gemini_client = None
        self._gemini_clients: dict[str, object] = {}
        self._openai_client = None
        self._openrouter_client = None
        self._deepseek_client = None
        self._redis_override = None

    def _cooldown_redis(self):
        if self._redis_override is not None:
            return self._redis_override
        if self.cfg.app_env != "test" and self.cfg.redis_url:
            try:
                return _get_router_redis(self.cfg.redis_url)
            except Exception:
                return None
        return None

    def _get_gemini(self, api_key: str | None = None):
        if self._gemini_client is not None and api_key in (None, self.cfg.gemini_api_key):
            return self._gemini_client
        keys = self.cfg.all_gemini_api_keys
        chosen_key = (api_key or (keys[0] if keys else "")).strip()
        if not chosen_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        client = self._gemini_clients.get(chosen_key)
        if client is None:
            from google import genai
            from google.genai import types as gtypes

            client = genai.Client(
                api_key=chosen_key,
                http_options=gtypes.HttpOptions(api_version="v1beta", timeout=35_000),
            )
            self._gemini_clients[chosen_key] = client
        return client

    def _iter_gemini_attempts(self, models: list[str]) -> list[tuple[int, str, str]]:
        """Build round-robin (key_idx, api_key, model) attempts, trying all healthy keys per model before downgrading."""
        keys = self.cfg.all_gemini_api_keys
        if not keys:
            raise RuntimeError("GEMINI_API_KEY is not configured.")
        start_idx = next(_GEMINI_RR_COUNTER) % len(keys)
        key_order = [(start_idx + offset) % len(keys) for offset in range(len(keys))]
        now = time.monotonic()

        all_pairs: list[tuple[int, str, str]] = [
            (key_idx, keys[key_idx], model_name)
            for model_name in models
            for key_idx in key_order
        ]
        active = [
            pair for pair in all_pairs if _RATE_LIMITED_UNTIL.get((pair[0], pair[2]), 0.0) <= now
        ]
        return active or all_pairs

    @staticmethod
    def _record_gemini_error_cooldown(key_idx: int, model_name: str, err_str: str) -> None:
        ttl = _cooldown_ttl_for_error(err_str)
        if ttl > 0:
            _RATE_LIMITED_UNTIL[(key_idx, model_name)] = time.monotonic() + float(ttl)

    async def _async_iter_gemini_attempts(self, models: list[str]) -> list[tuple[int, str, str]]:
        """Filter cooled-down (key, model) pairs using both local RAM and shared Redis across workers."""
        all_pairs = self._iter_gemini_attempts(models)
        redis_client = self._cooldown_redis()
        if redis_client is None or not all_pairs:
            return all_pairs
        redis_keys = [f"sr:llm:cd:{k_idx}:{model}" for k_idx, _, model in all_pairs]
        try:
            flags = await redis_client.mget(redis_keys)
            active = [pair for pair, flag in zip(all_pairs, flags, strict=False) if not flag]
            return active or all_pairs
        except Exception:
            return all_pairs

    async def _async_record_gemini_error_cooldown(self, key_idx: int, model_name: str, err_str: str) -> None:
        self._record_gemini_error_cooldown(key_idx, model_name, err_str)
        ttl = _cooldown_ttl_for_error(err_str)
        redis_client = self._cooldown_redis()
        if ttl > 0 and redis_client is not None:
            try:
                await redis_client.setex(f"sr:llm:cd:{key_idx}:{model_name}", ttl, "1")
            except Exception:
                pass

    def _get_openai(self):
        if self._openai_client is None:
            if not self.cfg.openai_api_key:
                raise RuntimeError("OPENAI_API_KEY is not configured.")
            from openai import AsyncOpenAI

            kwargs: dict[str, str] = {"api_key": self.cfg.openai_api_key}
            if self.cfg.openai_base_url:
                kwargs["base_url"] = self.cfg.openai_base_url
            self._openai_client = AsyncOpenAI(**kwargs)
        return self._openai_client

    def _get_openrouter(self):
        if self._openrouter_client is None:
            if not self.cfg.openrouter_api_key:
                raise RuntimeError("OPENROUTER_API_KEY is not configured.")
            from openai import AsyncOpenAI

            self._openrouter_client = AsyncOpenAI(
                api_key=self.cfg.openrouter_api_key,
                base_url="https://openrouter.ai/api/v1",
                default_headers={
                    "HTTP-Referer": self.cfg.app_base_url,
                    "X-Title": self.cfg.app_name,
                },
            )
        return self._openrouter_client

    def _get_deepseek(self):
        if self._deepseek_client is None:
            if not self.cfg.deepseek_api_key:
                raise RuntimeError("DEEPSEEK_API_KEY is not configured.")
            from openai import AsyncOpenAI

            self._deepseek_client = AsyncOpenAI(
                api_key=self.cfg.deepseek_api_key,
                base_url=self.cfg.deepseek_base_url,
            )
        return self._deepseek_client

    def select_model(self, tier: Literal["fast", "strong"] = "fast") -> str:
        if self.cfg.primary_llm_provider == "deepseek":
            # Hybrid cost-optimized routing:
            # - tier="strong" (CV Parse, GitHub Bullets, Resume Tailoring, Bullet Rewriter, Cover Letters) -> DeepSeek
            # - tier="fast" (Interview Practice, Reply Assistant, Answer Library) -> Free Gemini when configured
            if tier == "fast" and self.cfg.all_gemini_api_keys:
                return self.cfg.default_fast_model
            return self.cfg.deepseek_model or "deepseek-flash"
        return self.cfg.default_fast_model if tier == "fast" else self.cfg.default_strong_model

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        tier: Literal["fast", "strong"] = "fast",
        temperature: float = 0.2,
    ) -> tuple[T, LLMCallMetadata]:
        """Generate a Pydantic-validated structured output with provider routing."""
        started = time.perf_counter()
        if self.cfg.primary_llm_provider == "deepseek":
            ds_model = self.cfg.deepseek_model or "deepseek-flash"
            # High-frequency helper tasks (Interview Practice, Inbox, Answer Library) use free Gemini first
            if tier == "fast" and self.cfg.all_gemini_api_keys:
                try:
                    return await self._call_gemini_structured(
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        response_model=response_model,
                        model=self.cfg.default_fast_model,
                        temperature=temperature,
                        started=started,
                    )
                except Exception as gem_exc:
                    if self.cfg.deepseek_api_key:
                        logger.warning("gemini_fast_failed_falling_back_to_deepseek", error=str(gem_exc))
                        return await self._call_openai_compat_json(
                            client=self._get_deepseek(),
                            provider="deepseek",
                            system_prompt=system_prompt,
                            user_prompt=user_prompt,
                            response_model=response_model,
                            model=ds_model,
                            temperature=temperature,
                            started=started,
                        )
                    raise

            # Core resume-quality pipeline (CV Parse, GitHub Bullets, Tailoring, Bullet Rewriter, Cover Letters) -> DeepSeek
            try:
                return await self._call_openai_compat_json(
                    client=self._get_deepseek(),
                    provider="deepseek",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    model=ds_model,
                    temperature=temperature,
                    started=started,
                )
            except Exception as ds_exc:
                if self.cfg.all_gemini_api_keys:
                    logger.warning("deepseek_failed_falling_back_to_gemini", error=str(ds_exc))
                    return await self._call_gemini_structured(
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        response_model=response_model,
                        model=self.cfg.default_fast_model,
                        temperature=temperature,
                        started=started,
                    )
                raise

        if self.cfg.primary_llm_provider == "openrouter":
            chosen = self.select_model(tier)
            if "/" not in chosen:
                chosen = f"google/{chosen}"
            return await self._call_openai_compat_json(
                client=self._get_openrouter(),
                provider="openrouter",
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
                model=chosen,
                temperature=temperature,
                started=started,
            )

        if self.cfg.primary_llm_provider == "openai":
            chosen = self.select_model(tier)
            if chosen.startswith("gemini"):
                chosen = "gpt-4.1-nano" if tier == "fast" else "gpt-4o-mini"
            if self.cfg.openai_base_url:
                return await self._call_openai_compat_json(
                    client=self._get_openai(),
                    provider="openai-compat",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    model=chosen,
                    temperature=temperature,
                    started=started,
                )
            parsed, meta = await self._call_openai_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
                model=chosen,
                temperature=temperature,
                started=started,
            )
            return parsed, meta

        try:
            return await self._call_gemini_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
                model=self.select_model(tier),
                temperature=temperature,
                started=started,
            )
        except Exception as gem_exc:
            # Cross-provider fallback: if Gemini quota/latency fails and DeepSeek/OpenAI/OpenRouter is configured, fail over seamlessly.
            if self.cfg.deepseek_api_key:
                logger.warning("gemini_failed_falling_back_to_deepseek", error=str(gem_exc))
                return await self._call_openai_compat_json(
                    client=self._get_deepseek(),
                    provider="deepseek",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    model=self.cfg.deepseek_model or "deepseek-flash",
                    temperature=temperature,
                    started=started,
                )
            if self.cfg.openai_api_key:
                logger.warning("gemini_failed_falling_back_to_openai", error=str(gem_exc))
                oa_model = "gpt-4.1-nano" if tier == "fast" else "gpt-4o-mini"
                if self.cfg.openai_base_url:
                    return await self._call_openai_compat_json(
                        client=self._get_openai(),
                        provider="openai-compat",
                        system_prompt=system_prompt,
                        user_prompt=user_prompt,
                        response_model=response_model,
                        model=oa_model,
                        temperature=temperature,
                        started=started,
                    )
                return await self._call_openai_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    model=oa_model,
                    temperature=temperature,
                    started=started,
                )
            if self.cfg.openrouter_api_key:
                logger.warning("gemini_failed_falling_back_to_openrouter", error=str(gem_exc))
                chosen = self.select_model(tier)
                if "/" not in chosen:
                    chosen = f"google/{chosen}"
                return await self._call_openai_compat_json(
                    client=self._get_openrouter(),
                    provider="openrouter",
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    response_model=response_model,
                    model=chosen,
                    temperature=temperature,
                    started=started,
                )
            raise

    async def _call_gemini_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        model: str,
        temperature: float,
        started: float,
    ) -> tuple[T, LLMCallMetadata]:
        from google.genai import types as gtypes

        schema_json = response_model.model_json_schema()
        prompt = (
            f"{system_prompt}\n\n{user_prompt}\n\n"
            f"Respond with ONLY valid JSON conforming to this JSON schema:\n{schema_json}"
        )

        seen: set[str] = set()
        cascade = [m for m in (model, *_GEMINI_FALLBACK_CASCADE) if not (m in seen or seen.add(m))]
        attempts = (await self._async_iter_gemini_attempts(cascade))[:_MAX_CASCADE_ATTEMPTS]
        deadline = time.monotonic() + _TOTAL_CASCADE_BUDGET_SECONDS

        last_err: Exception | None = None
        timed_out_models: set[str] = set()
        for key_idx, api_key, candidate in attempts:
            if candidate in timed_out_models:
                continue
            remaining = deadline - time.monotonic()
            if remaining <= 2.0:
                last_err = last_err or TimeoutError("LLM cascade exceeded total latency budget.")
                break
            client = self._get_gemini(api_key)
            cfg_kwargs: dict[str, object] = {"temperature": temperature}
            if "gemini" in candidate:
                cfg_kwargs["response_mime_type"] = "application/json"
            gen_cfg = gtypes.GenerateContentConfig(**cfg_kwargs)
            try:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=candidate,
                        contents=prompt,
                        config=gen_cfg,
                    ),
                    timeout=min(_SINGLE_ATTEMPT_TIMEOUT_SECONDS, remaining),
                )
                raw = _strip_json_fences(resp.text or "")
                parsed = response_model.model_validate_json(raw)
                usage = getattr(resp, "usage_metadata", None)
                meta = LLMCallMetadata(
                    provider="gemini",
                    model_name=candidate,
                    prompt_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
                    completion_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
                    latency_ms=int((time.perf_counter() - started) * 1000),
                )
                return parsed, meta
            except Exception as exc:
                last_err = exc
                err_str = str(exc)
                await self._async_record_gemini_error_cooldown(key_idx, candidate, err_str)
                if isinstance(exc, TimeoutError) or "504" in err_str or "DEADLINE_EXCEEDED" in err_str:
                    timed_out_models.add(candidate)
                logger.warning("gemini_cascade_fallback", key_slot=key_idx + 1, model=candidate, error=err_str)
                continue

        assert last_err is not None
        raise last_err

    async def _call_openai_compat_json(
        self,
        *,
        client,
        provider: str,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        model: str,
        temperature: float,
        started: float,
    ) -> tuple[T, LLMCallMetadata]:
        schema_json = response_model.model_json_schema()
        sys_full = (
            f"{system_prompt}\n\n"
            f"Respond with ONLY a single valid JSON object conforming strictly to this JSON schema:\n{schema_json}"
        )
        completion = await asyncio.wait_for(
            client.chat.completions.create(
                model=model,
                temperature=temperature,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": sys_full},
                    {"role": "user", "content": user_prompt},
                ],
            ),
            timeout=40.0,
        )
        raw = _strip_json_fences(completion.choices[0].message.content or "")
        parsed = response_model.model_validate_json(raw)
        usage = completion.usage
        meta = LLMCallMetadata(
            provider=provider,
            model_name=model,
            prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        return parsed, meta

    async def _call_openai_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        model: str,
        temperature: float,
        started: float,
    ) -> tuple[T, LLMCallMetadata]:
        client = self._get_openai()
        completion = await asyncio.wait_for(
            client.beta.chat.completions.parse(
                model=model,
                temperature=temperature,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                response_format=response_model,
            ),
            timeout=28.0,
        )
        parsed = completion.choices[0].message.parsed
        if parsed is None:
            raise RuntimeError("OpenAI structured completion returned empty parsed payload.")
        usage = completion.usage
        meta = LLMCallMetadata(
            provider="openai",
            model_name=model,
            prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
        return parsed, meta

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate fixed-dimension embeddings via API (zero PyTorch container bloat)."""
        if not texts:
            return []

        if self.cfg.embedding_provider == "openai":
            client = self._get_openai()
            resp = await asyncio.wait_for(
                client.embeddings.create(
                    model=self.cfg.embedding_model,
                    input=texts,
                    dimensions=self.cfg.embedding_dimensions,
                ),
                timeout=25.0,
            )
            return [list(item.embedding) for item in resp.data]

        from google.genai import types as gtypes

        attempts = (await self._async_iter_gemini_attempts([self.cfg.embedding_model]))[:3]
        deadline = time.monotonic() + 30.0
        last_err: Exception | None = None
        for key_idx, api_key, emb_model in attempts:
            remaining = deadline - time.monotonic()
            if remaining <= 2.0:
                last_err = last_err or TimeoutError("Embedding cascade exceeded latency budget.")
                break
            client = self._get_gemini(api_key)
            try:
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.embed_content,
                        model=emb_model,
                        contents=texts,
                        config=gtypes.EmbedContentConfig(
                            output_dimensionality=self.cfg.embedding_dimensions,
                        ),
                    ),
                    timeout=min(20.0, remaining),
                )
                return [list(emb.values) for emb in resp.embeddings]
            except Exception as exc:
                last_err = exc
                await self._async_record_gemini_error_cooldown(key_idx, emb_model, str(exc))
                logger.warning("gemini_embed_fallback", key_slot=key_idx + 1, model=emb_model, error=str(exc))
                continue
        assert last_err is not None
        raise last_err

    async def extract_text_from_image(self, data: bytes, mime_type: str = "image/jpeg") -> str:
        """Transcribe a resume image (.jpg/.png/.webp) into clean structured plain text via multimodal LLM."""
        prompt = (
            "Transcribe ALL text from this resume image accurately into clean plain text.\n"
            "RULES:\n"
            "1. Preserve section headings on their own lines (e.g., EDUCATION, EXPERIENCE, LEADERSHIP, SKILLS).\n"
            "2. Preserve every employer, job title, location, date range, GPA, degree, school, contact detail, and skill.\n"
            "3. Prefix every bullet point with '• ' on its own line (join wrapped bullet lines onto the same bullet line).\n"
            "4. Output ONLY the transcribed resume text - no markdown code fences, no commentary."
        )

        # Prefer OpenAI/OpenRouter if configured as primary, otherwise Gemini with automatic fallback to OpenAI if available.
        async def _via_gemini() -> str:
            from google.genai import types as gtypes

            seen: set[str] = set()
            cascade = [
                m
                for m in (self.select_model("fast"), *_GEMINI_FALLBACK_CASCADE)
                if "gemini" in m and not (m in seen or seen.add(m))
            ]
            attempts = (await self._async_iter_gemini_attempts(cascade))[:_MAX_CASCADE_ATTEMPTS]
            deadline = time.monotonic() + _TOTAL_CASCADE_BUDGET_SECONDS
            last_err: Exception | None = None
            for key_idx, api_key, candidate in attempts:
                remaining = deadline - time.monotonic()
                if remaining <= 2.0:
                    last_err = last_err or TimeoutError("Vision OCR exceeded total latency budget.")
                    break
                client = self._get_gemini(api_key)
                try:
                    resp = await asyncio.wait_for(
                        asyncio.to_thread(
                            client.models.generate_content,
                            model=candidate,
                            contents=[
                                gtypes.Part.from_bytes(data=data, mime_type=mime_type),
                                prompt,
                            ],
                        ),
                        timeout=min(_SINGLE_ATTEMPT_TIMEOUT_SECONDS, remaining),
                    )
                    txt = (resp.text or "").strip()
                    if txt:
                        return txt
                except Exception as exc:
                    last_err = exc
                    await self._async_record_gemini_error_cooldown(key_idx, candidate, str(exc))
                    logger.warning("gemini_vision_fallback", key_slot=key_idx + 1, model=candidate, error=str(exc))
            if last_err:
                raise last_err
            return ""

        async def _via_openai_compat(client, model: str) -> str:
            b64 = base64.b64encode(data).decode("ascii")
            resp = await asyncio.wait_for(
                client.chat.completions.create(
                    model=model,
                    temperature=0.0,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                            ],
                        }
                    ],
                ),
                timeout=28.0,
            )
            return (resp.choices[0].message.content or "").strip()

        providers_to_try: list[str] = [self.cfg.primary_llm_provider]
        for fallback in ("deepseek", "gemini", "openai", "openrouter"):
            if fallback not in providers_to_try:
                providers_to_try.append(fallback)

        last_err: Exception | None = None
        for prov in providers_to_try:
            try:
                if prov == "deepseek" and self.cfg.deepseek_api_key:
                    out = await _via_openai_compat(
                        self._get_deepseek(), self.cfg.deepseek_model or "deepseek-flash"
                    )
                    if out:
                        return out
                elif prov == "gemini" and self.cfg.gemini_api_key:
                    out = await _via_gemini()
                    if out:
                        return out
                elif prov == "openai" and self.cfg.openai_api_key:
                    model = "gpt-4o-mini"
                    out = await _via_openai_compat(self._get_openai(), model)
                    if out:
                        return out
                elif prov == "openrouter" and self.cfg.openrouter_api_key:
                    chosen = self.select_model("fast")
                    if "/" not in chosen:
                        chosen = f"google/{chosen}"
                    out = await _via_openai_compat(self._get_openrouter(), chosen)
                    if out:
                        return out
            except Exception as exc:
                last_err = exc
                logger.warning("vision_provider_failed", provider=prov, error=str(exc))
                continue

        if last_err is not None:
            raise RuntimeError(f"Image resume OCR failed: {last_err}") from last_err
        raise RuntimeError(
            "Image resume uploads (.jpg/.png/.webp) require a configured vision LLM API key (GEMINI_API_KEY, OPENAI_API_KEY, or OPENROUTER_API_KEY)."
        )
