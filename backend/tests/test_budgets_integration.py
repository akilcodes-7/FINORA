from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app


@pytest.fixture
def budgets_client_and_db():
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
    yield client, engine
    app.dependency_overrides.clear()


def _reg_and_login(client: TestClient, email: str, name: str):
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "BudgetPass123!", "full_name": name},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            headers={"X-Session-Mode": "cookie"},
            json={"email": email, "password": "BudgetPass123!"},
        ).status_code
        == 200
    )


def test_budget_crud_spending_and_cross_user_isolation(budgets_client_and_db):
    client, _ = budgets_client_and_db
    _reg_and_login(client, "alice.budget@finora.test", "Alice Budget")

    # 1. Empty budgets for new user
    assert client.get("/api/v1/budgets").json() == []

    # 2. Create multiple budgets
    b1 = client.post(
        "/api/v1/budgets",
        json={"category": "Dining & food", "limit_amount": "500.00", "period": "monthly"},
    )
    assert b1.status_code == 201
    b1_id = b1.json()["id"]

    b2 = client.post(
        "/api/v1/budgets",
        json={"category": "Subscriptions", "limit_amount": "150.00", "period": "monthly"},
    )
    assert b2.status_code == 201
    b2_id = b2.json()["id"]

    # Duplicate category returns 409
    dup = client.post(
        "/api/v1/budgets",
        json={"category": "Dining & food", "limit_amount": "300.00", "period": "monthly"},
    )
    assert dup.status_code == 409

    # 3. Spend against Dining & food and verify progress
    acc = client.post(
        "/api/v1/accounts",
        json={"id": "acc_b_1", "name": "Checking", "type": "checking", "balance": "2000.00"},
    )
    assert acc.status_code == 201

    tx = client.post(
        "/api/transactions",
        json={
            "date": date.today().isoformat(),
            "amount": -125.50,
            "description": "Dinner",
            "merchant": "Bistro",
            "category": "Dining & food",
            "account_id": "acc_b_1",
        },
    )
    assert tx.status_code == 200

    budgets = {b["id"]: b for b in client.get("/api/v1/budgets").json()}
    assert Decimal(str(budgets[b1_id]["actual_spending"])) == Decimal("125.50")
    assert Decimal(str(budgets[b1_id]["remaining_amount"])) == Decimal("374.50")

    # 4. Edit budget limit
    upd = client.put(
        f"/api/v1/budgets/{b1_id}",
        json={"category": "Dining & food", "limit_amount": "600.00", "period": "monthly"},
    )
    assert upd.status_code == 200
    assert Decimal(str(upd.json()["limit_amount"])) == Decimal("600.00")
    assert Decimal(str(upd.json()["remaining_amount"])) == Decimal("474.50")

    # 5. Cross-user isolation: User B cannot view, edit, or delete User A's budget
    client.post("/api/v1/auth/logout")
    _reg_and_login(client, "bob.budget@finora.test", "Bob Budget")
    assert client.get("/api/v1/budgets").json() == []
    assert (
        client.put(
            f"/api/v1/budgets/{b1_id}",
            json={"category": "Dining & food", "limit_amount": "10.00", "period": "monthly"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/budgets/{b2_id}").status_code == 403

    # 6. User A deletes second budget
    client.post("/api/v1/auth/logout")
    assert (
        client.post(
            "/api/v1/auth/login",
            headers={"X-Session-Mode": "cookie"},
            json={"email": "alice.budget@finora.test", "password": "BudgetPass123!"},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/budgets/{b2_id}").status_code == 204
    remaining_ids = [b["id"] for b in client.get("/api/v1/budgets").json()]
    assert remaining_ids == [b1_id]
