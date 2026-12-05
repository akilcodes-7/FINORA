from collections import defaultdict
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from .merchants import normalize_merchant

INTERVALS = {
    "weekly": (7, 2),
    "biweekly": (14, 3),
    "monthly": (30, 6),
    "quarterly": (91, 12),
    "annual": (365, 25),
}

VARIABLE_PURCHASE_CATEGORIES = {
    "groceries",
    "dining",
    "eating out",
    "shopping",
    "shopping & clothing",
    "transport",
    "transportation",
    "transportation & gas",
}

SUBSCRIPTION_KEYWORDS = {
    "netflix",
    "spotify",
    "youtube premium",
    "apple services",
    "icloud",
    "amazon prime",
    "hotstar",
    "subscription",
    "membership",
    "saas",
    "google storage",
}

UTILITY_BILL_KEYWORDS = {
    "electricity",
    "tneb",
    "tnpdcl",
    "bescom",
    "water",
    "internet",
    "broadband",
    "airtel",
    "jiofiber",
    "act fibernet",
    "rent",
    "maintenance",
    "gas",
    "piped",
}

ORDINARY_PURCHASE_KEYWORDS = {
    "petrol",
    "iocl",
    "indian oil",
    "hpcl",
    "bpcl",
    "fuel",
    "supermarket",
    "reliance smart",
    "dmart",
    "bigbasket",
    "swiggy",
    "zomato",
}


