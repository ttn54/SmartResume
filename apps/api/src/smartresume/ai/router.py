"""Unified multi-provider LLM & embedding router with structured outputs and fallback cascade."""

from __future__ import annotations

import asyncio
import base64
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
    "gemini-3.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemma-4-31b-it",
)

# Process-wide cooldown for models returning 429 RESOURCE_EXHAUSTED
_RATE_LIMITED_UNTIL: dict[str, float] = {}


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
        self._openai_client = None
        self._openrouter_client = None

    def _get_gemini(self):
        if self._gemini_client is None:
            if not self.cfg.gemini_api_key:
                raise RuntimeError("GEMINI_API_KEY is not configured.")
            from google import genai
            from google.genai import types as gtypes

            self._gemini_client = genai.Client(
                api_key=self.cfg.gemini_api_key,
                http_options=gtypes.HttpOptions(api_version="v1beta", timeout=25_000),
            )
        return self._gemini_client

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

    def select_model(self, tier: Literal["fast", "strong"] = "fast") -> str:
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
            # Cross-provider fallback: if Gemini quota is exhausted and OpenAI/OpenRouter is configured, use it seamlessly!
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

        client = self._get_gemini()
        schema_json = response_model.model_json_schema()
        prompt = (
            f"{system_prompt}\n\n{user_prompt}\n\n"
            f"Respond with ONLY valid JSON conforming to this JSON schema:\n{schema_json}"
        )

        seen: set[str] = set()
        cascade = [m for m in (model, *_GEMINI_FALLBACK_CASCADE) if not (m in seen or seen.add(m))]
        now = time.monotonic()
        active_cascade = [m for m in cascade if _RATE_LIMITED_UNTIL.get(m, 0.0) <= now] or cascade

        last_err: Exception | None = None
        for candidate in active_cascade:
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
                    timeout=28.0,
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
                if "404" in err_str or "NOT_FOUND" in err_str:
                    _RATE_LIMITED_UNTIL[candidate] = time.monotonic() + 3600.0
                elif "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    _RATE_LIMITED_UNTIL[candidate] = time.monotonic() + 45.0
                elif "503" in err_str or "UNAVAILABLE" in err_str:
                    _RATE_LIMITED_UNTIL[candidate] = time.monotonic() + 30.0
                logger.warning("gemini_cascade_fallback", model=candidate, error=err_str)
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
        completion = await client.chat.completions.create(
            model=model,
            temperature=temperature,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": sys_full},
                {"role": "user", "content": user_prompt},
            ],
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
        completion = await client.beta.chat.completions.parse(
            model=model,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            response_format=response_model,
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
            resp = await client.embeddings.create(
                model=self.cfg.embedding_model,
                input=texts,
                dimensions=self.cfg.embedding_dimensions,
            )
            return [list(item.embedding) for item in resp.data]

        from google.genai import types as gtypes

        client = self._get_gemini()
        resp = await asyncio.to_thread(
            client.models.embed_content,
            model=self.cfg.embedding_model,
            contents=texts,
            config=gtypes.EmbedContentConfig(
                output_dimensionality=self.cfg.embedding_dimensions,
            ),
        )
        return [list(emb.values) for emb in resp.embeddings]

    async def extract_text_from_image(self, data: bytes, mime_type: str = "image/jpeg") -> str:
        """Transcribe a resume image (.jpg/.png/.webp) into clean structured plain text via multimodal LLM."""
        prompt = (
            "Transcribe ALL text from this resume image accurately into clean plain text.\n"
            "RULES:\n"
            "1. Preserve section headings on their own lines (e.g., EDUCATION, EXPERIENCE, LEADERSHIP, SKILLS).\n"
            "2. Preserve every employer, job title, location, date range, GPA, degree, school, contact detail, and skill.\n"
            "3. Prefix every bullet point with '• ' on its own line (join wrapped bullet lines onto the same bullet line).\n"
            "4. Output ONLY the transcribed resume text — no markdown code fences, no commentary."
        )

        # Prefer OpenAI/OpenRouter if configured as primary, otherwise Gemini with automatic fallback to OpenAI if available.
        async def _via_gemini() -> str:
            from google.genai import types as gtypes

            client = self._get_gemini()
            seen: set[str] = set()
            cascade = [
                m
                for m in (self.select_model("fast"), *_GEMINI_FALLBACK_CASCADE)
                if "gemini" in m and not (m in seen or seen.add(m))
            ]
            now = time.monotonic()
            active = [m for m in cascade if _RATE_LIMITED_UNTIL.get(m, 0.0) <= now] or cascade
            last_err: Exception | None = None
            for candidate in active:
                try:
                    resp = await asyncio.to_thread(
                        client.models.generate_content,
                        model=candidate,
                        contents=[
                            gtypes.Part.from_bytes(data=data, mime_type=mime_type),
                            prompt,
                        ],
                    )
                    txt = (resp.text or "").strip()
                    if txt:
                        return txt
                except Exception as exc:
                    last_err = exc
                    if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                        _RATE_LIMITED_UNTIL[candidate] = time.monotonic() + 300.0
                    logger.warning("gemini_vision_fallback", model=candidate, error=str(exc))
            if last_err:
                raise last_err
            return ""

        async def _via_openai_compat(client, model: str) -> str:
            b64 = base64.b64encode(data).decode("ascii")
            resp = await client.chat.completions.create(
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
            )
            return (resp.choices[0].message.content or "").strip()

        providers_to_try: list[str] = [self.cfg.primary_llm_provider]
        for fallback in ("gemini", "openai", "openrouter"):
            if fallback not in providers_to_try:
                providers_to_try.append(fallback)

        last_err: Exception | None = None
        for prov in providers_to_try:
            try:
                if prov == "gemini" and self.cfg.gemini_api_key:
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
