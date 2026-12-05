"""
Provider-Independent AI Service Layer for FINORA.

Supports Google Gemini (primary) and Grok (future drop-in) behind a single
interface with Pydantic structured JSON validation, timeouts, retries,
rate limiting, response caching, token/cost telemetry, and safe failure handling.
"""

from collections import deque
from dataclasses import dataclass, field
import hashlib
import json
import logging
import random
import re
import threading
import time
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field, field_validator

from ..core.config import settings

logger = logging.getLogger(__name__)

ALLOWED_CATEGORIES = (
    "Agriculture",
    "Education",
    "Financial Services",
    "Food & Dining",
    "Groceries",
    "Health & Fitness",
    "Housing",
    "Income",
    "Lifestyle & Entertainment",
    "Shopping",
    "Software & Subscriptions",
    "Subscription",
    "Transport",
    "Transportation",
    "Travel",
    "Utilities",
    "Transfer",
    "Uncategorized",
)


_ALLOWED_CAT_MAP = {c.casefold(): c for c in ALLOWED_CATEGORIES}


class AITransactionInterpretation(BaseModel):
    """Strict structured output contract for AI transaction interpretation."""

    normalized_merchant: str | None = Field(default=None, max_length=200)
    category: str = Field(min_length=1, max_length=100)
    semantic_hint: Literal["INCOME", "EXPENSE", "TRANSFER", "REFUND", "NEEDS_REVIEW"]
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(min_length=1, max_length=300)

    @field_validator("normalized_merchant", mode="before")
    @classmethod
    def clean_merchant(cls, v: Any) -> str | None:
        if v is None:
            return None
        s = str(v).strip()
        return s[:200] if s else None

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        clean = v.strip()
        canonical = _ALLOWED_CAT_MAP.get(clean.casefold())
        if not canonical:
            raise ValueError(f"Unsupported AI category '{clean}'")
        return canonical


@dataclass
class AIUsageStats:
    requests: int = 0
    cache_hits: int = 0
    failures: int = 0
    rate_limited: int = 0
    prompt_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    last_model: str = ""
    last_error: str | None = None


class AIProvider(Protocol):
    provider_name: str
    model_name: str

    def is_configured(self) -> bool: ...

    def health_check(self) -> dict[str, Any]: ...

    def interpret_transaction(
        self,
        description: str,
        raw_merchant: str = "",
        payment_method: str | None = None,
        deterministic_type: str | None = None,
        user_id: int | None = None,
    ) -> AITransactionInterpretation | None: ...

    def generate_grounded_summary(
        self,
        question: str,
        verified_context: dict[str, Any],
    ) -> str | None: ...


