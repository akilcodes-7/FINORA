# FINORA PHASE 2 — TRANSACTION INTELLIGENCE ENGINE REPORT

**Date**: 2026-11-28  
**Scope**: Backend-only Transaction Intelligence Engine (ingestion, provenance, Indian merchant intelligence, review/correction workflows, transaction detail intelligence, SQL-aggregated analytics, and 160-row unseen holdout evaluation).

---

## 1. Schema & Migration Changes

Added four new columns to `Transaction` (`backend/app/models.py`), exposed them in `TransactionOut` (`backend/app/schemas.py`), added SQLite migration support in `migrate_missing_columns` (`backend/app/core/init_db.py`), and applied `ALTER TABLE transactions ADD COLUMN IF NOT EXISTS ...` to live PostgreSQL (`finora_postgres_test`):

- `subcategory` (`VARCHAR(100)`, nullable, indexed)
- `classification_source` (`VARCHAR(40)`, nullable, indexed): `deterministic_rule`, `verified_merchant`, `ml_suggestion`, `gemini_suggestion`, `user_correction`, `manual_review`
- `is_business` (`BOOLEAN`, default `False`)
- `ai_suggestion_status` (`VARCHAR(20)`, nullable, indexed): `pending`, `confirmed`, `rejected`, `abstained`, or `null`

Updated `TransactionCorrectionIn` and added `BulkTransactionCorrectionIn` (`backend/app/schemas.py`) supporting `subcategory`, `is_business`, `ai_action` (`confirm` | `reject`), and `confirm_direction` (`INCOME` | `EXPENSE` | `TRANSFER` | `REFUND`).

### Database Migration State & Record Preservation
- **SQLite (`finora.db`)**: Columns `['subcategory', 'classification_source', 'is_business', 'ai_suggestion_status']` verified present via `PRAGMA table_info(transactions)`; `44` existing transaction rows preserved.
- **PostgreSQL (`finora_postgres_test`)**: Columns `['ai_suggestion_status', 'classification_source', 'is_business', 'subcategory']` verified present via `information_schema.columns`; `15` existing transaction rows preserved.

---

## 2. Unified Ingestion, Categorization Provenance & Indian Merchant Intelligence

- **Unified Ingestion** (`backend/app/services/pipeline.py` `ingest_transaction` and `backend/app/services/__init__.py` `import_csv`):
  - Both pathways populate `classification_status`, `classification_source`, `subcategory` (via deterministic `derive_subcategory`), `currency`, `reference_id`, `is_business`, and `ai_suggestion_status` consistently.
  - Neither ML V2 nor Gemini can alter `amount`, `currency`, `transaction_date`, `user_id`, or authoritative `classification_status` / direction.
- **Expanded Indian Merchant Registry** (`backend/app/intelligence/data/merchant_registry_v1.json`) & **Indian Narration Heuristics** (`backend/app/services/pipeline.py`):
  - Added canonical Indian merchants & aliases including *Adyar Ananda Bhavan* (`a2b`), *Nilgiris*, *MSEDCL* (`mahadiscom`, `mahavitaran`), *ACT Fibernet* (`atria convergence`, `actcorp`), *Disney+ Hotstar* (`novi digital`), *BigBasket*, *IRCTC*, *NHAI FASTag*, *Tata 1mg*, *PharmEasy*, *Nykaa*, and *MakeMyTrip*.
  - Added Indian banking narration keyword heuristics without ever inferring transaction direction from merchant name alone.

---

## 3. Review, Correction & Transaction Detail Intelligence APIs

Implemented in `backend/app/main.py`:

- **`POST /api/v1/transactions/{transaction_id}/correct`**: Supports `clean_merchant`, `category`, `subcategory`, `is_business`, `ai_action` (`confirm`/`reject`), `confirm_direction` (promoting `NEEDS_REVIEW` to `INCOME`/`EXPENSE`/`TRANSFER`/`REFUND`), and `apply_to_historical`, setting `classification_source="user_correction"` and `confidence=1.00`.
- **`POST /api/v1/transactions/bulk-correct`**: User-scoped atomic bulk correction endpoint (up to 200 transaction IDs per call, `403` on cross-user access, `404` on missing IDs).
- **`GET /api/v1/transactions/{transaction_id}/intelligence`**: Returns original narration, normalized merchant & registry resolution metadata, amount, currency, direction, category/subcategory, `is_business`, payment rail, account, `reference_id`, refund linkage, recurring status, latest `ShadowPredictionLog` ML prediction (or `null`), Gemini evidence summary (or `null`), `ai_suggestion_status`, review status, confidence, and provenance.

