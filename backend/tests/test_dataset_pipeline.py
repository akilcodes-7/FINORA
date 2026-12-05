import pytest
from pathlib import Path
import pandas as pd

from ml.datasets.storage_monitor import check_storage_quota, get_directory_size_bytes

PARQUET_FILE = Path(r"D:\FINORA_DATA\processed\finora_100k_canonical.parquet")
SPLITS_DIR = Path(r"D:\FINORA_DATA\processed\splits")

REQUIRED_COLUMNS = [
    "transaction_id",
    "synthetic_user_id",
    "description",
    "normalized_description",
    "merchant_name",
    "merchant_id",
    "category",
    "subcategory",
    "transaction_type",
    "amount",
    "currency",
    "payment_rail",
    "country",
    "transaction_date",
    "is_income",
    "is_recurring",
    "is_transfer",
    "is_refund",
    "is_fraud",
    "source_dataset",
    "source_record_id",
    "data_origin",
    "label_confidence",
    "data_quality"
]

def test_storage_quota_enforcement():
    status = check_storage_quota()
    assert status["within_limit"] is True
    assert status["size_gb"] <= 10.0
    assert status["percent_used"] < 1.0  # Only uses ~15 MB (< 0.2%)

def test_canonical_dataset_integrity():
    assert PARQUET_FILE.exists(), f"Parquet dataset missing at {PARQUET_FILE}"
    df = pd.read_parquet(PARQUET_FILE)
    
    # 1. Exact 100,000 record count
    assert len(df) == 100000, f"Expected 100,000 records, got {len(df)}"
    
    # 2. Schema compliance
    for col in REQUIRED_COLUMNS:
        assert col in df.columns, f"Missing required column: {col}"
        
    # 3. Deduplication: zero duplicate descriptions
    assert df.duplicated(subset=["description"]).sum() == 0, "Duplicate descriptions found!"
    
    # 4. Data origins explicitly differentiated
    origins = set(df["data_origin"].unique())
    assert origins == {"PUBLIC_SYNTHETIC", "FINORA_SYNTHETIC"}
    assert df["data_origin"].value_counts()["PUBLIC_SYNTHETIC"] > 40000
    assert df["data_origin"].value_counts()["FINORA_SYNTHETIC"] > 50000
    
    # 5. Non-zero realistic amounts
    assert (df["amount"] <= 0).sum() == 0, "Non-positive amounts detected!"

def test_leak_free_splits():
    train_path = SPLITS_DIR / "train.parquet"
    val_path = SPLITS_DIR / "val.parquet"
    test_path = SPLITS_DIR / "test.parquet"
    
    assert train_path.exists()
    assert val_path.exists()
    assert test_path.exists()
    
    train_df = pd.read_parquet(train_path)
    val_df = pd.read_parquet(val_path)
    test_df = pd.read_parquet(test_path)
    
    # Sum of rows is exactly 100,000
    assert len(train_df) + len(val_df) + len(test_df) == 100000
    
    # Verify zero user intersection
    train_users = set(train_df["synthetic_user_id"])
    val_users = set(val_df["synthetic_user_id"])
    test_users = set(test_df["synthetic_user_id"])
    
    assert len(train_users & val_users) == 0, "User leakage between train and val!"
    assert len(train_users & test_users) == 0, "User leakage between train and test!"
    assert len(val_users & test_users) == 0, "User leakage between val and test!"

def test_demographic_and_scenario_representation():
    df = pd.read_parquet(PARQUET_FILE)
    
    # Diverse occupations represented
    occupations = set(df["demographic_occupation"].dropna())
    assert any("Farmer" in occ for occ in occupations)
    assert any("Daily Laborer" in occ or "Construction" in occ for occ in occupations)
    assert any("Kirana" in occ or "Shop" in occ for occ in occupations)
    assert any("Driver" in occ for occ in occupations)
    assert any("Teacher" in occ or "Nurse" in occ for occ in occupations)
    assert any("Student" in occ for occ in occupations)
    assert any("Pensioner" in occ for occ in occupations)
    assert any("Strain" in occ or "Unstable" in occ for occ in occupations)
    assert any("Wealth" in occ or "Investor" in occ for occ in occupations)
    
    # Payment rails represented
    rails = set(df["payment_rail"].unique())
    for r in ["UPI", "POS", "NEFT", "IMPS", "ACH", "CARD", "ATM", "CASH"]:
        assert r in rails, f"Missing payment rail: {r}"
        
    # Categories represented
    categories = set(df["category"].unique())
    for c in ["Income", "Housing", "Utilities", "Food & Dining", "Groceries", "Transportation", "Shopping", "Health & Fitness", "Financial Services", "Agriculture"]:
        assert c in categories, f"Missing category: {c}"
