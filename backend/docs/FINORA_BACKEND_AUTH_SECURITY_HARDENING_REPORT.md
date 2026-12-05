# FINORA — Backend Authentication, Authorization & Multi-Tenant Security Hardening Report

**Date:** 2026-11-27  
**Final Verdict:** `AUTHENTICATION HARDENED WITH PRODUCTION CONFIGURATION REQUIREMENTS VERIFIED`

---

## 1. Original Security Weaknesses Identified

1. **Implicit Default User 1 Fallback (`dependencies.py`):** All financial, transaction, account, budget, goal, analytics, insights, ARIA, and ML shadow endpoints used `get_optional_current_user`, which silently fell back to User 1 (`select(User).order_by(User.id.asc())`) whenever no `Authorization` header was supplied.
2. **Unprotected Simulator Endpoints (`main.py`):** `POST /api/simulate` and `POST /api/v1/simulator/savings` had no authentication dependency at all.
3. **Hardcoded Production-Looking Default Secret (`config.py`):** `Settings.secret_key` defaulted to a committed string literal (`"finora_production_grade_secret_key_2026_deterministic_ai"`), allowing anyone with repository access to forge JWTs if `SECRET_KEY` was omitted from `.env`.
4. **Cross-Tenant `user_id IS NULL` & Ownership Gaps (`main.py`, `financial_core.py`, `services/__init__.py`):**
   - Queries included `| (Model.user_id.is_(None))`, exposing any unowned row to every authenticated user.
   - Single-resource ownership checks used `if current_user and obj.user_id and obj.user_id != current_user.id:`, allowing access/mutation of `user_id=None` records.
   - `pipeline.ingest_transaction()` did not verify `acc.user_id == user_id` before debiting/crediting `Account.balance`.
   - `GET /api/v1/ml/shadow-metrics` (`compute_metrics` and `compute_db_metrics`) returned global metrics across all users without `user_id` filtering.

---

## 2. Route Authentication Inventory

| Route Group | Auth Before | Auth After | Notes |
| :--- | :--- | :--- | :--- |
| `GET /api/health` | Public | Public | Intentional public health check |
| `POST /api/v1/auth/register`, `POST /api/v1/auth/login` | Public | Public | Public auth endpoints |
| `GET /api/v1/auth/me` | `get_current_user` | `get_current_user` | Strict JWT required |
| `/api/accounts`, `/api/transactions`, `/api/categories`, `/api/goals`, `/api/subscriptions`, `/api/financial-health`, `/api/cash-flow`, `/api/chat` | `get_optional_current_user` (User 1 fallback) | `get_current_user` (HTTP 401 if unauthenticated) | Frontend compatibility preserved via `Bearer` token |
| `POST /api/simulate`, `POST /api/v1/simulator/savings` | None | `get_current_user` (HTTP 401 if unauthenticated) | Protected |
| `/api/v1/accounts*`, `/api/v1/transactions*`, `/api/v1/analytics/*`, `/api/v1/budgets*`, `/api/v1/goals*`, `/api/v1/insights*`, `/api/v1/intelligence/*`, `/api/v1/aria/*` | `get_optional_current_user` (User 1 fallback) | `get_current_user` (HTTP 401 if unauthenticated) | Strict JWT + `user_id` ownership |
| `GET /api/v1/ml/shadow-metrics` | `get_optional_current_user` (unscoped) | `get_current_user` + `user_id=current_user.id` | Scoped per user in memory & DB |

---

## 3. Authentication Flow (Before vs After)

- **Before:** `Request (no token)` → `get_optional_current_user` → `User 1` → `Query (user_id == 1 OR user_id IS NULL)` → `200 OK (User 1 data leaked)`
- **After (Default):** `Request (no token | bad/expired/malformed/inactive token)` → `get_current_user` → `HTTP 401 Unauthorized`
- **After (Authenticated):** `Request (Authorization: Bearer <valid_jwt>)` → `get_current_user` → `User N` → `Query (user_id == N)` → `200 OK`

---

## 4. Development-Mode Configuration

Added explicit settings in `backend/app/core/config.py`:
- `environment: str = "development"` (`development`, `local`, `test`, `staging`, `production`)
- `dev_auth_bypass_enabled: bool = False` (**disabled by default**)

**Enforcement Rules:**
1. Bypass is **only** permitted when `dev_auth_bypass_enabled=True` AND `environment` is explicitly local (`development`/`dev`/`local`) AND no `Authorization` header is sent.
2. Even when bypass is enabled, an explicit invalid/expired/malformed `Authorization` header **still returns HTTP 401**.
3. Attempting `dev_auth_bypass_enabled=True` when `environment` is `production` or `staging` raises `RuntimeError` during `lifespan()` startup (`settings.validate_security_settings()`).

---

## 5. Secret-Management Changes

