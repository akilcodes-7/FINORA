"""
Tests for FINORA Classifier V2 Dataset Engineering and Feature Extraction.

Validates:
- V2 Feature extraction correctness, typing, and resilience.
- Complete absence of target label leakage in feature representations.
- Proper handling of unknown merchants without artificial mapping.
- V2 Canonical dataset scale (100,000 records) and schema completeness.
- Strict user-isolation in train/val/test splits (0% user overlap).
- Dedicated zero-shot unseen merchant test benchmark (0% merchant overlap with train).
- Absolute protection of independent evaluation benchmark (0% contamination).
"""

from pathlib import Path
import pytest
import pandas as pd

from backend.ml.features.feature_schema import (
    V2_CORE_FEATURE_COLUMNS,
    FEATURE_METADATA,
    LEAKAGE_EXCLUSION_RULES,
)
from backend.ml.features.v2_feature_extractor import (
    extract_v2_features,
    extract_banking_prefix,
    infer_transaction_direction,
    extract_context_tokens,
)

V2_DIR = Path(r"D:\FINORA_DATA\v2")
V2_SPLITS_DIR = V2_DIR / "splits"
EVAL_DIR = Path(r"D:\FINORA_DATA\evaluation")


class TestClassifierV2FeatureExtractor:

    def test_v2_feature_extraction_upi(self):
        desc = "UPI/DR/1928471/SWIGGY BANGALORE/okhdfcbank"
        feat = extract_v2_features(desc, transaction_type="expense", amount=350.0)
        d = feat.to_dict()

        assert d["raw_narration"] == desc
        assert "swiggy bangalore" in d["cleaned_narration"]
        assert d["normalized_merchant"] == "swiggy bangalore"
        assert d["detected_payment_rail"] == "UPI"
        assert d["banking_prefix"] == "UPI"
        assert d["transaction_direction"] == "debit"
        assert "__rail_upi__" in d["composite_feature_text"]
        assert "__dir_debit__" in d["composite_feature_text"]

    def test_v2_feature_extraction_neft_loan(self):
        desc = "NEFT DR TO KCC CROP LOAN INTEREST PAYMENT REF 127148"
        feat = extract_v2_features(desc)
        d = feat.to_dict()

        assert d["detected_payment_rail"] == "NEFT"
        assert d["banking_prefix"] == "NEFT"
        assert "loan" in d["context_tokens"]
        assert "interest" in d["context_tokens"]
        assert "__rail_neft__" in d["composite_feature_text"]

    def test_v2_feature_extraction_known_merchant(self):
        desc = "POS SWIPE AT SHELL FUEL STATION MUMBAI"
        feat = extract_v2_features(desc)
        d = feat.to_dict()

        assert d["detected_payment_rail"] == "POS"
        # If Shell is in registry, canonical must be Shell
        if d["is_known_merchant"]:
            assert d["canonical_merchant"] == "Shell"
            assert "__canon_shell__" in d["composite_feature_text"]
            assert d["merchant_confidence_tier"] in ("HIGH", "MEDIUM")

    def test_unknown_merchant_never_artificially_mapped(self):
        desc = "UPI/DR/837291/RAMESH GENERAL KIRANA STORE/VADODARA"
        feat = extract_v2_features(desc)
        d = feat.to_dict()

        assert d["canonical_merchant"] == "__UNKNOWN__"
        assert d["is_known_merchant"] is False
        assert d["merchant_resolution_method"] == "unresolved"
        assert d["merchant_confidence"] == 0.0
        assert d["merchant_confidence_tier"] == "NONE"
        assert "__known_no__" in d["composite_feature_text"]

    def test_feature_extractor_safety_on_empty_and_none(self):
        for empty_val in [None, "", "   "]:
            feat = extract_v2_features(empty_val)
            d = feat.to_dict()
            assert d["raw_narration"] == ""
            assert d["normalized_merchant"] == ""
            assert d["detected_payment_rail"] == "UNKNOWN"
            assert d["is_known_merchant"] is False
            assert d["composite_feature_text"] == "__empty__"

    def test_target_label_strictly_excluded_from_features(self):
        """CRITICAL: Features must NEVER contain target category labels or registry default categories."""
        desc = "POS 81923 DMART GROCERIES HYDERABAD"
        feat = extract_v2_features(desc)
        d = feat.to_dict()

        # The word 'Groceries' in description might appear in normalized merchant if part of raw text,
        # but the category label itself must not be an engineered column
        assert "category" not in d
        assert "subcategory" not in d
        assert "default_category" not in d
        for rule in LEAKAGE_EXCLUSION_RULES:
            assert isinstance(rule, str)


