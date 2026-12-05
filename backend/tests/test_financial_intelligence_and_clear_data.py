from datetime import date
from decimal import Decimal
import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest

from app.core.database import Base, get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import (
    Account,
    Budget,
    DeletionAuditLog,
    Goal,
    GoalContribution,
    ImportBatch,
    ShadowPredictionLog,
    Transaction,
    User,
    UserCorrection,
)
from app.services.transaction_intelligence import classify_statement_row


@pytest.fixture
def client_and_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = Session(engine)
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    with Session(engine) as db:
        db.add_all(
            [
                User(
                    id=1,
                    email="user_a@finora.test",
                    hashed_password=get_password_hash("password123"),
                    full_name="User A",
                    is_active=True,
                ),
                User(
                    id=2,
                    email="user_b@finora.test",
                    hashed_password=get_password_hash("password123"),
                    full_name="User B",
                    is_active=True,
                ),
            ]
        )
        db.commit()

    yield client, engine
    app.dependency_overrides.clear()


def test_deterministic_classification_rules():
    assert classify_statement_row("SALARY CREDIT JAN 2026", Decimal("75000.00")).classification_status == "INCOME"
    assert classify_statement_row("INTEREST CREDIT Q3", Decimal("450.00")).classification_status == "INCOME"
    assert classify_statement_row("UPI/SWIGGY/P2M", Decimal("649.50")).classification_status == "EXPENSE"
    assert classify_statement_row("ATM CASH WITHDRAWAL", Decimal("5000.00")).classification_status == "EXPENSE"
    assert classify_statement_row("SELF NEFT TRANSFER", Decimal("10000.00")).classification_status == "TRANSFER"
    assert classify_statement_row("CREDIT CARD BILL PAYMENT", Decimal("-12000.00")).classification_status == "TRANSFER"
    assert classify_statement_row("AMAZON REFUND ORDER 123", Decimal("1299.00")).classification_status == "REFUND"
    # Ambiguous positive amount without explicit type or income signal -> NEEDS_REVIEW (never INCOME!)
    ambiguous = classify_statement_row("MISC ADJUSTMENT 9981", Decimal("1500.00"))
    assert ambiguous.classification_status == "NEEDS_REVIEW"
    assert ambiguous.review_required is True


