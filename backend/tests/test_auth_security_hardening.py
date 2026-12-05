"""
Comprehensive Authentication, Authorization & Multi-Tenant Security Hardening Tests.

Covers all 15 required security regression scenarios across both /api/* compatibility
routes and /api/v1/* versioned routes:
1. Missing Authorization header
2. Invalid Bearer token
3. Expired token
4. Malformed token (bad format, missing sub, non-numeric sub)
5. Inactive user
6. Valid authenticated user
7. User A accessing User B's transaction
8. User A updating User B's transaction
9. User A deleting User B's transaction
10. User A accessing/modifying User B's budget
11. User A accessing User B's shadow metrics
12. Development bypass enabled in local development
13. Development bypass attempted in production
14. Missing production secret
15. No default User 1 fallback (and cross-user account_id ingestion blocked)
"""

from datetime import date, timedelta
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, settings
from app.core.database import Base, get_db
from app.core.security import _get_jwt_secret, create_access_token, get_password_hash
from app.main import app
from app.models import Account, Budget, ShadowPredictionLog, Transaction, User
from app.services.shadow_metrics import shadow_metrics_service


@pytest.fixture
def sec_client_and_db():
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
    shadow_metrics_service.reset()

    with Session(engine) as db:
        user_a = User(
            id=1,
            email="alice@finora.test",
            hashed_password=get_password_hash("alice_password_123"),
            full_name="Alice",
            is_active=True,
        )
        user_b = User(
            id=2,
            email="bob@finora.test",
            hashed_password=get_password_hash("bob_password_123"),
            full_name="Bob",
            is_active=True,
        )
        user_inactive = User(
            id=3,
            email="inactive@finora.test",
            hashed_password=get_password_hash("inactive_pass_123"),
            full_name="Inactive User",
            is_active=False,
        )
        acc_a = Account(
            id="acc_alice_sec",
            user_id=1,
            name="Alice Checking",
            type="checking",
            balance=Decimal("1000.00"),
        )
        acc_b = Account(
            id="acc_bob_sec",
            user_id=2,
            name="Bob Checking",
            type="checking",
            balance=Decimal("9000.00"),
        )
        db.add_all([user_a, user_b, user_inactive, acc_a, acc_b])
        db.commit()

    client = TestClient(app)
    yield client, engine
    app.dependency_overrides.clear()


def test_missing_authorization_header_rejected_everywhere(sec_client_and_db):
    """1 & 15. Missing Authorization header must return 401 on /api/* and /api/v1/* (no User 1 fallback)."""
    client, _ = sec_client_and_db

    # Public routes remain accessible
    assert client.get("/api/health").status_code == 200

    protected_gets = [
        "/api/accounts",
        "/api/transactions",
        "/api/categories",
        "/api/goals",
        "/api/subscriptions",
        "/api/financial-health",
        "/api/cash-flow",
        "/api/v1/auth/me",
        "/api/v1/accounts",
        "/api/v1/transactions",
        "/api/v1/transactions/review-queue",
        "/api/v1/analytics/overview",
        "/api/v1/analytics/spending-by-category",
        "/api/v1/analytics/cash-flow",
        "/api/v1/analytics/safe-to-spend",
        "/api/v1/analytics/financial-health",
        "/api/v1/budgets",
        "/api/v1/goals",
        "/api/v1/insights",
        "/api/v1/insights/anomalies",
        "/api/v1/insights/subscriptions",
        "/api/v1/intelligence/behavior",
        "/api/v1/intelligence/data-quality",
        "/api/v1/intelligence/forecast",
        "/api/v1/ml/shadow-metrics",
    ]
    for path in protected_gets:
        res = client.get(path)
        assert res.status_code == 401, f"Expected 401 on GET {path}, got {res.status_code}"

    protected_posts = [
        ("/api/transactions", {"amount": -10, "description": "Coffee"}),
        ("/api/goals", {"title": "Trip", "target_amount": 1000}),
        ("/api/simulate", {"monthly_income": 5000}),
        ("/api/chat", {"message": "hello"}),
        ("/api/v1/simulator/savings", {"categories": [{"category": "Dining", "current_monthly_spending": 100, "reduction_percentage": 10}]}),
        ("/api/v1/aria/ask", {"question": "What is my balance?"}),
    ]
    for path, body in protected_posts:
        res = client.post(path, json=body)
        assert res.status_code == 401, f"Expected 401 on POST {path}, got {res.status_code}"


