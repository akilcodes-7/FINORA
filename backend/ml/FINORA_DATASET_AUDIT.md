# FINORA Dataset Pipeline Audit
**Date**: November 2026  
**Auditor**: Principal Data Engineer & Financial ML Systems Architect  
**Status**: AUDIT COMPLETE — EXPANSION ARCHITECTURE ESTABLISHED

---

## 1. Existing Dataset Pipeline Inventory

Prior to this expansion, the FINORA repository contained:
1. **Raw Storage**:
   - `backend/ml/data/raw/sumeetgpt_indian_transaction_categorization_synthetic/`: 970 rows of synthetic Indian UPI/IMPS narrations (MIT License).
2. **Pipelines**:
   - `backend/ml/data/fetch_dataset.py`: Pinned single-source fetcher with SHA-256 integrity verification.
   - `backend/ml/data/prepare_dataset.py`: Basic tokenizer and grouped merchant splitter for 970 rows.
   - `backend/ml/datasets/generator.py`: Initial prototype generator based on retail and tech merchants.
3. **Taxonomy & Schemas**:
   - `backend/ml/taxonomy/taxonomy_v1.json`: Versioned 12-category hierarchical taxonomy.
4. **Hardware & Storage Status**:
   - Target disk location: `D:\FINORA_DATA\`
   - Available space: **61.62 GB** free
   - Strict operational limit: **10.0 GB** maximum

---

## 2. Identified Deficiencies for Real-World Financial Representation

1. **Monoculture of White-Collar / Urban Spending**:
   - Previous data focused almost entirely on e-commerce, coffee shops, ride-hailing, and digital SaaS subscriptions.
   - Zero coverage of agriculture, rural life, daily wage earners, informal sector businesses, manufacturing workers, or government pensioners.
2. **Absence of Real-World Public Benchmark Scale**:
   - 970 rows is insufficient for training robust generalized embeddings or n-gram models.
   - Ingestion of large public datasets (such as `DoDataThings/us-bank-transaction-categories-v2` with 68,000 rows) is necessary to anchor real-world banking statement syntax.
3. **Lack of Persona-Based Temporal Coherence**:
   - Previous synthetic attempts generated unlinked rows without user profiles, missing realistic salary-to-rent-to-grocery cycles.
4. **Missing Canonical Schema Fields**:
   - Earlier data lacked standardized flags for `is_income`, `is_recurring`, `is_transfer`, `is_refund`, `is_fraud`, `payment_rail`, `country`, `data_origin`, and `data_quality`.

---

## 3. Approved Expansion Strategy (100,000 Records)

- **Real & Public Benchmark Ingestion**: Download and normalize `DoDataThings v2` (68,000 rows) and `Sumeetgpt` (970 rows).
- **FINORA Multi-Persona Life Engine**: Synthesize ~32,000+ realistic, temporally linked transactions representing:
  - Farmers & agricultural workers (seeds, mandi sales, tractor fuel, KCC loans)
  - Daily wage laborers & construction workers
  - Street vendors & kirana store proprietors
  - Auto/taxi & delivery gig workers
  - Public servants, nurses, teachers & pensioners
  - Low-income & financially strained households
  - Wealthy multi-asset households
- **Format & Efficiency**: Process and store using Apache Parquet and zstandard compression under `D:\FINORA_DATA\`.
- **Zero Fabrication**: Clear separation of `REAL`, `PUBLIC_SYNTHETIC`, and `FINORA_SYNTHETIC`.
