# FINORA — Financial Ledger Integrity, Account Reconciliation & Transaction Pipeline Unification Report

**Date:** 2026-11-27  
**Final Verdict:** `LEDGER RECONCILIATION VERIFIED`

---

## 1. Existing Transaction Lifecycle (Pre-Hardening)

1. **Create (`POST /api/transactions`, `POST /api/v1/transactions`):** Routed through `pipeline.ingest_transaction()`, which adjusted `Account.balance` on creation only; `create_transaction_v1` computed `dedupe_key` using raw merchant instead of resolved canonical merchant.
2. **CSV Import (`POST /api/v1/transactions/import`):** Routed through `services.import_csv()`, which used a separate 10-rule `categorize()` function, bypassed `resolve_merchant_and_category()` and `detect_transfers_and_refunds()`, and did not pass `transaction_id` to shadow logging.
3. **Edit (`PUT /api/v1/transactions/{id}`):** Mutated `Transaction` fields directly in `main.py` **without** reversing the old balance effect or applying the new balance effect to `Account.balance`.
4. **Delete (`DELETE /api/v1/transactions/{id}`):** Deleted the `Transaction` row **without** reversing its balance effect on `Account.balance`.
5. **Transfers (`is_transfer=True`):** Adjusted only source `account_id`, ignoring `transfer_account_id` on destination accounts.

---

## 2. Original Financial Logic Weaknesses

- **Fabricated Demo Fallbacks (`financial_core.py`, `main.py`):** Empty or zero-activity accounts returned hardcoded constants (`8500.00` income, `4650.00` expenses, `53270.50` liquid cash, `2568.00` fixed bills, `2000.00` savings target, `1450.00` spent, `86240.00` investments, `2180.40` debt) and hardcoded `/api/categories` and `/api/subscriptions` lists.
- **Unreconciled Edits & Deletes:** Updating amount, type, or account or deleting a transaction left `Account.balance` permanently out of sync with the ledger.
- **Float Arithmetic in Savings Simulation:** `run_deterministic_savings_simulation()` converted inputs to binary `float`.
- **Income Short-Circuit on Refunds:** `resolve_merchant_and_category()` classified all `transaction_type == "income"` rows as `"Income"`, preventing incoming refunds from resolving to their original expense category.

---

## 3. Demo Fallback Removal & Balance Semantics

Removed all fabricated numeric fallbacks from `backend/app/services/financial_core.py` and hardcoded fallback lists from `backend/app/main.py` (`/api/categories` returns `[]`; `/api/subscriptions` falls back only to actual DB `is_recurring=True` transactions).

### Balance Semantics Defined
- **Actual Account Balance (`Account.balance`):** Authoritative signed `Numeric(14, 2)` balance stored on `Account` (updated atomically on balance-affecting transactions). Empty users have `0.00`.
- **Calculated Transaction-Derived Balance:** Not used to invent `Account.balance`; `services.analytics()` explicitly returns `balance: None` when summarizing CSV/unlinked transactions.
- **Opening Balance:** Stored directly in `Account.balance` at account creation; never fabricated from transaction history.
- **Unknown Balance:** Represented as `None` (`balance: None` in `analytics()`).

---

## 4. Balance Reconciliation Strategy

Implemented in `backend/app/services/pipeline.py`:
- **`_compute_signed_delta(amount, transaction_type)`:** `+money(abs(amount))` for `income`, `-money(abs(amount))` for `expense`.
- **`_apply_account_balance_effect(...)`:** Atomically applies (`multiplier=1`) or reverses (`multiplier=-1`) balance deltas on `account_id` and (for transfers) `transfer_account_id`, verifying `user_id` ownership of every affected account before mutation.
- **Creation (`ingest_transaction`):** Checks `dedupe_key` idempotency before touching balances; raises `DuplicateTransactionError` (`409`) when `raise_on_duplicate=True`. Rolls back on any error.
- **Editing (`reconcile_transaction_update`):** Atomically reverses old balance effect(s), updates fields + `dedupe_key`, and applies new balance effect(s). If any step fails (e.g., nonexistent or cross-user account), `db.rollback()` restores the prior state completely.
- **Deletion (`reconcile_transaction_delete`):** Atomically reverses balance effect(s) and deletes the transaction.

---

## 5. Refund Accounting Policy

- Refunds (`is_refund=True`) **never** inflate `total_income` (excluded from income sums in `financial_core.py`, `services/__init__.py`, and `main.py`).
- `resolve_merchant_and_category()` skips the `"Income"` short-circuit when refund keywords are present so refunds resolve to the merchant's expense category (e.g., `"Amazon Refund"` → `"Shopping"`).
- In `calculate_cash_flow_summary`, `calculate_deterministic_safe_to_spend`, `analytics()`, `category_spend()`, `/api/v1/analytics/cash-flow`, and `budget_row()`, refunds (`is_refund=True`, `not is_transfer`) offset gross expenses, clamped at `>= Decimal("0.00")`.