def test_invalid_expired_malformed_and_inactive_tokens(sec_client_and_db):
    """2, 3, 4, 5. Invalid, expired, malformed, and inactive-user tokens must all return 401."""
    client, _ = sec_client_and_db

    # 2. Invalid signature / garbage token
    assert client.get("/api/accounts", headers={"Authorization": "Bearer not.a.valid.jwt"}).status_code == 401
    assert client.get("/api/v1/transactions", headers={"Authorization": "Bearer garbage"}).status_code == 401

    # 3. Expired token
    expired_tok = create_access_token({"sub": "1", "email": "alice@finora.test"}, expires_delta=timedelta(seconds=-30))
    assert client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401
    assert client.get("/api/accounts", headers={"Authorization": f"Bearer {expired_tok}"}).status_code == 401

    # 4. Malformed claims: missing sub, non-numeric sub
    no_sub_tok = jwt.encode({"email": "alice@finora.test"}, _get_jwt_secret(), algorithm=settings.jwt_algorithm)
    assert client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {no_sub_tok}"}).status_code == 401

    bad_sub_tok = create_access_token({"sub": "not_an_int"})
    assert client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {bad_sub_tok}"}).status_code == 401

    # 5. Inactive user
    inactive_tok = create_access_token({"sub": "3", "email": "inactive@finora.test"})
    assert client.get("/api/v1/accounts", headers={"Authorization": f"Bearer {inactive_tok}"}).status_code == 401
    assert client.get("/api/accounts", headers={"Authorization": f"Bearer {inactive_tok}"}).status_code == 401


def test_valid_authenticated_user_on_compat_and_v1(sec_client_and_db):
    """6. Valid authenticated user can access both /api/* and /api/v1/* routes."""
    client, _ = sec_client_and_db
    tok_a = create_access_token({"sub": "1", "email": "alice@finora.test"})
    headers_a = {"Authorization": f"Bearer {tok_a}"}

    assert client.get("/api/accounts", headers=headers_a).status_code == 200
    assert client.get("/api/v1/accounts", headers=headers_a).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers_a).json()["email"] == "alice@finora.test"


