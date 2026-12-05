# FINORA — Backend Architecture Audit

**Date:** 2026-11-27  
**Scope:** Complete backend (`backend/main.py`, `backend/app/*`, `backend/ml/*`, `backend/migrations/*`, `backend/data/*`, `backend/models/*`, `backend/tests/*`) and frontend API integration (`frontend/src/lib/api.ts`).

---

## 1. Executive Architecture Overview

FINORA is a FastAPI + SQLAlchemy (SQLite-backed) Financial Intelligence Platform combining:
- **Authoritative Deterministic Financial Core** (`backend/app/services/financial_core.py`, `backend/app/services/__init__.py`)
- **Transaction Ingestion & Merchant Intelligence Pipeline** (`backend/app/services/pipeline.py`, `backend/app/intelligence/*`)
- **Dual-Model ML Shadow Monitoring** (`backend/app/services/shadow_classifier.py`, `backend/app/services/shadow_metrics.py`, `backend/ml/*`)
- **Deterministic ARIA Financial Assistant** (`backend/app/services/aria_copilot.py`, `backend/app/ai/orchestrator.py`)
- **Dual API Surface** (`backend/app/main.py`): Legacy frontend compatibility routes (`/api/*`) and versioned REST routes (`/api/v1/*`).

### Actual Runtime Execution Flow

```
Frontend (frontend/src/lib/api.ts -> http://127.0.0.1:8000/api)
  └──► backend/main.py (re-exports backend/app/main.py:app)
        ├──► Auth & Dependencies (backend/app/core/dependencies.py, security.py)
        ├──► Transactions & CSV Import
        │     ├── POST /api/transactions -> pipeline.ingest_transaction()
        │     ├── POST /api/v1/transactions -> dedupe_key() + pipeline.ingest_transaction()
        │     └── POST /api/v1/transactions/import -> services.import_csv()
        │           └──► Categorization (authoritative) + shadow_classifier.record_shadow_prediction() (V1 + V2, non-blocking)
        ├──► Financial Analytics & Core
        │     ├── /api/cash-flow, /api/financial-health, /api/v1/analytics/safe-to-spend -> financial_core.py
        │     ├── /api/categories, /api/v1/analytics/overview, /api/v1/analytics/spending-by-category -> services/__init__.py
        │     └── /api/v1/budgets, /api/v1/goals -> main.py inline queries + schemas.py
        ├──► Intelligence & Insights
        │     └── /api/v1/insights/*, /api/v1/intelligence/* -> app/intelligence/*.py
        ├──► ARIA Copilot
        │     └── /api/chat, /api/v1/aria/* -> services/aria_copilot.py (DeterministicAriaAssistant)
        └──► ML Shadow Observability
              └── GET /api/v1/ml/shadow-metrics -> services/shadow_metrics.py (in-memory deque & ShadowPredictionLog DB)
```

---

## 2. Complete Project Inventory & Classification

