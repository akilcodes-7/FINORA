# FINORA Frontend API Integration & Developer Guide
**Version**: 1.0.0 (Unified & Production-Ready)  
**Base URL**: `http://127.0.0.1:8000`  
**Protocol**: HTTP/1.1 REST + JSON

---

## 1. Overview & Dual-Mode Compatibility

The FINORA backend serves two synchronized endpoint spaces from a single persistent SQLite database (`finora.db`):

1. **Compatibility Layer (`/api/*`)**:
   Designed for zero-configuration, zero-downtime consumption by the Next.js frontend (`frontend/src/lib/api.ts`). Monetary values are formatted as standard JSON numbers, with automatic fallback to the primary user session if no Bearer token is provided.
2. **Versioned REST API (`/api/v1/*`)**:
   Full multi-user, strictly typed financial API for authenticated clients, automated pipelines, CSV ingestion, user-specific rules, and mobile/external applications. All monetary values are formatted with exact `Decimal(14, 2)` precision.

---

## 2. Authentication & User Isolation

### 2.1 Register User
- **Endpoint**: `POST /api/v1/auth/register`
- **Request Body**:
```json
{
  "email": "alexander@finora.internal",
  "password": "strong_secure_password_123",
  "full_name": "Alexander Sterling"
}
```
- **Response** (`201 Created`):
```json
{
  "id": 1,
  "email": "alexander@finora.internal",
  "full_name": "Alexander Sterling",
  "is_active": true,
  "created_at": "2026-11-22T14:04:11.293520Z"
}
```

### 2.2 Login & Token Retrieval
- **Endpoint**: `POST /api/v1/auth/login`
- **Request Body**:
```json
{
  "email": "alexander@finora.internal",
  "password": "strong_secure_password_123"
}
```
- **Response** (`200 OK`):
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### 2.3 Using Authenticated Endpoints
Attach the access token in the standard HTTP header:
```http
Authorization: Bearer <access_token>
```
*Note: In local development, if no `Authorization` header is passed, the backend automatically defaults to the primary seeded user (`user_id=1`), ensuring the Next.js web application works immediately without requiring mandatory sign-in.*

---

## 3. Core Frontend Endpoints (`/api/*`)

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/health` | `GET` | System status, service health, and database connection. |
| `/api/accounts` | `GET` | List accounts (checking, HYSA, investments, credit cards) with balances. |
| `/api/transactions` | `GET` | List transactions with filters (`category`, `account_id`, `is_recurring`, `search`). |
| `/api/transactions` | `POST` | Ingest a new transaction; updates account balance atomically. |
| `/api/categories` | `GET` | Category spending breakdown, historical variance, and budget limits. |
| `/api/goals` | `GET` | List all savings and wealth accumulation goals. |
| `/api/goals` | `POST` | Create a new savings goal with target date and monthly contribution. |
| `/api/subscriptions` | `GET` | Detected recurring bills, memberships, and SaaS subscriptions. |
| `/api/financial-health` | `GET` | Deterministic Financial Health Score (0-100), Grade (A+ to D), breakdowns. |
| `/api/cash-flow` | `GET` | 30-day net cash flow, savings rate %, daily burn rate, and liquid runway. |
| `/api/simulate` | `POST` | Deterministic savings simulation with compounding and inflation. |
| `/api/chat` | `POST` | Deterministic ARIA AI copilot response with grounded financial metrics. |

---

## 4. Versioned API Reference (`/api/v1/*`)

### 4.1 Accounts (`/api/v1/accounts`)
- `GET /api/v1/accounts`: Returns user-scoped accounts.
- `POST /api/v1/accounts`: Creates a new financial account.
- `GET /api/v1/accounts/{id}`: Returns account details (strictly scoped to owner).
- `DELETE /api/v1/accounts/{id}`: Deletes an account (returns `204 No Content`).

### 4.2 Transactions (`/api/v1/transactions`)
- `GET /api/v1/transactions`:
  - Query parameters: `page`, `page_size`, `search`, `start_date`, `end_date`, `category`, `merchant`, `transaction_type` (`income` | `expense`), `sort` (`transaction_date` | `amount` | `created_at`), `order` (`desc` | `asc`).
- `POST /api/v1/transactions`:
  - Processes through transaction intelligence pipeline (normalization, canonical merchant resolution, transfer detection, duplicate prevention via SHA-256 dedupe key).
- `POST /api/v1/transactions/import`:
  - Accepts multipart/form-data CSV file. Automatically parses Indian numbering (`₹1,23,456.78`), negative parentheses (`(1,200.00)`), and ISO/British dates.
- `GET /api/v1/transactions/review-queue`:
  - Returns transactions flagged with `review_required=True` (low-confidence classifications).
- `POST /api/v1/transactions/{id}/correct`:
  - Body: `{"clean_merchant": "Whole Foods", "category": "Groceries", "apply_to_historical": true}`.
  - Saves the user correction rule and optionally updates all historical matching records.

### 4.3 Analytics & Intelligence
- `GET /api/v1/analytics/overview`: Summary of income, expenses, and savings rate.
- `GET /api/v1/analytics/safe-to-spend`: Real-time daily and monthly safe discretionary limit.
- `GET /api/v1/analytics/financial-health`: Institutional-grade deterministic scoring.
- `GET /api/v1/insights/anomalies`: Spike anomalies and category overrun flags.
- `GET /api/v1/insights/subscriptions`: Detected recurring subscriptions with cadence.
- `GET /api/v1/intelligence/behavior`: Discretionary vs nondiscretionary ratio and velocity.
- `GET /api/v1/intelligence/forecast`: Month-end spend projection with historical bounds.
- `GET /api/v1/intelligence/data-quality`: Checks for gaps, missing months, and currency tags.

### 4.4 ARIA AI Copilot
- `POST /api/v1/aria/ask` & `POST /api/chat`:
```json
{
  "message": "What is my safe to spend today?"
}
```
**Response Contract**:
```json
{
  "response": "Your current Safe-to-Spend limit is **$134.20/day** ($1,207.80 for the remaining 9 days of this cycle). This accounts for $2,568.00 in upcoming commitments and $4,050.00 in planned goal funding.",
  "grounded_metrics": {
    "safe_to_spend_daily": 134.20,
    "safe_to_spend_monthly": 1207.80,
    "days_remaining": 9,
    "committed_bills": 2568.0,
    "planned_savings": 4050.0
  },
  "suggested_followups": [
    "How is my safe-to-spend calculated?",
    "What subscriptions are coming up?",
    "What is my cash flow summary?"
  ],
  "provider": "finora-deterministic-intelligence-v1",
  "timestamp": "2026-11-22T14:19:27.279886Z"
}
```

---

## 5. Standard Error Format

All error responses strictly follow the structured error schema:

```json
{
  "detail": {
    "code": "invalid_sort",
    "message": "Unsupported sort field or order"
  }
}
```

Common status codes:
- `400 Bad Request`: Malformed payload.
- `401 Unauthorized`: Token missing or invalid.
- `403 Forbidden`: Resource belongs to another user (multi-tenant boundary violated).
- `404 Not Found`: Resource ID does not exist.
- `409 Conflict`: Duplicate transaction (matching dedupe key) or unique constraint violation.
- `422 Unprocessable Entity`: Request validation failure.