---

## 6. Internal Transfer Policy

- Internal transfers (`is_transfer=True`) are excluded from `income`, `expenses`, `category_spend`, `cash_flow`, and `budgets`.
- When `transfer_account_id` is provided (and distinct from `account_id`), `_apply_account_balance_effect()` verifies ownership of both accounts and applies `delta` to `account_id` and `-delta` to `transfer_account_id` atomically on create, edit, and delete.
- Cross-user `account_id` or `transfer_account_id` raises `PermissionError` → HTTP `403 Forbidden`.

---

## 7. Credit-Card Accounting Policy

- Credit card accounts (`Account.type == "credit"`) use signed balances where negative values represent debt owed (e.g., `-500.00` = \$500 owed).
- **Card Purchase / Fee / Interest (`transaction_type="expense"`):** Applies `-amount` (e.g., `-500.00 - 150.00 = -650.00` debt) and counts as an expense.
- **Card Refund (`is_refund=True`, `transaction_type="income"`):** Applies `+amount` (reducing debt) and offsets category/total expenses.
- **Card Payment (`is_transfer=True`, `account_id=checking`, `transfer_account_id=credit_card`):** Debits checking (`-amount`), credits credit card (`+amount`, reducing debt), and is excluded from expenses so purchases are never double-counted.

---

## 8. Transaction Pipeline Unification

- `services.import_csv()` now delegates merchant normalization, canonical/registry/heuristic categorization, user correction precedence, transfer/refund detection, and `compute_dedupe_key(..., user_id=user_id)` directly to `backend/app/services/pipeline.py`.
- `db.flush()` assigns `tx.id` per imported row so shadow predictions link `transaction_id` accurately while preserving row-level error reporting and batch idempotency.
- `create_transaction_v1` delegates duplicate detection to `ingest_transaction(..., raise_on_duplicate=True)` so manual creation and ingestion share a single `dedupe_key` calculation.

---

## 9. Financial Calculation Changes

- All monetary computations in `run_deterministic_savings_simulation()` converted from `float` to `Decimal` + `money()` (`ROUND_HALF_UP`).
- Centralized `_net_income_and_expenses()` in `financial_core.py` and aligned `analytics()`, `category_spend()`, `cash_flow()`, and `budget_row()` to identical transfer/refund rules.

---

## 10. Database Changes & Migrations

No destructive schema changes or migration history rewrites were required; existing `Transaction.is_transfer`, `Transaction.is_refund`, `Transaction.transfer_account_id`, `Account.balance (Numeric(14, 2))`, and `Account.type` columns support full reconciliation.

---

## 11. Tests & Results

- **Full Backend Suite (`pytest backend/tests`):** **`119 passed, 0 failed, 0 skipped, 1 warning`** (Starlette `httpx` deprecation warning) in `35.32s`.
- **New Ledger Integrity Suite (`backend/tests/test_ledger_integrity.py`):** 6 comprehensive test functions verifying all 17 required ledger, reconciliation, refund, transfer, credit-card, rollback, CSV unification, zero-fallback, and Decimal precision scenarios.

---

## 12. Remaining Limitations

1. **No Explicit `refund_of_transaction_id` Foreign Key:** Refunds offset expenses by category/period rather than linking to a specific parent `Transaction.id`.
2. **Row-Level Concurrency Locking (`SELECT ... FOR UPDATE`):** SQLite uses file-level locking; PostgreSQL deployments should add `.with_for_update()` on `Account` rows inside `_apply_account_balance_effect()` for high-concurrency protection.
3. **No Multi-Currency Conversion:** All accounts and transactions are assumed to share a single currency.

---

## 13. Exact Files Modified / Added

- `backend/app/services/financial_core.py`
- `backend/app/services/pipeline.py`
- `backend/app/services/__init__.py`
- `backend/app/main.py`
- `backend/tests/test_hardening_regressions.py`
- `backend/tests/test_ledger_integrity.py` (new)
- `backend/docs/FINORA_FINANCIAL_LEDGER_INTEGRITY_REPORT.md` (new)

---

## 14. Recommended Next Engineering Task

**PostgreSQL Row-Level Locking & Explicit `refund_of_transaction_id` / Multi-Currency Support:**
Add `with_for_update()` on `Account` queries when running on PostgreSQL, optional `refund_of_transaction_id` linking for exact parent-expense validation, and a `currency` column on `Account` and `Transaction`.
