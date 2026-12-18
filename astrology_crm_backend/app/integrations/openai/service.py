"""Secure OpenAI SDK wrapper with PII scrubbing, structured output validation, and embeddings."""

import hashlib
import math
import re
from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import settings

try:
    from openai import AsyncOpenAI  # type: ignore[import-not-found]
except ImportError:
    AsyncOpenAI = None

TModel = TypeVar("TModel", bound=BaseModel)

_PHONE_RE = re.compile(r"(\+?\d[\d\s\-().]{7,}\d)")
_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")


def scrub_pii_for_llm(text: str) -> str:
    """Redact phone numbers and email addresses before sending context to OpenAI."""
    cleaned = _PHONE_RE.sub("[REDACTED_MOBILE]", text)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    return cleaned


def deterministic_hash_embedding(text: str, dimensions: int = 1536) -> list[float]:
    """Deterministic unit-norm fallback vector used only when OpenAI API key is unavailable."""
    vec = [0.0] * dimensions
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    if not tokens:
        vec[0] = 1.0
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


class OpenAIService:
    """Configurable OpenAI Chat + Embeddings service enforcing strict data grounding."""

    def __init__(self) -> None:
        self._client: Any = None

    def is_configured(self) -> bool:
        return bool(settings.OPENAI_API_KEY and AsyncOpenAI is not None)

    def _get_client(self) -> Any:
        if not self.is_configured():
            return None
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=float(settings.API_TIMEOUT_SECONDS),
                max_retries=settings.MAX_API_RETRIES,
            )
        return self._client

    async def create_embedding(self, text: str) -> tuple[list[float], str]:
        """Generate embedding via OpenAI Embeddings API, or deterministic local vector if unconfigured."""
        safe_text = scrub_pii_for_llm(text)[:8000]
        client = self._get_client()
        if client is not None:
            try:
                resp = await client.embeddings.create(
                    model=settings.OPENAI_EMBEDDING_MODEL,
                    input=safe_text,
                )
                return list(resp.data[0].embedding), settings.OPENAI_EMBEDDING_MODEL
            except Exception:
                pass
        return deterministic_hash_embedding(safe_text), "local-hash-1536"

    async def generate_structured_analysis(
        self,
        *,
        system_prompt: str,
        user_payload: dict[str, Any],
        response_model: type[TModel],
    ) -> tuple[TModel | None, dict[str, Any]]:
        """Call OpenAI with structured JSON output validation; returns (None, meta) if unconfigured."""
        client = self._get_client()
        if client is None:
            return None, {
                "ai_provider": "unconfigured",
                "model": None,
                "status": "unavailable",
                "reason": "OPENAI_API_KEY is not configured; deterministic rule-grounded synthesis used.",
            }

        import json
        serialized_user = scrub_pii_for_llm(json.dumps(user_payload, default=str, ensure_ascii=False))
        try:
            completion = await client.beta.chat.completions.parse(
                model=settings.OPENAI_CHAT_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": serialized_user},
                ],
                response_format=response_model,
                temperature=0.2,
            )
            parsed = completion.choices[0].message.parsed
            usage = getattr(completion, "usage", None)
            return parsed, {
                "ai_provider": "openai",
                "model": settings.OPENAI_CHAT_MODEL,
                "status": "completed",
                "token_usage": {
                    "prompt_tokens": getattr(usage, "prompt_tokens", 0),
                    "completion_tokens": getattr(usage, "completion_tokens", 0),
                    "total_tokens": getattr(usage, "total_tokens", 0),
                }
                if usage
                else None,
            }
        except Exception as exc:
            return None, {
                "ai_provider": "openai",
                "model": settings.OPENAI_CHAT_MODEL,
                "status": "failed",
                "reason": str(exc),
            }


openai_service = OpenAIService()
