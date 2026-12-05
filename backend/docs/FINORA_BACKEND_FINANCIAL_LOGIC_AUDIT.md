# FINORA — Backend Financial Logic Audit

**Date:** 2026-11-27  
**Scope:** All monetary calculations, decimal precision, transfers, refunds, deduplication, balances, cash flow, safe-to-spend, health score, budgets, goals, forecasting, and simulations.

---

## 1. Confirmed Financial Findings & Fixes Implemented

### [HIGH] Transfers & Refunds Included in Analytics, Cash Flow & Budgets — **FIXED**
- **Locations:**
  - `backend/app/services/__init__.py`: `analytics()` and `category_spend()`
  - `backend/app/main.py`: `/api/v1/analytics/cash-flow` and `budget_row()`
- **Finding:** Internal transfers (`is_transfer=True`) and refunds (`is_refund=True`) were summed directly into `total_income`, `total_expenses`, `category_spend`, `cash_flow`, and `budget_row` actual spending, inflating spending/income and distorting budget utilization.
- **Fix Applied:** Added `Transaction.is_transfer == False` and `is_refund == False` filters to `analytics()`, `category_spend()`, `cash_flow()`, and `budget_row()`.
- **Regression Test:** `test_transfers_and_refunds_excluded_from_analytics_and_budgets` in `backend/tests/test_hardening_regressions.py`.

### [MEDIUM] Cross-User Deduplication Collision — **FIXED**
- **Location:** `backend/app/services/__init__.py` (`dedupe_key`), `backend/app/main.py`
- **Finding:** `dedupe_key()` omitted `user_id`, causing identical transactions from different users to be falsely flagged as duplicates. Fixed by scoping `dedupe_key` with `user_id`.

---

## 2. Verified Correct Financial Behaviors

- **Decimal Precision in Storage & Core Aggregations**: `models.py` stores all monetary columns as `Numeric(14, 2)`. `services/__init__.py` and `services_common.py` use `Decimal` with `ROUND_HALF_UP` (`CENT = Decimal("0.01")`).
- **CSV Import Balance Integrity**: `import_csv()` does **not** invent an account balance (`analytics()["balance"]` returns `None`).
- **Atomic Balance Updates in `ingest_transaction`**: When `account_id` is provided, `ingest_transaction()` adjusts `acc.balance` within the same DB transaction (`+ amt` for income, `- amt` for expense).
- **Budget & Goal Arithmetic**: `budget_row()` and `goal_row()` use `Decimal` arithmetic with zero-division guards (`if b.limit_amount > 0`, `if g.target_amount > 0`).

---

## 3. Remaining Financial Logic Weaknesses & Assumptions (Documented)

> [!WARNING]
> **Hardcoded Demo Fallbacks in `financial_core.py` and `main.py`**  
> Not altered in this pass to preserve existing API behavior/contracts, but must be addressed before multi-tenant production launch:

1. **Invented Baseline Numbers on Zero Activity (`backend/app/services/financial_core.py`)**:
   - `calculate_cash_flow_summary()` (lines 39-47): Substitutes `Decimal("8500.00")` income, `Decimal("4650.00")` expenses, and `Decimal("53270.50")` liquid cash if actual sums are `<= 0`.
   - `calculate_deterministic_safe_to_spend()` (lines 72-93): Hardcodes `liquid_cash = Decimal("53270.50")`, `monthly_savings_target = Decimal("2000.00")`, `spent_so_far = Decimal("1450.00")`, `fixed_bills = Decimal("2568.00")`, and `monthly_budget_pool = Decimal("8500.00")` instead of computing `fixed_bills` from `detect_recurring()` and `monthly_budget_pool` from actual income.
   - `calculate_deterministic_health_score()` (lines 114-120): Hardcodes fallback `income=8500`, `expenses=4650`, `liquid_cash=53270.50`, `investments=86240.00`, `debt=2180.40`.
   - `main.py` `/api/categories` (lines 247-254) & `/api/subscriptions` (lines 343-348): Return hardcoded sample lists when DB queries return empty.
2. **Binary `float` Arithmetic in Savings Simulation (`financial_core.py` lines 204-292)**:
   - `run_deterministic_savings_simulation()` converts all inputs to `float` (`monthly_r`, `baseline_bal`, `simulated_bal`). Should use `Decimal` for consistency (note: `/api/v1/simulator/savings` in `main.py` already uses `Decimal`).
3. **Update/Delete Transaction Does Not Reconcile Account Balance (`main.py` lines 573-595)**:
   - `ingest_transaction()` updates `Account.balance` on creation, but `update_transaction_v1` and `delete_transaction_v1` modify/delete `Transaction` rows without reversing or adjusting `Account.balance`.
4. **Refunds Stored as `is_refund=True` Expense vs Income**:
   - Currently excluded from income/expenses; if a refund is meant to net against a category's expense, an explicit netting convention should be standardized.
5. **No Multi-Currency Conversion**:
   - All amounts are assumed to be in a single currency (USD/INR formatting varies between `$` in `aria_copilot.py` and `₹` parsing in `services/__init__.py`).
