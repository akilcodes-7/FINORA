from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import Account, Transaction


@pytest.fixture
def tx_client_and_db():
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


def _register_and_login(client: TestClient, email: str, full_name: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SecurePassword123!", "full_name": full_name},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        headers={"X-Session-Mode": "cookie"},
        json={"email": email, "password": "SecurePassword123!"},
    )
    assert login.status_code == 200
    assert login.json() == {"authenticated": True, "token_type": "cookie"}


def test_new_user_with_no_accounts_cannot_post_to_nonexistent_account(tx_client_and_db):
    client, engine = tx_client_and_db
    _register_and_login(client, "noacc@finora.test", "No Account User")

    assert client.get("/api/v1/accounts").json() == []

    res = client.post(
        "/api/transactions",
        json={
            "date": "2026-11-28",
            "amount": -42.50,
            "description": "Coffee",
            "merchant": "Cafe",
            "category": "Dining & food",
            "account_id": "acc_chk_01",
        },
    )
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "invalid_transaction"

    with Session(engine) as db:
        assert db.scalars(select(Transaction)).all() == []


def test_user_with_one_account_creates_transactions_and_reconciles_balance(tx_client_and_db):
    client, _ = tx_client_and_db
    _register_and_login(client, "oneacc@finora.test", "One Account User")

    acc_res = client.post(
        "/api/v1/accounts",
        json={
            "id": "acc_user1_chk",
            "name": "Primary Checking",
            "type": "checking",
            "balance": "1000.00",
            "institution": "Mercury",
            "mask": "1234",
        },
    )
    assert acc_res.status_code == 201

    exp_res = client.post(
        "/api/transactions",
        json={
            "date": "2026-11-28",
            "amount": -125.75,
            "description": "Groceries",
            "merchant": "Whole Foods",
            "category": "Groceries",
            "account_id": "acc_user1_chk",
            "account_name": "Primary Checking",
        },
    )
    assert exp_res.status_code == 200
    assert exp_res.json()["account_id"] == "acc_user1_chk"

    inc_res = client.post(
        "/api/transactions",
        json={
            "date": "2026-11-28",
            "amount": 500.25,
            "description": "Retainer",
            "merchant": "Client",
            "category": "Income",
            "account_id": "acc_user1_chk",
            "account_name": "Primary Checking",
        },
    )
    assert inc_res.status_code == 200

    accounts = client.get("/api/v1/accounts").json()
    assert len(accounts) == 1
    assert Decimal(str(accounts[0]["balance"])) == Decimal("1374.50")

    txs = client.get("/api/transactions").json()
    assert len(txs) == 2


def test_user_with_multiple_accounts_updates_only_target_account(tx_client_and_db):
    client, _ = tx_client_and_db
    _register_and_login(client, "multi@finora.test", "Multi Account User")

    client.post(
        "/api/v1/accounts",
        json={"id": "acc_m_1", "name": "Checking", "type": "checking", "balance": "2000.00"},
    )
    client.post(
        "/api/v1/accounts",
        json={"id": "acc_m_2", "name": "Savings", "type": "savings", "balance": "5000.00"},
    )

    r1 = client.post(
        "/api/transactions",
        json={
            "date": "2026-11-28",
            "amount": -300.00,
            "description": "Rent",
            "merchant": "Landlord",
            "category": "Bills & commitments",
            "account_id": "acc_m_1",
        },
    )
    assert r1.status_code == 200

    r2 = client.post(
        "/api/transactions",
        json={
            "date": "2026-11-28",
            "amount": 250.00,
            "description": "Interest",
            "merchant": "Treasury",
            "category": "Income",
            "account_id": "acc_m_2",
        },
    )
    assert r2.status_code == 200

    by_id = {a["id"]: Decimal(str(a["balance"])) for a in client.get("/api/v1/accounts").json()}
    assert by_id["acc_m_1"] == Decimal("1700.00")
    assert by_id["acc_m_2"] == Decimal("5250.00")


def test_cannot_create_transaction_using_another_users_account(tx_client_and_db):
    client, engine = tx_client_and_db

    _register_and_login(client, "owner@finora.test", "Owner User")
    client.post(
        "/api/v1/accounts",
        json={"id": "acc_owner_secret", "name": "Owner Vault", "type": "checking", "balance": "900.00"},
    )
    client.post("/api/v1/auth/logout")

    _register_and_login(client, "attacker@finora.test", "Attacker User")
    res = client.post(
        "/api/transactions",
        json={
            "date": "2026-11-28",
            "amount": -100.00,
            "description": "Unauthorized",
            "merchant": "Evil Corp",
            "category": "Other",
            "account_id": "acc_owner_secret",
        },
    )
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "forbidden"

    with Session(engine) as db:
        owner_acc = db.get(Account, "acc_owner_secret")
        assert owner_acc is not None
        assert owner_acc.balance == Decimal("900.00")
        assert db.scalars(select(Transaction)).all() == []
