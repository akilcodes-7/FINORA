# FINORA — Independent Real-World-Style Transaction Intelligence Evaluation

**Date**: 2026-11-28  
**Model Under Evaluation**: Deterministic Engine + `transaction_classifier_v2` (Shadow) + `gemini-3.5-flash-lite` (Hybrid)  
**Dataset**: `backend/tests/test_data/independent_indian_eval_220.csv` (220 rows)

---

## 1. Dataset Provenance, Construction & Independence Limitations

### 1.1 Construction Method
To avoid circular evaluation against `FINORA_Chennai_Bank_Statement_250.csv` or training skeletons, we constructed an independent **220-row Indian bank-style evaluation dataset** (`independent_indian_eval_220.csv`) from **48 unseen narration templates** across Indian payment rails (`UPI`, `IMPS`, `NEFT`, `RTGS`, `ATM`, `POS`, `ACH`, `BILLPAY`, `NET_BANKING`) and regional Indian merchants (e.g., *Adyar Ananda Bhavan*, *Murugan Idli Shop*, *Chai Kings*, *Nilgiris*, *Spencers Retail*, *Kovai Pazhamudir Nilayam*, *MSEDCL*, *ACT Fibernet*, *Croma*, *Pothys*, *MedPlus*, *Fortis Hospital*, *Thyrocare*, *Coromandel Fertilizers*, *IFFCO Kisan*).
- **Exact description overlap with `FINORA_Chennai_Bank_Statement_250.csv`**: **0 / 220**.
- **Direction Distribution**: `INCOME`: 30, `EXPENSE`: 154, `TRANSFER`: 16, `REFUND`: 12, `NEEDS_REVIEW`: 8.

### 1.2 Independence Limitations (Explicit Disclosure)
- **Constructed Bank-Style Data, Not Live User Statements**: Because real customer bank statements contain PII and are unavailable in this repository, these 220 rows are hand-authored Indian bank-style narrations with independently assigned accounting ground-truth labels. They do not capture every bank's proprietary truncation quirks.
- **Partial Gemini Sampling**: Due to Google Free Tier's **15 RPM** limit on `gemini-3.5-flash-lite`, live Gemini interpretation was executed on **12 diverse unseen templates** (`~4.2s` pacing) rather than all 220 rows sequentially; the remaining un-sampled unfamiliar merchants retained deterministic `Uncategorized` abstention in the hybrid aggregate.

---

## 2. Evaluation Methodology

1. **Direction Resolution (`classify_statement_row`)**: Evaluated across `debit`/`credit` columns and raw positive/negative `amount` (for `NEEDS_REVIEW` rows without explicit direction).
2. **Category & Normalization**: Evaluated Deterministic Rules (`resolve_merchant_and_category`), ML V2 Shadow (`run_shadow_prediction_v2`), Gemini (`GeminiProvider`), and Hybrid Pipeline separately against pre-established ground-truth labels.
3. **Financial Integrity**: Imported the full 220-row CSV into an isolated SQLite database (`User 1` and `User 2`), re-imported for deduplication, and reconciled `analytics()` against direct expected sums.

---

## 3. Direction Confusion Matrix & Overall Metrics

### 3.1 Direction Classification (220 Rows)
- **Direction Accuracy**: **1.0000 (100.0%)**
- **False Income/Expense Classification Rate**: **0.0000 (0.0%)**
- **Refund & Transfer Classification Accuracy**: **100.0%** (`16/16` transfers, `12/12` refunds)

| Actual \ Predicted | `INCOME` | `EXPENSE` | `TRANSFER` | `REFUND` | `NEEDS_REVIEW` |
|---|---:|---:|---:|---:|---:|
| **`INCOME` (30)** | **30** | 0 | 0 | 0 | 0 |
| **`EXPENSE` (154)** | 0 | **154** | 0 | 0 | 0 |
| **`TRANSFER` (16)** | 0 | 0 | **16** | 0 | 0 |
| **`REFUND` (12)** | 0 | 0 | 0 | **12** | 0 |
| **`NEEDS_REVIEW` (8)** | 0 | 0 | 0 | 0 | **8** |

---

## 4. Category, Abstention & Per-Type Metrics