def analyze_recurring_intelligence(
    transactions: list[dict],
    *,
    minimum_occurrences: int = 3,
    amount_tolerance: Decimal = Decimal("0.05"),
) -> list[dict]:
    """
    Analyze all merchant groups and classify each into one of 6 states:
      - confirmed_subscription
      - probable_subscription
      - recurring_utility_or_bill
      - repeated_ordinary_purchase
      - one_time_purchase
      - insufficient_evidence
    """
    groups = defaultdict(list)
    for tx in transactions:
        merchant = normalize_merchant(tx.get("merchant") or tx.get("description", ""))
        if merchant:
            groups[merchant].append(tx)

    results = []
    for merchant, rows in groups.items():
        rows = sorted(rows, key=lambda x: x["date"])
        n = len(rows)
        last_tx = rows[-1]
        desc_all = " ".join((r.get("description") or "") + " " + (r.get("merchant") or "") for r in rows).casefold()
        category = (last_tx.get("category") or "").casefold()
        amounts = [Decimal(r["amount"]) for r in rows]
        avg_amt = sum(amounts, Decimal(0)) / n

        if n == 1:
            results.append({
                "merchant": last_tx.get("merchant") or merchant,
                "normalized_merchant": merchant,
                "candidate_type": "one_time_purchase",
                "classification": "one_time_purchase",
                "average_amount": avg_amt,
                "typical_amount": amounts[-1],
                "frequency": None,
                "last_transaction": last_tx["date"],
                "estimated_next_transaction": None,
                "annualized_cost": Decimal("0.00"),
                "price_change_percentage": None,
                "confidence": "low",
                "occurrences": n,
                "evidence": ["Single occurrence; not recurring."],
                "classification_note": "One-time purchase.",
            })
            continue

        gaps = [(b["date"] - a["date"]).days for a, b in zip(rows, rows[1:])]
        gap_median = Decimal(str(median(gaps)))
        frequency = next(
            (name for name, (days, tol) in INTERVALS.items() if abs(gap_median - days) <= tol),
            None,
        )
        historical = amounts[:-1]
        baseline = Decimal(str(median(historical)))
        spread = (max(historical) - min(historical)) / baseline if baseline else Decimal(1)
        is_stable_amt = spread <= amount_tolerance
        has_sub_kw = any(k in desc_all for k in SUBSCRIPTION_KEYWORDS) or category in {"subscription", "software & subscriptions"}
        has_util_kw = any(k in desc_all for k in UTILITY_BILL_KEYWORDS) or category in {"utilities", "housing"}
        has_ordinary_kw = any(k in desc_all for k in ORDINARY_PURCHASE_KEYWORDS) or category in VARIABLE_PURCHASE_CATEGORIES

        evidence = [
            f"{n} occurrences",
            f"median interval {int(gap_median)}d" + (f" ({frequency})" if frequency else " (irregular)"),
            f"amount spread {float(round(spread * 100, 1))}%",
        ]

        if has_ordinary_kw and not has_sub_kw and not has_util_kw:
            evidence.append("ordinary discretionary/fuel merchant pattern")
            results.append({
                "merchant": last_tx.get("merchant") or merchant,
                "normalized_merchant": merchant,
                "candidate_type": "repeated_ordinary_purchase",
                "classification": "repeated_ordinary_purchase",
                "average_amount": avg_amt,
                "typical_amount": amounts[-1],
                "frequency": frequency,
                "last_transaction": last_tx["date"],
                "estimated_next_transaction": None,
                "annualized_cost": Decimal("0.00"),
                "price_change_percentage": None,
                "confidence": "medium",
                "occurrences": n,
                "evidence": evidence,
                "classification_note": "Repeated ordinary purchase (not a subscription).",
            })
            continue

        if n < minimum_occurrences or not frequency or not is_stable_amt:
            if not is_stable_amt:
                evidence.append("amount varies beyond tolerance")
            if n < minimum_occurrences:
                evidence.append(f"fewer than {minimum_occurrences} occurrences")
            results.append({
                "merchant": last_tx.get("merchant") or merchant,
                "normalized_merchant": merchant,
                "candidate_type": "insufficient_evidence",
                "classification": "insufficient_evidence",
                "average_amount": avg_amt,
                "typical_amount": amounts[-1],
                "frequency": frequency,
                "last_transaction": last_tx["date"],
                "estimated_next_transaction": None,
                "annualized_cost": Decimal("0.00"),
                "price_change_percentage": None,
                "confidence": "low",
                "occurrences": n,
                "evidence": evidence,
                "classification_note": "Insufficient evidence for recurring commitment.",
            })
            continue

        change = (amounts[-1] - baseline) * 100 / baseline if baseline else Decimal(0)
        gap_days = int(gap_median.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        annualized = amounts[-1] * (Decimal(365) / gap_median)

        if has_util_kw:
            cls_name = "recurring_utility_or_bill"
            evidence.append("utility/bill narration or category match")
            note = "Recurring utility or fixed bill obligation."
            conf = "high" if n >= 4 else "medium"
        elif has_sub_kw:
            cls_name = "confirmed_subscription"
            evidence.append("subscription indicator match")
            note = "Confirmed subscription based on stable cadence, amount, and subscription indicator."
            conf = "high" if n >= 3 else "medium"
        else:
            cls_name = "probable_subscription"
            evidence.append("stable cadence and amount without explicit subscription keyword")
            note = "Probable subscription; user confirmation recommended."
            conf = "medium"

        results.append({
            "merchant": last_tx.get("merchant") or merchant,
            "normalized_merchant": merchant,
            "candidate_type": cls_name,
            "classification": cls_name,
            "average_amount": avg_amt,
            "typical_amount": amounts[-1],
            "frequency": frequency,
            "last_transaction": last_tx["date"],
            "estimated_next_transaction": last_tx["date"] + timedelta(days=gap_days),
            "annualized_cost": annualized,
            "price_change_percentage": change if abs(change) >= 3 else None,
            "confidence": conf,
            "occurrences": n,
            "evidence": evidence,
            "classification_note": note,
        })

    return sorted(results, key=lambda x: (x["classification"], x["normalized_merchant"]))


def detect_recurring(
    transactions: list[dict],
    *,
    minimum_occurrences: int = 3,
    amount_tolerance: Decimal = Decimal("0.05"),
) -> list[dict]:
    """Return only true recurring commitments (subscriptions and recurring utilities/bills)."""
    all_items = analyze_recurring_intelligence(
        transactions,
        minimum_occurrences=minimum_occurrences,
        amount_tolerance=amount_tolerance,
    )
    recurring_classes = {
        "confirmed_subscription",
        "probable_subscription",
        "recurring_utility_or_bill",
    }
    return [item for item in all_items if item["classification"] in recurring_classes]
