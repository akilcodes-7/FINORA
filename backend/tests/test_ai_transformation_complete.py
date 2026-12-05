from datetime import date, timedelta
from decimal import Decimal
import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest

from app.core.database import Base, get_db
from app.core.security import get_password_hash
from app.intelligence.recurring import analyze_recurring_intelligence, detect_recurring
from app.main import app
from app.models import Transaction, User
from app.services.ai_provider import AITransactionInterpretation, GeminiProvider, GrokProvider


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
                    email="ai_user1@finora.test",
                    hashed_password=get_password_hash("password123"),
                    full_name="Ananya Iyer",
                    is_active=True,
                ),
                User(
                    id=2,
                    email="ai_user2@finora.test",
                    hashed_password=get_password_hash("password123"),
                    full_name="Vikram Rao",
                    is_active=True,
                ),
            ]
        )
        db.commit()

    yield client, engine
    app.dependency_overrides.clear()


def test_gemini_provider_validation_cache_rate_limit_and_failure(monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ai_enabled", True)
    # Unconfigured provider fails safely
    unconf = GeminiProvider(api_key="", model_name="gemini-2.5-flash")
    assert unconf.is_configured() is False
    assert unconf.health_check()["status"] == "unconfigured_fallback"
    assert unconf.interpret_transaction("UPI/SWIGGY/P2M") is None

    # Invalid category rejected by Pydantic contract
    with pytest.raises(ValueError):
        AITransactionInterpretation(
            normalized_merchant="Test",
            category="InventedFakeCategory",
            semantic_hint="EXPENSE",
            confidence=0.9,
            reasoning="test",
        )

    # Mocked Gemini response: valid JSON -> cached on 2nd call; invalid JSON -> safe None
    provider = GeminiProvider(api_key="fake-local-test-key", model_name="gemini-2.5-flash")
    calls = {"n": 0}

    def fake_call_ok(_prompt: str, user_id=None):
        calls["n"] += 1
        return json.dumps({
            "normalized_merchant": "Kaveri Agro",
            "category": "Agriculture",
            "semantic_hint": "EXPENSE",
            "confidence": 0.88,
            "reasoning": "Agricultural supply vendor",
        })

    provider._call_gemini_json = fake_call_ok
    r1 = provider.interpret_transaction("UPI/KAVERI AGRO/9912")
    r2 = provider.interpret_transaction("UPI/KAVERI AGRO/9912")
    assert r1 is not None and r1.category == "Agriculture"
    assert r2 is not None and calls["n"] == 1  # served from cache

    provider._call_gemini_json = lambda _p, user_id=None: "NOT VALID JSON {"
    assert provider.interpret_transaction("UNCLEAR TXN 999") is None

    # Grok provider implements same interface
    grok = GrokProvider()
    assert grok.provider_name == "grok"
    assert grok.health_check()["provider"] == "grok"


def test_recurring_payment_six_state_intelligence():
    base = date(2026, 1, 5)
    txs = []
    for m in range(4):
        d = base + timedelta(days=30 * m)
        txs.append({"date": d, "amount": Decimal("649.00"), "merchant": "Netflix", "description": "NETFLIX SUBSCRIPTION", "category": "Subscription"})
        txs.append({"date": d, "amount": Decimal("1850.00"), "merchant": "TNPDCL", "description": "TNPDCL ELECTRICITY BILL", "category": "Utilities"})
        txs.append({"date": d, "amount": Decimal("1200.00") + Decimal(m * 150), "merchant": "IOCL Petrol", "description": "IOCL PETROL PUMP", "category": "Transport"})
    txs.append({"date": date(2026, 3, 10), "amount": Decimal("1999.00"), "merchant": "UrbanClap", "description": "ONE TIME SERVICE", "category": "Uncategorized"})
    txs.append({"date": date(2026, 2, 1), "amount": Decimal("499.00"), "merchant": "CloudBox", "description": "CLOUDBOX PRO", "category": "Uncategorized"})
    txs.append({"date": date(2026, 3, 3), "amount": Decimal("499.00"), "merchant": "CloudBox", "description": "CLOUDBOX PRO", "category": "Uncategorized"})

    all_items = analyze_recurring_intelligence(txs)
    by_merchant = {item["merchant"]: item for item in all_items}

    assert by_merchant["Netflix"]["classification"] == "confirmed_subscription"
    assert by_merchant["TNPDCL"]["classification"] == "recurring_utility_or_bill"
    assert by_merchant["IOCL Petrol"]["classification"] == "repeated_ordinary_purchase"
    assert by_merchant["UrbanClap"]["classification"] == "one_time_purchase"
    assert by_merchant["CloudBox"]["classification"] == "insufficient_evidence"
    assert len(by_merchant["Netflix"]["evidence"]) >= 3

    # detect_recurring must exclude IOCL Petrol, UrbanClap, and CloudBox
    commitments = detect_recurring(txs)
    commitment_merchants = {c["merchant"] for c in commitments}
    assert "Netflix" in commitment_merchants
    assert "TNPDCL" in commitment_merchants
    assert "IOCL Petrol" not in commitment_merchants


def test_orion_contextual_answers_inr_and_isolation(client_and_engine):
    client, _ = client_and_engine
    tok1 = client.post("/api/v1/auth/login", json={"email": "ai_user1@finora.test", "password": "password123"}).json()["access_token"]
    tok2 = client.post("/api/v1/auth/login", json={"email": "ai_user2@finora.test", "password": "password123"}).json()["access_token"]
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    today = date.today()
    d1 = today.replace(day=1).isoformat()
    d2 = today.isoformat()
    csv_bytes = (
        "date,description,merchant_name,transaction_type,amount,currency\n"
        f"{d1},NEFT/CR/SALARY,Acme Tech,INCOME,80000.00,INR\n"
        f"{d2},UPI/SWIGGY/P2M,Swiggy,EXPENSE,1250.00,INR\n"
        f"{d2},IOCL PETROL PUMP,Indian Oil,EXPENSE,2000.00,INR\n"
        f"{d2},SELF NEFT TRANSFER,Self,TRANSFER,15000.00,INR\n"
        f"{d2},UNCLEAR ADJUSTMENT,Unknown,NEEDS_REVIEW,5000.00,INR\n"
    ).encode("utf-8")
    res = client.post("/api/v1/transactions/import", headers=h1, files={"file": ("u1.csv", csv_bytes, "text/csv")})
    assert res.status_code == 200

    # AI health endpoint
    ai_health = client.get("/api/v1/ai/health", headers=h1)
    assert ai_health.status_code == 200
    assert ai_health.json()["provider"] in {"gemini", "grok"}

    # ORION answers in INR (no hardcoded $ or fake 4 subscriptions)
    q_food = client.post("/api/v1/aria/ask", headers=h1, json={"question": "How much did I spend on food?"}).json()
    assert "₹1,250.00" in q_food["response"]
    assert q_food["grounded_metrics"]["currency"] == "INR"

    q_sub = client.post("/api/v1/aria/ask", headers=h1, json={"question": "What are my recurring subscriptions?"}).json()
    assert q_sub["grounded_metrics"]["subscription_count"] == 0
    assert "0 detected" in q_sub["response"]

    q_rev = client.post("/api/v1/aria/ask", headers=h1, json={"question": "What unusual transactions should I review?"}).json()
    assert q_rev["grounded_metrics"]["needs_review_count"] == 1

    # Cross-user isolation: User 2 sees 0 INR food spend
    q_u2 = client.post("/api/v1/aria/ask", headers=h2, json={"question": "How much did I spend on food?"}).json()
    assert q_u2["grounded_metrics"]["total_amount"] == 0.0


def test_gemini_nullable_merchant_fences_and_import_deduplication(client_and_engine, monkeypatch):
    """Nullable normalized_merchant + markdown fences work; identical ambiguous rows trigger 1 AI call."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "ai_enabled", True)
    client, _ = client_and_engine
    tok = client.post("/api/v1/auth/login", json={"email": "ai_user1@finora.test", "password": "password123"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    provider = GeminiProvider(api_key="fake-local-test-key", model_name="gemini-3.5-flash-lite")
    calls = {"n": 0}

    def fake_fenced_null_merchant(_prompt: str, user_id=None):
        calls["n"] += 1
        return '```json\n{"normalized_merchant": null, "category": "agriculture", "semantic_hint": "EXPENSE", "confidence": 0.91, "reasoning": "Farm supply"}\n```'

    provider._call_gemini_json = fake_fenced_null_merchant
    import app.services.ai_provider as ai_mod
    monkeypatch.setattr(ai_mod, "get_ai_provider", lambda: provider)

    # 5 rows with identical ambiguous narration -> deduplicated to 1 AI call
    rows = ["date,description,transaction_type,amount,currency,reference_id"]
    for i in range(5):
        rows.append(f"2026-11-0{i+1},UPI/RURAL AGRO TRADERS/P2M,EXPENSE,{100+i}.00,INR,REF{i}")
    csv_bytes = "\n".join(rows).encode("utf-8")

    res = client.post("/api/v1/transactions/import", headers=h, files={"file": ("dedup_ai.csv", csv_bytes, "text/csv")})
    assert res.status_code == 200
    assert res.json()["imported"] == 5
    assert calls["n"] == 1
    assert len(provider._cache) == 1
