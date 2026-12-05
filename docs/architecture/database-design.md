# Database Design & Migrations

FINORA uses **SQLAlchemy 2** ORM models (`backend/app/models.py`) and **Alembic** migrations (`backend/migrations/versions/`), supporting **SQLite** for local development and **PostgreSQL** (`psycopg[binary]`) for production/integration.

---

## Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o{ accounts : owns
    users ||--o{ transactions : owns
    users ||--o{ budgets : sets
    users ||--o{ goals : tracks
    users ||--o{ user_corrections : submits
    users ||--o{ import_batches : uploads
    accounts ||--o{ transactions : holds
    goals ||--o{ goal_contributions : receives
    transactions ||--o{ shadow_prediction_logs : evaluated_by
    transactions ||--o| transactions : refund_of
```

---

## Core Tables (`backend/app/models.py`)

| Table | Model Class | Purpose |
| --- | --- | --- |
| `users` | `User` | User credentials (hashed password), active status, timestamps |
| `accounts` | `Account` | Bank/wallet accounts with `Numeric(14, 2)` balance and currency |
| `transactions` | `Transaction` | Normalized ledger entries, `transaction_type` (`income`, `expense`, `transfer`, `refund`), `category`, `merchant`, `dedupe_key`, `refund_of_transaction_id`, `needs_review`, `confidence` |
| `budgets` | `Budget` | Category spending limits, period, and currency per user |
| `goals` | `Goal` | Savings targets, current progress, target dates |
| `goal_contributions` | `GoalContribution` | Contribution ledger linked to `goals` |
| `user_corrections` | `UserCorrection` | Explicit user merchant/category corrections used to prioritize future categorization |
| `import_batches` | `ImportBatch` | CSV import audit metadata (row counts, duplicates, status) |
| `deletion_audit_logs` | `DeletionAuditLog` | Audit trail for account/financial data deletion actions |
| `shadow_prediction_logs` | `ShadowPredictionLog` | Non-authoritative ML shadow predictions (`transaction_classifier_v1` / `v2`), probabilities, and latency |

---

## Monetary Precision & Migrations

- All monetary columns use SQL `Numeric(14, 2)` and Python `Decimal` with `ROUND_HALF_UP`.
- **Alembic Migrations (`backend/migrations/versions/`):**
  1. `0001_initial.py` — Initial schema for core entities.
  2. `0002_add_refund_of_transaction_id.py` — Links refund transactions back to original expense entries.
  3. `0003_sync_full_models.py` — Synchronizes Phase 1–4 intelligence, audit, and shadow-logging tables.
