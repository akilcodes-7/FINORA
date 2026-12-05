"""
FINORA Classifier V2 Dataset Generation Pipeline.

Generates a clean, reproducible, 100,000-record dataset for FINORA Transaction Classifier V2:
- Re-balances demographic distribution with 70% Indian transactions.
- Enriches every record with 15 structured V2 features using Merchant Intelligence V1.
- Guarantees strict user-isolated train/val/test splits (70/15/15) with zero user leakage.
- Generates a dedicated zero-shot unseen merchant evaluation benchmark split.
- Strictly excludes independent benchmark datasets and protects against target label leakage.
"""

import csv
import gzip
import hashlib
import json
import os
from datetime import date, timedelta
from pathlib import Path
import random
import time
from typing import Dict, List, Any

import numpy as np
import pandas as pd

from backend.ml.datasets.storage_monitor import check_storage_quota
from backend.ml.datasets.persona_engine import generate_persona_dataset
from backend.ml.features.v2_feature_extractor import extract_v2_features
from backend.ml.features.feature_schema import V2_CORE_FEATURE_COLUMNS

RAW_DIR = Path(r"D:\FINORA_DATA\raw")
V2_DIR = Path(r"D:\FINORA_DATA\v2")
V2_SPLITS_DIR = V2_DIR / "splits"
CONFIG_FILE = Path(__file__).resolve().parent / "v2_config.json"

CATEGORY_MAP_DODATHINGS = {
    "Groceries": ("Groceries", "Supermarkets", "expense", False, False),
    "Restaurants": ("Food & Dining", "Restaurants & Dining Out", "expense", False, False),
    "Transportation": ("Transportation", "Public Transit & Metro", "expense", False, False),
    "Utilities": ("Utilities", "Electricity & Power", "expense", False, True),
    "Subscription": ("Software & Subscriptions", "Developer Tools & SaaS", "expense", False, True),
    "Healthcare": ("Health & Fitness", "Doctor & Medical Visits", "expense", False, False),
    "Entertainment": ("Lifestyle & Entertainment", "Movies & Cinema", "expense", False, False),
    "Shopping": ("Shopping", "Online E-Commerce", "expense", False, False),
    "Education": ("Education", "Courses & Certifications", "expense", False, False),
    "Insurance": ("Health & Fitness", "Health & Life Insurance", "expense", False, True),
    "Mortgage": ("Housing", "Mortgage", "expense", False, True),
    "Rent": ("Housing", "Rent", "expense", False, True),
    "Income": ("Income", "Salary & Wages", "income", True, True),
    "Transfer": ("Financial Services", "Investment Transfers", "transfer", False, False),
    "Fees": ("Financial Services", "Bank Fees & Charges", "expense", False, False),
    "Personal Care": ("Health & Fitness", "Pharmacy & Prescriptions", "expense", False, False),
    "Travel": ("Transportation", "Flights & Trains", "expense", False, False),
}

CATEGORY_MAP_SUMEET = {
    "Groceries": ("Groceries", "Supermarkets", "expense", False),
    "Eating Out": ("Food & Dining", "Restaurants & Dining Out", "expense", False),
    "Rent & Mortgage": ("Housing", "Rent", "expense", True),
    "Loan Payment": ("Financial Services", "Loan Interest & Principal", "expense", True),
    "ATM & Cash": ("Financial Services", "ATM & Cash", "expense", False),
    "Education": ("Education", "Tuition & University", "expense", False),
    "Personal Care": ("Health & Fitness", "Pharmacy & Prescriptions", "expense", False),
    "Entertainment": ("Lifestyle & Entertainment", "Movies & Cinema", "expense", False),
    "Shopping": ("Shopping", "Online E-Commerce", "expense", False),
    "Utilities": ("Utilities", "Electricity & Power", "expense", True),
    "Healthcare": ("Health & Fitness", "Doctor & Medical Visits", "expense", False),
    "Travel": ("Transportation", "Flights & Trains", "expense", False),
    "Income": ("Income", "Salary & Wages", "income", True),
    "Transfer": ("Financial Services", "Investment Transfers", "transfer", False),
}


def load_config() -> Dict[str, Any]:
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "version": "2.0.0",
        "seed": 42,
        "target_records": 100000,
        "persona_count": 70000,
        "doda_count": 29142,
        "sumeet_count": 858
    }