def test_needs_review_excluded_and_mixed_currency_blocked(client_and_engine):
    client, _ = client_and_engine
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "user_a@finora.test", "password": "password123"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    csv_inr = (
        "date,description,amount,currency\n"
        "2026-11-01,SALARY CREDIT NOV,50000.00,INR\n"
        "2026-11-02,UPI/SWIGGY/P2M,500.00,INR\n"
        "2026-11-03,MISC UNCLEAR ENTRY 4421,9000.00,INR\n"
    ).encode("utf-8")
    res = client.post(
        "/api/v1/transactions/import",
        headers=headers,
        files={"file": ("inr.csv", csv_inr, "text/csv")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["type_counts"]["INCOME"] == 1
    assert body["type_counts"]["EXPENSE"] == 1
    assert body["type_counts"]["NEEDS_REVIEW"] == 1

    ov = client.get(
        "/api/v1/analytics/overview?start_date=2026-11-01&end_date=2026-11-30",
        headers=headers,
    ).json()
    # NEEDS_REVIEW 9000.00 must NOT inflate income or expenses
    assert Decimal(str(ov["total_income"])) == Decimal("50000.00")
    assert Decimal(str(ov["total_expenses"])) == Decimal("500.00")
    assert ov["needs_review_count"] == 1

    # Import USD transaction -> mixed_currency=True blocks silent aggregation
    csv_usd = (
        "date,description,transaction_type,amount,currency\n"
        "2026-11-04,AWS CLOUD,EXPENSE,25.00,USD\n"
    ).encode("utf-8")
    client.post(
        "/api/v1/transactions/import",
        headers=headers,
        files={"file": ("usd.csv", csv_usd, "text/csv")},
    )
    ov_mixed = client.get(
        "/api/v1/analytics/overview?start_date=2026-11-01&end_date=2026-11-30",
        headers=headers,
    ).json()
    assert ov_mixed["mixed_currency"] is True
    assert ov_mixed["total_income"] is None
    assert ov_mixed["total_expenses"] is None
    assert "INR" in ov_mixed["currencies"] and "USD" in ov_mixed["currencies"]


def test_clear_all_financial_data_atomic_and_isolated(client_and_engine):
    client, engine = client_and_engine
    tok_a = client.post(
        "/api/v1/auth/login",
        json={"email": "user_a@finora.test", "password": "password123"},
    ).json()["access_token"]
    tok_b = client.post(
        "/api/v1/auth/login",
        json={"email": "user_b@finora.test", "password": "password123"},
    ).json()["access_token"]
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # Seed data for both User A and User B
    with Session(engine) as db:
        db.add_all(
            [
                Account(id="acc_a", user_id=1, name="A Checking", type="checking", balance=Decimal("1000.00"), currency="INR"),
                Account(id="acc_b", user_id=2, name="B Checking", type="checking", balance=Decimal("2000.00"), currency="INR"),
                Budget(user_id=1, category="Food & Dining", limit_amount=Decimal("5000.00"), currency="INR"),
                Budget(user_id=2, category="Food & Dining", limit_amount=Decimal("5000.00"), currency="INR"),
                Goal(id=10, user_id=1, name="A Goal", target_amount=Decimal("10000.00"), currency="INR"),
                Goal(id=20, user_id=2, name="B Goal", target_amount=Decimal("10000.00"), currency="INR"),
                GoalContribution(goal_id=10, user_id=1, amount=Decimal("500.00")),
                GoalContribution(goal_id=20, user_id=2, amount=Decimal("500.00")),
                UserCorrection(user_id=1, raw_merchant="swiggy", clean_merchant="Swiggy", category="Food & Dining"),
                UserCorrection(user_id=2, raw_merchant="swiggy", clean_merchant="Swiggy", category="Food & Dining"),
            ]
        )
        db.commit()

    csv_data = (
        "date,description,transaction_type,amount,currency\n"
        "2026-11-01,SALARY,INCOME,50000.00,INR\n"
    ).encode("utf-8")
    client.post("/api/v1/transactions/import", headers=h_a, files={"file": ("a.csv", csv_data, "text/csv")})
    client.post("/api/v1/transactions/import", headers=h_b, files={"file": ("b.csv", csv_data, "text/csv")})

    # User A clears all financial data
    del_res = client.delete("/api/v1/account/financial-data", headers=h_a)
    assert del_res.status_code == 200, del_res.text
    del_body = del_res.json()
    assert del_body["status"] == "cleared"
    assert del_body["deleted"]["transactions"] == 1
    assert del_body["deleted"]["accounts"] == 1
    assert del_body["deleted"]["budgets"] == 1
    assert del_body["deleted"]["goals"] == 1
    assert del_body["deleted"]["goal_contributions"] == 1
    assert del_body["deleted"]["user_corrections"] == 1
    assert del_body["deleted"]["import_batches"] == 1

    # User A's login account still works
    me_res = client.get("/api/v1/auth/me", headers=h_a)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "user_a@finora.test"

    # User A has 0 financial records; User B's data is 100% preserved
    with Session(engine) as db:
        assert db.scalars(select(Transaction).where(Transaction.user_id == 1)).all() == []
        assert db.scalars(select(Account).where(Account.user_id == 1)).all() == []
        assert db.scalars(select(Budget).where(Budget.user_id == 1)).all() == []
        assert db.scalars(select(Goal).where(Goal.user_id == 1)).all() == []
        assert db.scalars(select(ImportBatch).where(ImportBatch.user_id == 1)).all() == []
        assert db.scalars(select(UserCorrection).where(UserCorrection.user_id == 1)).all() == []
        assert db.scalars(select(ShadowPredictionLog).where(ShadowPredictionLog.user_id == 1)).all() == []

        audit = db.scalar(select(DeletionAuditLog).where(DeletionAuditLog.user_id == 1))
        assert audit is not None
        assert json.loads(audit.deleted_counts_json)["transactions"] == 1

        # User B untouched
        assert len(db.scalars(select(Transaction).where(Transaction.user_id == 2)).all()) == 1
        assert len(db.scalars(select(Account).where(Account.user_id == 2)).all()) == 1
        assert len(db.scalars(select(Budget).where(Budget.user_id == 2)).all()) == 1
        assert len(db.scalars(select(Goal).where(Goal.user_id == 2)).all()) == 1


def test_safe_to_spend_no_double_counting_paid_recurring_bills(client_and_engine):
    """Recurring bills already paid in the current month must not be deducted twice in Safe-to-Spend."""
    client, engine = client_and_engine
    from datetime import timedelta
    from app.services.financial_core import calculate_deterministic_safe_to_spend

    today = date.today()
    start_of_month = today.replace(day=1)
    with Session(engine) as db:
        # Income of 10,000 this month
        db.add(Transaction(
            user_id=1, transaction_date=start_of_month, description="SALARY",
            merchant="Acme", amount=Decimal("10000.00"), currency="INR",
            transaction_type="income", classification_status="INCOME",
            category="Income", dedupe_key="sts_inc_1",
        ))
        # 3 prior monthly Netflix charges + 1 THIS month (already inside spent_this_month!)
        for m_ago in (3, 2, 1):
            d = max(date(2025, 1, 1), start_of_month - timedelta(days=30 * m_ago))
            db.add(Transaction(
                user_id=1, transaction_date=d, description="NETFLIX SUBSCRIPTION",
                merchant="Netflix", amount=Decimal("500.00"), currency="INR",
                transaction_type="expense", classification_status="EXPENSE",
                category="Subscription", dedupe_key=f"sts_nf_{m_ago}",
            ))
        db.add(Transaction(
            user_id=1, transaction_date=start_of_month, description="NETFLIX SUBSCRIPTION",
            merchant="Netflix", amount=Decimal("500.00"), currency="INR",
            transaction_type="expense", classification_status="EXPENSE",
            category="Subscription", dedupe_key="sts_nf_0",
        ))
        db.commit()

        sts = calculate_deterministic_safe_to_spend(db, user_id=1)
        assert sts["spent_this_month"] == 500.0
        # Already paid this month -> committed_bills (remaining unpaid) must be 0.0, not 500.0!
        assert sts["committed_bills"] == 0.0
        assert abs(sts["safe_to_spend_monthly"] - 9500.0) <= 0.05
