# FINORA — CSV Import Accuracy Audit & Financial Data Correction

**Date**: 2026-11-28  
**Audited Statement**: `FINORA_Chennai_Bank_Statement_250.csv` (250 rows, `2026-01-01` to `2026-11-27`, `INR`)

---

## 1. Root Causes

Reproducing the import on `FINORA_Chennai_Bank_Statement_250.csv` against the pre-fix codebase and inspecting the live PostgreSQL `import_batches` table identified five root causes:

1. **Explicit `transaction_type` was dropped by both frontend and backend**:
   - `ImportCsvModal.tsx` rebuilt the uploaded CSV with only `["date", "description", "amount"]`, stripping `transaction_type`, `merchant_name`, `currency`, `payment_method`, and `reference_id`.
   - `backend/app/services/__init__.py` (`ALIASES` and `import_csv()`) had no `transaction_type` mapping and classified direction solely via `typ = "income" if amount > 0 else "expense"`.
   - Because all 250 rows in `FINORA_Chennai_Bank_Statement_250.csv` have positive `amount > 0`, **all 250 rows were persisted as `transaction_type = "income"`** (`DB_TYPE_COUNTS: {'income': 250}`).
2. **Why the UI displayed "123 verified entries" instead of 250**:
   - All 250 rows *were* inserted into PostgreSQL (`Batch #6: imported_count=250, skipped_count=0, failed_count=0`).
   - `AnalyticsView.tsx` defaults to a **6-month** window (Jun–Nov 2026: `21 + 18 + 20 + 25 + 25 + 17 = 126` rows), and `analytics()` filters `Transaction.is_transfer == False`. Pre-fix keyword transfer detection matched 3 transfers in Jun–Nov 2026, leaving `126 - 3 = 123` entries in `overview.transaction_count`.
3. **Zero expenses, 100% savings rate, and inflated Safe-to-Spend (`$40,564.57/day`)**:
   - With all 201 `EXPENSE` rows misclassified as `income`, `total_expenses_30d` was `0.00`, `savings_rate_pct` was `100.0%`, and `calculate_deterministic_safe_to_spend()` divided unreduced monthly "income" (`121,693.71`) by 3 remaining days in November (`$40,564.57/day`).
   - Additionally, `resolve_merchant_and_category()` hit its `transaction_type == "income"` short-circuit on 242 rows, assigning `category = "Income"` to expenses and transfers.
4. **Currency was not modeled or preserved**:
   - `Transaction` and `Account` had no `currency` column, `import_csv()` discarded the `currency` column, and `frontend/src/lib/utils.ts` hardcoded `en-US` / `USD` (`$`).
5. **Account balance fabricated as `$0.00` when no accounts exist**:
   - `calculate_cash_flow_summary()` and `calculate_deterministic_safe_to_spend()` summed `accounts` (`[]` -> `0.00`) instead of returning `None` / `account_balance_known: False` when no bank accounts are linked (CSV statements contain no opening balance).

---

## 2. Row Reconciliation (`FINORA_Chennai_Bank_Statement_250.csv`)

| Outcome | Count | Breakdown |
|---|---:|---|
| **Source Rows** | **250** | `2026-01-01` to `2026-11-27`, all `INR` |
| **Accepted (Imported)** | **250** | `INCOME`: 19, `EXPENSE`: 201, `TRANSFER`: 22, `REFUND`: 8 |
| **Rejected (Failed)** | **0** | Malformed/unknown `transaction_type` rows are now rejected at row level |
| **Duplicates** | **0** | Re-importing the exact same CSV yields `imported: 0, duplicates: 250, failed: 0` |

### Type & Monetary Reconciliation

| Statement Type | Rows | Gross CSV Total (INR) | Ledger Treatment |
|---|---:|---:|---|
| `INCOME` | 19 | ₹8,61,287.25 | `transaction_type="income"`, `is_transfer=False`, `is_refund=False` |
| `EXPENSE` | 201 | ₹4,35,945.22 | `transaction_type="expense"`, `is_transfer=False`, `is_refund=False` |
| `TRANSFER` | 22 | ₹1,98,950.00 | `is_transfer=True` — excluded from income, expenses, and categories |
| `REFUND` | 8 | ₹12,896.49 | `is_refund=True` — 8/8 reliably linked via `reference_id` to original purchases; offsets expenses, excluded from income |

---

## 3. Financial Correctness Findings (Before vs After)

Full-year (`2026-01-01` to `2026-12-31`) and 30-day / Safe-to-Spend metrics for `FINORA_Chennai_Bank_Statement_250.csv` (isolated test user with 0 linked accounts):

