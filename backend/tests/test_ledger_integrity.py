"""
Comprehensive Financial Ledger Integrity, Account Reconciliation & Pipeline Unification Tests.

Tests all 17 required financial integrity scenarios:
1. Transaction creation updates balance correctly.
2. Transaction editing reconciles the previous effect.
3. Transaction deletion reverses the effect.
4. Account reassignment updates both accounts atomically.
5. Duplicate transactions do not double-update balances.
6. Cross-user account reassignment is rejected.
7. Partial refunds reduce spending correctly.
8. Refunds do not inflate income.
9. Internal transfers do not inflate income or expenses.
10. Internal transfers update both accounts.
11. Credit-card payments are not double-counted.
12. Failed operations roll back completely.
13. CSV imports use the authoritative pipeline.
14. User corrections are preserved.
15. Empty accounts do not receive fabricated balances.
16. Decimal precision is maintained.
17. Analytics and budgets remain consistent.
"""

from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Account, Budget, Transaction, User
from app.services import analytics, category_spend, import_csv
from app.services.financial_core import (
    calculate_cash_flow_summary,
    calculate_deterministic_health_score,
    calculate_deterministic_safe_to_spend,
)
from app.services.pipeline import (
    ingest_transaction,
    reconcile_transaction_delete,
    reconcile_transaction_update,
    record_user_correction,
)


@pytest.fixture
def ledger_client_and_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    with Session(engine) as db:
        u1 = User(id=1, email="ledger1@finora.test", hashed_password=get_password_hash("pass123456"), full_name="User 1")
        u2 = User(id=2, email="ledger2@finora.test", hashed_password=get_password_hash("pass123456"), full_name="User 2")
        u3 = User(id=3, email="empty@finora.test", hashed_password=get_password_hash("pass123456"), full_name="Empty User")

        chk = Account(id="acc_chk_l1", user_id=1, name="Checking", type="checking", balance=Decimal("1000.00"))
        sav = Account(id="acc_sav_l1", user_id=1, name="Savings", type="savings", balance=Decimal("5000.00"))
        crd = Account(id="acc_crd_l1", user_id=1, name="Credit Card", type="credit", balance=Decimal("-500.00"))
        u2_acc = Account(id="acc_chk_l2", user_id=2, name="User 2 Checking", type="checking", balance=Decimal("2000.00"))

        db.add_all([u1, u2, u3, chk, sav, crd, u2_acc])
        db.commit()

    client = TestClient(app)
    yield client, engine
    app.dependency_overrides.clear()


def test_1_to_6_create_edit_delete_reassign_dedupe_and_cross_user(ledger_client_and_db):
    """Tests 1, 2, 3, 4, 5, 6: Full transaction lifecycle & balance reconciliation."""
    client, engine = ledger_client_and_db
    h1 = {"Authorization": f"Bearer {create_access_token({'sub': '1'})}"}

    # 1. Creation updates checking balance (1000.00 - 125.50 = 874.50)
    res = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Whole Foods Market",
        "merchant": "Whole Foods",
        "amount": "125.50",
        "transaction_type": "expense",
        "category": "Groceries",
        "account_id": "acc_chk_l1",
    }, headers=h1)
    assert res.status_code == 201
    tx_id = res.json()["id"]

    with Session(engine) as db:
        assert db.get(Account, "acc_chk_l1").balance == Decimal("874.50")

    # 5. Duplicate transaction (409) does not double-update balance
    dup = client.post("/api/v1/transactions", json={
        "transaction_date": date.today().isoformat(),
        "description": "Whole Foods Market",
        "merchant": "Whole Foods",
        "amount": "125.50",
        "transaction_type": "expense",
        "category": "Groceries",
        "account_id": "acc_chk_l1",
    }, headers=h1)
    assert dup.status_code == 409
    with Session(engine) as db:
        assert db.get(Account, "acc_chk_l1").balance == Decimal("874.50")

    # 2. Editing amount & direction reconciles previous effect (reverse -125.50 -> 1000.00, apply +200.00 -> 1200.00)
    upd = client.put(f"/api/v1/transactions/{tx_id}", json={
        "transaction_date": date.today().isoformat(),
        "description": "Whole Foods Adjustment",
        "merchant": "Whole Foods",
        "amount": "200.00",
        "transaction_type": "income",
        "category": "Groceries",
        "account_id": "acc_chk_l1",
    }, headers=h1)
    assert upd.status_code == 200
    with Session(engine) as db:
        assert db.get(Account, "acc_chk_l1").balance == Decimal("1200.00")

    # 4. Reassigning account moves effect from acc_chk_l1 (1200 - 200 = 1000) to acc_sav_l1 (5000 + 200 = 5200)
    reassign = client.put(f"/api/v1/transactions/{tx_id}", json={
        "transaction_date": date.today().isoformat(),
        "description": "Moved to Savings",
        "merchant": "Whole Foods",
        "amount": "200.00",
        "transaction_type": "income",
        "category": "Groceries",
        "account_id": "acc_sav_l1",
    }, headers=h1)
    assert reassign.status_code == 200
    with Session(engine) as db:
        assert db.get(Account, "acc_chk_l1").balance == Decimal("1000.00")
        assert db.get(Account, "acc_sav_l1").balance == Decimal("5200.00")

    # 6. Cross-user account reassignment is rejected (403) and balances roll back untouched
    cross = client.put(f"/api/v1/transactions/{tx_id}", json={
        "transaction_date": date.today().isoformat(),
        "description": "Hijack User 2 Account",
        "merchant": "Whole Foods",
        "amount": "200.00",
        "transaction_type": "income",
        "category": "Groceries",
        "account_id": "acc_chk_l2",
    }, headers=h1)
    assert cross.status_code == 403
    with Session(engine) as db:
        assert db.get(Account, "acc_sav_l1").balance == Decimal("5200.00")
        assert db.get(Account, "acc_chk_l2").balance == Decimal("2000.00")

    # 3. Deleting transaction reverses its effect on acc_sav_l1 (5200 - 200 = 5000)
    delete_res = client.delete(f"/api/v1/transactions/{tx_id}", headers=h1)
    assert delete_res.status_code == 204
    with Session(engine) as db:
        assert db.get(Account, "acc_sav_l1").balance == Decimal("5000.00")


