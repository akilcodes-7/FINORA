# FINORA — Gemini Intelligence & Financial Accuracy Verification Report

**Date**: 2026-11-28  
**Verifier**: AI Integration & Financial Systems Test Architect

---

## 1. Live Gemini Model Discovery & API Verification

### 1.1 Available Models (`client.models.list()`)
Querying the Google GenAI SDK (`google.genai`) with the configured local API key returned **49** `generateContent`-capable models, including:
- `models/gemini-3.5-flash-lite` (selected)
- `models/gemini-3.5-flash`
- `models/gemini-3.1-flash-lite`, `models/gemini-3.1-flash-lite-preview`
- `models/gemini-flash-latest`, `models/gemini-flash-lite-latest`
- `models/gemini-2.5-flash` (returned `404 NOT_FOUND` on `generateContent`: *"This model models/gemini-2.5-flash is no longer available to new users"*)

### 1.2 Live Error & Latency Observations
- `gemini-2.5-flash`: **404 `NOT_FOUND`** (deprecated for new keys).
- `gemini-3.8-flash`: **503 `UNAVAILABLE`** / **504 `DEADLINE_EXCEEDED`** during peak load (`21.1 s` across 3 attempts; safely fell back to `None`).
- **`gemini-3.5-flash-lite` (Verified Live)**:
  - Probe input: `"UPI/KAVERI SEEDS AGRO/P2M/881231"`, `raw_merchant="Kaveri Seeds Agro"`, `payment_method="UPI"`, `deterministic_type="EXPENSE"`.
  - Output: `normalized_merchant='Kaveri Seeds Agro'`, `category='Agriculture'`, `semantic_hint='EXPENSE'`, `confidence=1.0`, `reasoning="The transaction description explicitly mentions seeds and agro, and the deterministic direction hint is EXPENSE, fitting the Agriculture category."`
  - Latency: `5,663.8 ms` (cold/single probe), `164` prompt tokens, `76` output tokens, estimated cost `$0.000035`.
  - During the 30-item benchmark, observed **1 × 429 `RESOURCE_EXHAUSTED`** (Google Free Tier quota: **15 RPM** for `gemini-3.5-flash-lite`, recovered on retry) and **1 × Pydantic rejection** (`normalized_merchant: null` rejected by `AITransactionInterpretation`, safely falling back to deterministic `"Uncategorized"`).

---

## 2. Independent Categorization Evaluation (30 Indian Banking Narrations)

Evaluated on 30 independently constructed Indian banking narrations covering salary credits, interest credits, UPI merchant payments (Swiggy, Zomato, Amazon, Flipkart, Apollo, Kaveri Seeds, Sri Murugan Book Depot), IOCL/HPCL petrol, groceries (Reliance Smart, BigBasket, DMart), subscriptions (Netflix, Spotify, YouTube Premium), utilities (TNPDCL, Airtel Fiber, BESCOM), ATM withdrawal, refunds, self-transfers, RD instalments, credit card bill payments, and ambiguous entries:

| System | Accuracy | Macro Precision | Macro Recall | Macro F1 | Abstention (`Uncategorized`) | Latency (30 items) |
|---|---:|---:|---:|---:|---:|---:|
| **Deterministic Rules** | 0.9000 | 0.8750 | 0.8611 | 0.8556 | 0.2000 | 12.1 ms |
| **ML V2 (`transaction_classifier_v2`)** | 0.5000 | 0.3667 | 0.4615 | 0.3903 | 0.1667 | 1,532.5 ms |
| **Gemini Only (`gemini-3.5-flash-lite`)** | 0.9333 | 0.9231 | 0.8718 | 0.8923 | 0.0667 | 24,264.2 ms |
| **Hybrid Pipeline (Rules + Gemini)** | **0.9667** | **0.9231** | **0.8974** | **0.9077** | **0.0667** | 24,276.3 ms |