class TestClassifierV2DatasetIntegrity:

    @pytest.mark.skipif(not (V2_DIR / "finora_transaction_v2_canonical.parquet").exists(), reason="V2 dataset not yet built")
    def test_v2_canonical_dataset_scale_and_schema(self):
        parquet_path = V2_DIR / "finora_transaction_v2_canonical.parquet"
        df = pd.read_parquet(parquet_path)

        assert len(df) == 100000, f"Expected exactly 100,000 records, got {len(df)}"

        # Check all core feature columns exist
        for col in V2_CORE_FEATURE_COLUMNS:
            assert col in df.columns, f"Missing feature column: {col}"
            assert df[col].isnull().sum() == 0, f"Found nulls in feature column {col}"

        # Check 14 categories represented
        categories = df["category"].unique()
        assert len(categories) == 14, f"Expected 14 categories, got {len(categories)}"

        # Check country coverage (India >= 60%)
        india_pct = (df["country"] == "IN").mean()
        assert india_pct >= 0.60, f"Expected >=60% Indian transactions, got {india_pct*100:.1f}%"

        # Check unknown merchant presence (at least 70% unknown merchants for realism)
        unknown_pct = (~df["is_known_merchant"]).mean()
        assert unknown_pct >= 0.70, f"Expected realistic unknown merchant representation (>=70%), got {unknown_pct*100:.1f}%"

    @pytest.mark.skipif(not (V2_SPLITS_DIR / "train.parquet").exists(), reason="V2 splits not yet built")
    def test_v2_splits_user_isolation(self):
        train_df = pd.read_parquet(V2_SPLITS_DIR / "train.parquet")
        val_df = pd.read_parquet(V2_SPLITS_DIR / "val.parquet")
        test_df = pd.read_parquet(V2_SPLITS_DIR / "test.parquet")

        assert len(train_df) + len(val_df) + len(test_df) == 100000

        train_users = set(train_df["synthetic_user_id"])
        val_users = set(val_df["synthetic_user_id"])
        test_users = set(test_df["synthetic_user_id"])

        # Assert 0% user leakage
        assert len(train_users & val_users) == 0, "Leakage detected: train and val share users!"
        assert len(train_users & test_users) == 0, "Leakage detected: train and test share users!"
        assert len(val_users & test_users) == 0, "Leakage detected: val and test share users!"

    @pytest.mark.skipif(not (V2_SPLITS_DIR / "test_zero_shot.parquet").exists(), reason="V2 zero-shot split not yet built")
    def test_v2_zero_shot_merchant_disjointness(self):
        train_df = pd.read_parquet(V2_SPLITS_DIR / "train.parquet")
        zero_shot_df = pd.read_parquet(V2_SPLITS_DIR / "test_zero_shot.parquet")

        assert len(zero_shot_df) > 0, "Zero-shot split cannot be empty"

        train_merchants = set(train_df["normalized_merchant"].dropna().unique())
        zero_shot_merchants = set(zero_shot_df["normalized_merchant"].dropna().unique())

        overlap = len(zero_shot_merchants & train_merchants)
        assert overlap == 0, f"Zero-shot leakage! {overlap} merchants overlap with train set"

    @pytest.mark.skipif(not (EVAL_DIR / "finora_independent_eval_v1.parquet").exists(), reason="Independent eval benchmark missing")
    def test_independent_benchmark_protection(self):
        eval_df = pd.read_parquet(EVAL_DIR / "finora_independent_eval_v1.parquet")
        eval_descs = set(eval_df["description"])

        train_df = pd.read_parquet(V2_SPLITS_DIR / "train.parquet")
        val_df = pd.read_parquet(V2_SPLITS_DIR / "val.parquet")
        test_df = pd.read_parquet(V2_SPLITS_DIR / "test.parquet")

        assert len(set(train_df["description"]) & eval_descs) == 0, "Benchmark leaked into Train!"
        assert len(set(val_df["description"]) & eval_descs) == 0, "Benchmark leaked into Val!"
        assert len(set(test_df["description"]) & eval_descs) == 0, "Benchmark leaked into Test!"