| Metric | Before Fix | After Fix |
|---|---|---|
| **Imported `INCOME` / `EXPENSE` / `TRANSFER` / `REFUND`** | `250 / 0 / 0 / 0` (5 keyword transfers) | `19 / 201 / 22 / 8` (8/8 refunds linked) |
| **Full-Year Total Income** | Inflated (included expenses + transfers) | **₹8,61,287.25** |
| **Full-Year Net Expenses** | `₹0.00` (`$0.00`) | **₹4,23,048.73** (`4,35,945.22 - 12,896.49`) |
| **Full-Year Net Savings** | Inflated | **₹4,38,238.52** |
| **Full-Year Savings Rate** | `100.0%` | **50.88%** |
| **Analytics Count (`is_transfer=False`)** | `245` (full year) / `123` (6M) | **228** (full year, `250 - 22` transfers) |
| **30d Income / Expenses / Net** | `$122,026.50 / $0.00 / $122,026.50` | **₹75,120.50 / ₹30,406.00 / ₹44,714.50** |
| **30d Savings Rate** | `100.0%` | **59.5%** |
| **Safe-to-Spend (Daily)** | `$40,564.57/day` | **₹14,212.71/day** (`₹42,638.13` monthly, 3 days left) |
| **Account Balance / Liquid Cash** | `$0.00` (fabricated from empty accounts) | **`None` / Unavailable** (`account_balance_known: False`) |

---

## 4. Currency Support Findings

- Added `currency` (`String(10)`) to `Transaction` and `Account` models (`backend/app/models.py`), schemas (`backend/app/schemas.py`), and DB migrations (`backend/app/core/init_db.py` + PostgreSQL `ALTER TABLE`).
- `import_csv()` preserves explicit `currency` (validating 3-letter ISO codes such as `INR`, `USD`) and falls back to currency symbol detection (`₹`/`INR` -> `INR`).
- `analytics()`, `calculate_cash_flow_summary()`, and `calculate_deterministic_safe_to_spend()` propagate `currency`, `currencies`, `mixed_currency`, and `currency_note`. When multiple currencies are present, totals return `None` with an explicit `currency_note` rather than silently summing unconverted amounts.
- `frontend/src/lib/utils.ts` formats `INR` using `Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" })` (`₹`) and Indian compact units (`L`, `Cr`), and `OverviewView`, `AnalyticsView`, `TransactionsView`, `SafeToSpendView`, and `AriaView` pass the backend currency.

---

## 5. Changed Files

- `backend/app/models.py` — Added `currency` (`Account`, `Transaction`) and `reference_id` (`Transaction`).
- `backend/app/schemas.py` — Added `currency` and `reference_id` to account/transaction schemas.
- `backend/app/core/init_db.py` — Added SQLite column migrations for `currency` and `reference_id`.
- `backend/app/services/__init__.py` — Rewrote `import_csv()` to honor explicit `transaction_type`, reject unknown types, preserve `merchant_name`, `currency`, `payment_method`, `reference_id`, link refunds via `reference_id`, and return `type_counts`, `currencies`, `linked_refunds`, `unlinked_refunds`; updated `analytics()` with currency metadata and mixed-currency protection.
- `backend/app/services/pipeline.py` — Extended `compute_dedupe_key()` with optional `reference_id`.
- `backend/app/services/financial_core.py` — Added `account_balance_known`, `balance_note`, `None` balances when no accounts are linked, and currency/mixed-currency metadata.
- `backend/app/main.py` — Exposed `currency`, `transaction_type`, `is_transfer`, `is_refund`, `payment_method`, `reference_id`, and `refund_of_transaction_id` on `/api/transactions` and `/api/accounts`.
- `frontend/src/lib/utils.ts` — Added multi-currency `formatCurrency(..., currency)` (`en-IN` / `₹` for `INR`) and `formatCompactCurrency(..., currency)`.
- `frontend/src/types/finance.ts` & `frontend/src/lib/api.ts` — Added currency, semantic transaction flags, and unknown-balance fields; fixed `getTransactions()` to use `t.transaction_type`.
- `frontend/src/components/transactions/ImportCsvModal.tsx` — Preserved `transaction_type`, `merchant_name`, `currency`, `payment_method`, and `reference_id` during column mapping, preview, and upload; added semantic breakdown in summary.
- `frontend/src/components/transactions/TransactionsView.tsx`, `OverviewView.tsx`, `AnalyticsView.tsx`, `SafeToSpendView.tsx`, `AriaView.tsx` — Passed backend currency to `formatCurrency`, added `Transfer`/`Refund` badges, and guarded nullable balances/metrics.
- `backend/tests/test_chennai_250_csv_import.py` & `backend/tests/test_data/FINORA_Chennai_Bank_Statement_250.csv` — Added full 250-row verification suite.

---

## 6. Before-and-After Verification

### PostgreSQL Database Comparison (Live `finora_postgres_test`)
- **User 2 (`akil.1982.2006@gmail.com`) — Pre-Fix Batch #6** (preserved untouched per non-destructive policy):
  - `tx_count=250`, `transaction_type={'income': 250}`, `currency={'USD': 250}`, `semantic={'INCOME': 237, 'EXPENSE': 0, 'TRANSFER': 5, 'REFUND': 8}`, `ref=None`.
  - Sample pre-fix transfer: `id=189, date=2026-04-09, amt=6200.00, ccy=USD, type=income, cat=Income, ref=None`.
  - This explains why a browser session logged in as User 2 still rendered `Income` and `USD ($)` prior to re-importing into a clean batch.