### A. Essential Production Backend Code
| File Path | Responsibility | Actively Used | Dependents | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `backend/main.py` | Unified FastAPI entry point | Yes | Uvicorn / Docker | Re-exports `app` from `backend/app/main.py` and legacy schemas from `backend/models/schemas.py` |
| `backend/app/main.py` | FastAPI app, lifespan, middleware, all `/api/*` & `/api/v1/*` routes | Yes | `backend/main.py`, all API tests | Monolithic router file (1,022 lines) with inline DB queries for budgets/goals/insights |
| `backend/app/models.py` | SQLAlchemy 2.0 ORM models (`User`, `Account`, `Transaction`, `Budget`, `Goal`, `GoalContribution`, `UserCorrection`, `ImportBatch`, `ShadowPredictionLog`) | Yes | `main.py`, `services/*`, `init_db.py` | Global `Account.id` PK and `uq_transaction_dedupe` |
| `backend/app/schemas.py` | Pydantic v2 request/response schemas | Yes | `main.py` | Clean validation; `/api/*` compat routes bypass schemas and accept raw `dict` |
| `backend/app/core/config.py` | `Settings` via `pydantic-settings` | Yes | `database.py`, `security.py`, `shadow_*` | Defaults `secret_key` to a hardcoded literal if `.env` omitted |
| `backend/app/core/database.py` | SQLAlchemy engine, `SessionLocal`, `Base`, `get_db` | Yes | All DB-backed modules | SQLite `check_same_thread=False` |
| `backend/app/core/security.py` | PBKDF2-HMAC-SHA256 hashing, JWT encode/decode | Yes | `main.py`, `dependencies.py` | Also supports bcrypt verification fallback |
| `backend/app/core/dependencies.py` | `get_current_user`, `get_optional_current_user` | Yes | `main.py` | Hardened to reject invalid tokens with 401 |
| `backend/app/core/init_db.py` | `migrate_missing_columns`, `init_database` seeding | Yes | `main.py` lifespan, tests | Runs `PRAGMA table_info` + `ALTER TABLE` on startup |
| `backend/app/services/__init__.py` | `import_csv`, `analytics`, `category_spend`, `dedupe_key`, `parse_date`, `parse_amount` | Yes | `main.py`, `aria_copilot.py`, tests | Duplicates parts of `pipeline.py` (`dedupe_key`, `categorize`) |
| `backend/app/services/pipeline.py` | `ingest_transaction`, `resolve_merchant_and_category`, `record_user_correction`, `compute_dedupe_key` | Yes | `main.py`, `init_db.py`, tests | Authoritative transaction ingestion & multi-tier categorization |
| `backend/app/services/financial_core.py` | Cash flow, safe-to-spend, health score, savings simulation | Yes | `main.py`, `aria_copilot.py`, tests | Contains hardcoded fallback constants for empty accounts |
| `backend/app/services/services_common.py` | `money()` Decimal quantization helper | Yes | `pipeline.py`, `financial_core.py` | Duplicated by `money()` in `services/__init__.py` |
| `backend/app/services/shadow_classifier.py` | V1 & V2 singleton model loaders, `run_shadow_prediction`, `run_shadow_prediction_v2`, `record_shadow_prediction` | Yes | `pipeline.py`, `services/__init__.py`, tests | Non-blocking parallel shadow inference |
| `backend/app/services/shadow_metrics.py` | `ShadowMetricsStore` (rolling deque + DB metrics + user-correction comparison) | Yes | `main.py`, `shadow_classifier.py`, tests | Exposes V1, V2, and V1-vs-V2 comparison |
| `backend/app/services/aria_copilot.py` | `DeterministicAriaAssistant` | Yes | `main.py` | Keyword-routed deterministic assistant |
| `backend/app/ai/*` (`orchestrator.py`, `contracts.py`, `config.py`, `prompts.py`) | Tool registry, sliding-window limiter, external AI provider router | Library / Ready | Unit-tested / future LLM integration | Not yet wired to `/api/v1/aria/*` |
| `backend/app/intelligence/*` | `anomalies.py`, `behavior.py`, `budgeting.py`, `data_quality.py`, `forecasting.py`, `health.py`, `insights.py`, `merchants.py`, `merchant_normalizer.py`, `merchant_registry.py`, `query.py`, `recurring.py`, `savings.py`, `data/merchant_registry_v1.json` | Yes | `main.py`, `pipeline.py`, `aria_copilot.py`, `ml/features/v2_feature_extractor.py` | Core Merchant Intelligence V1 & analytics helpers |
| `backend/models/schemas.py` | Legacy Pydantic schemas | Yes (compat) | `backend/main.py` (re-exported) | Retained for backward compatibility with `backend/main.py` |
| `backend/data/seed_data.py` | Seed accounts, goals, transactions | Yes | `backend/app/core/init_db.py` | Actively imported on startup |

### B. Essential Configuration & Migrations
- `backend/requirements.txt`, `backend/.env.example`, `backend/alembic.ini`, `backend/Dockerfile`, `backend/docker-compose.yml`
- `backend/migrations/env.py`, `backend/migrations/script.py.mako`, `backend/migrations/versions/0001_initial.py`

### C. Tests & Development Utilities
- 16 test modules under `backend/tests/` totaling **107 tests** (all passing).

### D. ML Research, Models & Evaluation Artifacts (Preserved)
- `backend/ml/models/transaction_classifier_v1/`, `backend/ml/models/transaction_classifier_v2/`, `backend/ml/models/registry.json`
- `backend/ml/features/v2_feature_extractor.py`, `feature_schema.py`
- `backend/ml/inference/categorizer.py`, `backend/ml/taxonomy/taxonomy_v1.json`
- `backend/ml/training/*`, `backend/ml/datasets/*`, `backend/ml/evaluation/*`, `backend/ml/reports/*`

### E. Obsolete or Duplicated Files (Safely Removed)
- `backend/services/ai_copilot.py` & `backend/services/calculations.py` (replaced by `backend/app/services/aria_copilot.py` and `financial_core.py`; zero active imports).
- Stray root pytest cache artifacts `v/` and `CACHEDIR.TAG`.

---

## 3. Architectural Inconsistencies Identified

1. **Monolithic Router (`backend/app/main.py`)**: All `/api/*` and `/api/v1/*` routes, budget/goal aggregations, and anomaly queries live in a single 1,020-line file instead of modular FastAPI `APIRouter`s (`routers/auth.py`, `routers/transactions.py`, etc.).
2. **Duplicate Categorization & Ingestion Paths**: `import_csv()` in `services/__init__.py` uses a 10-rule `categorize()` function instead of `pipeline.resolve_merchant_and_category()`, resulting in different categories for CSV imports vs `POST /api/v1/transactions`.
3. **Dual API Surface (`/api/*` vs `/api/v1/*`)**: `frontend/src/lib/api.ts` calls `/api/*` (unauthenticated, raw `dict` payloads, silent mock fallbacks), while `/api/v1/*` uses Pydantic schemas and supports JWT auth.
4. **Dual Migration Mechanism**: Alembic (`0001_initial.py`) only defines 4 tables from the initial schema, while `init_db.py` performs ad-hoc `PRAGMA table_info` + `ALTER TABLE` migrations on startup.