| System | Accuracy | Macro Precision | Macro Recall | Macro F1 | Abstention (`Uncategorized`) | Runtime (220 rows) |
|---|---:|---:|---:|---:|---:|---:|
| **Deterministic Rules** | 0.6136 | 0.8010 | 0.6362 | 0.6216 | 0.3909 (39.1%) | 56.8 ms |
| **ML V2 (`transaction_classifier_v2`)** | 0.5682 | 0.5374 | 0.5183 | 0.4872 | 0.1545 (15.5%) | 3,425.6 ms |
| **Hybrid Pipeline (Rules + 12-sample Gemini)** | **0.6591** | **0.8941** | **0.6771** | **0.6827** | **0.3455 (34.6%)** | 56.8 ms (rules) |

### Per-Transaction-Type Breakdown (Hybrid Pipeline)
| Transaction Type | Count | Direction Accuracy | Category Accuracy |
|---|---:|---:|---:|
| `INCOME` | 30 | 1.0000 | 1.0000 |
| `EXPENSE` | 154 | 1.0000 | 0.5649 |
| `TRANSFER` | 16 | 1.0000 | 1.0000 |
| `REFUND` | 12 | 1.0000 | 0.3333 |
| `NEEDS_REVIEW` | 8 | 1.0000 | 1.0000 (abstained) |

---

## 5. Failure Examples & Root Causes

1. **Unfamiliar Regional Indian Merchants**: Deterministic rules abstained (`Uncategorized`) on 39.1% of rows (e.g., *Adyar Ananda Bhavan*, *Murugan Idli Shop*, *Croma*, *MedPlus*, *Coromandel Fertilizers*) because they are absent from the static canonical dictionary.
2. **ML V2 Domain Gap (`0.5682` accuracy)**: `transaction_classifier_v2` was trained on synthetic templates and struggled on unseen regional Indian merchants, confirming why ML must remain in **Shadow Mode**.
3. **Unlinked Refunds (`12/12` unlinked)**: Because the 220-row fixture did not embed `vs ref <id>` inside refund narrations, all 12 refunds were preserved as unlinked refunds (`unlinked_refunds=12`) and safely offset aggregate expenses (`29,352.00 INR`) rather than inflating income.

---

## 6. Gemini Latency, Reliability & Cost Results (`gemini-3.5-flash-lite`)

Across 12 live unseen Indian narration calls:
- **Success Rate**: **12 / 12 (100%)**, **Failures / Fallbacks**: **0 (0.0%)**
- **P50 Latency**: **919.2 ms**
- **P95 Latency**: **6,906.9 ms** (includes initial cold-start TLS/client setup)
- **Token Usage & Cost**: `1,866` prompt tokens, `1,056` output tokens, **`$0.000457` USD** for 12 calls (**`~$0.0381` per 1,000 AI-routed transactions**). Because deterministic rules resolve ~61% of rows without calling Gemini, effective hybrid cost is **`~$0.015` per 1,000 statement rows**.

---

## 7. Financial Integrity Verification (Isolated SQLite DB)

- **Import 1**: `imported=220`, `duplicates=0`, `failed=0`, `currencies={'INR': 220}`, `type_counts={'INCOME': 30, 'EXPENSE': 154, 'TRANSFER': 16, 'REFUND': 12, 'NEEDS_REVIEW': 8}`.
- **Duplicate Re-import**: `imported=0`, `duplicates=220`.
- **Ledger Reconciliation (`analytics()`)**:
  - Expected Income: `₹16,42,727.50` | Actual: **`₹16,42,727.50`**
  - Expected Net Expenses (`gross - ₹29,352.00 refunds`): `₹2,07,290.00` | Actual: **`₹2,07,290.00`**
  - `needs_review_count=8` (excluded from income & expenses)
  - `total_ledger_entries=220`, `transaction_count=196` (`220 - 16 TRANSFER - 8 NEEDS_REVIEW`)
  - `balance=None` (not fabricated)
- **Cross-User Isolation (`User 2`)**: `transaction_count=0`, `total_income=0.00`.

---

## 8. Production-Readiness Assessment

- **Ledger & Direction Engine**: **Production-Ready** (`100.0%` direction accuracy, `0.0%` false income/expense rate, exact Decimal reconciliation, zero cross-user leakage).
- **Hybrid AI Categorization**: **Ready for Shadow/Assisted Operation with Paid-Tier Quota** — safe deterministic fallback works cleanly, and Gemini significantly improves unfamiliar Indian merchant categorization, but free-tier 15 RPM limits throughput on large uncached imports and ML V2 (`0.5682` accuracy) must remain in Shadow Mode.