class _BaseResilientProvider:
    def __init__(self, provider_name: str, model_name: str, rpm: int, cache_ttl: int = 3600):
        self.provider_name = provider_name
        self.model_name = model_name
        self._rpm = max(1, rpm)
        self._cache_ttl = cache_ttl
        self._lock = threading.Lock()
        self._req_timestamps: deque[float] = deque()
        self._user_req_timestamps: dict[int, deque[float]] = {}
        self._cache: dict[str, tuple[float, Any]] = {}
        self.stats = AIUsageStats(last_model=model_name)

    def _cache_key(self, kind: str, payload: str) -> str:
        raw = f"{self.provider_name}|{self.model_name}|{kind}|{payload}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _get_cached(self, key: str) -> Any | None:
        with self._lock:
            entry = self._cache.get(key)
            if not entry:
                return None
            ts, val = entry
            if time.monotonic() - ts > self._cache_ttl:
                del self._cache[key]
                return None
            self.stats.cache_hits += 1
            return val

    def _set_cached(self, key: str, val: Any) -> None:
        with self._lock:
            if len(self._cache) >= 512:
                oldest = next(iter(self._cache))
                del self._cache[oldest]
            self._cache[key] = (time.monotonic(), val)

    def _allow_request(self, user_id: int | None = None) -> bool:
        now = time.monotonic()
        with self._lock:
            while self._req_timestamps and now - self._req_timestamps[0] > 60.0:
                self._req_timestamps.popleft()
            if len(self._req_timestamps) >= self._rpm:
                self.stats.rate_limited += 1
                return False
            if user_id is not None:
                u_q = self._user_req_timestamps.setdefault(user_id, deque())
                while u_q and now - u_q[0] > 60.0:
                    u_q.popleft()
                if len(u_q) >= max(5, self._rpm // 2):
                    self.stats.rate_limited += 1
                    return False
                u_q.append(now)
            self._req_timestamps.append(now)
            self.stats.requests += 1
            return True

    def _record_tokens(self, prompt_tokens: int, output_tokens: int) -> None:
        with self._lock:
            self.stats.prompt_tokens += prompt_tokens
            self.stats.output_tokens += output_tokens
            # Approximate Flash-tier pricing ($0.075/1M input, $0.30/1M output)
            self.stats.estimated_cost_usd = round(
                (self.stats.prompt_tokens * 0.000000075) + (self.stats.output_tokens * 0.00000030),
                6,
            )


class GeminiProvider(_BaseResilientProvider):
    def __init__(self, api_key: str | None = None, model_name: str | None = None):
        super().__init__(
            provider_name="gemini",
            model_name=(model_name or settings.gemini_model).strip(),
            rpm=settings.ai_rate_limit_rpm,
        )
        self._api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self._client = None

    def is_configured(self) -> bool:
        return bool(settings.ai_enabled and self._api_key and "YOUR_" not in self._api_key)

    def _get_client(self):
        if self._client is None:
            from google import genai
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def health_check(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "configured": self.is_configured(),
            "status": "ready" if self.is_configured() else "unconfigured_fallback",
            "usage": {
                "requests": self.stats.requests,
                "cache_hits": self.stats.cache_hits,
                "failures": self.stats.failures,
                "rate_limited": self.stats.rate_limited,
                "prompt_tokens": self.stats.prompt_tokens,
                "output_tokens": self.stats.output_tokens,
                "estimated_cost_usd": self.stats.estimated_cost_usd,
                "last_error": self.stats.last_error,
            },
        }

    @staticmethod
    def _strip_json_fences(raw: str) -> str:
        s = raw.strip()
        m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", s, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else s

    @staticmethod
    def _is_transient_error(err: Exception) -> bool:
        msg = str(err).upper()
        return any(code in msg for code in ("429", "503", "504", "RESOURCE_EXHAUSTED", "UNAVAILABLE", "DEADLINE_EXCEEDED", "TIMEOUT"))

    def _call_gemini_json(self, prompt: str, user_id: int | None = None) -> str | None:
        if not self.is_configured() or not self._allow_request(user_id=user_id):
            return None
        from google.genai import types

        last_err: Exception | None = None
        for attempt in range(settings.ai_max_retries + 1):
            try:
                client = self._get_client()
                resp = client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.1,
                        response_mime_type="application/json",
                        http_options=types.HttpOptions(timeout=int(settings.ai_timeout_seconds * 1000)),
                    ),
                )
                usage = getattr(resp, "usage_metadata", None)
                if usage:
                    self._record_tokens(
                        int(getattr(usage, "prompt_token_count", 0) or 0),
                        int(getattr(usage, "candidates_token_count", 0) or 0),
                    )
                logger.info("Gemini call model=%s success", self.model_name)
                return getattr(resp, "text", None)
            except Exception as e:
                last_err = e
                logger.warning("Gemini attempt %d failed: %s", attempt + 1, e)
                if not self._is_transient_error(e):
                    break
                if attempt < settings.ai_max_retries:
                    backoff = (0.3 * (2 ** attempt)) + random.uniform(0.0, 0.25)
                    time.sleep(backoff)

        with self._lock:
            self.stats.failures += 1
            self.stats.last_error = str(last_err) if last_err else "unknown_error"
        return None

    def interpret_transaction(
        self,
        description: str,
        raw_merchant: str = "",
        payment_method: str | None = None,
        deterministic_type: str | None = None,
        user_id: int | None = None,
    ) -> AITransactionInterpretation | None:
        desc_norm = re.sub(r"\s+", " ", (description or "").casefold()).strip()
        merch_norm = re.sub(r"\s+", " ", (raw_merchant or "").casefold()).strip()
        pm_norm = (payment_method or "").casefold().strip()
        dt_norm = (deterministic_type or "").upper().strip()
        key = self._cache_key(
            "tx_interp",
            f"{desc_norm}|{merch_norm}|{pm_norm}|{dt_norm}",
        )
        cached = self._get_cached(key)
        if cached is not None:
            return cached

        prompt = (
            "You are a financial ledger classification assistant for FINORA. "
            "Do NOT invent amounts, dates, balances, or currencies. "
            f"Classify this transaction into one of these categories: {', '.join(ALLOWED_CATEGORIES)}. "
            "Return JSON with keys: normalized_merchant, category, semantic_hint "
            "(one of INCOME, EXPENSE, TRANSFER, REFUND, NEEDS_REVIEW), confidence (0..1), reasoning.\n"
            f"Description: {description}\n"
            f"Merchant: {raw_merchant}\n"
            f"Payment Method: {payment_method or 'unknown'}\n"
            f"Deterministic Direction Hint: {deterministic_type or 'unknown'}"
        )
        raw_text = self._call_gemini_json(prompt, user_id=user_id)
        if not raw_text:
            return None
        try:
            data = json.loads(self._strip_json_fences(raw_text))
            parsed = AITransactionInterpretation.model_validate(data)
            self._set_cached(key, parsed)
            return parsed
        except Exception as e:
            with self._lock:
                self.stats.failures += 1
                self.stats.last_error = f"validation_error: {e}"
            logger.warning("Invalid Gemini JSON payload rejected: %s", e)
            return None

    def generate_grounded_summary(
        self,
        question: str,
        verified_context: dict[str, Any],
    ) -> str | None:
        if not self.is_configured() or not self._allow_request():
            return None
        from google.genai import types

        prompt = (
            "You are ORION, FINORA's financial assistant. "
            "Answer the user's question using ONLY the verified JSON numbers below. "
            "Do NOT invent or recalculate numbers. Always state the reporting period, currency, "
            "and any missing/unavailable data.\n"
            f"Verified Ledger Context: {json.dumps(verified_context, default=str)}\n"
            f"User Question: {question}"
        )
        try:
            client = self._get_client()
            resp = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    http_options=types.HttpOptions(timeout=int(settings.ai_timeout_seconds * 1000)),
                ),
            )
            usage = getattr(resp, "usage_metadata", None)
            if usage:
                self._record_tokens(
                    int(getattr(usage, "prompt_token_count", 0) or 0),
                    int(getattr(usage, "candidates_token_count", 0) or 0),
                )
            text = (getattr(resp, "text", None) or "").strip()
            return text or None
        except Exception as e:
            with self._lock:
                self.stats.failures += 1
                self.stats.last_error = str(e)
            logger.warning("Gemini ORION summary failed: %s", e)
            return None


