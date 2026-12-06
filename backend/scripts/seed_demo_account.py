"""
Reproducible local demonstration account seeder for FINORA.

Creates or resets an isolated demo user (`demo@finora.local`) with ~175 synthetic
INR transactions spanning 5 months up to today, realistic Indian merchants and
payment rails, linked refunds, internal transfers, recurring commitments,
ambiguous review-queue entries, budgets, and savings goals.

All transactions flow through `ingest_transaction()` so deduplication,
categorization, refund linking, and account balances reconcile deterministically.

Usage (from repository root):
    python backend/scripts/seed_demo_account.py --reset
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from decimal import Decimal
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
for p in (str(ROOT_DIR), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from sqlalchemy import delete, select  # noqa: E402
from app.core.database import SessionLocal  # noqa: E402
from app.core.init_db import init_database  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.models import Account, Budget, Goal, Transaction, User  # noqa: E402
from app.services.pipeline import ingest_transaction  # noqa: E402

DEMO_EMAIL = "demo@finora.local"
DEMO_PASSWORD = "FinoraDemo!2026"
DEMO_NAME = "Aarav Sharma (Demo)"


def _clamp_date(year: int, month: int, day: int, max_date: date) -> date:
    import calendar

    last_day = calendar.monthrange(year, month)[1]
    d = date(year, month, min(day, last_day))
    return min(d, max_date)


def _add_months(anchor: date, delta: int) -> tuple[int, int]:
    total = (anchor.year * 12 + (anchor.month - 1)) + delta
    return total // 12, (total % 12) + 1


def seed_demo_account(reset: bool = True) -> dict:
    init_database()
    today = date.today()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user and reset:
            db.execute(delete(Transaction).where(Transaction.user_id == user.id))
            db.execute(delete(Budget).where(Budget.user_id == user.id))
            db.execute(delete(Goal).where(Goal.user_id == user.id))
            db.execute(delete(Account).where(Account.user_id == user.id))
            db.commit()
        elif not user:
            user = User(
                email=DEMO_EMAIL,
                full_name=DEMO_NAME,
                hashed_password=get_password_hash(DEMO_PASSWORD),
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)

        chk_id = f"acc_demo_hdfc_{user.id}"
        sav_id = f"acc_demo_sbi_{user.id}"
        cc_id = f"acc_demo_icici_{user.id}"

        if not db.get(Account, chk_id):
            db.add_all(
                [
                    Account(
                        id=chk_id,
                        user_id=user.id,
                        name="HDFC Salary Checking",
                        type="checking",
                        balance=Decimal("185000.00"),
                        currency="INR",
                        institution="HDFC Bank",
                        mask="4821",
                    ),
                    Account(
                        id=sav_id,
                        user_id=user.id,
                        name="SBI Savings Reserve",
                        type="savings",
                        balance=Decimal("320000.00"),
                        currency="INR",
                        institution="State Bank of India",
                        mask="9104",
                    ),
                    Account(
                        id=cc_id,
                        user_id=user.id,
                        name="ICICI Coral Credit",
                        type="credit",
                        balance=Decimal("0.00"),
                        currency="INR",
                        institution="ICICI Bank",
                        mask="7732",
                    ),
                ]
            )
            db.commit()

        ingested = 0
        linked_refunds = 0

        def add_tx(
            tx_date: date,
            description: str,
            amount: str,
            tx_type: str = "expense",
            account_id: str = chk_id,
            merchant: str = "",
            category: str | None = None,
            payment_method: str = "UPI",
            transfer_account_id: str | None = None,
            refund_of_id: int | None = None,
        ) -> Transaction:
            nonlocal ingested
            payload = {
                "account_id": account_id,
                "transaction_date": tx_date,
                "description": description,
                "merchant": merchant,
                "amount": Decimal(amount),
                "currency": "INR",
                "transaction_type": tx_type,
                "payment_method": payment_method,
                "transfer_account_id": transfer_account_id,
                "refund_of_transaction_id": refund_of_id,
            }
            if category:
                payload["category"] = category
            tx = ingest_transaction(db, payload, user_id=user.id, commit=True)
            ingested += 1
            return tx

        # 6 months: -5, -4, -3, -2, -1, 0 (current month)
        monthly_templates = [
            # (day, desc, merchant, amount, type, category, rail, account)
            (1, "NEFT/SALARY/ACME TECH SOLUTIONS INDIA", "Acme Tech Solutions", "142000.00", "income", "Income", "NEFT", chk_id),
            (2, "IMPS/RENT/WHITEFIELD RESIDENCY", "Whitefield Residency", "28500.00", "expense", "Housing", "IMPS", chk_id),
            (3, "UPI/DR/JIOFIBER BROADBAND", "JioFiber", "1178.00", "expense", "Utilities", "UPI", chk_id),
            (4, "UPI/DR/BIGBASKET DAILY GROCERIES", "BigBasket", "2840.00", "expense", "Groceries", "UPI", chk_id),
            (5, "AUTOPAY/NETFLIX INDIA SUBSCRIPTION", "Netflix", "649.00", "expense", "Entertainment", "Credit Card", cc_id),
            (6, "UPI/DR/SWIGGY FOOD ORDER", "Swiggy", "540.00", "expense", "Food & Dining", "UPI", chk_id),
            (7, "POS/INDIANOIL FUEL STATION", "IndianOil", "2400.00", "expense", "Transport", "Debit Card", chk_id),
            (8, "AUTOPAY/SPOTIFY INDIA PREMIUM", "Spotify", "119.00", "expense", "Entertainment", "Credit Card", cc_id),
            (9, "UPI/DR/BLINKIT EXPRESS GROCERY", "Blinkit", "920.00", "expense", "Groceries", "UPI", chk_id),
            (10, "UPI/DR/UBER INDIA TRIP", "Uber", "415.00", "expense", "Transport", "UPI", chk_id),
            (11, "UPI/DR/APOLLO PHARMACY HEALTHCARE", "Apollo Pharmacy", "1260.00", "expense", "Healthcare", "UPI", chk_id),
            (12, "NEFT/SAVINGS TRANSFER TO SBI RESERVE", "SBI Savings Transfer", "25000.00", "transfer", "Transfer", "NEFT", chk_id),
            (13, "UPI/DR/ZOMATO DINNER DELIVERY", "Zomato", "780.00", "expense", "Food & Dining", "UPI", chk_id),
            (14, "POS/AMAZON INDIA RETAIL", "Amazon India", "3490.00", "expense", "Shopping", "Credit Card", cc_id),
            (15, "UPI/DR/BESCOM ELECTRICITY BILL", "BESCOM", "2150.00", "expense", "Utilities", "UPI", chk_id),
            (16, "UPI/DR/ZEPTO GROCERIES", "Zepto", "745.00", "expense", "Groceries", "UPI", chk_id),
            (17, "UPI/DR/THIRD WAVE COFFEE", "Third Wave Coffee", "385.00", "expense", "Food & Dining", "UPI", chk_id),
            (18, "ATM/WDL/HDFC KORAMANGALA ATM", "HDFC ATM", "3000.00", "expense", "Cash & ATM", "ATM", chk_id),
            (19, "UPI/DR/AIRTEL POSTPAID MOBILE", "Airtel", "799.00", "expense", "Utilities", "UPI", chk_id),
            (20, "UPI/DR/DMART SUPERMARKET", "DMart", "3620.00", "expense", "Groceries", "UPI", chk_id),
            (21, "UPI/DR/SWIGGY INSTAMART & DINING", "Swiggy", "690.00", "expense", "Food & Dining", "UPI", chk_id),
            (22, "POS/FLIPKART ELECTRONICS", "Flipkart", "2850.00", "expense", "Shopping", "Credit Card", cc_id),
            (23, "UPI/DR/OLA CABS AIRPORT RIDE", "Ola Cabs", "890.00", "expense", "Transport", "UPI", chk_id),
            (24, "UPI/DR/1MG DIAGNOSTICS", "Tata 1mg", "1450.00", "expense", "Healthcare", "UPI", chk_id),
            (25, "UPI/DR/ZOMATO WEEKEND ORDER", "Zomato", "960.00", "expense", "Food & Dining", "UPI", chk_id),
            (26, "POS/SHELL PETROL PUMP", "Shell", "2100.00", "expense", "Transport", "Credit Card", cc_id),
            (27, "UPI/DR/BIGBASKET MONTHLY STOCKUP", "BigBasket", "2490.00", "expense", "Groceries", "UPI", chk_id),
            (28, "IMPS/FREELANCE CONSULTING PAYOUT", "Design Advisory", "18500.00", "income", "Income", "IMPS", chk_id),
            (29, "POS/MYNTRA APPAREL", "Myntra", "2399.00", "expense", "Shopping", "Credit Card", cc_id),
            (30, "UPI/DR/SWIGGY DINING", "Swiggy", "625.00", "expense", "Food & Dining", "UPI", chk_id),
        ]

        refund_candidates: list[Transaction] = []

        for m_offset in (-5, -4, -3, -2, -1, 0):
            yr, mo = _add_months(today, m_offset)
            for day, desc, merch, amt, ttype, cat, rail, acc in monthly_templates:
                tx_d = date(yr, mo, min(day, 28 if mo == 2 else 30))
                if tx_d > today:
                    continue
                t_acc = sav_id if ttype == "transfer" else None
                # Slight month-to-month variation so charts look organic
                adj = Decimal(amt) + Decimal(str((m_offset + 4) * (15 if ttype == "expense" else 0)))
                tx = add_tx(
                    tx_date=tx_d,
                    description=f"{desc} [{yr}-{mo:02d}]",
                    amount=str(adj),
                    tx_type=ttype,
                    account_id=acc,
                    merchant=merch,
                    category=cat,
                    payment_method=rail,
                    transfer_account_id=t_acc,
                )
                if merch in ("Amazon India", "Myntra", "Flipkart") and m_offset in (-3, -2, -1):
                    refund_candidates.append(tx)

        # Add linked refunds for realism
        for idx, orig in enumerate(refund_candidates[:3]):
            r_date = min(orig.transaction_date + timedelta(days=3), today)
            r_amt = (orig.amount * Decimal("0.50")).quantize(Decimal("0.01"))
            add_tx(
                tx_date=r_date,
                description=f"REFUND/{orig.merchant.upper()} RETURN #{idx+1}",
                amount=str(r_amt),
                tx_type="refund",
                account_id=orig.account_id or cc_id,
                merchant=orig.merchant,
                category=orig.category,
                payment_method=orig.payment_method or "Credit Card",
                refund_of_id=orig.id,
            )
            linked_refunds += 1

        # Current month active spend (ensure Dec/current month has rich activity even early in month)
        recent_burst = [
            (max(today - timedelta(days=4), today.replace(day=1)), "UPI/DR/SWIGGY GOURMET ORDER", "Swiggy", "1850.00", "Food & Dining", "UPI", chk_id),
            (max(today - timedelta(days=3), today.replace(day=1)), "POS/AMAZON INDIA HOME", "Amazon India", "6490.00", "Shopping", "Credit Card", cc_id),
            (max(today - timedelta(days=2), today.replace(day=1)), "UPI/DR/ZOMATO DINNER", "Zomato", "1420.00", "Food & Dining", "UPI", chk_id),
            (max(today - timedelta(days=1), today.replace(day=1)), "POS/MYNTRA WINTER JACKET", "Myntra", "4299.00", "Shopping", "Credit Card", cc_id),
            (today, "UPI/DR/THIRD WAVE COFFEE MORNING", "Third Wave Coffee", "460.00", "Food & Dining", "UPI", chk_id),
        ]
        for d, desc, merch, amt, cat, rail, acc in recent_burst:
            add_tx(d, desc, amt, "expense", acc, merch, cat, rail)

        # Ambiguous transactions for Review Center (no category override -> triggers NEEDS_REVIEW)
        ambiguous_rows = [
            (max(today - timedelta(days=5), today.replace(day=1)), "UPI/DR/99481023/RAHUL SHARMA P2P", "", "4500.00", "UPI"),
            (max(today - timedelta(days=4), today.replace(day=1)), "POS/441928/CHENN RETAIL MART 991", "", "2750.00", "Debit Card"),
            (max(today - timedelta(days=3), today.replace(day=1)), "NEFT/MISC/REF-77218/SETTLEMENT", "", "6200.00", "NEFT"),
            (max(today - timedelta(days=2), today.replace(day=1)), "UPI/DR/77120411/LOCAL VENDOR 42", "", "1180.00", "UPI"),
            (max(today - timedelta(days=1), today.replace(day=1)), "IMPS/UNKNOWN/TXN-558291", "", "3400.00", "IMPS"),
        ]
        for d, desc, merch, amt, rail in ambiguous_rows:
            add_tx(d, desc, amt, "expense", chk_id, merch, None, rail)

        # Realistic monthly INR budgets (Food & Shopping intentionally high utilization)
        budgets = [
            ("Groceries", "12000.00"),
            ("Food & Dining", "6000.00"),
            ("Shopping", "8500.00"),
            ("Transport", "6500.00"),
            ("Utilities", "5000.00"),
            ("Healthcare", "3500.00"),
        ]
        for cat, lim in budgets:
            db.add(
                Budget(
                    user_id=user.id,
                    category=cat,
                    limit_amount=Decimal(lim),
                    currency="INR",
                    period="monthly",
                )
            )

        # Realistic INR Savings Goals
        db.add_all(
            [
                Goal(
                    user_id=user.id,
                    name="Emergency Runway (6 Months)",
                    title="Emergency Runway (6 Months)",
                    category="emergency",
                    target_amount=Decimal("600000.00"),
                    current_amount=Decimal("320000.00"),
                    currency="INR",
                    target_date=today + timedelta(days=270),
                    monthly_contribution=Decimal("20000.00"),
                    priority="high",
                    status="active",
                ),
                Goal(
                    user_id=user.id,
                    name="Japan Autumn Trip",
                    title="Japan Autumn Trip",
                    category="travel",
                    target_amount=Decimal("250000.00"),
                    current_amount=Decimal("95000.00"),
                    currency="INR",
                    target_date=today + timedelta(days=330),
                    monthly_contribution=Decimal("12000.00"),
                    priority="medium",
                    status="active",
                ),
            ]
        )
        db.commit()

        return {
            "email": DEMO_EMAIL,
            "user_id": user.id,
            "transactions_ingested": ingested,
            "linked_refunds": linked_refunds,
            "budgets": len(budgets),
            "goals": 2,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed isolated FINORA INR demo account.")
    parser.add_argument("--no-reset", action="store_true", help="Do not clear existing demo user data first.")
    args = parser.parse_args()
    summary = seed_demo_account(reset=not args.no_reset)
    print("DEMO_SEED_OK:", summary)
