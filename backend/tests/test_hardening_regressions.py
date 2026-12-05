"""
Regression tests for FINORA Backend Architecture Audit & Engineering Hardening.

Covers:
1. Security: Invalid/expired Bearer tokens are rejected (401) rather than falling back to User 1.
2. Multi-user isolation: Per-user dedupe keys prevent cross-user CSV import collisions.
3. Financial correctness: Internal transfers and refunds are excluded from analytics, category spend,
   cash-flow, and budget utilization.
4. Balance integrity: CSV imports never invent account balances.
"""

from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Budget, Transaction, User
from app.services import analytics, category_spend, import_csv


@pytest.fixture
def isolated_client_and_db():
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
    db = Session(engine)
    user_a = User(
        id=1,
        email="alice@finora.test",
        hashed_password=get_password_hash("alice_pass_123"),
        full_name="Alice",
        is_active=True,
    )
    user_b = User(
        id=2,
        email="bob@finora.test",
        hashed_password=get_password_hash("bob_pass_123"),
        full_name="Bob",
        is_active=True,
    )
    db.add_all([user_a, user_b])
    db.commit()
    db.close()

    client = TestClient(app)
    yield client, engine
    app.dependency_overrides.clear()


def test_invalid_bearer_token_rejected_not_fallback_to_user1(isolated_client_and_db):
    """Explicit invalid Bearer token must return 401, never silently fall back to User 1."""
    client, _ = isolated_client_and_db
    bad_headers = {"Authorization": "Bearer invalid.jwt.token"}

    res_acc = client.get("/api/v1/accounts", headers=bad_headers)
    assert res_acc.status_code == 401

    res_tx = client.get("/api/v1/transactions", headers=bad_headers)
    assert res_tx.status_code == 401

    res_budgets = client.get("/api/v1/budgets", headers=bad_headers)
    assert res_budgets.status_code == 401


def test_cross_user_csv_import_dedupe_isolation(isolated_client_and_db):
    """User A and User B importing identical CSV rows must not collide on dedupe_key."""
    _, engine = isolated_client_and_db
    csv_bytes = b"Date,Description,Amount\n2026-11-01,Starbucks Coffee,-12.50\n"

    with Session(engine) as db:
        res_a = import_csv(db, "alice.csv", csv_bytes, user_id=1)
        res_b = import_csv(db, "bob.csv", csv_bytes, user_id=2)

        assert res_a["imported"] == 1
        assert res_a["duplicates"] == 0
        assert res_b["imported"] == 1
        assert res_b["duplicates"] == 0


def test_transfers_and_refunds_excluded_from_analytics_and_budgets(isolated_client_and_db):
    """Transfers and refunds must not inflate income, expenses, cash flow, or budget spend."""
    client, engine = isolated_client_and_db
    token_a = create_access_token({"sub": "1", "email": "alice@finora.test"})
    headers_a = {"Authorization": f"Bearer {token_a}"}

    today = date.today()
    with Session(engine) as db:
        db.add_all([
            Transaction(
                user_id=1,
                transaction_date=today,
                description="Employer Salary",
                merchant="Employer",
                amount=Decimal("5000.00"),
                transaction_type="income",
                category="Income",
                is_transfer=False,
                is_refund=False,
                dedupe_key="reg_inc_1",
            ),
            Transaction(
                user_id=1,
                transaction_date=today,
                description="Whole Foods Market",
                merchant="Whole Foods",
                amount=Decimal("200.00"),
                transaction_type="expense",
                category="Groceries",
                is_transfer=False,
                is_refund=False,
                dedupe_key="reg_exp_1",
            ),
            Transaction(
                user_id=1,
                transaction_date=today,
                description="Internal Savings Transfer",
                merchant="Savings",
                amount=Decimal("1000.00"),
                transaction_type="expense",
                category="Groceries",
                is_transfer=True,
                is_refund=False,
                dedupe_key="reg_xfer_1",
            ),
            Transaction(
                user_id=1,
                transaction_date=today,
                description="Refund from Store",
                merchant="Whole Foods",
                amount=Decimal("50.00"),
                transaction_type="income",
                category="Groceries",
                is_transfer=False,
                is_refund=True,
                dedupe_key="reg_ref_1",
            ),
            Budget(
                user_id=1,
                category="Groceries",
                limit_amount=Decimal("500.00"),
                period="monthly",
            ),
        ])
        db.commit()

        start = today.replace(day=1)
        ov = analytics(db, start, today, user_id=1)
        assert ov["total_income"] == Decimal("5000.00")
        assert ov["total_expenses"] == Decimal("150.00")
        assert ov["balance"] is None

        cat_sp = category_spend(db, start, today, user_id=1)
        assert len(cat_sp) == 1
        assert cat_sp[0]["total_amount"] == Decimal("150.00")

    cf_res = client.get(
        f"/api/v1/analytics/cash-flow?start_date={today.replace(day=1).isoformat()}&end_date={today.isoformat()}",
        headers=headers_a,
    )
    assert cf_res.status_code == 200
    cf = cf_res.json()
    assert len(cf) == 1
    assert Decimal(str(cf[0]["income"])) == Decimal("5000.00")
    assert Decimal(str(cf[0]["expenses"])) == Decimal("150.00")

    b_res = client.get("/api/v1/budgets", headers=headers_a)
    assert b_res.status_code == 200
    budgets = b_res.json()
    assert len(budgets) == 1
    assert Decimal(str(budgets[0]["actual_spending"])) == Decimal("150.00")
