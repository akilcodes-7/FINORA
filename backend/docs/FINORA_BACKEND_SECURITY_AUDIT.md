# FINORA — Backend Security Audit

**Date:** 2026-11-27  
**Scope:** Authentication, authorization, multi-user isolation, input/upload validation, secrets, CORS, logging, and ML artifact loading.

---

## 1. Security Controls Verified Working

- **Password Hashing (`backend/app/core/security.py`)**: Uses PBKDF2-HMAC-SHA256 with 100,000 iterations, 16-byte random OS salt (`os.urandom(16)`), and constant-time comparison (`hmac.compare_digest`).
- **SQL Injection Protection**: All SQLAlchemy queries use bound parameters (`select()`, `.where()`), and `list_transactions_v1` whitelists `sort` columns (`{"transaction_date", "amount", "merchant", "category", "created_at"}`) and `order` (`{"asc", "desc"}`).
- **CSV Upload Bounds (`backend/app/main.py`)**: `import_transactions_v1` enforces `.csv` extension check and bounded read (`settings.max_upload_bytes + 1`, default 5 MB -> `413 Payload Too Large`).
- **ML Artifact Loading (`backend/ml/inference/categorizer.py`)**: Validates path containment within `ML_ROOT` and verifies SHA-256 checksum against `registry.json` before `joblib.load()` for V1.
- **ARIA External Consent & PII Guard (`backend/app/ai/orchestrator.py`)**: Enforces `external_data_consent=True`, principal scoping, tool allow-list, and strips prompts/financial data from error logs.
- **Shadow Mode PII Minimization (`backend/app/services/shadow_classifier.py`)**: V2 `ShadowPredictionLog` entries store `""` for `description` when `transaction_id` is linked, avoiding duplicate narration storage.

---

## 2. Confirmed Vulnerabilities & Fixes Implemented

### [HIGH] Authentication Bypass via Invalid Bearer Token Fallback — **FIXED**
- **Location:** `backend/app/core/dependencies.py` (`get_optional_current_user`)
- **Finding:** Previously, if a client sent an **invalid, malformed, or expired** `Authorization: Bearer <token>` header, `get_optional_current_user` caught the invalid token and silently fell back to returning User 1 (the primary seed user).
- **Fix Applied:** `get_optional_current_user` now raises `401 Unauthorized` whenever a Bearer token is provided and is invalid, expired, or maps to an inactive/non-existent user. Fallback to the primary seed user now occurs **only** when no `Authorization` header is sent (preserving unauthenticated local dev compatibility).
- **Regression Test:** `test_invalid_bearer_token_rejected_not_fallback_to_user1` in `backend/tests/test_hardening_regressions.py`.

### [MEDIUM] Cross-User Transaction Deduplication Collision — **FIXED**
- **Location:** `backend/app/services/__init__.py` (`dedupe_key`, `import_csv`) & `backend/app/main.py` (`create_transaction_v1`, `update_transaction_v1`)
- **Finding:** `dedupe_key()` omitted `user_id`, while `Transaction.dedupe_key` has a global `UniqueConstraint`. User B importing or creating an identical transaction to User A collided on `dedupe_key` and was blocked (`409` or skipped as duplicate).
- **Fix Applied:** Added `user_id` into `dedupe_key()` and passed `user_id` from `import_csv`, `create_transaction_v1`, and `update_transaction_v1`.
- **Regression Test:** `test_cross_user_csv_import_dedupe_isolation` in `backend/tests/test_hardening_regressions.py`.

---

## 3. Remaining Security Risks (Documented for Next Hardening Phase)

| Severity | Finding | Location | Recommendation |
| :--- | :--- | :--- | :--- |
| **CRITICAL (Prod)** | Unauthenticated fallback on financial endpoints | `backend/app/core/dependencies.py` (`get_optional_current_user`) | Almost all `/api/*` and `/api/v1/*` routes use `get_optional_current_user` instead of `get_current_user`. In production, unauthenticated requests access User 1's data. Gate fallback behind an explicit `ALLOW_DEV_USER_FALLBACK=false` setting or migrate routes to `get_current_user`. |
| **HIGH** | Hardcoded default JWT secret & seed password | `backend/app/core/config.py`, `backend/app/core/init_db.py` | Default `secret_key` is committed in `config.py`. Require `SECRET_KEY` from environment in non-dev mode and disable default seed password in production. |
| **MEDIUM** | Unscoped `user_id.is_(None)` query clauses | `backend/app/main.py`, `financial_core.py`, `services/__init__.py` | Queries use `(Model.user_id == user_id) | (Model.user_id.is_(None))`. Any orphaned `user_id=None` row would be visible to all users. Remove `is_(None)` fallback for authenticated users. |
| **MEDIUM** | Missing `user_id` ownership check on `Account.id` PK & `update_transaction_v1` | `backend/app/models.py`, `backend/app/main.py` | `Account.id` is globally unique (`String(64)` PK) rather than composite or UUID, allowing account ID enumeration (`409` vs `201`). Also `api_simulate` and `/api/transactions` accept untyped `dict` payloads bypassing Pydantic validation. |
| **LOW** | No rate limiting on `/api/v1/auth/login` or `/register` | `backend/app/main.py` | Add rate limiting to prevent credential stuffing. |
| **LOW** | V2 model artifact lacks SHA-256 check in `get_shadow_model_v2()` | `backend/app/services/shadow_classifier.py` | Verify SHA-256 against `model_metadata.json` before `joblib.load()`. |