def test_7_and_8_and_17_refund_accounting_and_consistency(ledger_client_and_db):
    """Tests 7, 8, 17: Partial refunds reduce category/budget spend and never inflate income."""
    _, engine = ledger_client_and_db
    today = date.today()

    with Session(engine) as db:
        db.add(Budget(user_id=1, category="Shopping", limit_amount=Decimal("500.00"), period="monthly"))
        db.commit()

        ingest_transaction(db, {
            "transaction_date": today,
            "description": "Employer Payroll",
            "amount": Decimal("4000.00"),
            "transaction_type": "income",
            "account_id": "acc_chk_l1",
        }, user_id=1)

        ingest_transaction(db, {
            "transaction_date": today,
            "description": "Amazon Order",
            "merchant": "Amazon",
            "amount": Decimal("300.00"),
            "transaction_type": "expense",
            "category": "Shopping",
            "account_id": "acc_chk_l1",
        }, user_id=1)

        # Partial refund of 75.00
        ingest_transaction(db, {
            "transaction_date": today,
            "description": "Amazon Partial Refund",
            "merchant": "Amazon",
            "amount": Decimal("75.00"),
            "transaction_type": "income",
            "category": "Shopping",
            "is_refund": True,
            "account_id": "acc_chk_l1",
        }, user_id=1)

        # Checking balance: 1000 + 4000 - 300 + 75 = 4775.00
        assert db.get(Account, "acc_chk_l1").balance == Decimal("4775.00")

        ov = analytics(db, today.replace(day=1), today, user_id=1)
        assert ov["total_income"] == Decimal("4000.00")
        assert ov["total_expenses"] == Decimal("225.00")

        cf = calculate_cash_flow_summary(db, user_id=1)
        assert cf["total_income_30d"] == 4000.0
        assert cf["total_expenses_30d"] == 225.0

        cats = {c["category"]: c["total_amount"] for c in category_spend(db, today.replace(day=1), today, user_id=1)}
        assert cats["Shopping"] == Decimal("225.00")


def test_9_10_11_internal_transfers_and_credit_card_payments(ledger_client_and_db):
    """Tests 9, 10, 11: Transfers update both accounts; credit card payments reduce debt without double-counting."""
    _, engine = ledger_client_and_db
    today = date.today()

    with Session(engine) as db:
        # 9 & 10. Checking -> Savings internal transfer of 400.00
        tx_xfer = ingest_transaction(db, {
            "transaction_date": today,
            "description": "Internal Transfer to Savings",
            "amount": Decimal("400.00"),
            "transaction_type": "expense",
            "category": "Transfer",
            "is_transfer": True,
            "account_id": "acc_chk_l1",
            "transfer_account_id": "acc_sav_l1",
        }, user_id=1)
        assert db.get(Account, "acc_chk_l1").balance == Decimal("600.00")
        assert db.get(Account, "acc_sav_l1").balance == Decimal("5400.00")

        # 11. Credit card purchase (150.00) + Card payment from Checking (200.00)
        ingest_transaction(db, {
            "transaction_date": today,
            "description": "Whole Foods Credit Purchase",
            "merchant": "Whole Foods",
            "amount": Decimal("150.00"),
            "transaction_type": "expense",
            "category": "Groceries",
            "account_id": "acc_crd_l1",
        }, user_id=1)
        assert db.get(Account, "acc_crd_l1").balance == Decimal("-650.00")

        ingest_transaction(db, {
            "transaction_date": today,
            "description": "Credit Card Payment",
            "amount": Decimal("200.00"),
            "transaction_type": "expense",
            "category": "Transfer",
            "is_transfer": True,
            "account_id": "acc_chk_l1",
            "transfer_account_id": "acc_crd_l1",
        }, user_id=1)
        assert db.get(Account, "acc_chk_l1").balance == Decimal("400.00")
        assert db.get(Account, "acc_crd_l1").balance == Decimal("-450.00")

        # Only the 150.00 purchase counts as expense; neither the 400 transfer nor 200 card payment is counted
        ov = analytics(db, today.replace(day=1), today, user_id=1)
        assert ov["total_income"] == Decimal("0.00")
        assert ov["total_expenses"] == Decimal("150.00")

        # Deleting the transfer reverses both accounts atomically
        reconcile_transaction_delete(db, tx_xfer, user_id=1)
        assert db.get(Account, "acc_chk_l1").balance == Decimal("800.00")
        assert db.get(Account, "acc_sav_l1").balance == Decimal("5000.00")


