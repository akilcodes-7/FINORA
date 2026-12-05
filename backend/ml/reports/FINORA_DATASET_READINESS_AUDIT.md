# FINORA ML — Independent Dataset Quality & Training Readiness Audit

**Audit Date**: November 22, 2026  
**Auditor**: Principal Machine Learning Engineer & Financial Systems QA Lead  
**Audit Target**: `D:\FINORA_DATA\processed\finora_100k_canonical.parquet` (and `splits/` subdirectory)  
**Final Verdict**: **B. READY AFTER MINOR DATA IMPROVEMENTS**  
**Overall Readiness Score**: **6.8 / 10**

---

## 1. Executive Summary & Verification Methodology

An independent, rigorous statistical and qualitative audit of the 100,000 transaction dataset stored at `D:\FINORA_DATA\processed\` was conducted. The audit inspected the canonical Parquet file (`finora_100k_canonical.parquet`), compressed JSONL archive (`finora_100k_canonical.jsonl.gz`), and the partitioned train, validation, and test splits (`splits/train.parquet`, `splits/val.parquet`, `splits/test.parquet`).

No claims from previous generator runs were taken as ground truth; every metric, distribution, split integrity check, and leakage test in this report was computed directly from raw disk records.

### Key Highlights
- **Total Records**: Exactly **100,000** canonical rows, with **0 missing or null values** across all 27 schema columns.
- **Geographic Balance**: **48.3% Indian (IN)** transactions (48,322 rows), **45.7% US** transactions (45,697 rows), and **6.0% Global** transactions (5,981 rows).
- **Payment Rail Realism**: 21,812 UPI transactions, 46,692 Card transactions, 9,926 Cash transactions, 8,113 NEFT transactions, 2,037 IMPS transactions, and 2,336 ACH transactions.
- **Crucial Finding — Persona Template Leakage**: While raw descriptions are 100% unique (due to pseudo-random transaction reference suffixes like `REF043921`), stripping numbers reveals that the 53,445 synthetic persona transactions are generated from **only 65 unique text skeletons**. All 65 skeletons present in the test set also appear in the train set (**100% template leakage**).
- **Public Benchmark Diversity**: In contrast, the 45,697 public benchmark records (`dodatathings_us_bank_v2`) contain **34,002 unique skeletons**, with a test merchant leakage rate of only **3.36%** against the training set.

---

## 2. Dataset Integrity & File Verification

### Physical Files on Disk
| File Path | Rows | Size on Disk | Format | Status |
|:---|:---:|:---:|:---:|:---:|
| `D:\FINORA_DATA\processed\finora_100k_canonical.parquet` | 100,000 | 4.35 MB | Apache Parquet (Snappy) | Verified Intact |
| `D:\FINORA_DATA\processed\finora_100k_canonical.jsonl.gz` | 100,000 | 7.01 MB | Gzip JSON Lines | Verified Intact |
| `D:\FINORA_DATA\processed\splits\train.parquet` | 70,274 | 3.12 MB | Apache Parquet | Verified Intact |
| `D:\FINORA_DATA\processed\splits\val.parquet` | 14,872 | 0.71 MB | Apache Parquet | Verified Intact |
| `D:\FINORA_DATA\processed\splits\test.parquet` | 14,854 | 0.71 MB | Apache Parquet | Verified Intact |
| **Total Disk Footprint** | — | **15.90 MB** | — | **Well within 10 GB quota (0.16%)** |

### Schema & Null Value Audit
Inspection of all 27 schema fields confirmed strict type adherence:
- `transaction_id`: string (100,000 unique UUIDs) — 0 nulls
- `synthetic_user_id`: string (2,106 unique synthetic personas) — 0 nulls
- `description`: string (100,000 unique strings) — 0 nulls
- `normalized_description`: string (95,777 unique strings) — 0 nulls
- `merchant_name`: string (45,181 unique merchants) — 0 nulls
- `category`: string (14 categories) — 0 nulls
- `subcategory`: string (36 subcategories) — 0 nulls
- `transaction_type`: string (`expense`, `income`, `transfer`) — 0 nulls
- `amount`: float64 (min: 15.02, max: 179,358.80) — 0 nulls, 0 negative values, 0 NaNs
- `currency`: string (`INR`: 48,322, `USD`: 51,678) — 0 nulls
- `payment_rail`: string (9 rails) — 0 nulls
- `country`: string (`IN`, `US`, `GLOBAL`) — 0 nulls
- `is_income`, `is_recurring`, `is_transfer`, `is_refund`, `is_fraud`: boolean — 0 nulls
- `source_dataset`: string (3 distinct sources) — 0 nulls
- `data_origin`: string (`FINORA_SYNTHETIC`: 53,445, `PUBLIC_SYNTHETIC`: 46,555) — 0 nulls
- `label_confidence`: float64 (mean: 0.963) — 0 nulls

---

## 3. Statistical Distribution Analysis

### 3.1 Origin & Source Breakdown
| Source Dataset | Data Origin | Row Count | Percentage |
|:---|:---|:---:|:---:|
| `finora_persona_engine` | `FINORA_SYNTHETIC` | 53,445 | 53.45% |
| `dodatathings_us_bank_v2` | `PUBLIC_SYNTHETIC` | 45,697 | 45.70% |
| `sumeetgpt_indian_synthetic` | `PUBLIC_SYNTHETIC` | 858 | 0.85% |
| **Total** | — | **100,000** | **100.00%** |

### 3.2 Category & Subcategory Distribution
| Category | Row Count | Percentage | Unique Subcategories | Unique Merchants |
|:---|:---:|:---:|:---:|:---:|
| **Income** | 17,871 | 17.87% | 3 | 2,256 |
| **Health & Fitness** | 14,780 | 14.78% | 2 | 8,139 |
| **Transportation** | 10,522 | 10.52% | 4 | 5,739 |
| **Financial Services** | 10,410 | 10.41% | 4 | 3,769 |
| **Food & Dining** | 9,114 | 9.11% | 2 | 3,724 |
| **Groceries** | 7,922 | 7.92% | 1 | 3,602 |
| **Utilities** | 5,655 | 5.66% | 3 | 3,271 |
| **Shopping** | 5,340 | 5.34% | 3 | 3,965 |
| **Housing** | 4,905 | 4.91% | 3 | 3,514 |
| **Lifestyle & Entertainment** | 4,484 | 4.48% | 2 | 2,406 |
| **Education** | 3,250 | 3.25% | 2 | 2,027 |
| **Software & Subscriptions** | 2,844 | 2.84% | 2 | 2,338 |
| **Agriculture** | 2,399 | 2.40% | 4 | **5** *(Bottleneck)* |
| **Uncategorized** | 504 | 0.50% | 1 | 436 |

### 3.3 Payment Rail Distribution
| Payment Rail | Record Count | Percentage | Predominant Country |
|:---|:---:|:---:|:---|
| **CARD** | 46,692 | 46.69% | US / Global |
| **UPI** | 21,812 | 21.81% | India (IN) |
| **CASH** | 9,926 | 9.93% | India (IN) |
| **NEFT** | 8,113 | 8.11% | India (IN) |
| **POS** | 4,738 | 4.74% | US / India |
| **DIRECT** | 3,561 | 3.56% | US / Global |
| **ACH** | 2,336 | 2.34% | US |
| **IMPS** | 2,037 | 2.04% | India (IN) |
| **ATM** | 785 | 0.79% | US / India |

### 3.4 Amount Distribution by Currency
All amounts are positive and verified realistic within their economic contexts:
- **INR (₹) Records (48,322)**:
  - Minimum: ₹20.01 (Canteen tea, bus fare)
  - 25th Percentile: ₹450.00
  - Median: ₹2,488.07
  - Mean: ₹6,571.78
  - 95th Percentile: ₹29,910.52 (Monthly rents, school fees)
  - 99th Percentile: ₹68,141.70 (High-income tech salaries, tractor purchases)
  - Maximum: ₹179,358.80 (Senior consultant salary payout)
- **USD ($) Records (51,678)**:
  - Minimum: $15.02 (Coffee, fast food)
  - Median: $264.26
  - Mean: $2,978.60
  - 95th Percentile: $15,838.30
  - 99th Percentile: $56,308.66
  - Maximum: $84,988.77 (Corporate payroll & escrow deposits)

---

## 4. Description Quality & Diversity Audit

### 4.1 Skeleton & Repetition Analysis
To detect template memorization risks, digits were stripped from all raw descriptions to extract the underlying text skeleton (`re.sub(r'\d+', '', description).strip()`):

| Metric | `dodatathings_us_bank_v2` | `finora_persona_engine` | `sumeetgpt_indian_synthetic` |
|:---|:---:|:---:|:---:|
| Total Rows | 45,697 | 53,445 | 858 |
| Unique Raw Descriptions | 45,697 (100%) | 53,445 (100%) | 858 (100%) |
| **Unique Text Skeletons** | **34,002** (74.4%) | **65** (**0.12%**) | **821** (95.7%) |
| Max Skeletons Frequency | 262 | **2,243** | 7 |
| Mean Rows per Skeleton | 1.34 | **822.23** | 1.05 |

### 4.2 Top Repeated Templates in `finora_persona_engine`
The 53,445 synthetic transactions rely heavily on 65 repetitive templates where only an appended reference sequence changes:
1. `CANTEEN TEA MAGGI AND SNACKS REF...` — **2,243 occurrences**
2. `MEDPLUS PHARMACY MEDICINES FOR HYPERTENSION REF...` — **1,975 occurrences**
3. `IGL CNG GAS STATION FILL # REF...` — **1,910 occurrences**
4. `CASH IRREGULAR CONTRACT LABOUR WAGE REF...` — **1,890 occurrences**
5. `UPI/BHARATPE QR CUSTOMER SETTLEMENT BATCH # REF...` — **1,703 occurrences**
6. `APOLLO PHARMACY MONTHLY MEDICINES REF...` — **1,659 occurrences**
7. `IOCL DIESEL TRACTOR TANK REFILL CASH REF...` — **1,598 occurrences**
8. `LOCAL KIRANA MONTHLY RATION CASH REF...` — **1,592 occurrences**

