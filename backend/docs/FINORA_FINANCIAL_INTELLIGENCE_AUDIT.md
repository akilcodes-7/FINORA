# FINORA — Financial Data Intelligence, Currency Consistency & User Data Management Audit

**Date**: 2026-11-28  
**Scope**: Deterministic Transaction Intelligence Engine, Global ISO Currency Consistency, Authoritative Financial Calculation Engine, and User-Scoped Data Deletion (`Clear All My Financial Data`).

---

## 1. Architecture & Root-Cause Findings

1. **Classification Ambiguity & Positive-Amount Fallacy**:
   - The legacy importer classified direction solely via `amount > 0 ? "income" : "expense"` and dropped explicit `transaction_type`, `merchant_name`, `currency`, `payment_method`, and `reference_id`.
   - On `FINORA_Chennai_Bank_Statement_250.csv` (where all 250 amounts are positive and direction is in `transaction_type`), all 250 rows were stored as `income`, inflating income, zeroing expenses, reporting `100%` savings rate, and inflating Safe-to-Spend to `$40,564.57/day`.
2. **Currency Blindness**:
   - `Transaction`, `Account`, `ImportBatch`, `Budget`, and `Goal` lacked `currency` persistence, and `frontend/src/lib/utils.ts` + chart formatters hardcoded `USD` (`$`).
3. **Fabricated Empty-Account Balances**:
   - `calculate_cash_flow_summary()` and `calculate_deterministic_safe_to_spend()` previously returned `0.0` when `accounts` was empty (`[]`), instead of representing unlinked account balances as `None` / unavailable.

---

## 2. Deterministic Transaction Intelligence Engine (`backend/app/services/transaction_intelligence.py`)

`classify_statement_row()` classifies every statement row into one of 5 deterministic states (`INCOME`, `EXPENSE`, `TRANSFER`, `REFUND`, `NEEDS_REVIEW`) without allowing ML predictions or merchant names to override bank direction:

1. **Explicit `transaction_type` column** (`INCOME`/`CR`/`CREDIT`, `EXPENSE`/`DR`/`DEBIT`, `TRANSFER`, `REFUND`, `UNKNOWN`/`NEEDS_REVIEW`). Unrecognized values are rejected at row level (`ValueError`) rather than silently coerced into `income`.
2. **Explicit `debit` / `credit` columns**:
   - `debit > 0` -> `TRANSFER` if narration matches internal transfer / credit card bill payment (`self`, `own account`, `rd instalment`, `sip`, `credit card bill`, `card payment`), else `EXPENSE`.
   - `credit > 0` -> `REFUND` if refund/reversal keywords, `TRANSFER` if internal transfer keywords, else `INCOME`.
3. **Signed `amount` + narration signals** (when neither `transaction_type` nor `debit`/`credit` is present):
   - Negative `amount < 0` -> `TRANSFER` or `EXPENSE`.
   - Positive `amount > 0` -> `REFUND`, `TRANSFER`, `INCOME` (only on explicit income signals like `SALARY`, `INTEREST CREDIT`, `DIVIDEND`, `NEFT/CR`), `EXPENSE` (on explicit expense rails like `UPI/`, `/P2M`, `POS/`, `ATM`, `BILLPAY`), or **`NEEDS_REVIEW`** (`review_required=True`, `confidence=0.40`) when ambiguous.

- **Refund & Transfer Semantics**:
  - `TRANSFER` (`is_transfer=True`) is excluded from income, expenses, categories, budgets, and Safe-to-Spend.
  - `REFUND` (`is_refund=True`) is excluded from income and linked via `reference_id` in narration (`_find_refund_target()`) to offset original expenses; unlinked refunds still offset aggregate expenses and are tracked via `unlinked_refund_count`.
  - `NEEDS_REVIEW` (`classification_status == "NEEDS_REVIEW"`) is excluded from all trusted totals until confirmed by the user.

---

## 3. Currency Architecture

- **Detection Order**: (1) Explicit `currency` column (`INR`, `USD`, etc., validated as 3-letter ISO code), (2) amount symbol/code (`₹`/`INR`, `$`/`USD`), (3) user-confirmed `default_currency` form parameter on `POST /api/v1/transactions/import`, (4) explicit fallback `USD`.
- **Persistence**: `currency` stored on `Account`, `Transaction`, `ImportBatch`, `Budget`, and `Goal`.
- **Multi-Currency Protection**: `analytics()`, `calculate_cash_flow_summary()`, and `calculate_deterministic_safe_to_spend()` never sum distinct currencies together. When `mixed_currency=True`, totals return `None` with `currencies: [...]` and `currency_note`.
- **Authoritative Frontend Formatting (`frontend/src/lib/utils.ts`)**: `formatCurrency(amount, showDecimals, currency)` and `formatCompactCurrency(amount, currency)` use `en-IN` (`₹`, `L`, `Cr`) for `INR` and `en-US` (`$`, `k`, `M`) for `USD` across `OverviewView`, `TransactionsView`, `AnalyticsView` (including chart axes), `BudgetsView`, `SafeToSpendView`, `SavingsGoalsView`, `SimulatorView`, `InsightsView`, `AriaView`, and `ActivityModal`.