def build_v2_dataset() -> Dict[str, Any]:
    start_time = time.time()
    config = load_config()
    seed = config.get("seed", 42)
    random.seed(seed)
    np.random.seed(seed)

    print(f"=== Starting FINORA Classifier V2 Dataset Generation ===")
    print(f"Configuration version: {config.get('version', '2.0.0')}")
    print(f"Target record count: {config.get('target_records', 100000):,}")

    # Ensure output directories exist
    V2_DIR.mkdir(parents=True, exist_ok=True)
    V2_SPLITS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Storage Quota Check
    quota = check_storage_quota()
    print(f"Pre-generation storage quota: {quota['size_mb']} MB used ({quota['percent_used']}% of 10 GB limit)")

    records: List[Dict[str, Any]] = []
    seen_descriptions = set()
    base_date = date(2025, 1, 1)

    # 2. Ingest Sumeetgpt Indian Public Benchmark (~858 records)
    sumeet_path = RAW_DIR / "sumeetgpt_indian" / "synthetic_indian_transactions.csv"
    count_sumeet_accepted = 0
    if sumeet_path.exists():
        print(f"Ingesting Indian benchmark: {sumeet_path}...")
        with open(sumeet_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, 1):
                desc = row["text"].strip()
                src_cat = row.get("category", "").strip()
                if not desc or desc in seen_descriptions:
                    continue
                seen_descriptions.add(desc)

                cat_info = CATEGORY_MAP_SUMEET.get(src_cat, ("Uncategorized", "General Expense", "expense", False))
                t_date = base_date + timedelta(days=random.randint(0, 365))
                rail = "UPI" if "UPI" in desc.upper() else ("NEFT" if "NEFT" in desc.upper() else ("IMPS" if "IMPS" in desc.upper() else "POS"))

                if cat_info[0] == "Income":
                    amt = round(random.uniform(25000, 85000), 2)
                elif cat_info[0] == "Housing":
                    amt = round(random.uniform(8000, 28000), 2)
                elif cat_info[0] in ("Groceries", "Food & Dining"):
                    amt = round(random.uniform(150, 2200), 2)
                else:
                    amt = round(random.uniform(200, 4500), 2)

                m_name = desc.split("-")[-1].strip()[:50] if "-" in desc else desc[:50]

                records.append({
                    "transaction_id": f"pub_sumeet_{idx:05d}",
                    "synthetic_user_id": f"usr_in_bench_{idx % 100:03d}",
                    "description": desc,
                    "normalized_description": desc.lower(),
                    "merchant_name": m_name,
                    "merchant_id": f"m_in_{idx % 500:03d}",
                    "category": cat_info[0],
                    "subcategory": cat_info[1],
                    "transaction_type": cat_info[2],
                    "amount": amt,
                    "currency": "INR",
                    "payment_rail": rail,
                    "country": "IN",
                    "transaction_date": t_date.isoformat(),
                    "is_income": cat_info[2] == "income",
                    "is_recurring": cat_info[3],
                    "is_transfer": cat_info[2] == "transfer",
                    "is_refund": False,
                    "is_fraud": False,
                    "source_dataset": "sumeetgpt_indian_synthetic",
                    "source_record_id": str(idx),
                    "data_origin": "PUBLIC_SYNTHETIC",
                    "label_confidence": 0.95,
                    "data_quality": "high",
                    "demographic_occupation": "Indian Urban Digital Consumer",
                    "demographic_household": "Urban Metro Household",
                    "demographic_income_level": "Middle Income"
                })
                count_sumeet_accepted += 1
        print(f"  Sumeetgpt accepted: {count_sumeet_accepted} unique records.")

    # 3. Generate Diverse Demographic Persona Records (70,000 records)
    target_persona = config.get("sources", {}).get("finora_persona_engine", {}).get("target_count", 70000)
    print(f"Generating {target_persona:,} diverse demographic persona records...")
    persona_recs = generate_persona_dataset(target_count=target_persona + 500, seed=seed)
    count_persona_accepted = 0
    for p in persona_recs:
        if count_persona_accepted >= target_persona:
            break
        desc = p["description"]
        if desc in seen_descriptions:
            continue
        seen_descriptions.add(desc)
        records.append(p)
        count_persona_accepted += 1
    print(f"  Persona accepted: {count_persona_accepted} unique records.")

    # 4. Ingest Subsampled DoDataThings US Benchmark (to reach exactly 100,000 records)
    target_total = config.get("target_records", 100000)
    needed_doda = target_total - len(records)
    print(f"Ingesting {needed_doda:,} US benchmark records from DoDataThings to reach {target_total:,}...")
    doda_path = RAW_DIR / "dodatathings_v2" / "transactions-synthetic.csv"
    count_doda_accepted = 0
    if doda_path.exists():
        with open(doda_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, 1):
                if len(records) >= target_total:
                    break
                desc = row["description"].strip()
                src_cat = row.get("category", "").strip()
                if not desc or desc in seen_descriptions:
                    continue
                seen_descriptions.add(desc)

                cat_info = CATEGORY_MAP_DODATHINGS.get(src_cat, ("Uncategorized", "General Expense", "expense", False, False))
                t_date = base_date + timedelta(days=random.randint(0, 365))

                if cat_info[0] == "Income":
                    amt = round(random.uniform(2500, 9500), 2)
                elif cat_info[0] == "Housing":
                    amt = round(random.uniform(1200, 3800), 2)
                elif cat_info[0] in ("Groceries", "Food & Dining"):
                    amt = round(random.uniform(15, 180), 2)
                else:
                    amt = round(random.uniform(20, 450), 2)

                m_name = desc.replace("[debit]", "").replace("[credit]", "").strip()[:50]

                records.append({
                    "transaction_id": f"pub_doda_{idx:06d}",
                    "synthetic_user_id": f"usr_us_bench_{idx % 800:04d}",
                    "description": desc,
                    "normalized_description": desc.lower(),
                    "merchant_name": m_name,
                    "merchant_id": f"m_doda_{idx % 5000:04d}",
                    "category": cat_info[0],
                    "subcategory": cat_info[1],
                    "transaction_type": cat_info[2],
                    "amount": amt,
                    "currency": "USD",
                    "payment_rail": "ACH" if "ACH" in desc.upper() else ("POS" if "POS" in desc.upper() else "CARD"),
                    "country": "US",
                    "transaction_date": t_date.isoformat(),
                    "is_income": cat_info[3],
                    "is_recurring": cat_info[4],
                    "is_transfer": cat_info[2] == "transfer",
                    "is_refund": False,
                    "is_fraud": False,
                    "source_dataset": "dodatathings_us_bank_v2",
                    "source_record_id": str(idx),
                    "data_origin": "PUBLIC_SYNTHETIC",
                    "label_confidence": 0.95,
                    "data_quality": "high",
                    "demographic_occupation": "US General Banking Consumer",
                    "demographic_household": "Standard Urban/Suburban Household",
                    "demographic_income_level": "Middle Income Benchmark"
                })
                count_doda_accepted += 1

    print(f"  DoDataThings accepted: {count_doda_accepted} unique records.")
    print(f"Total raw canonical records assembled: {len(records):,} (Target: {target_total:,})")
    assert len(records) == target_total, f"Expected {target_total}, got {len(records)}"

    # 5. Feature Extraction via Merchant Intelligence V1
    print("\nExtracting structured V2 features across all 100,000 records...")
    t_feat0 = time.time()
    feature_rows = []
    for r in records:
        f_rec = extract_v2_features(
            description=r["description"],
            transaction_type=r["transaction_type"],
            amount=r["amount"]
        )
        feature_rows.append(f_rec.to_dict())

    feat_duration = round(time.time() - t_feat0, 2)
    print(f"  Feature extraction completed in {feat_duration}s ({round(len(records) / feat_duration, 1)} records/sec)")

    # 6. Build Consolidated DataFrame
    df = pd.DataFrame(records)
    feat_df = pd.DataFrame(feature_rows)

    # Attach all V2 feature columns
    for col in V2_CORE_FEATURE_COLUMNS:
        df[col] = feat_df[col].values

    # Safety Invariant Check: Verify NO category label leakage in features
    for col in V2_CORE_FEATURE_COLUMNS:
        assert "category" not in col.lower() or col == "canonical_merchant", f"Suspicious column name {col}"

    # 7. Save Canonical V2 Parquet & JSONL.GZ Artifacts
    canonical_parquet_path = V2_DIR / "finora_transaction_v2_canonical.parquet"
    print(f"\nSaving Canonical V2 Parquet: {canonical_parquet_path}...")
    df.to_parquet(canonical_parquet_path, engine="pyarrow", compression="zstd", index=False)

    canonical_jsonl_path = V2_DIR / "finora_transaction_v2_canonical.jsonl.gz"
    print(f"Saving Canonical V2 JSONL.GZ: {canonical_jsonl_path}...")
    with gzip.open(canonical_jsonl_path, "wt", encoding="utf-8") as f:
        for rec_dict in df.to_dict(orient="records"):
            f.write(json.dumps(rec_dict) + "\n")

    # 8. Leak-Free Grouped Split Generation (70 / 15 / 15)
    print("\nGenerating leak-free train/val/test splits grouped by synthetic_user_id...")
    unique_users = df["synthetic_user_id"].unique()
    shuffled_users = np.random.permutation(unique_users)

    n_users = len(shuffled_users)
    n_train = int(n_users * 0.70)
    n_val = int(n_users * 0.15)

    train_users = set(shuffled_users[:n_train])
    val_users = set(shuffled_users[n_train:n_train + n_val])
    test_users = set(shuffled_users[n_train + n_val:])

    # Strict isolation assertions
    assert len(train_users & val_users) == 0, "User leakage detected between train and val!"
    assert len(train_users & test_users) == 0, "User leakage detected between train and test!"
    assert len(val_users & test_users) == 0, "User leakage detected between val and test!"

    train_df = df[df["synthetic_user_id"].isin(train_users)].copy()
    val_df = df[df["synthetic_user_id"].isin(val_users)].copy()
    test_df = df[df["synthetic_user_id"].isin(test_users)].copy()

    assert len(train_df) + len(val_df) + len(test_df) == target_total

    train_path = V2_SPLITS_DIR / "train.parquet"
    val_path = V2_SPLITS_DIR / "val.parquet"
    test_path = V2_SPLITS_DIR / "test.parquet"

    train_df.to_parquet(train_path, compression="zstd", index=False)
    val_df.to_parquet(val_path, compression="zstd", index=False)
    test_df.to_parquet(test_path, compression="zstd", index=False)

    print(f"  Splits created: Train={len(train_df):,}, Val={len(val_df):,}, Test={len(test_df):,}")

    # 9. Dedicated Merchant-Disjoint Zero-Shot Split (100% unseen merchants & users)
    train_merchants = set(train_df["normalized_merchant"].dropna().unique())
    zero_shot_df = test_df[~test_df["normalized_merchant"].isin(train_merchants)].copy()
    zero_shot_path = V2_SPLITS_DIR / "test_zero_shot.parquet"
    zero_shot_df.to_parquet(zero_shot_path, compression="zstd", index=False)
    print(f"  Dedicated Zero-Shot Split: {len(zero_shot_df):,} records (0% merchant overlap with train)")

    # 10. Compute Manifest & Hashes
    def file_hash(path: Path) -> str:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()

    manifest = {
        "dataset_name": "finora_transaction_classifier_v2",
        "version": "2.0.0",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_records": target_total,
        "splits": {
            "train": {"records": len(train_df), "users": len(train_users), "path": str(train_path), "sha256": file_hash(train_path)},
            "val": {"records": len(val_df), "users": len(val_users), "path": str(val_path), "sha256": file_hash(val_path)},
            "test": {"records": len(test_df), "users": len(test_users), "path": str(test_path), "sha256": file_hash(test_path)},
            "test_zero_shot": {"records": len(zero_shot_df), "users": zero_shot_df["synthetic_user_id"].nunique(), "path": str(zero_shot_path), "sha256": file_hash(zero_shot_path)},
        },
        "canonical": {
            "parquet": {"path": str(canonical_parquet_path), "size_mb": round(canonical_parquet_path.stat().st_size / (1024 * 1024), 2), "sha256": file_hash(canonical_parquet_path)},
            "jsonl_gz": {"path": str(canonical_jsonl_path), "size_mb": round(canonical_jsonl_path.stat().st_size / (1024 * 1024), 2), "sha256": file_hash(canonical_jsonl_path)},
        },
        "sources": {
            "finora_persona_engine": count_persona_accepted,
            "dodatathings_us_bank_v2": count_doda_accepted,
            "sumeetgpt_indian_synthetic": count_sumeet_accepted,
        },
        "countries": df["country"].value_counts().to_dict(),
        "categories": df["category"].value_counts().to_dict(),
        "rails": df["detected_payment_rail"].value_counts().to_dict(),
        "merchants": {
            "total_unique_normalized": df["normalized_merchant"].nunique(),
            "known_merchants_count": int(df["is_known_merchant"].sum()),
            "unknown_merchants_count": int((~df["is_known_merchant"]).sum()),
            "unknown_merchant_ratio": round(float((~df["is_known_merchant"]).mean()), 4)
        }
    }

    manifest_path = V2_DIR / "dataset_manifest_v2.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    total_time = round(time.time() - start_time, 2)
    print(f"\n=== FINORA Classifier V2 Dataset Generation Complete in {total_time}s ===")
    print(f"Manifest written to {manifest_path}")

    # Storage Check
    final_quota = check_storage_quota()
    print(f"Final storage quota: {final_quota['size_mb']} MB used ({final_quota['percent_used']}% of 10 GB limit)\n")

    return manifest


if __name__ == "__main__":
    build_v2_dataset()