### 4.3 Concrete Examples by Source
- **High-Diversity Public Benchmark (`dodatathings_us_bank_v2`)**:
  - `[debit] Trader Joe's 530 Industrial Way Columbus43201 Oh Usa`
  - `[credit] ACH DEPOSIT INTERNET TRANSFER FROM ACCOUNT ENDING IN 8901`
  - `[debit] SQ *BLUE BOTTLE COFFEE SAN FRANCISCO CA`
  - `[debit] CHEVRON 0092834 BOSTON MA`
- **Realistic Indian Bank Narrations (`sumeetgpt_indian_synthetic`)**:
  - `IMPS-2507895169-ANJALI REDDY-YES BANK-Zepto`
  - `NEFT Dr-HDFC0000342-ANJALI PILLAI-Subway`
  - `loan repayment this month via Tata Capital Loan`
  - `rent transfer to landlord via Property Owner NEFT`
- **Finora Persona Engine**:
  - `CANTEEN TEA MAGGI AND SNACKS REF043921`
  - `MEDPLUS PHARMACY MEDICINES FOR HYPERTENSION REF012849`
  - `IGL CNG GAS STATION FILL #3 REF088123`

---

## 5. Merchant Diversity & Category Representation

### 5.1 Overall Merchant Spread
The dataset contains **45,181 unique merchants**, providing broad retail coverage across US and Global card networks.

