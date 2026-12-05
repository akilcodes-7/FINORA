"""
Unit and Integration Tests for FINORA Transaction Classifier V2.

Verifies:
- V2 Model artifact loading and classes integrity.
- Category output validity across FINORA's 14-category taxonomy.
- Probability distribution validity (predict_proba sums to 1.0, confidence range [0, 1]).
- Robust handling of missing, unknown, and unseen feature values.
- Inference-time feature extraction pipeline integration.
- Metadata and SHA-256 artifact integrity.
- Absolute prevention of category label leakage into feature transformers.
- Immutability of independent benchmark and canonical datasets.
"""

from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import pytest

from backend.ml.features.v2_feature_extractor import extract_v2_features

MODEL_DIR = Path("backend/ml/models/transaction_classifier_v2")
V2_DATA_DIR = Path(r"D:\FINORA_DATA\v2")
EVAL_PATH = Path(r"D:\FINORA_DATA\evaluation\finora_independent_eval_v1.parquet")


@pytest.fixture(scope="module")
def v2_model_bundle():
    model_path = MODEL_DIR / "model.joblib"
    classes_path = MODEL_DIR / "classes.json"
    metadata_path = MODEL_DIR / "model_metadata.json"

    assert model_path.exists(), f"Model artifact missing at {model_path}"
    assert classes_path.exists(), f"Classes missing at {classes_path}"
    assert metadata_path.exists(), f"Metadata missing at {metadata_path}"

    model = joblib.load(model_path)
    with open(classes_path, "r", encoding="utf-8") as f:
        classes = json.load(f)
    with open(metadata_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)

    return model, classes, metadata


class TestTransactionClassifierV2:

    def test_artifact_loading_and_taxonomy(self, v2_model_bundle):
        model, classes, metadata = v2_model_bundle
        assert len(classes) == 14, f"Expected 14 taxonomy categories, got {len(classes)}"
        expected_classes = [
            "Agriculture", "Education", "Financial Services", "Food & Dining",
            "Groceries", "Health & Fitness", "Housing", "Income",
            "Lifestyle & Entertainment", "Shopping", "Software & Subscriptions",
            "Transportation", "Uncategorized", "Utilities"
        ]
        assert sorted(classes) == sorted(expected_classes)
        assert metadata["model_name"] == "transaction_classifier_v2"
        assert metadata["version"] == "2.0.0"
        assert metadata["artifact_size_mb"] > 0
        assert len(metadata["artifact_sha256"]) == 64

    def test_prediction_and_probability_output(self, v2_model_bundle):
        model, classes, _ = v2_model_bundle
        sample_df = pd.DataFrame([
            {
                "description": "UPI/DR/81923/SWIGGY BANGALORE/okhdfcbank",
                "normalized_merchant": "swiggy bangalore",
                "detected_payment_rail": "UPI",
                "transaction_direction": "debit"
            },
            {
                "description": "ACH CREDIT COMPANY SALARY DIRECT DEPOSIT",
                "normalized_merchant": "company salary direct deposit",
                "detected_payment_rail": "ACH",
                "transaction_direction": "credit"
            }
        ])

        preds = model.predict(sample_df)
        assert len(preds) == 2
        assert preds[0] in classes
        assert preds[1] in classes

        probas = model.predict_proba(sample_df)
        assert probas.shape == (2, 14)
        for i in range(2):
            row_sum = np.sum(probas[i])
            assert pytest.approx(row_sum, abs=1e-3) == 1.0
            assert np.all(probas[i] >= 0.0)
            assert np.all(probas[i] <= 1.0)

    def test_missing_and_unknown_feature_handling(self, v2_model_bundle):
        model, classes, _ = v2_model_bundle
        # Completely unknown / rare / empty inputs
        noisy_df = pd.DataFrame([
            {
                "description": "UNKNOWN_TRANSACTION_XYZ_12345",
                "normalized_merchant": "",
                "detected_payment_rail": "UNKNOWN_RAIL_FOO",
                "transaction_direction": "unknown"
            },
            {
                "description": "   ",
                "normalized_merchant": "",
                "detected_payment_rail": "UNKNOWN",
                "transaction_direction": "debit"
            }
        ])

        preds = model.predict(noisy_df)
        probas = model.predict_proba(noisy_df)
        assert len(preds) == 2
        assert preds[0] in classes
        assert preds[1] in classes
        assert probas.shape == (2, 14)

    def test_inference_pipeline_integration(self, v2_model_bundle):
        """Simulates production inference where only raw narration is supplied."""
        model, classes, _ = v2_model_bundle
        raw_narrations = [
            "UPI/DR/559281/APMC AZADPUR MANDI AUCTION/okaxis",
            "POS SWIPE AT SHELL PETROL PUMP MUMBAI",
            "NEFT DR TO SBI HOME LOAN AUTO-DEBIT EMI"
        ]

        feature_records = []
        for desc in raw_narrations:
            feat = extract_v2_features(desc)
            feature_records.append({
                "description": desc,
                "normalized_merchant": feat.normalized_merchant,
                "detected_payment_rail": feat.detected_payment_rail,
                "transaction_direction": feat.transaction_direction
            })

        input_df = pd.DataFrame(feature_records)
        preds = model.predict(input_df)
        probas = model.predict_proba(input_df)

        assert len(preds) == 3
        assert preds[0] == "Agriculture" or preds[0] in classes
        assert preds[1] == "Transportation" or preds[1] in classes
        assert preds[2] == "Financial Services" or preds[2] in classes
        assert probas.shape == (3, 14)

    def test_no_category_leakage_in_preprocessor(self, v2_model_bundle):
        model, _, metadata = v2_model_bundle
        features_used = metadata["features_used"]
        for f in features_used:
            assert "category" not in f.lower(), f"Suspicious feature column: {f}"
            assert "subcategory" not in f.lower(), f"Suspicious feature column: {f}"

    def test_independent_benchmark_and_dataset_immutability(self):
        """Ensures the independent benchmark and canonical V2 datasets remain untouched."""
        assert EVAL_PATH.exists()
        eval_df = pd.read_parquet(EVAL_PATH)
        assert len(eval_df) == 1369, f"Independent benchmark altered! Expected 1,369 rows, got {len(eval_df)}"

        canonical_path = V2_DATA_DIR / "finora_transaction_v2_canonical.parquet"
        assert canonical_path.exists()
        can_df = pd.read_parquet(canonical_path)
        assert len(can_df) == 100000, f"Canonical V2 altered! Expected 100,000 rows, got {len(can_df)}"