---

## 4. SQL-Aggregated Transaction Analytics

Implemented in `backend/app/services/transaction_analytics.py` and wired in `backend/app/main.py` (registered before `/{transaction_id}`):

- **`GET /api/v1/transactions/summary`**: SQL `COUNT`/`SUM`/`CASE`/`GROUP BY` aggregation separated strictly by `currency`, excluding `TRANSFER` and `NEEDS_REVIEW` from spend/income totals, offsetting gross expense by `REFUND` totals (clamped `>= 0`), and including `category_breakdown`, `uncategorized_count`, `needs_review_count`, and `ai_pending_count`.
- **`GET /api/v1/transactions/merchants`**: SQL-aggregated per-merchant spend, refund, net spend, count, primary category, last date, and recurring flag.
- **`GET /api/v1/transactions/merchants/{merchant_name}`**: Per-merchant multi-currency summary, category/subcategory breakdown, and recent transactions.
- **`GET /api/v1/transactions/payment-rails`**: SQL-aggregated breakdown across UPI, IMPS, NEFT, RTGS, POS, BILLPAY, Card, ACH, etc.

---

## 5. 160-Row Independent Unseen Indian Holdout Evaluation

Generated `backend/tests/test_data/holdout_indian_eval_160.csv` after all production code changes were complete, with **0 narration overlap** against `FINORA_Chennai_Bank_Statement_250.csv` and `independent_indian_eval_220.csv`. It was never used to tune merchant aliases, rules, prompts, or thresholds.

*Disclosure: These 160 rows are constructed Indian bank-style test narrations, not live customer bank statements.*

### Summary Comparison

- **Deterministic Direction Accuracy**: `159 / 160` (**99.4%**)
- **Gemini (`gemini-3.5-flash-lite`)**: `19` calls, `19` succeeded (transient `503 UNAVAILABLE` retried cleanly), `0` errors.

| Method | Overall Accuracy | Known-Cat Acc (152) | Macro F1 (True Cats) | Abstention Rate |
|---|---:|---:|---:|---:|
| Deterministic Rules + Merchant Registry | 136 / 160 (85.0%) | 128 / 152 (84.2%) | **0.873** | 19 / 160 (11.9%) |
| ML V2 Shadow Classifier | 73 / 160 (45.6%) | 73 / 152 (48.0%) | **0.303** | 18 / 160 (11.2%) |
| Hybrid Pipeline (Deterministic + Gemini) | 143 / 160 (89.4%) | 139 / 152 (91.4%) | **0.909** | 4 / 160 (2.5%) |

### Per-Category Metrics & Off-Diagonal Confusions

#### 5.1 Deterministic Rules + Merchant Registry
| Category | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Agriculture | 1.000 | 1.000 | 1.000 | 3 |
| Food & Dining | 1.000 | 1.000 | 1.000 | 24 |
| Groceries | 1.000 | 0.810 | 0.895 | 21 |
| Healthcare | 1.000 | 0.786 | 0.880 | 14 |
| Income | 1.000 | 1.000 | 1.000 | 20 |
| Shopping | 1.000 | 0.615 | 0.762 | 13 |
| Subscription | 0.875 | 1.000 | 0.933 | 7 |
| Transfer | 1.000 | 0.833 | 0.909 | 6 |
| Transport | 0.941 | 0.800 | 0.865 | 20 |
| Travel | 1.000 | 0.667 | 0.800 | 6 |
| Uncategorized | 0.421 | 1.000 | 0.593 | 8 |
| Utilities | 1.000 | 0.722 | 0.839 | 18 |

Off-diagonal confusions (`true -> pred`): `Shopping -> Uncategorized` (5), `Transport -> Transportation` (4), `Groceries -> Uncategorized` (3), `Healthcare -> Health & Fitness` (3), `Utilities -> Uncategorized` (2), `Utilities -> Transportation` (2), `Travel -> Transportation` (2), `Groceries -> Subscription` (1), `Utilities -> Transport` (1), `Transfer -> Uncategorized` (1).