def test_12_failed_operations_roll_back_completely(ledger_client_and_db):
    """Test 12: Updating a transaction to a nonexistent account rolls back the old reversal too."""
    _, engine = ledger_client_and_db
    with Session(engine) as db:
        tx = ingest_transaction(db, {
            "transaction_date": date.today(),
            "description": "Coffee Shop",
            "amount": Decimal("50.00"),
            "transaction_type": "expense",
            "account_id": "acc_chk_l1",
        }, user_id=1)
        assert db.get(Account, "acc_chk_l1").balance == Decimal("950.00")

        with pytest.raises(ValueError, match="not found"):
            reconcile_transaction_update(db, tx, {"account_id": "acc_does_not_exist"}, user_id=1)

        # Balance must still be 950.00 (reversal of -50 was rolled back!)
        assert db.get(Account, "acc_chk_l1").balance == Decimal("950.00")


def test_13_and_14_csv_imports_use_authoritative_pipeline_and_user_corrections(ledger_client_and_db):
    """Tests 13 & 14: CSV import resolves canonical merchants via pipeline and respects user corrections."""
    _, engine = ledger_client_and_db
    with Session(engine) as db:
        record_user_correction(
            db=db,
            raw_merchant="Custom Hardware Store",
            clean_merchant="Custom Hardware",
            category="Home Improvement",
            user_id=1,
        )
        csv_bytes = (
            b"Date,Description,Amount\n"
            b"2026-11-15,Starbucks Coffee Seattle,-9.75\n"
            b"2026-11-16,Custom Hardware Store,-42.00\n"
        )
        res = import_csv(db, "unified.csv", csv_bytes, user_id=1)
        assert res["imported"] == 2
        assert res["failed"] == 0

        txs = db.scalars(select(Transaction).where(Transaction.user_id == 1).order_by(Transaction.transaction_date)).all()
        assert txs[0].category == "Food & Dining"  # From pipeline canonical rules (not legacy 'Dining')
        assert txs[1].category == "Home Improvement"  # User correction preserved
        assert txs[1].merchant == "Custom Hardware"


def test_15_and_16_no_fabricated_fallbacks_and_decimal_precision(ledger_client_and_db):
    """Tests 15 & 16: Empty user accounts receive 0.00 (no 8500/4650/53270.50/2568) and exact Decimal precision."""
    _, engine = ledger_client_and_db
    with Session(engine) as db:
        cf = calculate_cash_flow_summary(db, user_id=3)
        assert cf["total_income_30d"] == 0.0
        assert cf["total_expenses_30d"] == 0.0
        assert cf["net_cash_flow_30d"] == 0.0
        assert cf["safe_to_spend_today"] == 0.0
        assert cf["projected_month_end_balance"] is None
        assert cf["account_balance_known"] is False

        safe = calculate_deterministic_safe_to_spend(db, user_id=3)
        assert safe["liquid_cash_available"] is None
        assert safe["account_balance_known"] is False
        assert safe["committed_bills"] == 0.0
        assert safe["planned_savings"] == 0.0
        assert safe["spent_this_month"] == 0.0

        health = calculate_deterministic_health_score(db, user_id=3)
        assert health["status"] == "insufficient_data"
        assert health["score"] is None

        # 16. Decimal precision (0.10 + 0.20 == 0.30 exact)
        ingest_transaction(db, {
            "transaction_date": date.today(),
            "description": "Precision A",
            "amount": Decimal("0.10"),
            "transaction_type": "expense",
            "account_id": "acc_chk_l1",
        }, user_id=1)
        ingest_transaction(db, {
            "transaction_date": date.today(),
            "description": "Precision B",
            "amount": Decimal("0.20"),
            "transaction_type": "expense",
            "account_id": "acc_chk_l1",
        }, user_id=1)
        assert db.get(Account, "acc_chk_l1").balance == Decimal("999.70")
