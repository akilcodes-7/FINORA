# FINORA — Live PostgreSQL Setup and Integration Verification Report

**Date:** 2026-11-28  
**Final Verdict:** `POSTGRESQL LEDGER CONCURRENCY VERIFIED`

---

## 1. PostgreSQL Environment & Connection Evidence

- **PostgreSQL Server Version:** `PostgreSQL 19.0 on x86_64-windows, compiled by msvc-19.44.35230, 64-bit`
- **Python Driver:** `psycopg==3.3.9` (`psycopg-binary==3.3.9`)
- **Verified Identity (via `DATABASE_URL` from environment, no credentials printed):**
  - `current_database()`: `finora_postgres_test`
  - `current_user`: `finora_test`
- **Other Databases:** Existing SQLite development databases (`finora.db`, `backend/finora.db`) were not modified or reset.

---

## 2. Migration & Schema Verification Results (`0001 -> 0002 -> 0003`)

- **Fix Discovered & Applied (`backend/migrations/env.py`):**
  - `config.set_main_option("sqlalchemy.url", settings.database_url)` failed with `ValueError: invalid interpolation syntax` when `DATABASE_URL` contained URL-encoded characters (`%40`). Fixed via `settings.database_url.replace("%", "%%")`.
- **Migration Chain Executed on `finora_postgres_test`:**
  - `upgrade -> 0001_initial -> 0002_refund_link -> 0003_sync_full_models` (`PostgresqlImpl`, transactional DDL)
  - `downgrade 0003_sync_full_models -> 0002_refund_link -> 0001_initial`
  - `upgrade 0001_initial -> 0002_refund_link -> 0003_sync_full_models`
- **Schema Comparison Against `Base.metadata.tables`:**
  - All **9 tables** verified: `accounts`, `budgets`, `goal_contributions`, `goals`, `import_batches`, `shadow_prediction_logs`, `transactions`, `user_corrections`, `users`.
  - All columns matched `Base.metadata.tables`.
  - `transactions.refund_of_transaction_id` FK (`fk_transactions_refund_of_transaction_id`) verified with `ondelete='SET NULL'`.
  - All expected indexes and unique constraints (`ix_users_email`, `uq_transaction_dedupe`, `ix_transactions_refund_of_transaction_id`, etc.) verified.

---

## 3. Live PostgreSQL Concurrency & Ledger Verification (`test_postgresql_live.py`)

Executed against `finora_postgres_test` using independent SQLAlchemy sessions and `ThreadPoolExecutor`:
- **Command:** `pytest backend/tests/test_postgresql_live.py -v`
- **Result:** **`4 passed, 0 failed in 10.23s`**

| Test Case | Methodology & Observations | Result |
| :--- | :--- | :--- |
| `test_pg_select_for_update_lock_acquired` | Connection 1 locked `Account` via `_lock_accounts_deterministically()`; Connection 2 executed `WITH FOR UPDATE NOWAIT` and raised `OperationalError` (`LockNotAvailable`). | **PASSED** |
| `test_pg_concurrent_partial_refunds` | ₹10,000 purchase; 6 concurrent threads each attempted ₹3,000 refund (₹18,000 total). `SELECT ... FOR UPDATE` serialized refund validation: exactly **3** succeeded (`total_refunded == 9000.00 <= 10000.00`), balance `19000.00`. | **PASSED** |
| `test_pg_concurrent_account_transactions_and_overlapping_transfers` | 10 concurrent income/expense threads (`+500 - 200 = +300`) + 8 overlapping bidirectional transfers (`4 A->B`, `4 B->A`) with deterministic `Account.id` locking. Zero deadlocks; `bal_a == 20300.00`, `bal_b == 20000.00`. | **PASSED** |
| `test_pg_updates_deletes_on_delete_set_null_and_rollback` | Verified cross-user refund `PermissionError`, failed update rollback leaving balances intact, refund edit reconciliation, and deleting original purchase triggers `ON DELETE SET NULL` (`surviving_refund.refund_of_transaction_id is None`). | **PASSED** |

---

## 4. SQLite Regression Results

- **Command:** `$env:DATABASE_URL="sqlite:///./finora.db"; pytest backend/tests`
- **Result:** **`122 passed, 4 skipped, 0 failed, 1 warning`** (Starlette `httpx` deprecation warning) in **42.09s**.
- The 4 skipped tests are `test_postgresql_live.py`, which skip automatically when `DATABASE_URL` is SQLite.

---

## 5. Exact Files Modified / Added

- `backend/migrations/env.py` (escaped `%` in `sqlalchemy.url` for `ConfigParser`)
- `backend/tests/test_postgresql_live.py` (new live PostgreSQL concurrency & `SELECT FOR UPDATE` suite)
- `backend/docs/FINORA_POSTGRESQL_LIVE_VERIFICATION_REPORT.md` (updated with live verification results)

---

## 6. Remaining Limitations

1. Live PostgreSQL concurrency was verified on a single local PostgreSQL 19.0 node (`max_workers=8`); multi-node read-replica routing or high-load connection-pool saturation testing was not performed.
2. `backend/app/main.py` FastAPI HTTP endpoints were tested against SQLite in `test_unified_api.py` / `test_ledger_integrity.py`; `test_postgresql_live.py` exercised the service/pipeline layer directly against PostgreSQL 19.0.