#### 5.2 ML V2 Shadow Classifier (`run_shadow_prediction_v2`)
| Category | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Agriculture | 0.167 | 1.000 | 0.286 | 3 |
| Food & Dining | 0.760 | 0.792 | 0.776 | 24 |
| Groceries | 0.938 | 0.714 | 0.811 | 21 |
| Healthcare | 0.000 | 0.000 | 0.000 | 14 |
| Income | 0.769 | 1.000 | 0.870 | 20 |
| Shopping | 0.000 | 0.000 | 0.000 | 13 |
| Subscription | 0.000 | 0.000 | 0.000 | 7 |
| Transfer | 0.000 | 0.000 | 0.000 | 6 |
| Transport | 0.000 | 0.000 | 0.000 | 20 |
| Travel | 0.000 | 0.000 | 0.000 | 6 |
| Uncategorized | 0.000 | 0.000 | 0.000 | 8 |
| Utilities | 0.889 | 0.889 | 0.889 | 18 |

Top off-diagonal confusions (`true -> pred`): `Transport -> Transportation` (13), `Healthcare -> Health & Fitness` (8), `Shopping -> Uncategorized` (6), `Transport -> Uncategorized` (5), `Subscription -> Software & Subscriptions` (5), `Transfer -> Financial Services` (5), `Healthcare -> Uncategorized` (4), `Travel -> Transportation` (4), `Uncategorized -> Agriculture` (4), `Groceries -> Agriculture` (3).

#### 5.3 Hybrid Pipeline (Deterministic + Gemini `gemini-3.5-flash-lite`)
| Category | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Agriculture | 1.000 | 1.000 | 1.000 | 3 |
| Food & Dining | 1.000 | 1.000 | 1.000 | 24 |
| Groceries | 0.909 | 0.952 | 0.930 | 21 |
| Healthcare | 1.000 | 0.786 | 0.880 | 14 |
| Income | 1.000 | 1.000 | 1.000 | 20 |
| Shopping | 0.867 | 1.000 | 0.929 | 13 |
| Subscription | 0.875 | 1.000 | 0.933 | 7 |
| Transfer | 1.000 | 1.000 | 1.000 | 6 |
| Transport | 0.941 | 0.800 | 0.865 | 20 |
| Travel | 1.000 | 0.667 | 0.800 | 6 |
| Uncategorized | 1.000 | 0.500 | 0.667 | 8 |
| Utilities | 1.000 | 0.833 | 0.909 | 18 |

Off-diagonal confusions (`true -> pred`): `Transport -> Transportation` (4), `Healthcare -> Health & Fitness` (3), `Utilities -> Transportation` (2), `Travel -> Transportation` (2), `Uncategorized -> Shopping` (2), `Uncategorized -> Groceries` (2), `Groceries -> Subscription` (1), `Utilities -> Transport` (1).

---

## 6. Verification & Regression Results

- **Complete SQLite Pytest Suite (`AI_ENABLED=false`)**: Exit code `0` — `153 passed, 4 skipped, 0 failed` in `50.96s` (4 skipped are PostgreSQL-only concurrency tests when running against SQLite).
- **Live PostgreSQL Integration (`finora_postgres_test`)**: Exit code `0` — `6 passed, 0 failed` (`test_postgresql_live.py` 4/4 + `test_phase2_transaction_intelligence.py` 2/2).
- **Frontend Production Build (`frontend/npm run build`)**: Exit code `0` — Next.js 16.4.6 (Turbopack) + TypeScript check succeeded.

---

## 7. Known Limitations

1. **Taxonomy Label Drift**: `merchant_registry_v1.json` and ML V2 emit `Transportation`, `Health & Fitness`, and `Software & Subscriptions`, whereas `pipeline.py` heuristics emit `Transport`, `Healthcare`, and `Subscription`. This accounts for 7 of 17 Hybrid off-diagonal errors and 26 of ML V2's errors.
2. **Constructed Evaluation Data**: `holdout_indian_eval_160.csv` consists of synthetic Indian bank-style narrations rather than live customer bank statements.
3. **ML V2 Remains Shadow-Only**: Per Phase 2 rules, ML V2 was not retrained and remains strictly observational.
