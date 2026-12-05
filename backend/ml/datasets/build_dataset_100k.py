"""
FINORA 100K Diverse Financial Dataset Builder
Combines verified public benchmark datasets with multi-demographic persona data,
enforces canonical schema, eliminates duplicates, and generates Parquet artifacts.
"""

import csv
import gzip
import json
import random
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

from .storage_monitor import check_storage_quota
from .persona_engine import generate_persona_dataset

RAW_DIR = Path(r"D:\FINORA_DATA\raw")
PROCESSED_DIR = Path(r"D:\FINORA_DATA\processed")
REPORTS_DIR = Path(r"D:\FINORA_DATA\reports")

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

def build_dataset_100k() -> dict:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    
    print("Checking storage quota before build...")
    check_storage_quota()
    
    records = []
    seen_descriptions = set()
    base_date = date(2025, 1, 1)
    
    # 1. Ingest DoDataThings v2
    doda_path = RAW_DIR / "dodatathings_v2" / "transactions-synthetic.csv"
    count_doda_raw = 0
    count_doda_accepted = 0
    
    if doda_path.exists():
        print(f"Ingesting public benchmark: {doda_path}...")
        with open(doda_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, 1):
                count_doda_raw += 1
                desc = row["description"].strip()
                src_cat = row.get("category", "").strip()
                if not desc or desc in seen_descriptions:
                    continue
                seen_descriptions.add(desc)
                
                cat_info = CATEGORY_MAP_DODATHINGS.get(src_cat, ("Uncategorized", "General Expense", "expense", False, False))
                t_date = base_date + timedelta(days=random.randint(0, 365))
                
                # Realistic amount modeling by category
                if cat_info[0] == "Income":
                    amt = round(random.uniform(2500, 9500), 2)
                elif cat_info[0] == "Housing":
                    amt = round(random.uniform(1200, 3800), 2)
                elif cat_info[0] in ("Groceries", "Food & Dining"):
                    amt = round(random.uniform(15, 180), 2)
                else:
                    amt = round(random.uniform(20, 450), 2)
                    
                records.append({
                    "transaction_id": f"pub_doda_{idx:06d}",
                    "synthetic_user_id": f"usr_us_bench_{idx % 800:04d}",
                    "description": desc,
                    "normalized_description": desc.lower(),
                    "merchant_name": desc.replace("[debit]", "").replace("[credit]", "").strip()[:50],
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
                
    print(f"  DoDataThings: {count_doda_raw} raw -> {count_doda_accepted} unique accepted.")
    
    # 2. Ingest Sumeetgpt Indian Synthetic
    sumeet_path = RAW_DIR / "sumeetgpt_indian" / "synthetic_indian_transactions.csv"
    count_sumeet_raw = 0
    count_sumeet_accepted = 0
    
    if sumeet_path.exists():
        print(f"Ingesting Indian public benchmark: {sumeet_path}...")
        with open(sumeet_path, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, 1):
                count_sumeet_raw += 1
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
                    
                records.append({
                    "transaction_id": f"pub_sumeet_{idx:05d}",
                    "synthetic_user_id": f"usr_in_bench_{idx % 100:03d}",
                    "description": desc,
                    "normalized_description": desc.lower(),
                    "merchant_name": desc.split("-")[-1].strip()[:50] if "-" in desc else desc[:50],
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
                
    print(f"  Sumeetgpt: {count_sumeet_raw} raw -> {count_sumeet_accepted} unique accepted.")
    
    current_count = len(records)
    target_total = 100000
    needed_persona_records = target_total - current_count
    print(f"\nCurrent unique benchmark records: {current_count}")
    print(f"Generating {needed_persona_records} diverse demographic persona records to reach exactly {target_total}...")
    
    count_persona_accepted = 0
    persona_records = generate_persona_dataset(target_count=needed_persona_records + 500, seed=42)
    for p_rec in persona_records:
        if len(records) >= target_total:
            break
        desc = p_rec["description"]
        if desc in seen_descriptions:
            continue
        seen_descriptions.add(desc)
        records.append(p_rec)
        count_persona_accepted += 1
        
    print(f"Total canonical records assembled: {len(records)} (Target: {target_total})")
    assert len(records) == target_total, f"Expected exactly {target_total}, got {len(records)}"
    
    # 3. Create DataFrame
    df = pd.DataFrame(records)
    
    # 4. Save to Parquet
    parquet_path = PROCESSED_DIR / "finora_100k_canonical.parquet"
    print(f"Saving Parquet artifact to {parquet_path}...")
    df.to_parquet(parquet_path, engine="pyarrow", compression="zstd", index=False)
    
    # 5. Save sample / compressed JSONL for portability
    jsonl_gz_path = PROCESSED_DIR / "finora_100k_canonical.jsonl.gz"
    print(f"Saving compressed JSONL artifact to {jsonl_gz_path}...")
    with gzip.open(jsonl_gz_path, "wt", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
            
    parquet_size_mb = round(parquet_path.stat().st_size / (1024 * 1024), 2)
    jsonl_size_mb = round(jsonl_gz_path.stat().st_size / (1024 * 1024), 2)
    print(f"Artifacts successfully created: Parquet ({parquet_size_mb} MB), JSONL.GZ ({jsonl_size_mb} MB)")
    
    quota = check_storage_quota()
    print(f"Storage quota verification: {quota['size_mb']} MB used ({quota['percent_used']}% of 10 GB limit)\n")
    
    return {
        "total_records": len(records),
        "doda_accepted": count_doda_accepted,
        "sumeet_accepted": count_sumeet_accepted,
        "persona_accepted": count_persona_accepted,
        "parquet_path": str(parquet_path),
        "parquet_size_mb": parquet_size_mb,
        "df": df
    }

if __name__ == "__main__":
    build_dataset_100k()