- Removed the hardcoded default secret from `backend/app/core/config.py` (`secret_key: str = ""`).
- `Settings.validate_security_settings()` fails application startup in `production`/`staging` if `SECRET_KEY` is empty, `< 32` characters, or contains placeholder text (`replace_with`, `changeme`).
- `backend/app/core/security.py:_get_jwt_secret()` generates an ephemeral per-process random secret (`secrets.token_urlsafe(32)`) only in local dev/test when `SECRET_KEY` is unset, and raises `RuntimeError` in production/staging if unset.
- Updated `backend/.env.example` with `ENVIRONMENT=development`, `DEV_AUTH_BYPASS_ENABLED=false`, and `SECRET_KEY=replace_with_a_32_plus_char_random_secret_key` (no `.env` files were overwritten).

---

## 6. User-Isolation Changes

- Removed all `| (Model.user_id.is_(None))` query clauses from `backend/app/main.py`, `backend/app/services/financial_core.py`, and `backend/app/services/__init__.py`.
- Tightened single-record ownership checks in `backend/app/main.py` to `if obj.user_id != current_user.id: raise HTTPException(403, ...)`.
- Added target account ownership check in `backend/app/services/pipeline.py:ingest_transaction()` (`if user_id is not None and acc.user_id != user_id: raise PermissionError(...)`), mapped to HTTP `403 Forbidden` in `main.py`.
- Added `user_id` filtering to `ShadowMetricsStore` (`compute_metrics`, `compute_v2_metrics`, `compute_comparison_metrics`, `compute_db_metrics`) in `backend/app/services/shadow_metrics.py` and propagated `user_id` from `shadow_classifier.py`.

---

## 7. Frontend Compatibility

Inspected `frontend/src/lib/api.ts`:
- Added `getAuthHeaders()` reading `localStorage.getItem("finora_access_token")` and attaching `Authorization: Bearer <token>` on all `/api/*` requests.
- Added `handleAuthStatus(res)` clearing stale tokens on `401`.
- Added `finoraApi.login(email, password)` and `finoraApi.logout()` helpers targeting `/api/v1/auth/login`.
- Preserved all existing response schemas, `/api/*` paths, and component contracts without UI redesign.

---

## 8. Tests & Verification Results

- **Baseline Test Count (before auth hardening):** `107 passed, 0 failed, 0 skipped, 1 warning`
- **Final Test Count (after auth hardening):** `113 passed, 0 failed, 0 skipped, 1 warning` (Starlette `httpx` deprecation warning) in `39.49s` (`pytest backend/tests`)
- **Regression Coverage (`backend/tests/test_auth_security_hardening.py`):**
  - Missing `Authorization` header across 26 GET and 6 POST `/api/*` and `/api/v1/*` endpoints (`401`).
  - Invalid, expired, malformed (`no sub`, `non-int sub`), and inactive-user tokens (`401`).
  - Valid authenticated user access on both `/api/*` and `/api/v1/*` (`200`).
  - Cross-user isolation: User A reading, updating, correcting, deleting User B's transaction (`403`), accessing/modifying User B's budget (`403`), ingesting into User B's `account_id` (`403`), and viewing User B's shadow metrics (`total_predictions == 0`).
  - Explicit local `dev_auth_bypass_enabled=True` behavior and startup failure on production bypass or missing/weak production `SECRET_KEY`.

---

## 9. Remaining Security Risks

1. **Frontend Login UI Not Yet Built:** `frontend/src/lib/api.ts` now supports Bearer tokens and `/api/v1/auth/login`, but the Next.js UI does not yet include a dedicated login modal/page; local unauthenticated dev requires explicitly setting `ENVIRONMENT=development` and `DEV_AUTH_BYPASS_ENABLED=true`.
2. **No Rate Limiting on Auth Endpoints:** `/api/v1/auth/login` and `/api/v1/auth/register` do not yet enforce brute-force rate limiting.
3. **Global `Account.id` Primary Key:** `Account.id` is a global `String(64)` PK (`409` on collision across users).
4. **V2 Artifact Checksum Verification:** `get_shadow_model_v2()` loads `model.joblib` without verifying SHA-256 against `model_metadata.json`.

---

## 10. Exact Files Modified / Added

- `backend/app/core/config.py`
- `backend/app/core/security.py`
- `backend/app/core/dependencies.py`
- `backend/app/main.py`
- `backend/app/services/financial_core.py`
- `backend/app/services/__init__.py`
- `backend/app/services/pipeline.py`
- `backend/app/services/shadow_classifier.py`
- `backend/app/services/shadow_metrics.py`
- `backend/.env.example`
- `frontend/src/lib/api.ts`
- `backend/tests/test_unified_api.py`
- `backend/tests/test_shadow_mode.py`
- `backend/tests/test_shadow_mode_v2.py`
- `backend/tests/test_auth_security_hardening.py` (new)
- `backend/docs/FINORA_BACKEND_AUTH_SECURITY_HARDENING_REPORT.md` (new)

---

## 11. Recommended Next Task

**Add Login UI Flow & Rate Limiting + Remove Hardcoded Zero-State Financial Fallbacks:**
1. Wire a minimal login flow in the frontend to `finoraApi.login()` so users authenticate cleanly without `DEV_AUTH_BYPASS_ENABLED`.
2. Add rate limiting on `/api/v1/auth/login` and `/api/v1/auth/register`.
3. Remove hardcoded demo fallbacks in `financial_core.py` and reconcile `Account.balance` on transaction update/delete.
