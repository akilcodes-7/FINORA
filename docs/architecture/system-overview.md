# System Overview & Request Flow

FINORA separates deterministic financial accounting from probabilistic ML/AI layers so balances, cash flow, budgets, and health scores never depend on LLM outputs.

---

## High-Level Architecture

```mermaid
flowchart LR
    Browser["Next.js 16 Frontend\n(React 19, Recharts, Tailwind v4)"] -->|JSON + JWT Cookie/Bearer| FastAPI["FastAPI Application\n(backend/app/main.py)"]
    FastAPI --> Auth["Auth Dependencies\n(Bearer JWT + HttpOnly Cookie)"]
    FastAPI --> Orchestrator["Shared Intelligence Orchestrator\n(backend/app/services/intelligence_orchestrator.py)"]
    Orchestrator --> Core["Deterministic Financial Core\n(Decimal(14,2), ROUND_HALF_UP)"]
    Orchestrator --> Pipeline["Transaction Intelligence Pipeline\n(Normalize -> Rules -> Dedupe -> Refund/Transfer)"]
    Pipeline -.->|Non-authoritative shadow log| Shadow["ML Shadow Classifier\n(v1 / v2 .joblib)"]
    Orchestrator -.->|Optional, timeout & fallback| AI["Gemini / Grok Provider\n(backend/app/services/ai_provider.py)"]
    Core --> DB["SQLAlchemy 2 + Alembic\n(SQLite / PostgreSQL)"]
```

---

## 1. Frontend-to-Backend Request Flow

- `frontend/src/lib/api.ts` sends authenticated JSON requests with `credentials: "include"` (and Bearer token when present) to `NEXT_PUBLIC_API_URL`.
- `frontend/src/components/auth/AuthGuard.tsx` gates the workspace views (`/`), redirecting unauthenticated sessions to `/login` or `/register`.
- `frontend/src/components/layout/AppShell.tsx` coordinates navigation across Overview, Analytics, Transactions, Review Center, Budgets, Safe-to-Spend, Goals, Simulator, Insights, ORION/ARIA, and Settings.

## 2. FastAPI Application & Error Handling (`backend/app/main.py`)

- **Startup Lifespan (`lifespan`):** Calls `settings.validate_security_settings()` (blocking startup if `staging`/`production` lacks a 32+ char `SECRET_KEY` or enables `DEV_AUTH_BYPASS_ENABLED`) and initializes/migrates the database via `init_database()`.
- **Unified Error Envelope:** Custom `HTTPException` and `RequestValidationError` handlers return structured JSON `{ "detail": { "code": "...", "message": "..." } }`.

## 3. Authentication & User Isolation (`backend/app/core/dependencies.py`)

- `get_current_user` extracts JWT credentials from either the `Authorization: Bearer <token>` header or the `finora_session` HttpOnly cookie.
- All `/api/v1/*` financial endpoints scope queries by `user.id` so users cannot access or mutate another user's accounts, transactions, budgets, or goals.
- When `DEV_AUTH_BYPASS_ENABLED=true` in local development (`ENVIRONMENT=development|dev|local`) and no credentials are supplied, it resolves to the first active local user; this bypass is strictly rejected in `staging`/`production`.
