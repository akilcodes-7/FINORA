# FINORA — Complete Alembic Schema Synchronization Report (Migration 0003)

**Date:** 2026-11-27  
**Final Verdict:** `SQLITE MIGRATION SYNC VERIFIED` *(PostgreSQL live execution: NOT TESTED — no running PostgreSQL instance or `psycopg` driver in this environment)*

---

## 1. Complete Model-to-Migration Comparison (`0001` + `0002` vs `models.py`)

| Table | Status in `0001` + `0002` | Action in `0003_sync_full_models.py` |
| :--- | :--- | :--- |
| `users` | Missing | Created table + unique index `ix_users_email` |
| `accounts` | Missing | Created table + FK `fk_accounts_user_id` (`ON DELETE CASCADE`) + `ix_accounts_user_id` |
| `import_batches` | Exists (`0001`) | Added `user_id` + FK `fk_import_batches_user_id` (`ON DELETE CASCADE`) |
| `transactions` | Exists (`0001` + `0002` `refund_of_transaction_id`) | Added `user_id`, `account_id`, `account_name`, `is_recurring`, `is_transfer`, `is_refund`, `transfer_account_id`, `status`, `confidence`, `review_required` + FKs (`fk_transactions_user_id`, `fk_transactions_account_id`) + indexes (`ix_transactions_user_id`, `ix_transactions_account_id`, `ix_transactions_dedupe_key`) |
| `budgets` | Exists (`0001`) | Added `user_id` + FK `fk_budgets_user_id` (`ON DELETE CASCADE`) + `ix_budgets_user_id`, `ix_budgets_category` |
| `goals` | Exists (`0001`) | Added `user_id`, `title`, `category`, `monthly_contribution`, `priority`, `status` + FK `fk_goals_user_id` (`ON DELETE CASCADE`) + `ix_goals_user_id` |
| `goal_contributions` | Missing | Created table + FKs (`fk_goal_contributions_goal_id`, `fk_goal_contributions_user_id`) + indexes |
| `user_corrections` | Missing | Created table + FK (`fk_user_corrections_user_id`) + indexes (`ix_user_corrections_user_id`, `ix_user_corrections_raw_merchant`) |
| `shadow_prediction_logs` | Missing | Created table + FKs (`fk_shadow_prediction_logs_transaction_id` `ON DELETE SET NULL`, `fk_shadow_prediction_logs_user_id` `ON DELETE CASCADE`) + indexes |

Migrations `0001_initial.py` and `0002_add_refund_of_transaction_id.py` were **not modified**, and `transactions.refund_of_transaction_id` (`ON DELETE SET NULL`) is preserved.

---

## 2. Migration Verification Results (SQLite)

1. **Empty Database (`base -> head`):** Upgraded `0001_initial -> 0002_refund_link -> 0003_sync_full_models`. Inspected via SQLAlchemy `inspect()`: all **9 tables** and **every column** matched `Base.metadata.tables` exactly, and `transactions.refund_of_transaction_id` FK had `ON DELETE SET NULL`.
2. **Downgrade & Re-Upgrade (`0003 -> 0002 -> 0003`):** Downgraded cleanly back to the 4 pre-0003 tables, re-upgraded to `head`, and re-ran `upgrade head` repeatedly with zero duplicate-object errors.
3. **Existing Database Copy (`backend/finora.db`):** Stamped `0002_refund_link` and upgraded to `head`. Zero errors; all **15 transaction rows** and **1 user row** were preserved intact.
4. **Startup Consistency (`init_db.py`):** PostgreSQL deployments skip `create_all()` and SQLite-only `PRAGMA` alterations, relying solely on Alembic; SQLite local dev remains compatible.

---

## 3. Full Backend Test Suite Results

- **Command:** `pytest backend/tests`
- **Result:** **`122 passed, 0 failed, 0 skipped, 1 warning`** (Starlette `httpx` deprecation warning) in **38.85s** *(verified after migration addition)*.

---

## 4. Remaining PostgreSQL-Specific Verification Gaps

- **NOT TESTED:** Executing `alembic upgrade head` (`0001 -> 0002 -> 0003`), `downgrade`, and `SELECT ... FOR UPDATE` against a live PostgreSQL server (blocked by unavailable PostgreSQL server, missing `psycopg`, and unavailable Docker).