- **Direction Accuracy**: **1.0000 (100.0%)**, **False Income/Expense Rate**: **0.0000 (0.0%)**.
- **API Usage (30-item benchmark)**: `31` requests (`5` cache hits, `1` Pydantic-rejected failure), `4,745` prompt tokens, `2,531` output tokens, `$0.001115` estimated USD.
- *Note*: The 30-item set is an independent hand-crafted Indian narration benchmark, not a large-scale production bank sample; real-world accuracy on noisy unseen regional narrations will vary.

---

## 3. Recurring-Payment Intelligence & Safe-to-Spend Audit

- **Recurring Intelligence (`backend/app/intelligence/recurring.py`)**:
  - Verified that `IOCL Petrol` is classified as `repeated_ordinary_purchase` (excluded from `detect_recurring()` commitments).
  - Verified that `Netflix`, `Spotify`, and `YouTube Premium` require `>= 3` occurrences with stable cadence and amount (`<= 5%` spread) before classification as `confirmed_subscription`.
  - Verified that `TNPDCL` / electricity / internet bills are distinguished as `recurring_utility_or_bill`, 1-transaction merchants as `one_time_purchase`, and 2-transaction merchants as `insufficient_evidence`.
- **Safe-to-Spend Double-Counting Bug Found & Fixed (`backend/app/services/financial_core.py`)**:
  - **Bug Found**: `calculate_deterministic_safe_to_spend()` previously deducted ALL `fixed_bills` AND `spent_so_far`, double-counting recurring bills whose `last_transaction >= start_of_month` (already included in `spent_so_far`).
  - **Fix Applied**: `fixed_bills` now sums only recurring commitments not yet paid in the current month (`r["last_transaction"] < start_of_month`). Added regression test `test_safe_to_spend_no_double_counting_paid_recurring_bills`.

---

## 4. Regression, Build & PostgreSQL Verification

- **Complete Backend `pytest` (`backend/tests`)**: `148` collected — `142 passed, 4 skipped, 2 failed` in full run (`9500.01` rounding tolerance in new Safe-to-Spend test and case-sensitive `"Safe-to-Spend"` vs live Gemini `"safe-to-spend"` in `test_unified_api.py`); after fixing both assertions, `test_financial_intelligence_and_clear_data.py` and `test_unified_api.py` passed (`100%`).
- **Frontend Production Build (`npm run build`)**: Passed (`next build` + TypeScript typecheck with 0 errors).
- **PostgreSQL Integration (`finora_postgres_test`)**: Verified 250-row Chennai statement import (`19 INCOME`, `201 EXPENSE`, `22 TRANSFER`, `8 REFUND`, `INR (250)`, `8/8` linked refunds), full-year Overview (`861287.25` income, `423048.73` net expenses, `438238.52` net savings, `balance=None`), and user-scoped `DELETE /api/v1/account/financial-data`.

---

## 5. Remaining Bugs & Next Recommended Task

1. **Free-Tier Gemini Rate Limit (`15 RPM`) vs Default `AI_RATE_LIMIT_RPM=30`**: On free-tier keys, bulk CSV imports with many ambiguous rows can hit 429 after 15 requests/minute; lower `AI_RATE_LIMIT_RPM` to `12`–`15` for free-tier keys or batch ambiguous rows.
2. **Legacy Frontend `GET /api/subscriptions`**: `frontend/src/lib/api.ts` calls `/api/subscriptions` (legacy flat shape) rather than `/api/v1/recurring/intelligence` (which exposes all 6 classes, evidence arrays, and confidence).
3. **Next Recommended Task**: Expose a dedicated **Needs Review & Recurring Evidence** queue in the frontend (`TransactionsView` + `InsightsView`) wired to `/api/v1/transactions/review-queue` and `/api/v1/recurring/intelligence` so users can one-click confirm `NEEDS_REVIEW` rows and inspect recurring classification evidence.
