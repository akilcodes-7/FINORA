import pytest
import joblib
import json
from pathlib import Path

MODEL_DIR = Path("backend/ml/models/transaction_classifier_v1")
MODEL_PATH = MODEL_DIR / "model.joblib"
CLASSES_PATH = MODEL_DIR / "classes.json"
METADATA_PATH = MODEL_DIR / "model_metadata.json"

TAXONOMY_CATEGORIES = {
    "Agriculture", "Education", "Financial Services", "Food & Dining",
    "Groceries", "Health & Fitness", "Housing", "Income",
    "Lifestyle & Entertainment", "Shopping", "Software & Subscriptions",
    "Transportation", "Uncategorized", "Utilities"
}

def test_model_artifact_files_exist():
    assert MODEL_PATH.exists(), f"Model file missing: {MODEL_PATH}"
    assert CLASSES_PATH.exists(), f"Classes file missing: {CLASSES_PATH}"
    assert METADATA_PATH.exists(), f"Metadata file missing: {METADATA_PATH}"

def test_model_loading_and_classes():
    model = joblib.load(MODEL_PATH)
    assert hasattr(model, "predict"), "Loaded model has no predict method"
    
    with open(CLASSES_PATH, "r", encoding="utf-8") as f:
        classes = json.load(f)
        
    assert len(classes) == 14
    assert set(classes) == TAXONOMY_CATEGORIES

def test_single_prediction_outputs():
    model = joblib.load(MODEL_PATH)
    
    # Test recognizable financial narrations across sectors
    samples = [
        ("UPI/CR/9823410291/MAHYCO SEEDS/okhdfcbank", "Agriculture"),
        ("AMAZON MKTPLACE RETAIL ORDER #4812", "Shopping"),
        ("DELHI METRO SMART CARD RECHARGE TAP", "Transportation"),
        ("WHOLE FOODS MARKET GROCERY STORE", "Groceries"),
        ("NETFLIX MONTHLY SUBSCRIPTION RECURRING", "Software & Subscriptions"),
        ("CMS/CR/INFOSYS LIMITED/SALARY FOR NOV 2025", "Income")
    ]
    
    for text, expected in samples:
        pred = model.predict([text])[0]
        assert pred in TAXONOMY_CATEGORIES, f"Prediction {pred} not in taxonomy"
        assert pred == expected, f"For '{text}', expected {expected}, got {pred}"

def test_batch_prediction():
    model = joblib.load(MODEL_PATH)
    texts = [
        "POS 481923 RELIANCE FRESH MUMBAI IN",
        "APMC AZADPUR MANDI WHEAT AUCTION LOT",
        "CHEVRON GAS STATION BOSTON MA"
    ]
    preds = model.predict(texts)
    assert len(preds) == len(texts)
    for p in preds:
        assert p in TAXONOMY_CATEGORIES

def test_empty_or_noisy_descriptions():
    model = joblib.load(MODEL_PATH)
    noisy_texts = [
        "POS 000000000 UNKNOWN VENDOR",
        "RANDOM TRANSACTION TEXT REF99999",
        "MISC CASH PMT"
    ]
    preds = model.predict(noisy_texts)
    for p in preds:
        assert p in TAXONOMY_CATEGORIES

def test_probability_distribution():
    model = joblib.load(MODEL_PATH)
    if hasattr(model, "predict_proba"):
        probs = model.predict_proba(["SWIGGY FOOD DELIVERY ORDER"])[0]
        assert len(probs) == 14
        assert pytest.approx(sum(probs), rel=1e-3) == 1.0
        assert max(probs) > 0.4

def test_pipeline_reproducibility():
    model = joblib.load(MODEL_PATH)
    desc = "PAYTM* MSEDCL LIGHT BILL PAYMENT PUNE"
    pred1 = model.predict([desc])[0]
    pred2 = model.predict([desc])[0]
    assert pred1 == pred2 == "Utilities"