def test_cross_user_transaction_budget_account_and_shadow_isolation(sec_client_and_db):
    """7, 8, 9, 10, 11. User A cannot read, update, delete, or ingest into User B's data or shadow metrics."""
    client, engine = sec_client_and_db
    tok_a = create_access_token({"sub": "1", "email": "alice@finora.test"})
    tok_b = create_access_token({"sub": "2", "email": "bob@finora.test"})
    headers_a = {"Authorization": f"Bearer {tok_a}"}
    headers_b = {"Authorization": f"Bearer {tok_b}"}

    # Bob creates a transaction & budget
    bob_tx_res = client.post("/api/v1/transactions", json={
        "transaction_date": "2026-11-20",
        "description": "Bob Private Wire",
        "merchant": "Private Vendor",
        "amount": 250.0,
        "transaction_type": "expense",
        "category": "Shopping",
        "account_id": "acc_bob_sec",
    }, headers=headers_b)
    assert bob_tx_res.status_code == 201
    bob_tx_id = bob_tx_res.json()["id"]

    bob_budget_res = client.post("/api/v1/budgets", json={
        "category": "Shopping",
        "limit_amount": 1000.0,
        "period": "monthly",
    }, headers=headers_b)
    assert bob_budget_res.status_code == 201
    bob_budget_id = bob_budget_res.json()["id"]

    # 7. Alice cannot read Bob's transaction
    assert client.get(f"/api/v1/transactions/{bob_tx_id}", headers=headers_a).status_code == 403
    alice_txs = client.get("/api/v1/transactions", headers=headers_a).json()["items"]
    assert not any(t["id"] == bob_tx_id for t in alice_txs)

    # 8. Alice cannot update or correct Bob's transaction
    assert client.put(f"/api/v1/transactions/{bob_tx_id}", json={
        "transaction_date": "2026-11-20",
        "description": "Tampered",
        "merchant": "Tampered",
        "amount": 1.0,
        "transaction_type": "expense",
        "category": "Shopping",
    }, headers=headers_a).status_code == 403
    assert client.post(f"/api/v1/transactions/{bob_tx_id}/correct", json={
        "category": "Groceries",
    }, headers=headers_a).status_code == 403

    # 9. Alice cannot delete Bob's transaction
    assert client.delete(f"/api/v1/transactions/{bob_tx_id}", headers=headers_a).status_code == 403

    # 10. Alice cannot see or modify Bob's budget
    alice_budgets = client.get("/api/v1/budgets", headers=headers_a).json()
    assert not any(b["id"] == bob_budget_id for b in alice_budgets)
    assert client.put(f"/api/v1/budgets/{bob_budget_id}", json={
        "category": "Shopping",
        "limit_amount": 1.0,
        "period": "monthly",
    }, headers=headers_a).status_code == 403
    assert client.delete(f"/api/v1/budgets/{bob_budget_id}", headers=headers_a).status_code == 403

    # Cross-user account_id ingestion blocked
    bad_ingest = client.post("/api/v1/transactions", json={
        "transaction_date": "2026-11-21",
        "description": "Attempt to debit Bob account",
        "merchant": "Attacker",
        "amount": 500.0,
        "transaction_type": "expense",
        "category": "Shopping",
        "account_id": "acc_bob_sec",
    }, headers=headers_a)
    assert bad_ingest.status_code == 403
    with Session(engine) as db:
        bob_acc = db.get(Account, "acc_bob_sec")
        assert bob_acc.balance == Decimal("8750.00")  # 9000 - 250 from Bob's own tx, untouched by Alice

    # 11. Alice cannot see Bob's shadow metrics (in-memory or DB)
    alice_shadow_mem = client.get("/api/v1/ml/shadow-metrics?source=memory", headers=headers_a).json()
    assert alice_shadow_mem["total_predictions"] == 0
    alice_shadow_db = client.get("/api/v1/ml/shadow-metrics?source=db", headers=headers_a).json()
    assert alice_shadow_db["total_predictions"] == 0

    bob_shadow_db = client.get("/api/v1/ml/shadow-metrics?source=db", headers=headers_b).json()
    assert bob_shadow_db["total_predictions"] >= 1


def test_dev_auth_bypass_only_in_explicit_local_dev(sec_client_and_db):
    """12. Explicit dev_auth_bypass_enabled=True works in local dev when token is omitted, but still rejects bad tokens."""
    client, _ = sec_client_and_db
    orig_env = settings.environment
    orig_bypass = settings.dev_auth_bypass_enabled
    try:
        settings.environment = "development"
        settings.dev_auth_bypass_enabled = True

        # Missing token allowed in explicit local dev bypass
        res = client.get("/api/accounts")
        assert res.status_code == 200
        assert any(a["id"] == "acc_alice_sec" for a in res.json())

        # Explicit invalid token STILL rejected with 401
        assert client.get("/api/accounts", headers={"Authorization": "Bearer bad_token"}).status_code == 401
    finally:
        settings.environment = orig_env
        settings.dev_auth_bypass_enabled = orig_bypass


def test_production_startup_validation_blocks_bypass_and_missing_secret():
    """13 & 14. Production/staging fails startup if dev bypass is enabled or SECRET_KEY is missing/weak."""
    # 13. Dev bypass attempted in production
    prod_bypass = Settings(
        environment="production",
        secret_key="a_very_strong_random_production_secret_key_32_chars_plus",
        dev_auth_bypass_enabled=True,
    )
    with pytest.raises(RuntimeError, match="DEV_AUTH_BYPASS_ENABLED"):
        prod_bypass.validate_security_settings()

    # 14. Missing production secret
    prod_no_secret = Settings(
        environment="production",
        secret_key="",
        dev_auth_bypass_enabled=False,
    )
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        prod_no_secret.validate_security_settings()

    # Weak / placeholder staging secret
    staging_placeholder = Settings(
        environment="staging",
        secret_key="replace_with_a_32_plus_char_random_secret_key",
        dev_auth_bypass_enabled=False,
    )
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        staging_placeholder.validate_security_settings()

    # Valid production config passes
    prod_valid = Settings(
        environment="production",
        secret_key="x9K!mP2qL8vR4zW7nB5cT1yF6hJ3dG0s",
        dev_auth_bypass_enabled=False,
    )
    prod_valid.validate_security_settings()