---

## 4. Authoritative Financial Calculation Formulas

All endpoints (`analytics()`, `calculate_cash_flow_summary()`, `calculate_deterministic_safe_to_spend()`, `cash_flow`, `budget_row`) share the same trusted-ledger filter (`not is_transfer and classification_status != "NEEDS_REVIEW"`):

- `Gross Income` = $\sum \text{amount}$ where `transaction_type == "income"` and `not is_refund`
- `Gross Expenses` = $\sum \text{amount}$ where `transaction_type == "expense"` and `not is_refund`
- `Refund-Adjusted Expenses` = $\max(0.00, \text{Gross Expenses} - \sum \text{Refunds})$
- `Net Savings` = $\text{Gross Income} - \text{Refund-Adjusted Expenses}$
- `Savings Rate (%)` = $(\text{Net Savings} / \text{Gross Income}) \times 100$ (or `None` if `Gross Income == 0`)
- `Safe-to-Spend (Daily)` = $\max(0.00, \text{Month Income} - \text{Recurring Bills} - \text{Planned Goal Savings} - \text{Spent This Month}) / \text{Days Remaining}$
- `Account Balance / Liquid Cash` = `None` (`account_balance_known: False`) when 0 accounts are linked.

---

## 5. Database Migration Details

- Added `transactions.classification_status` (`VARCHAR(20) DEFAULT 'EXPENSE'`), `transactions.currency` (`VARCHAR(10) DEFAULT 'USD'`), `transactions.reference_id` (`VARCHAR(128)`), `accounts.currency`, `import_batches.currency`, `budgets.currency`, and `goals.currency`.
- Added `deletion_audit_logs` (`id`, `user_id`, `deleted_counts_json`, `created_at`) storing only aggregate deletion counts.
- Applied to both SQLite (`migrate_missing_columns` in `backend/app/core/init_db.py`) and live PostgreSQL (`finora_postgres_test`).

---

## 6. ML Evaluation & Limitations

Audited `FINORA_INDEPENDENT_CATEGORIZATION_EVALUATION_REPORT.md`, `transaction_classifier_v2/evaluation_metrics.json`, and `shadow_v2_latency_benchmark.json`:
- `transaction_classifier_v1`: **99.8%** on synthetic split vs **44.49% accuracy / 0.4333 Macro F1** on the 1,369-record independent Indian bank-narration benchmark (`finora_independent_eval_v1`).
- `transaction_classifier_v2` (`V2-D_MultiChannel`): **0.9978 validation Macro F1**, **0.9943 zero-shot Macro F1** on V2 synthetic splits, **10.907 ms** median single-tx latency (`13.475 ms` P95).
- **Policy**: ML remains strictly in **Shadow Mode** (`shadow_classifier.py`) for category telemetry; deterministic rules remain authoritative for transaction direction and ledger totals.

---

## 7. Data Deletion Security (`Clear All My Financial Data`)

- **Endpoint**: `DELETE /api/v1/account/financial-data` (authenticated via `get_current_user`).
- **Scope**: Atomically deletes only `current_user.id`'s `ShadowPredictionLog`, `GoalContribution`, `Goal`, `Budget`, `UserCorrection`, `Transaction`, `ImportBatch`, and `Account` inside a single DB transaction (`rollback` on failure), and writes a `DeletionAuditLog` with aggregate counts only.
- **Preserved**: User login account (`User`), credentials, shared merchant registry, global ML artifacts, and all other users' data.
- **UI**: `SettingsView.tsx` requires typing `CLEAR MY DATA` in an explicit confirmation modal before enabling the destructive action, then clears client caches and refreshes all dashboard modules.

---

## 8. Test Results

- **Backend `pytest`** (`backend/tests`): Run on SQLite (`DATABASE_URL="sqlite:///./finora.db"`), covering 144 tests including `test_chennai_250_csv_import.py`, `test_financial_intelligence_and_clear_data.py`, `test_ledger_integrity.py`, `test_advanced_ledger_integrity.py`, and `test_auth_isolation.py`.
- **Frontend Production Build (`npm run build`)**: Passed (`next build` + TypeScript typecheck with 0 errors).
- **Playwright E2E (`e2e_full_intelligence_and_clear_data.py`)**: Verifies 250-row Chennai statement UI import, `INR`/`₹`, `Income`/`Expense`/`Transfer`/`Refund` labels, `Settings -> Clear All My Financial Data` (`CLEAR MY DATA` guard), post-clear `0 of 0 verified entries`, and reload persistence.

---

## 9. Remaining Production Risks

1. **No Live FX Conversion**: Multi-currency portfolios block aggregation (`mixed_currency: True`) rather than converting currencies until an audited FX rate table is introduced.
2. **Pre-Fix Legacy Rows**: Existing pre-fix transactions in `finora_postgres_test` (e.g., User 2 Batch #6) remain untouched until the user chooses to clear and re-import their data via Settings.
3. **Independent Real-World ML Benchmark**: Real-world Indian narration accuracy (`44.49%` on V1) requires curated real-world labeled statements before promoting ML out of Shadow Mode.