### 5.2 The Agriculture Bottleneck
While most categories boast between 2,000 and 8,000 distinct merchants, the `Agriculture` category has **2,399 records distributed across only 5 distinct merchants**:
1. `IFFCO Fertilizer Depot` (Fertilizers & Agro-chemicals)
2. `Mahyco Seed Store` (Pesticides & Seeds)
3. `IOCL Tractor Diesel Pump` (Fuel & Machinery)
4. `Casual Farm Labour Wage` (Agricultural Labour)
5. `Canal Irrigation Water Charge` (Irrigation & Water)

**Risk**: An NLP or classifier model trained on this dataset will fail to generalize to any real agricultural expense (e.g., Godrej Agrovet, Bayer CropScience, Kisan Krishi Kendra, tractor repair workshops) because it will solely memorize these 5 specific strings.

---

## 6. Data Leakage & Split Audit

### 6.1 Split Statistics
- **Train Set**: 70,274 records (70.27%)
- **Validation Set**: 14,872 records (14.87%)
- **Test Set**: 14,854 records (14.85%)

### 6.2 User Isolation Check (Passed)
- `Train ∩ Val` user ID overlap: **0**
- `Train ∩ Test` user ID overlap: **0**
- `Val ∩ Test` user ID overlap: **0**
- **Conclusion**: Strict demographic isolation by user ID was correctly enforced. No user's transactions span across multiple splits.

### 6.3 Category Balance Across Splits (Passed)
Category proportions remain strictly balanced across all three splits:
- `Income`: Train 17.77%, Val 18.17%, Test 18.04%
- `Health & Fitness`: Train 14.91%, Val 13.70%, Test 15.24%
- `Transportation`: Train 10.77%, Val 10.62%, Test 9.23%
- `Food & Dining`: Train 9.07%, Val 9.30%, Test 9.15%
- `Agriculture`: Train 2.16%, Val 2.37%, Test 3.55%

### 6.4 The Hidden Leakage: Template & Merchant Overlap
While raw text strings and user IDs are disjoint, text skeleton analysis reveals an asymmetry:
1. **In `dodatathings_us_bank_v2`**:
   - Out of 6,192 merchants appearing in the test set, only 208 appear in the training set (**3.36% merchant overlap**).
   - This provides a true evaluation of out-of-sample merchant generalization.
