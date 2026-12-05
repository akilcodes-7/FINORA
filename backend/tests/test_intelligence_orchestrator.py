from datetime import date
from decimal import Decimal
import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import get_password_hash
from app.main import app
from app.models import Transaction, User
from app.services.ai_provider import GeminiProvider
from app.services.intelligence_orchestrator import IntelligenceOrchestrator


@pytest.fixture
def db_and_client():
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
                User(id=1, email="orch_a@finora.test", hashed_password=get_password_hash("password123"), full_name="Orch A", is_active=True),
                User(id=2, email="orch_b@finora.test", hashed_password=get_password_hash("password123"), full_name="Orch B", is_active=True),
            ]
        )
        db.commit()

    yield engine, client
    app.dependency_overrides.clear()


def test_01_deterministic_only_operation(db_and_client):
    engine, _ = db_and_client
    orch = IntelligenceOrchestrator()
    with Session(engine) as db:
        res = orch.orchestrate_transaction_interpretation(
            db=db,
            user_id=1,
            description="UPI/SWIGGY/P2M/1234",
            raw_amount=Decimal("-500.00"),
            currency="INR",
            allow_ai=False,
        )
        assert res.authoritative_facts["classification_status"] == "EXPENSE"
        assert res.authoritative_facts["authoritative_category"] == "Food & Dining"
        assert res.ai_interpretation is not None and res.ai_interpretation.status == "skipped"
        assert res.result["is_hypothetical"] is False


def test_02_ml_only_signals_shadow_only(db_and_client):
    engine, _ = db_and_client
    orch = IntelligenceOrchestrator()
    with Session(engine) as db:
        res = orch.orchestrate_transaction_interpretation(
            db=db,
            user_id=1,
            description="UPI/SWIGGY/P2M/9981",
            raw_amount=Decimal("-320.00"),
            currency="INR",
            allow_ai=False,
        )
        assert res.ml_prediction is not None
        assert res.ml_prediction.shadow_only is True
        assert res.authoritative_facts["authoritative_category"] == "Food & Dining"


def test_03_gemini_assisted_interpretation_and_14_cache_behavior(db_and_client, monkeypatch):
    engine, _ = db_and_client
    monkeypatch.setattr(settings, "ai_enabled", True)
    orch = IntelligenceOrchestrator()
    provider = GeminiProvider(api_key="fake-test-key", model_name="gemini-3.5-flash-lite")
    calls = {"n": 0}

    def fake_ok(_prompt: str, user_id=None):
        calls["n"] += 1
        return json.dumps({
            "normalized_merchant": "Kaveri Agro",
            "category": "Agriculture",
            "semantic_hint": "EXPENSE",
            "confidence": 0.92,
            "reasoning": "Agricultural inputs vendor",
        })

    provider._call_gemini_json = fake_ok
    with Session(engine) as db:
        r1 = orch.orchestrate_transaction_interpretation(
            db=db,
            user_id=1,
            description="UPI/COROMANDEL AGRO TECH/P2M/551",
            raw_amount=Decimal("-1450.00"),
            currency="INR",
            ai_provider_override=provider,
        )
        r2 = orch.orchestrate_transaction_interpretation(
            db=db,
            user_id=1,
            description="UPI/COROMANDEL AGRO TECH/P2M/551",
            raw_amount=Decimal("-1450.00"),
            currency="INR",
            ai_provider_override=provider,
        )
        assert calls["n"] == 1
        assert r1.ai_interpretation.status == "success"
        assert r1.ai_interpretation.cached is False
        assert r1.result["suggested_category"] == "Agriculture"
        assert r2.ai_interpretation.cached is True


def test_04_and_05_ml_gemini_agreement_and_disagreement(db_and_client, monkeypatch):
    engine, _ = db_and_client
    monkeypatch.setattr(settings, "ai_enabled", True)
    orch = IntelligenceOrchestrator()
    provider = GeminiProvider(api_key="fake-test-key", model_name="gemini-3.5-flash-lite")

    with Session(engine) as db:
        # Force ML prediction via monkeypatch on shadow_classifier
        import app.services.intelligence_orchestrator as orch_mod
        monkeypatch.setattr(
            orch_mod,
            "run_shadow_prediction_v2",
            lambda **kwargs: {
                "status": "success",
                "model_version": "transaction_classifier_v2",
                "predicted_category": "Agriculture",
                "confidence": 0.88,
                "is_valid_taxonomy": True,
            },
        )
        provider._call_gemini_json = lambda _p, user_id=None: json.dumps({
            "normalized_merchant": "Agro Store",
            "category": "Agriculture",
            "semantic_hint": "EXPENSE",
            "confidence": 0.91,
            "reasoning": "Match",
        })
        agree_res = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/UNSEEN AGRO/P2M", raw_amount=Decimal("-900.00"), ai_provider_override=provider
        )
        assert not any(c.field == "category" for c in agree_res.conflicts)

        # Now disagree: ML predicts Shopping, Gemini predicts Education
        monkeypatch.setattr(
            orch_mod,
            "run_shadow_prediction_v2",
            lambda **kwargs: {
                "status": "success",
                "model_version": "transaction_classifier_v2",
                "predicted_category": "Shopping",
                "confidence": 0.81,
                "is_valid_taxonomy": True,
            },
        )
        provider._call_gemini_json = lambda _p, user_id=None: json.dumps({
            "normalized_merchant": "Book Depot",
            "category": "Education",
            "semantic_hint": "EXPENSE",
            "confidence": 0.89,
            "reasoning": "Bookstore",
        })
        disagree_res = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/MURUGAN DEPOT/P2M", raw_amount=Decimal("-600.00"), ai_provider_override=provider
        )
        assert any(c.field == "category" and c.value_a == "Shopping" and c.value_b == "Education" for c in disagree_res.conflicts)


