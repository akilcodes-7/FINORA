# FINORA — Advanced Ledger Integrity: Refund Linking, Concurrency & Reconciliation Safety Report

**Date:** 2026-11-27  
**Final Verdict:** `REFUND AND CONCURRENCY INTEGRITY VERIFIED` *(verified against the active SQLite engine; PostgreSQL `FOR UPDATE` path implemented and ready for live PostgreSQL integration testing)*

---

## 1. Original Refund Architecture & Database Engine Verification

- **Original Refund Representation:** Refunds were stored as `Transaction(is_refund=True)` with no foreign key to the original purchase. Multiple partial refunds could not be validated against the original purchase amount, and concurrent SQLite `DEFERRED` transactions could read stale `already_refunded` sums (TOCTOU race condition).
- **Database Engine Verification:** `backend/app/core/config.py` defaults to `sqlite:///./finora.db` (active engine in this environment), while `requirements.txt` includes `psycopg[binary]>=3.1` for PostgreSQL production deployments.

---

## 2. New Refund Relationship (`refund_of_transaction_id`)

- **Model (`backend/app/models.py`):** Added optional self-referential FK `refund_of_transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True, index=True)`.
- **Schema (`backend/app/schemas.py`):** Added `refund_of_transaction_id: int | None = None` to `TransactionIn` and `TransactionOut`.
- **Unlinked Refunds:** Existing and new unlinked refunds (`refund_of_transaction_id=None`) remain valid and explicitly identifiable.

---

## 3. Partial Refund Validation Rules

Implemented in `backend/app/services/pipeline.py` (`_validate_and_lock_refund_target`, `_validate_original_purchase_edit`):
- **Eligibility:** Target must exist, belong to the same `user_id` (`403` on cross-user), be an `expense`, and have `is_refund=False` and `is_transfer=False`. A transaction cannot refund itself.
- **Decimal Remaining Calculation:** `remaining_refundable = money(original.amount) - sum(money(r.amount) for r in linked_refunds_excluding_current_tx)`.
- **Bounds Enforcement:** Rejects (`422` / `ValueError`) any linked refund creation or edit where `amount > remaining_refundable`, and rejects editing an original purchase below `sum(linked_refunds)`.
- **Fees, Tax & Currency:** Refunds are validated in the same single currency as the purchase; merchant fees/taxes are assumed to be included in the original purchase `amount` or adjusted via partial refund amounts.

---

## 4. Concurrency Strategy

- **SQLite (Active Engine):**
  - `database.py` sets `connect_args={"check_same_thread": False, "timeout": 30}`.
  - `_acquire_sqlite_write_lock(db)` issues `BEGIN IMMEDIATE` at the entry of `ingest_transaction()`, `reconcile_transaction_update()`, and `reconcile_transaction_delete()` **before** any `SELECT` runs. This eliminates the SQLite `DEFERRED`-mode TOCTOU race condition where concurrent threads read stale balances or `already_refunded` totals.
  - Limitation: SQLite serializes writes at the database-file level rather than row level.
- **PostgreSQL:**
  - `_lock_accounts_deterministically(db, account_ids)` sorts affected account IDs and locks rows with `SELECT ... FOR UPDATE` in deterministic ascending ID order to prevent deadlocks.
  - `_validate_and_lock_refund_target()` locks the original purchase row with `SELECT ... FOR UPDATE` to serialize concurrent refunds against the same purchase.

---

## 5. Migration Details

- **Startup Non-Destructive Check (`backend/app/core/init_db.py`):** Safely adds `refund_of_transaction_id` if missing on SQLite startup.
- **Forward-Only Alembic Migration (`backend/migrations/versions/0002_add_refund_of_transaction_id.py`):**
  - Revision `0002_refund_link` (down_revision `0001_initial`).
  - Uses `batch_alter_table("transactions")` with named FK `fk_transactions_refund_of_transaction_id` (`ondelete="SET NULL"`) and index `ix_transactions_refund_of_transaction_id`.
  - **Verified on DB Copy & Fresh DB:** Tested `0001_initial -> 0002_refund_link -> 0001_initial` on a fresh SQLite DB and `stamp 0001_initial -> upgrade 0002_refund_link` on a temporary copy of `backend/finora.db` (all 15 existing transaction rows preserved).

---

## 6. Ledger Invariants Verified

1. Balance effects are applied/reversed atomically in a single transaction.
2. Edits reverse the prior effect before applying the new effect.
3. Deletions reverse the effect once; transfers update both accounts atomically.
4. Refunds never inflate income and offset expense categories.
5. Cumulative linked refunds never exceed `original.amount` (verified under 5 concurrent threads!).
6. Cross-user accounts and refund links are rejected (`403`).
7. Failed operations roll back completely.

---

## 7. Tests & Results

- **Full Backend Test Suite (`pytest backend/tests`):** **`122 passed, 0 failed, 0 skipped, 1 warning`** (Starlette `httpx` deprecation warning) in `36.65s`.
- **New Test Suite (`backend/tests/test_advanced_ledger_integrity.py`):** Covers full refund, partial refunds, multiple partial refunds, excess refund rejection, refund editing & deletion, duplicate refund `409`, unlinked refunds, cross-user `403`, ineligible targets (self, refund-of-refund, transfer), and multi-threaded concurrent transfers + concurrent refunds on file-backed SQLite.

---

## 8. Remaining Limitations

1. PostgreSQL `SELECT ... FOR UPDATE` was not tested against a live PostgreSQL instance in this environment (SQLite is the active configured engine).
2. SQLite write serialization limits concurrent write throughput under heavy multi-user load.
3. No multi-currency conversion is implemented yet.

---

## 9. Exact Files Modified / Added

- `backend/app/models.py`
- `backend/app/schemas.py`
- `backend/app/core/database.py`
- `backend/app/core/init_db.py`
- `backend/app/services/pipeline.py`
- `backend/migrations/versions/0002_add_refund_of_transaction_id.py` (new)
- `backend/tests/test_advanced_ledger_integrity.py` (new)
- `backend/docs/FINORA_ADVANCED_LEDGER_INTEGRITY_REPORT.md` (new)

---

## 10. Recommended Next Engineering Task

**PostgreSQL Staging Integration Test & Frontend Auth/Ledger UI Wiring:**
Run the test suite and Alembic migrations (`0001_initial` → `0002_refund_link`) against a live PostgreSQL container to verify `SELECT ... FOR UPDATE` under concurrent load, and wire the frontend login flow to `/api/v1/auth/login`.