class GrokProvider(_BaseResilientProvider):
    """Future provider adapter for xAI Grok using the same AIProvider contract."""

    def __init__(self):
        super().__init__(
            provider_name="grok",
            model_name=settings.grok_model,
            rpm=settings.ai_rate_limit_rpm,
        )
        self._api_key = settings.grok_api_key.strip()

    def is_configured(self) -> bool:
        return bool(settings.ai_enabled and self._api_key)

    def health_check(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "configured": self.is_configured(),
            "status": "ready" if self.is_configured() else "unconfigured_fallback",
        }

    def interpret_transaction(self, *args, **kwargs) -> AITransactionInterpretation | None:
        return None

    def generate_grounded_summary(self, *args, **kwargs) -> str | None:
        return None


_PROVIDER_SINGLETON: AIProvider | None = None
_PROVIDER_LOCK = threading.Lock()


def get_ai_provider() -> AIProvider:
    global _PROVIDER_SINGLETON
    with _PROVIDER_LOCK:
        desired = settings.finora_ai_provider.strip().lower()
        if _PROVIDER_SINGLETON is None or _PROVIDER_SINGLETON.provider_name != desired:
            if desired == "grok":
                _PROVIDER_SINGLETON = GrokProvider()
            else:
                _PROVIDER_SINGLETON = GeminiProvider()
        return _PROVIDER_SINGLETON