def test_06_07_08_10_13_gemini_timeout_ratelimit_invalid_lowconf_fallback(db_and_client, monkeypatch):
    engine, _ = db_and_client
    monkeypatch.setattr(settings, "ai_enabled", True)
    orch = IntelligenceOrchestrator()

    with Session(engine) as db:
        # 13. Unconfigured provider fallback
        unconf = GeminiProvider(api_key="", model_name="gemini-3.5-flash-lite")
        r_unconf = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/MYSTERY VENDOR/P2M", raw_amount=Decimal("-100.00"), ai_provider_override=unconf
        )
        assert r_unconf.ai_interpretation.status == "unavailable"
        assert r_unconf.result["suggested_category"] == "Uncategorized"

        # 06. Timeout / provider failure
        p_err = GeminiProvider(api_key="fake-key", model_name="gemini-3.5-flash-lite")
        p_err._call_gemini_json = lambda _p, user_id=None: None
        r_err = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/MYSTERY TIMEOUT/P2M", raw_amount=Decimal("-100.00"), ai_provider_override=p_err
        )
        assert r_err.ai_interpretation.status == "error"
        assert r_err.requires_review is True

        # 07. Rate limited
        p_rl = GeminiProvider(api_key="fake-key", model_name="gemini-3.5-flash-lite")
        p_rl._rpm = 1
        p_rl._allow_request(user_id=1)  # consume quota
        r_rl = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/MYSTERY RL/P2M", raw_amount=Decimal("-100.00"), ai_provider_override=p_rl
        )
        assert r_rl.ai_interpretation.status == "rate_limited"
        assert r_rl.requires_review is True

        # 08. Invalid Gemini response (out-of-taxonomy / malformed)
        p_inv = GeminiProvider(api_key="fake-key", model_name="gemini-3.5-flash-lite")
        p_inv._call_gemini_json = lambda _p, user_id=None: "{bad json"
        r_inv = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/MYSTERY BADJSON/P2M", raw_amount=Decimal("-100.00"), ai_provider_override=p_inv
        )
        assert r_inv.ai_interpretation.status == "error"
        assert r_inv.result["suggested_category"] == "Uncategorized"

        # 10. Low-confidence interpretation (< 0.75) -> requires_review=True
        p_low = GeminiProvider(api_key="fake-key", model_name="gemini-3.5-flash-lite")
        p_low._call_gemini_json = lambda _p, user_id=None: json.dumps({
            "normalized_merchant": "Maybe Shop",
            "category": "Shopping",
            "semantic_hint": "EXPENSE",
            "confidence": 0.52,
            "reasoning": "Uncertain",
        })
        r_low = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/LOW CONF/P2M", raw_amount=Decimal("-250.00"), ai_provider_override=p_low
        )
        assert r_low.requires_review is True
        assert r_low.result["suggested_category"] == "Uncategorized"


def test_09_11_12_missing_info_isolation_and_no_ai_direction_override(db_and_client, monkeypatch):
    engine, client = db_and_client
    monkeypatch.setattr(settings, "ai_enabled", True)
    orch = IntelligenceOrchestrator()

    with Session(engine) as db:
        # 11. Missing user_id rejected
        with pytest.raises(PermissionError):
            orch.orchestrate_financial_overview(db, user_id=None)

        # 09. Empty user financial overview -> unknown balance + uncertainty
        ov_empty = orch.orchestrate_financial_overview(db, user_id=1)
        assert ov_empty.authoritative_facts["safe_to_spend"]["account_balance_known"] is False
        assert ov_empty.authoritative_facts["safe_to_spend"]["liquid_cash_available"] is None
        assert len(ov_empty.uncertainty) >= 1

        # 11. User A data isolated from User B
        db.add(Transaction(
            user_id=1, transaction_date=date.today(), description="SALARY",
            merchant="Acme", amount=Decimal("90000.00"), currency="INR",
            transaction_type="income", classification_status="INCOME",
            category="Income", dedupe_key="iso_1",
        ))
        db.commit()
        ov_b = orch.orchestrate_financial_overview(db, user_id=2)
        assert ov_b.authoritative_facts["overview"]["total_income"] == Decimal("0.00")

        # 12. Gemini attempting to flip EXPENSE -> INCOME is blocked and flagged as conflict
        p_flip = GeminiProvider(api_key="fake-key", model_name="gemini-3.5-flash-lite")
        p_flip._call_gemini_json = lambda _p, user_id=None: json.dumps({
            "normalized_merchant": "Vendor X",
            "category": "Shopping",
            "semantic_hint": "INCOME",
            "confidence": 0.95,
            "reasoning": "Wrong direction hint",
        })
        r_flip = orch.orchestrate_transaction_interpretation(
            db=db, user_id=1, description="UPI/VENDOR X/P2M", debit=Decimal("400.00"), raw_amount=None, ai_provider_override=p_flip
        )
        assert r_flip.authoritative_facts["classification_status"] == "EXPENSE"
        assert r_flip.result["classification_status"] == "EXPENSE"
        assert any(c.field == "transaction_direction" for c in r_flip.conflicts)

    # Authenticated /api/v1/intelligence/health endpoint
    assert client.get("/api/v1/intelligence/health").status_code == 401
    tok = client.post("/api/v1/auth/login", json={"email": "orch_a@finora.test", "password": "password123"}).json()["access_token"]
    h_res = client.get("/api/v1/intelligence/health", headers={"Authorization": f"Bearer {tok}"})
    assert h_res.status_code == 200
    assert h_res.json()["orchestrator"] == "ready"
    assert h_res.json()["ml"]["authority"] == "shadow_only"