- **User 8 (`chennai_e2e_1795847083@finora.test`) — Post-Fix Batch #8**:
  - `tx_count=250`, `transaction_type={'income': 27, 'expense': 223}`, `currency={'INR': 250}`, `semantic={'INCOME': 19, 'EXPENSE': 201, 'TRANSFER': 22, 'REFUND': 8}`.
  - Representative records:
    - `INCOME`: `id=748, date=2026-07-01, amt=75040.00, ccy=INR, type=income, cat=Income, ref=N2618252863908`
    - `EXPENSE`: `id=766, date=2026-08-01, amt=1090.00, ccy=INR, type=expense, cat=Uncategorized, ref=621372826566`
    - `TRANSFER`: `id=610, date=2026-01-08, amt=8500.00, ccy=INR, type=expense, cat=Transfer, ref=NB00808106257`
    - `REFUND`: `id=736, date=2026-06-12, amt=394.33, ccy=INR, type=income, cat=Travel, ref=616317623941, refund_of=731`

### Authenticated `/api/transactions` & Browser UI Verification
- **Raw `/api/transactions` JSON (User 8 / Post-Fix E2E Browser Session)**:
  - `total=250`, `inr=250`, `income=19`, `expense=201`, `transfer=22`, `refund=8`, `unlinked_account=250` (`account_id: null`, `account_name: "CSV Statement (Unlinked)"`).
- **Rendered UI (`TransactionsView.tsx`)**:
  - Header displays `250 of 250 verified entries · Unlinked statement import (no linked institutions)` (removed hardcoded `across 4 institutions`).
  - Rows visibly display `Income`, `Expense`, `Transfer`, and `Refund` badges, `₹` currency formatting (`en-IN`), and persist across `page.reload()`.
  - Verified screenshot saved at `backend/docs/evidence/FINORA_POST_IMPORT_VERIFIED.png`.

---

## 7. Test Results

- **Backend `pytest`** (`test_chennai_250_csv_import.py`, `test_csv_import_indian_statement.py`, `test_transaction_pipeline.py`, `test_auth_isolation.py`): **10 passed** in 13.21s.
- **Frontend production build (`npm run build`)**: **Passed** (`next build` + TypeScript typecheck with 0 errors).
- **Playwright E2E (`e2e_post_import_verify.py` against `localhost:3000` + `localhost:8000`)**: **Passed** (`E2E_POST_IMPORT_VERIFIED_PASSED`) — verified all 250 `INR` rows, in-browser `/api/transactions` parity, visible `Income`/`Expense`/`Transfer`/`Refund` labels, `₹` amounts (no `$`), honest unlinked institution header, reload persistence, and screenshot `backend/docs/evidence/FINORA_POST_IMPORT_VERIFIED.png`.

---

## 8. ML Training Readiness

Audited `backend/ml/reports/FINORA_INDEPENDENT_CATEGORIZATION_EVALUATION_REPORT.md`, `backend/ml/models/transaction_classifier_v2/evaluation_metrics.json`, and `backend/ml/reports/shadow_v2_latency_benchmark.json`:

- **Synthetic vs Real-World Gap**: `transaction_classifier_v1` achieved **99.8%** on its in-distribution synthetic split, but dropped to **44.49% accuracy / 0.4333 Macro F1** on the independent 1,369-record Indian bank-narration benchmark (`finora_independent_eval_v1`, zero description overlap with train/val/test). Without explicit keywords, accuracy dropped from **56.39% to 37.44%**.
- **V2 Multi-Channel Model (`V2-D_MultiChannel`)**: Achieved **0.9978 validation Macro F1** and **0.9943 zero-shot Macro F1** on the V2 synthetic split, with **10.907 ms** median (13.475 ms P95) single-transaction warm inference latency (`< 15 ms` SLA).
- **Shadow Mode Decision**: ML categorization remains strictly in **Shadow Mode** (`record_shadow_prediction` in `shadow_classifier.py`). Deterministic `transaction_type` parsing, `UserCorrection`, merchant registry, and ledger integrity rules remain authoritative until real-world Indian narration benchmarks meet production thresholds.

---

## 9. Remaining Limitations

1. **No opening account balance in CSV statements**: Account balance remains `None` / `"No accounts linked yet"` until a user explicitly links an account with a known balance.
2. **Legacy PostgreSQL Batch #6**: Existing pre-fix transactions for `User 2` in `finora_postgres_test` were intentionally left untouched per non-destructive policy; re-importing the CSV into a clean user/account produces the corrected ledger.
3. **No FX conversion**: Mixed-currency portfolios return `None` for aggregated totals with an explicit `currency_note` rather than converting between currencies.