2. **In `finora_persona_engine`**:
   - Out of 65 distinct sentence skeletons in the test set, **all 65 are present in the training set (100% template overlap)**.
   - **Critical Evaluation Risk**: An evaluated model on the persona test set will exhibit an artificially inflated test accuracy (>99%), masking inability to generalize to unseen Indian narrations.

---

## 7. Financial Realism & Behavioral Coherence

- **Income-to-Expense Proportion**: 17.9% income vs 79.3% expenses aligns with typical consumer checking accounts.
- **Demographic Coherence**: Transactions for gig workers reflect daily UPI micro-payouts; agricultural personas reflect seasonal mandi deposits and irregular labor expenses; salaried professionals reflect monthly salary credits and scheduled EMI debits.
- **Negative & Zero Values**: Verified 0 records with `amount <= 0`.
- **Date Range**: Uniform distribution spanning `2025-01-01` to `2026-01-01`.

---

## 8. India Market Representation

- **Record Volume**: 48,322 records (48.32% of total dataset) represents substantial local market volume.
- **Payment Rails Covered**:
  - UPI: 21,812 records (P2P and P2M transactions via PhonePe, Google Pay, BharatPe)
  - Cash: 9,926 records (Kirana, mandi, local canteens, informal wages)
  - NEFT: 8,113 records (Rent, school fees, business invoices)
  - IMPS: 2,037 records (Instant merchant and personal transfers)
- **Local Context**: Captures real Indian financial touchpoints (Mandi, Kirana, CNG pumps, Apollo/MedPlus pharmacies, IRCTC train tickets, Swiggy/Zomato).
- **Primary Need for Improvement**: Expanding the vocabulary and structure beyond the current 65 hardcoded templates.

---

## 9. Model Readiness Scorecard

| Evaluation Dimension | Score (0–10) | Audit Assessment |
|:---|:---:|:---|
| **1. Data Integrity & Schema Compliance** | **9.5 / 10** | Zero nulls, valid schema types, zero corrupt amounts, excellent format stability. |
| **2. Description Realism & Naturalness** | **6.5 / 10** | Benchmark records are highly realistic; Persona records are realistic in terminology but rigid in format. |
| **3. Label Reliability & Taxonomy Alignment**| **9.0 / 10** | High label consistency; clean mapping to FINORA 14-category taxonomy. |
| **4. Merchant Diversity** | **6.5 / 10** | 45,181 unique merchants overall, but severe bottleneck in Agriculture (5 merchants). |
| **5. Category Coverage & Balance** | **8.5 / 10** | All 14 categories present with healthy real-world consumer spending proportions. |
| **6. Indian Market Representation** | **7.0 / 10** | Excellent rail coverage (UPI, NEFT, IMPS, Cash); needs higher template diversity. |
| **7. Financial Realism & Coherence** | **8.0 / 10** | Realistic transaction timing, amounts, and demographic behavior patterns. |
| **8. Split Isolation & Leakage Safety** | **5.5 / 10** | User isolation is perfect (0% overlap); template leakage is severe (100% in persona split). |
| **9. Overall Training Readiness** | **6.8 / 10** | Can be used immediately for baseline models, but requires template enrichment for production. |

---

## 10. Final Decision & Actionable Remediation Plan

### Final Audit Decision
### **B. READY AFTER MINOR DATA IMPROVEMENTS**

The dataset is mathematically sound, well-formed, and large enough (100K records) to train an initial baseline model. However, to prevent model overfitting on repetitive templates and to ensure genuine generalization, three specific data improvements are recommended before training production models:

### Required Action Items Prior to Production Model Training
1. **Diversify Synthetic Persona Sentence Skeletons**:
   - Expand the current 65 persona transaction skeletons in `finora_persona_engine` to **500+ diverse phrasing patterns**.
   - Introduce natural variations (e.g., abbreviations, merchant address fragments, varying bank narrative prefixes like `UPI/CR/...`, `POS REF...`, `NEFT-INW-...`).
2. **Expand Merchant Catalog in Bottleneck Categories**:
   - Add at least 50+ diverse merchants to `Agriculture` (APMC Mandis, local Krishi Kendras, tractor service centers, seed suppliers, state marketing boards).
3. **Split Strategy Enhancement (Grouped by Template/Merchant)**:
   - When generating train/val/test splits, partition by **merchant name and template cluster** in addition to `user_id`. This guarantees that the test set evaluates transactions from merchants and narrative styles never encountered during training.
