# FINORA — Gemini Intelligence Stabilization & Full Regression Report

**Date**: 2026-11-28  
**Model**: `gemini-3.5-flash-lite` (`FINORA_AI_PROVIDER=gemini`)

---

## 1. Stabilization Changes Implemented

### 1.1 Gemini Provider Reliability (`backend/app/services/ai_provider.py`)
- **Nullable Optional Fields**: `AITransactionInterpretation.normalized_merchant` is now `str | None = None` with automatic whitespace cleanup so valid categorizations are not discarded when Gemini omits `normalized_merchant`.
- **Markdown Fence Stripping & Category Normalization**: `_strip_json_fences()` strips ` ```json ... ``` ` wrappers before `json.loads()`, and `validate_category()` normalizes case-insensitively against `ALLOWED_CATEGORIES` while rejecting any out-of-taxonomy label.
- **Transient Error Retries with Exponential Backoff + Jitter**: `_is_transient_error()` retries `429`, `503`, `504`, `RESOURCE_EXHAUSTED`, `UNAVAILABLE`, `DEADLINE_EXCEEDED`, and `TIMEOUT` with `(0.3 * 2^attempt) + random.uniform(0, 0.25)` backoff, and aborts immediately on non-transient `400`/`401`/`403`/`404` errors.
- **Per-User Rate Limiting & Normalized Cache Keys**: `_allow_request(user_id)` enforces per-user sliding-window caps alongside the global RPM limit; `_cache_key()` normalizes `description`, `raw_merchant`, `payment_method`, and `deterministic_type`.

### 1.2 CSV Import Performance Optimization (`backend/app/services/__init__.py`)
- **Two-Phase Deduplicated Batching**: `import_csv()` parses and deterministically classifies all rows first, deduplicates identical `(description, merchant, payment_method, classification_status)` keys among `Uncategorized` rows, and executes Gemini calls for only unique uncached ambiguous items using bounded concurrency (`ThreadPoolExecutor(max_workers=min(4, len(unique_ai_tasks)))`).
- **Ledger Integrity Preserved**: Row-order persistence, `reference_id` refund linkage, per-row error reporting, and deterministic fallback (`Uncategorized` + `review_required=True`) remain intact.

---

## 2. Live Gemini Latency Percentiles, Failures & Cache Metrics

Executed live benchmark (`8` requests: `5` distinct Indian bank narrations + `3` repeated narrations) against `gemini-3.5-flash-lite`:
- **Latencies (ms)**: `[6556.9, 874.2, 692.6, 740.7, 671.2, 0.0, 0.0, 0.0]`
- **P50 Latency**: **681.9 ms**
- **P95 Latency**: **874.2 ms** (warm) / **6,556.9 ms** (nearest-rank including cold start)
- **P99 Latency**: **874.2 ms** (warm) / **6,556.9 ms** (nearest-rank including cold start)
- **Success Rate**: **8 / 8 (100%)**, **429/503/504 Failures in Benchmark**: **0**, **Fallback Rate**: **0%**
  - *(Note: In earlier live probes, deprecated `gemini-2.5-flash` returned `404`, `gemini-3.8-flash` returned transient `503`/`504`, and the 30-item `gemini-3.5-flash-lite` run encountered `1` transient `429` recovered on retry.)*
- **Cache Hit Rate**: **3 / 8 (37.5%)** (`0.0 ms` on cache hits)
- **Token Usage & Cost**: `771` prompt tokens, `392` output tokens, `$0.000175` estimated USD.

---

## 3. Verification Results

- **PostgreSQL Live Integration (`finora_postgres_test`)**: **Passed** (`PG_STABILIZATION_PASSED`) — imported 250-row Chennai statement (`250` rows, `INR`), verified Overview (`861287.25` income, `423048.73` net expenses, `balance=None`), and verified `DELETE /api/v1/account/financial-data` (`250` transactions cleared, disposable test user removed).
- **Frontend Production Build (`npm run build`)**: **Passed** (`next build` + TypeScript typecheck with 0 errors).
- **Auth Isolation (`test_auth_isolation.py`, `test_auth_security_hardening.py`)**: **Passed**.
- **Complete SQLite Backend `pytest` (`backend/tests`)**: **145 passed, 4 skipped, 0 failed** in 89.08s (`149` collected).

---

## 4. Remaining Limitations

1. **Free-Tier 15 RPM Quota**: Google's free tier enforces 15 requests/minute on `gemini-3.5-flash-lite`; large statements with >15 unique uncached ambiguous merchants can still trigger transient 429s until upgraded to a paid tier.
2. **ML Models in Shadow Mode**: `transaction_classifier_v1`/`v2` remain in shadow telemetry mode due to synthetic-to-real-world domain gap.
3. **No Live FX Conversion**: Mixed-currency portfolios return `mixed_currency: True` (`None` totals) rather than converting currencies.
