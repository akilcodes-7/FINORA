# API Reference

Verified against `backend/app/main.py`.  
Base URL: `http://127.0.0.1:8000` | Interactive OpenAPI: `/docs` (Swagger UI) and `/redoc`.

- **Authentication:** `/api/v1/*` endpoints (except `/api/v1/auth/register` and `/api/v1/auth/login`) require either an `Authorization: Bearer <jwt>` header or the `finora_session` HttpOnly cookie.
- **Error Envelope:** Errors return `{ "detail": { "code": "...", "message": "..." } }`.

---

## Authentication (`/api/v1/auth/*`)

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register` | Public | Register a new user account |
| `POST` | `/api/v1/auth/login` | Public | Authenticate and issue JWT + `finora_session` cookie |
| `POST` | `/api/v1/auth/logout` | Cookie/Bearer | Clear session cookie |
| `GET` | `/api/v1/auth/me` | Required | Return current authenticated user |

## Accounts & Transactions (`/api/v1/accounts`, `/api/v1/transactions`)

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `GET`, `POST` | `/api/v1/accounts` | Required | List user accounts / create account |
| `GET`, `DELETE` | `/api/v1/accounts/{account_id}` | Required | Get or delete user account |
| `GET`, `POST` | `/api/v1/transactions` | Required | List/filter transactions or create transaction |
| `POST` | `/api/v1/transactions/import` | Required | Multipart CSV statement import (`file`) |
| `GET` | `/api/v1/transactions/summary` | Required | Aggregated transaction counts and totals |
| `GET` | `/api/v1/transactions/merchants` | Required | Merchant intelligence breakdown |
| `GET` | `/api/v1/transactions/merchants/{merchant_name}` | Required | Single merchant detail |
| `GET` | `/api/v1/transactions/payment-rails` | Required | Payment rail distribution (UPI, card, etc.) |
| `GET` | `/api/v1/transactions/review-queue` | Required | Transactions flagged `needs_review` |
| `POST` | `/api/v1/transactions/{transaction_id}/correct` | Required | Correct category/merchant & save rule |
| `POST` | `/api/v1/transactions/bulk-correct` | Required | Bulk correct multiple transactions |
| `GET` | `/api/v1/transactions/{transaction_id}/intelligence` | Required | Categorization & shadow ML explanation |
| `GET`, `PUT`, `DELETE` | `/api/v1/transactions/{transaction_id}` | Required | Retrieve, update, or delete transaction |

## Analytics, Budgets, Goals & Intelligence (`/api/v1/*`)

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/analytics/overview` | Required | Period overview totals |
| `GET` | `/api/v1/analytics/overview/intelligence` | Required | Phase 3 enriched overview intelligence |
| `GET` | `/api/v1/analytics/spending-by-category` | Required | Category spending breakdown |
| `GET` | `/api/v1/analytics/cash-flow` | Required | Day/week/month cash flow series |
| `GET` | `/api/v1/analytics/cash-flow/intelligence` | Required | Enriched cash flow intelligence & highlights |
| `GET` | `/api/v1/analytics/safe-to-spend` | Required | Safe-to-spend summary |
| `GET` | `/api/v1/analytics/safe-to-spend/intelligence` | Required | Phase 4 Safe-to-Spend intelligence |
| `GET` | `/api/v1/analytics/financial-health` | Required | Deterministic 4-pillar health score & grade |
| `GET`, `POST` | `/api/v1/budgets` | Required | List or create budgets |
| `GET` | `/api/v1/budgets/intelligence` | Required | Velocity, projections, and overspend warnings |
| `POST` | `/api/v1/budgets/simulate` | Required | Simulate budget adjustments |
| `PUT`, `DELETE` | `/api/v1/budgets/{budget_id}` | Required | Update or delete budget |
| `GET`, `POST` | `/api/v1/goals` | Required | List or create savings goals |
| `PUT`, `DELETE` | `/api/v1/goals/{goal_id}` | Required | Update or delete goal |
| `POST` | `/api/v1/goals/{goal_id}/contributions` | Required | Record goal contribution |
| `POST` | `/api/v1/simulator/savings` | Required | Deterministic savings simulator |
| `GET` | `/api/v1/insights` | Required | Ranked insights |
| `GET` | `/api/v1/insights/anomalies` | Required | Anomaly candidates |
| `GET` | `/api/v1/insights/subscriptions` | Required | Recurring subscription candidates |
| `GET` | `/api/v1/intelligence/behavior` | Required | Spending behavior features |
| `GET` | `/api/v1/intelligence/data-quality` | Required | Completeness & data quality checks |
| `GET` | `/api/v1/intelligence/forecast` | Required | Month-end expense forecast |
| `GET` | `/api/v1/recurring/intelligence` | Required | Verified recurring commitments |
| `POST` | `/api/v1/aria/ask`, `/api/v1/aria/chat` | Required | Grounded ARIA/ORION assistant |
| `GET` | `/api/v1/ml/shadow-metrics` | Required | Shadow ML evaluation telemetry |
| `GET` | `/api/v1/intelligence/health`, `/api/v1/ai/health` | Required | Orchestrator & AI provider health |
| `DELETE` | `/api/v1/account/financial-data` | Required | Clear user financial records (audited) |

## Health & Compatibility Routes (`/api/*`)

`GET /api/health` checks database connectivity (`SELECT 1`). Legacy compatibility routes under `/api/accounts`, `/api/transactions`, `/api/categories`, `/api/goals`, `/api/subscriptions`, `/api/financial-health`, `/api/cash-flow`, `/api/simulate`, and `/api/chat` are also mounted in `backend/app/main.py`.
