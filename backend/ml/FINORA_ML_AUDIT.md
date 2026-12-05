# FINORA Machine Learning System Audit
**Date**: November 2026  
**Auditor**: Principal Machine Learning Engineer & Financial AI Architect  
**Status**: COMPLETED — BASELINE LIMITATIONS IDENTIFIED

---

## 1. Executive Summary

FINORA's previous machine learning footprint consisted of a minimal, research-only prototype in `backend/ml/`. While structurally sound in its separation of concerns (raw data, preparation, training, evaluation, and inference), it suffered from critical data scale, taxonomy fragmentation, and feature limitations that capped its real-world effectiveness:

- **Historical Performance**:
  - Test Accuracy: **43.46%**
  - Test Macro-F1: **0.4237**
  - Status: `research_only` (never activated in production; `production_active_version: null`)
- **Primary Root Causes Identified**:
  1. **Extreme Data Scarcity**: Trained on an isolated synthetic dataset of only **970 rows** across **21 fine-grained classes** (~46 rows per class).
  2. **Taxonomy Over-Fragmentation**: The 21 classes had significant semantic overlap (e.g., "Food and Beverage" vs "Restaurants" vs "Food Delivery"; "Shopping" vs "Online Shopping"; "Entertainment" vs "Streaming Services").
  3. **Disjoint Split Penalty on Small Data**: When evaluated under a merchant-grouped disjoint split (to prevent data leakage), the model encountered previously unseen merchant tokens and lacked the sample diversity to generalize.
  4. **Uncalibrated Confidence & Disconnected Inference**: Inference explicitly refused to classify unless an uncalibrated confidence threshold (>0.75) was met, causing high abstention rates, while the primary transaction pipeline in `backend/app` defaulted to basic substring rules rather than invoking the model.

---

## 2. Inventory of Existing ML Assets

### 2.1 Dataset Registry (`backend/ml/data/registry.yaml`)
- Contained 4 dataset candidate references:
  1. `sumeetgpt_indian_transaction_categorization_synthetic`: 970 rows, 21 classes, MIT license. Approved for prototype only.
  2. `karthik_eswar_duplicate_indian_synthetic`: 810 rows, duplicate of above. Rejected.
  3. `dodatathings_us_bank_transaction_categories`: 16,000 rows US statement formats. Marked `pending_review`.
  4. `rupeeroast_adapted_indian_transactions`: Unclear licensing. Marked `unclear`.

### 2.2 Feature Engineering & Training (`backend/ml/training/train_categorizer.py`)
- Used `TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2)` or word n-grams `(1, 2)`.
- Model: `LogisticRegression(max_iter=1000, class_weight="balanced")`.
- Split logic: `grouped_split` keeping merchant or template groups strictly disjoint between train and test.

### 2.3 Model Artifacts & Registry (`backend/ml/models/registry.json`)
- Artifacts stored under `backend/ml/artifacts/transaction_categorizer/tfidf_logreg_char_20261122T122007Z/`.
- File size: 2.58 MB `model.joblib`.
- Inactive in production (`production_active_version: null`).

### 2.4 Inference Service (`backend/ml/inference/categorizer.py`)
- Evaluated `predict_proba`.
- Enforced a hard review gate (`minimum_confidence=0.75`), abstaining to `"Uncategorized"` when confidence was below 75%.
- Due to log-loss multi-class probability dilution across 21 classes, probabilities rarely exceeded 0.75, resulting in massive abstention.

---

## 3. Gap Analysis & Architecture Evolution

| Dimension | Legacy Baseline | Target FINORA AI System |
| :--- | :--- | :--- |
| **Dataset Scale** | 970 records | **100,000+ validated records** (Milestone 1) |
| **Taxonomy** | 21 flat overlapping labels | **Hierarchical 12 Primary Categories + 42 Subcategories** |
| **Features** | Character-only or Word-only TF-IDF | **Hybrid Word + Char-WB + Text Length + Rail Signal Features** |
| **Model Architectures** | Single Logistic Regression | **Benchmark Word LogReg, Char LogReg, Hybrid Calibrated SGD/LinearSVC** |
| **Calibration** | Uncalibrated softmax probabilities | **Platt Scaling / Isotonic Probability Calibration** |
| **Production State** | Inactive (`null`), disconnected | **Active, loaded in-memory, integrated into transaction ingestion** |
| **Precedence** | Model disconnected from pipeline | **User Corrections $\rightarrow$ Canonical Rules $\rightarrow$ Calibrated ML $\rightarrow$ Review Queue** |

---

## 4. Remediation Plan

1. **Catalog & Provenance**: Formulate a comprehensive dataset catalog documenting legal provenance, licensing, and schema mappings.
2. **Standardized Taxonomy**: Deploy `FINORA Taxonomy v1` with essential/discretionary flags and subcategories.
3. **Dataset Engine**: Build an industrial synthetic generation engine with 250+ realistic merchant families, dynamic payment rails (UPI, IMPS, NEFT, ACH, POS, Wire, Card), realistic log-normal amount distributions, and synthetic user timelines.
4. **Data Leakage Elimination**: Strict merchant-group and user-group splitting to ensure unbiased holdout evaluation.
5. **Multi-Model Benchmark**: Train and benchmark baseline, character, and hybrid calibrated models on 100k+ records.
6. **Artifact Versioning & Registration**: Register winning candidate as active version in `registry.json`.
7. **End-to-End Verification**: Connect model inference directly to backend ingestion, verify fallback safety, and ensure all tests pass.
