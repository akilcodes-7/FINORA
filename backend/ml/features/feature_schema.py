"""
FINORA Transaction Classifier V2 - Feature Schema & Metadata Definition.

Documents the full schema of the structured V2 feature representation,
including provenance, inference-time availability, default/missing value handling,
and rigorous label-leakage risk analysis.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any

# Canonical V2 Feature Columns present in the versioned V2 Parquet dataset
V2_CORE_FEATURE_COLUMNS = [
    # Text Representations
    "raw_narration",
    "cleaned_narration",
    "normalized_merchant",
    "merchant_tokens",
    # Merchant Intelligence (Identity & Resolution)
    "canonical_merchant",
    "merchant_aliases",
    "is_known_merchant",
    "merchant_resolution_method",
    "merchant_confidence",
    "merchant_confidence_tier",
    # Transaction Context & Rail
    "detected_payment_rail",
    "banking_prefix",
    "transaction_direction",
    "context_tokens",
    # Composite Model-Ready Text
    "composite_feature_text",
]

# Detailed Feature Metadata Dictionary
FEATURE_METADATA: Dict[str, Dict[str, Any]] = {
    "raw_narration": {
        "dtype": "string",
        "description": "Verbatim, unedited banking transaction description / narration.",
        "source": "Statement / SMS / Bank Feed input.",
        "available_at_inference": True,
        "leakage_risk": "None. Raw user input with no target label exposure.",
        "missing_handling": "Empty string '' if None or missing."
    },
    "cleaned_narration": {
        "dtype": "string",
        "description": "Unicode NFKC normalized, lowercased narration with excess whitespace collapsed.",
        "source": "Syntactic normalization layer.",
        "available_at_inference": True,
        "leakage_risk": "None. Pure text hygiene.",
        "missing_handling": "Empty string ''."
    },
    "normalized_merchant": {
        "dtype": "string",
        "description": "Extracted core merchant text after removing payment rails, UTR codes, terminal IDs, and banking boilerplate.",
        "source": "backend.app.intelligence.merchant_normalizer",
        "available_at_inference": True,
        "leakage_risk": "None. Deterministic regex-based extraction from narration text.",
        "missing_handling": "Empty string '' for purely numeric or unparseable narrations."
    },
    "merchant_tokens": {
        "dtype": "string",
        "description": "Space-separated sequence of meaningful tokens remaining after boilerplate token filtering.",
        "source": "backend.app.intelligence.merchant_normalizer.tokens",
        "available_at_inference": True,
        "leakage_risk": "None. Sub-tokens derived solely from normalized text.",
        "missing_handling": "Empty string ''."
    },
    "canonical_merchant": {
        "dtype": "string",
        "description": "Canonical brand name resolved from FINORA Verified Merchant Registry, or '__UNKNOWN__' if unresolved.",
        "source": "backend.app.intelligence.merchants.resolve_merchant_identity",
        "available_at_inference": True,
        "leakage_risk": "Low. Encodes brand identity only (e.g., 'Swiggy', 'Uber', 'Shell'), NOT category label. Unresolved merchants remain '__UNKNOWN__' without artificial mapping.",
        "missing_handling": "'__UNKNOWN__' when not found in registry."
    },
    "merchant_aliases": {
        "dtype": "string",
        "description": "Pipe-separated list of known aliases associated with the resolved canonical merchant.",
        "source": "backend.app.intelligence.merchant_registry",
        "available_at_inference": True,
        "leakage_risk": "None. Derived from canonical brand registry; empty for unknown merchants.",
        "missing_handling": "Empty string ''."
    },
    "is_known_merchant": {
        "dtype": "boolean",
        "description": "Binary flag indicating whether the merchant was resolved in the canonical registry (confidence >= 0.70).",
        "source": "backend.app.intelligence.merchants.MerchantResolution.is_known",
        "available_at_inference": True,
        "leakage_risk": "None. Binary indicator of registry presence; does not encode category.",
        "missing_handling": "False."
    },
    "merchant_resolution_method": {
        "dtype": "string",
        "description": "Method utilized to resolve merchant: 'exact_canonical', 'alias_match', 'token_match', 'user_alias', or 'unresolved'.",
        "source": "backend.app.intelligence.merchants.MerchantResolution.method",
        "available_at_inference": True,
        "leakage_risk": "None. Provenance tag for resolution pathway.",
        "missing_handling": "'unresolved'."
    },
    "merchant_confidence": {
        "dtype": "float32",
        "description": "Confidence score of merchant identity resolution between 0.0 and 1.0.",
        "source": "backend.app.intelligence.merchants.MerchantResolution.confidence",
        "available_at_inference": True,
        "leakage_risk": "None. Numeric confidence score.",
        "missing_handling": "0.0."
    },
    "merchant_confidence_tier": {
        "dtype": "string",
        "description": "Categorical tier: 'HIGH' (>=0.9), 'MEDIUM' (0.7-0.9), 'LOW' (<0.7), 'NONE' (0.0).",
        "source": "Engineered from merchant_confidence",
        "available_at_inference": True,
        "leakage_risk": "None. Binned score.",
        "missing_handling": "'NONE'."
    },
    "detected_payment_rail": {
        "dtype": "string",
        "description": "Payment rail identified from narration syntax: UPI, POS, GATEWAY, NACH, NEFT, IMPS, CARD, ATM, ACH, or UNKNOWN.",
        "source": "backend.app.intelligence.merchant_normalizer.rail",
        "available_at_inference": True,
        "leakage_risk": "None. Inferred strictly from banking narration prefixes/patterns.",
        "missing_handling": "'UNKNOWN'."
    },
    "banking_prefix": {
        "dtype": "string",
        "description": "Specific banking narration prefix matched (e.g., 'UPI', 'NEFT', 'IMPS', 'NACH', 'POS', 'ATM', 'GATEWAY', 'ACH', 'NONE').",
        "source": "Syntactic prefix detector in normalizer",
        "available_at_inference": True,
        "leakage_risk": "None. Pure syntactic rail/channel indicator.",
        "missing_handling": "'NONE'."
    },
    "transaction_direction": {
        "dtype": "string",
        "description": "Polarity of transaction: 'debit', 'credit', or 'unknown'.",
        "source": "Inferred from DR/CR narration indicators, amount sign, or transaction metadata.",
        "available_at_inference": True,
        "leakage_risk": "Low. Polarity ('debit'/'credit') does not uniquely identify categories (credits can be Income, Shopping refund, or Transfer).",
        "missing_handling": "'unknown'."
    },
    "context_tokens": {
        "dtype": "string",
        "description": "Space-separated domain context keywords found in narration (e.g. loan, emi, salary, dividend, refund, fees, tax, bill, toll, fuel).",
        "source": "Domain keyword filter over cleaned narration",
        "available_at_inference": True,
        "leakage_risk": "Low. Extracted directly from input text tokens; does not expose external labels.",
        "missing_handling": "Empty string ''."
    },
    "composite_feature_text": {
        "dtype": "string",
        "description": "Structured namespaced string combining normalized merchant, rail, direction, resolution status, and context tokens for NLP/TF-IDF models.",
        "source": "Engineered composite builder",
        "available_at_inference": True,
        "leakage_risk": "None. Synthetic combination of non-leaking features using unambiguous token namespaces.",
        "missing_handling": "'__empty__'."
    }
}

# Critical Safety Invariant: Target Label Exclusion
LEAKAGE_EXCLUSION_RULES = [
    "MerchantRegistry.default_category MUST NEVER be included in feature extraction.",
    "Categorization rules or deterministic category predictions MUST NEVER be fed as features.",
    "Synthetic generator persona tags (demographic_occupation, demographic_household) MUST NEVER be features.",
    "Target category 'category' and 'subcategory' are labels (y), strictly excluded from feature matrix (X)."
]


@dataclass(frozen=True)
class V2FeatureRecord:
    raw_narration: str
    cleaned_narration: str
    normalized_merchant: str
    merchant_tokens: str
    canonical_merchant: str
    merchant_aliases: str
    is_known_merchant: bool
    merchant_resolution_method: str
    merchant_confidence: float
    merchant_confidence_tier: str
    detected_payment_rail: str
    banking_prefix: str
    transaction_direction: str
    context_tokens: str
    composite_feature_text: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "raw_narration": self.raw_narration,
            "cleaned_narration": self.cleaned_narration,
            "normalized_merchant": self.normalized_merchant,
            "merchant_tokens": self.merchant_tokens,
            "canonical_merchant": self.canonical_merchant,
            "merchant_aliases": self.merchant_aliases,
            "is_known_merchant": self.is_known_merchant,
            "merchant_resolution_method": self.merchant_resolution_method,
            "merchant_confidence": self.merchant_confidence,
            "merchant_confidence_tier": self.merchant_confidence_tier,
            "detected_payment_rail": self.detected_payment_rail,
            "banking_prefix": self.banking_prefix,
            "transaction_direction": self.transaction_direction,
            "context_tokens": self.context_tokens,
            "composite_feature_text": self.composite_feature_text,
        }
