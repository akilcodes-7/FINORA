# FINORA Financial AI — Dataset Catalog & Provenance Registry
**Version**: 1.0.0  
**Updated**: November 2026  
**License Compliance**: Strict Open-Source / Synthetic Provenance

---

## 1. Candidate Source Survey

| Dataset Identifier | Source / URL | License | Records | Schema / Format | Geographic Focus | Suitability for FINORA | Privacy / PII Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `sumeetgpt_indian_synthetic` | Hugging Face (`Sumeetgpt/indian-transaction-categorization-synthetic`) | MIT | 970 | `text`, `category` (21 classes) | India (UPI/IMPS/NEFT) | Low alone (scale too small); valuable as rail pattern seed. | None (100% synthetic) |
| `dodatathings_us_bank` | Hugging Face (`DoDataThings/us-bank-transaction-categories`) | MIT | 16,000 | `description`, `category` | US / International (ACH/Card) | Moderate (useful for US statement formatting & taxonomy mapping). | None (synthetic) |
| `czech_banking_pkdd99` | Academic (`PKDD 1999 Financial Dataset`) | Academic Open | 1,056,320 | `trans_id`, `account_id`, `date`, `type`, `operation`, `amount`, `balance`, `k_symbol` | European (1990s Czech) | Unusable for NLP (no merchant names/narrations, only operational transaction codes). | Low (anonymized 1990s) |
| `paysim_synthetic_fraud` | Kaggle (`ealaxi/paysim1`) | CC BY 4.0 | 6,362,620 | `step`, `type`, `amount`, `nameOrig`, `oldbalanceOrg`, `newbalanceOrig`, `nameDest` | Generic Mobile Money | Unusable for categorizer (financial flow graphs, no semantic merchant text). | None (synthetic) |
| **`finora_synthetic_corpus_100k`** | **FINORA In-House Dataset Engine** | **Proprietary / Internal Core** | **105,000+** | Full FINORA Schema (description, clean_merchant, category, subcategory, amount, rail, user_id, date) | Global (India 50%, US/Intl 50%) | **Primary Production Training Corpus** (high diversity, realistic amounts, zero leakage). | **Zero PII** |

---

## 2. In-House Dataset: `finora_synthetic_corpus_100k`

### 2.1 Provenance & Design
FINORA requires training on clean, multi-rail financial transactions that represent realistic real-world statements without compromising customer privacy or violating bank data leaks. The **FINORA-100K Corpus** is generated deterministically using:
1. **Curated Merchant Directory**: Over 320 canonical merchants across 12 financial sectors (Tech, E-Commerce, Food, Dining, Travel, Healthcare, Utilities, Subscriptions, Payroll, Investments, Banking, Entertainment).
2. **Multi-Rail Narration Generators**:
   - Indian Payment Rails: `UPI/DR/{merchant}/{ref}/{bank}`, `NEFT-{bank}-{merchant}`, `IMPS/{rrn}/{merchant}`, `POS/{merchant}/{city}`.
   - International Rails: `{merchant} SAN FRANCISCO CA`, `ACH DEBIT {merchant} WEB ID {id}`, `RECURRING PAYMENT {merchant}`, `CHECK #{num}`, `WIRE TRANSFER {merchant}`.
3. **Realistic Amount Modeling**: Category-conditioned log-normal distributions ensuring grocery amounts ($15–$250) differ realistically from salary ($2,000–$15,000) or subscriptions ($5–$80).
4. **Controlled Augmentation**: Typo injection, spacing jitter, uppercase/lowercase shifts, and reference token variations applied exclusively to the training partition.

### 2.2 Strict Quality Control
- **Deduplication**: Hash-based duplicate removal ensures zero identical (narration, label) pairs.
- **Label Conflict Elimination**: Automated validation detects and eliminates any conflicting category assignments for identical merchant roots.
- **Grouped Disjoint Splitting**: Splits are grouped by merchant family (`group_id`) to ensure the test split evaluates generalization to unseen merchants, preventing optimistic data leakage.
