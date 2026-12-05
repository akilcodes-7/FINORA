from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.dependencies import SESSION_COOKIE_NAME
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models import Account, User


@pytest.fixture
def cookie_client_and_db():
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

    db = Session(engine)
    alice = User(
        id=1,
        email="alice.cookie@finora.test",
        hashed_password=get_password_hash("alice_pass_123"),
        full_name="Alice Cookie",
        is_active=True,
    )
    bob = User(
        id=2,
        email="bob.cookie@finora.test",
        hashed_password=get_password_hash("bob_pass_123"),
        full_name="Bob Cookie",
        is_active=True,
    )
    inactive = User(
        id=3,
        email="inactive@finora.test",
        hashed_password=get_password_hash("inactive_pass_123"),
        full_name="Inactive User",
        is_active=False,
    )
    db.add_all([alice, bob, inactive])
    db.commit()

    db.add_all(
        [
            Account(id="acc-alice-1", user_id=1, name="Alice Vault", type="checking", balance=1250),
            Account(id="acc-bob-2", user_id=2, name="Bob Vault", type="checking", balance=9999),
        ]
    )
    db.commit()
    db.close()

    yield client, engine
    app.dependency_overrides.clear()


def test_login_sets_httponly_cookie_and_authenticates_me(cookie_client_and_db):
    client, _ = cookie_client_and_db

    res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice.cookie@finora.test", "password": "alice_pass_123"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and len(body["access_token"]) > 20

    set_cookie = res.headers.get("set-cookie", "")
    assert f"{SESSION_COOKIE_NAME}=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie or "samesite=lax" in set_cookie.lower()

    # Cookie alone (no Authorization header) should authenticate /me and /accounts
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "alice.cookie@finora.test"
    assert me.json()["full_name"] == "Alice Cookie"

    accounts = client.get("/api/v1/accounts")
    assert accounts.status_code == 200
    names = [a["name"] for a in accounts.json()]
    assert names == ["Alice Vault"]


def test_logout_clears_cookie_and_blocks_subsequent_requests(cookie_client_and_db):
    client, _ = cookie_client_and_db

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice.cookie@finora.test", "password": "alice_pass_123"},
    )
    assert login_res.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200

    logout_res = client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    assert logout_res.json()["status"] == "logged_out"

    me_after = client.get("/api/v1/auth/me")
    assert me_after.status_code == 401


def test_expired_or_invalid_cookie_rejected(cookie_client_and_db):
    client, _ = cookie_client_and_db

    expired_token = create_access_token(
        data={"sub": "1"},
        expires_delta=timedelta(minutes=-5),
    )
    client.cookies.set(SESSION_COOKIE_NAME, expired_token)
    assert client.get("/api/v1/auth/me").status_code == 401

    client.cookies.set(SESSION_COOKIE_NAME, "not-a-valid-jwt")
    assert client.get("/api/v1/auth/me").status_code == 401


def test_inactive_user_cannot_login(cookie_client_and_db):
    client, _ = cookie_client_and_db

    res = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@finora.test", "password": "inactive_pass_123"},
    )
    assert res.status_code == 401
    assert res.json()["detail"]["code"] == "user_inactive"


def test_cookie_user_switch_isolates_accounts(cookie_client_and_db):
    client, _ = cookie_client_and_db

    res_a = client.post(
        "/api/v1/auth/login",
        json={"email": "alice.cookie@finora.test", "password": "alice_pass_123"},
    )
    assert res_a.status_code == 200
    assert [a["name"] for a in client.get("/api/v1/accounts").json()] == ["Alice Vault"]

    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/accounts").status_code == 401

    res_b = client.post(
        "/api/v1/auth/login",
        json={"email": "bob.cookie@finora.test", "password": "bob_pass_123"},
    )
    assert res_b.status_code == 200
    assert [a["name"] for a in client.get("/api/v1/accounts").json()] == ["Bob Vault"]


def test_cookie_mode_omits_access_token_from_json_body(cookie_client_and_db):
    client, _ = cookie_client_and_db

    res = client.post(
        "/api/v1/auth/login",
        headers={"X-Session-Mode": "cookie"},
        json={"email": "alice.cookie@finora.test", "password": "alice_pass_123"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body == {"authenticated": True, "token_type": "cookie"}
    assert "access_token" not in body

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "alice.cookie@finora.test"
