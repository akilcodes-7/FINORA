"""
FINORA Synthetic Transaction Generator
Generates realistic, multi-rail, multi-region financial transaction records
with strict category mapping, realistic amounts, and metadata for model training.
"""

import json
import random
import hashlib
from datetime import date, timedelta
from pathlib import Path
from decimal import Decimal

from .merchants import MERCHANT_CATALOG

CITIES_IN = ["MUMBAI", "BENGALURU", "DELHI", "HYDERABAD", "PUNE", "CHENNAI", "KOLKATA", "GURGAON", "NOIDA"]
CITIES_US = ["NEW YORK NY", "SAN FRANCISCO CA", "SEATTLE WA", "AUSTIN TX", "CHICAGO IL", "BOSTON MA", "LOS ANGELES CA"]
BANKS_IN = ["HDFC", "ICICI", "SBI", "AXIS", "KOTAK", "YESB"]
BANKS_US = ["CHASE", "BOA", "WELLS", "CITI", "CAPITALONE"]

def sample_amount(m_spec: dict) -> float:
    min_a = m_spec.get("min", 10.0)
    max_a = m_spec.get("max", 500.0)
    typ_a = m_spec.get("typ", (min_a + max_a) / 2.0)
    # Triangular or log-normal distribution centered around typical amount
    val = random.triangular(min_a, max_a, typ_a)
    return round(val, 2)

def generate_rail_description(m_name: str, alias: str, region: str, tx_date: date) -> tuple[str, str]:
    """Return (description, rail_name)"""
    rand = random.random()
    date_str = tx_date.strftime("%d%m%y")
    ref_num = f"{random.randint(100000, 999999)}"
    rrn = f"{random.randint(1000000000, 9999999999)}"
    
    if region == "IN" or (region == "GLOBAL" and rand < 0.45):
        # Indian rail patterns
        sub_r = random.random()
        bank = random.choice(BANKS_IN)
        city = random.choice(CITIES_IN)
        if sub_r < 0.50:
            # UPI
            vpa = f"{alias.lower().replace(' ', '')}@{bank.lower()}"
            desc = f"UPI/DR/{alias}/{ref_num}/{vpa}"
            return desc, "UPI"
        elif sub_r < 0.75:
            # POS
            desc = f"POS {ref_num} {alias} {city} REF:{rrn[:6]}"
            return desc, "POS"
        elif sub_r < 0.90:
            # NEFT / IMPS
            desc = f"NEFT-CR-{ref_num}-{alias}-{bank}"
            return desc, "NEFT"
        else:
            # Direct narration
            desc = f"{alias} {city} ID:{ref_num}"
            return desc, "DIRECT"
    else:
        # US / International patterns
        sub_r = random.random()
        city = random.choice(CITIES_US)
        if sub_r < 0.40:
            # Card purchase
            desc = f"PURCHASE AUTHORIZED ON {tx_date.strftime('%m/%d')} {alias} {city}"
            return desc, "CARD"
        elif sub_r < 0.70:
            # POS Terminal
            desc = f"POS DEBIT {alias} #{random.randint(100, 9999)} {city}"
            return desc, "POS"
        elif sub_r < 0.90:
            # ACH
            desc = f"ACH DEBIT {alias} WEB ID:{ref_num}"
            return desc, "ACH"
        else:
            # Direct Store
            desc = f"{alias} STORE #{random.randint(10, 999)} {city}"
            return desc, "DIRECT"

def generate_dataset(total_records: int = 105000, seed: int = 42) -> list[dict]:
    random.seed(seed)
    records = []
    base_date = date(2025, 1, 1)
    
    # We create multiple user profiles to represent varied transaction pacing
    num_users = 500
    user_ids = [f"usr_{i:04d}" for i in range(1, num_users + 1)]
    
    seen_keys = set()
    
    while len(records) < total_records:
        m_spec = random.choice(MERCHANT_CATALOG)
        m_name = m_spec["name"]
        alias = random.choice((m_name,) + m_spec.get("aliases", ()))
        region = m_spec.get("region", "GLOBAL")
        
        # Date offset within 365 days
        tx_date = base_date + timedelta(days=random.randint(0, 365))
        desc, rail = generate_rail_description(m_name, alias, region, tx_date)
        
        # Deduplication key to prevent identical descriptions with same label
        raw_key = f"{desc}|{m_spec['category']}"
        if raw_key in seen_keys:
            continue
        seen_keys.add(raw_key)
        
        amount = sample_amount(m_spec)
        t_type = "income" if m_spec["category"] == "Income" else "expense"
        user_id = random.choice(user_ids)
        
        records.append({
            "id": f"tx_{len(records) + 1:07d}",
            "user_id": user_id,
            "merchant_group": m_name,  # Critical for leak-free grouped splitting!
            "merchant": m_name,
            "alias_used": alias,
            "description": desc,
            "amount": amount,
            "transaction_type": t_type,
            "rail": rail,
            "category": m_spec["category"],
            "subcategory": m_spec["subcategory"],
            "is_essential": m_spec["category"] in {"Income", "Housing", "Utilities", "Groceries", "Transportation", "Health & Fitness", "Financial Services"},
            "date": tx_date.isoformat(),
        })
        
    return records

def save_dataset(records: list[dict], output_path: Path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")

if __name__ == "__main__":
    out_file = Path(__file__).parent.parent / "data" / "processed" / "finora_100k.jsonl"
    print(f"Generating 105,000 synthetic records to {out_file}...")
    dataset = generate_dataset(total_records=105000)
    save_dataset(dataset, out_file)
    print(f"Successfully generated {len(dataset)} records!")
