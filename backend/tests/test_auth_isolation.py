import pytest
from datetime import date
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import User, Account, Transaction, Budget, Goal
from app.core.security import get_password_hash, create_access_token

@pytest.fixture
def client_and_db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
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
    
    # Pre-create two distinct users
    db = Session(engine)
    user_a = User(
        id=1,
        email="alice@finora.test",
        hashed_password=get_password_hash("alice_secure_password"),
        full_name="Alice Sterling",
        is_active=True,
    )
    user_b = User(
        id=2,
        email="bob@finora.test",
        hashed_password=get_password_hash("bob_secure_password"),
        full_name="Bob Vance",
        is_active=True,
    )
    db.add_all([user_a, user_b])
    db.commit()
    db.close()
    
    yield client, engine
    app.dependency_overrides.clear()

def test_user_registration_and_authentication(client_and_db):
    client, _ = client_and_db
    
    # 1. Register new user
    res = client.post("/api/v1/auth/register", json={
        "email": "charlie@finora.test",
        "password": "charlie_password_123",
        "full_name": "Charlie Chaplin"
    })
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "charlie@finora.test"
    assert data["full_name"] == "Charlie Chaplin"
    
    # 2. Login with correct credentials
    login_res = client.post("/api/v1/auth/login", json={
        "email": "charlie@finora.test",
        "password": "charlie_password_123"
    })
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    assert token is not None
    
    # 3. Login with wrong password
    bad_login = client.post("/api/v1/auth/login", json={
        "email": "charlie@finora.test",
        "password": "wrong_password"
    })
    assert bad_login.status_code == 401
    
    # 4. Access /auth/me with Bearer token
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "charlie@finora.test"

def test_strict_multi_user_isolation(client_and_db):
    client, _ = client_and_db
    
    token_a = create_access_token({"sub": "1", "email": "alice@finora.test"})
    token_b = create_access_token({"sub": "2", "email": "bob@finora.test"})
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    
    # Alice creates an account
    acc_res = client.post("/api/v1/accounts", json={
        "id": "acc_alice_01",
        "name": "Alice Private Treasury",
        "type": "checking",
        "balance": 25000.0,
        "institution": "JPMorgan Chase",
        "mask": "••1111"
    }, headers=headers_a)
    assert acc_res.status_code == 201
    
    # Bob lists accounts -> must NOT see Alice's account
    bob_accounts = client.get("/api/v1/accounts", headers=headers_b).json()
    assert not any(a["id"] == "acc_alice_01" for a in bob_accounts)
    
    # Bob directly queries Alice's account by ID -> must be 403 Forbidden
    direct_acc = client.get("/api/v1/accounts/acc_alice_01", headers=headers_b)
    assert direct_acc.status_code == 403
    
    # Alice creates a transaction
    tx_res = client.post("/api/v1/transactions", json={
        "transaction_date": "2026-11-20",
        "description": "Confidential Alice Executive Wire",
        "merchant": "Private Client",
        "amount": 5000.0,
        "transaction_type": "income",
        "category": "Income",
        "account_id": "acc_alice_01"
    }, headers=headers_a)
    assert tx_res.status_code == 201
    alice_tx_id = tx_res.json()["id"]
    
    # Bob lists transactions -> must NOT contain Alice's transaction
    bob_txs = client.get("/api/v1/transactions", headers=headers_b).json()
    assert not any(t["id"] == alice_tx_id for t in bob_txs["items"])
    
    # Bob attempts to delete Alice's transaction -> must be 403 Forbidden
    del_res = client.delete(f"/api/v1/transactions/{alice_tx_id}", headers=headers_b)
    assert del_res.status_code == 403
    
    # Alice creates a Goal
    goal_res = client.post("/api/v1/goals", json={
        "name": "Alice Superyacht Fund",
        "category": "lifestyle",
        "target_amount": 500000.0,
        "current_amount": 100000.0,
        "monthly_contribution": 10000.0
    }, headers=headers_a)
    assert goal_res.status_code == 201
    alice_goal_id = goal_res.json()["id"]
    
    # Bob lists goals -> must NOT see Alice's goal
    bob_goals = client.get("/api/v1/goals", headers=headers_b).json()
    assert not any(g["id"] == alice_goal_id for g in bob_goals)
    
    # Bob attempts to update Alice's goal -> must be 403 Forbidden
    update_res = client.put(f"/api/v1/goals/{alice_goal_id}", json={
        "name": "Tampered Goal",
        "category": "lifestyle",
        "target_amount": 1.0,
        "current_amount": 0.0,
        "monthly_contribution": 0.0
    }, headers=headers_b)
    assert update_res.status_code == 403
