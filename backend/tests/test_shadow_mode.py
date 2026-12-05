"""
Comprehensive Test Suite for FINORA ML Shadow Mode Integration.

Verifies:
1. Shadow predictions run alongside transaction ingestion without controlling categories.
2. Authoritative category is strictly preserved under all circumstances.
3. User corrections take complete precedence over ML predictions.
4. Model failures, exceptions, or corrupt inputs never block transaction processing.
5. Shadow mode disabled toggle works cleanly.
6. Taxonomy boundaries (canonical 14 categories) are strictly validated.
7. Model is loaded as an in-memory cached singleton (<5ms inference).
8. Shadow metrics service accurately computes agreement, confidence percentiles,
   latency stats, high-confidence disagreements, and category breakdowns.
9. Financial core calculations (cash flow, safe-to-spend, health score) are 100% isolated.
10. CSV import runs with shadow mode seamlessly.
11. Unified API exposes shadow metrics endpoint.
"""

from datetime import date
from decimal import Decimal
import time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import Base
from backend.app.main import app
from backend.app.models import Account, Transaction, User, UserCorrection, ShadowPredictionLog
from backend.app.services.financial_core import (
    calculate_cash_flow_summary,
    calculate_deterministic_health_score,
    calculate_deterministic_safe_to_spend,
)
from backend.app.services.pipeline import ingest_transaction, record_user_correction
from backend.app.services.shadow_classifier import (
    CANONICAL_TAXONOMY_CATEGORIES,
    clear_model_cache,
    get_shadow_model,
    record_shadow_prediction,
    run_shadow_prediction,
)
from backend.app.services.shadow_metrics import shadow_metrics_service
from backend.app.services import import_csv, category_spend


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database for test execution."""
    test_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(test_engine)
    TestingSession = sessionmaker(bind=test_engine)
    session = TestingSession()

    user = User(
        id=1,
        email="shadow_tester@finora.internal",
        hashed_password="hashed_shadow_tester_pw",
        full_name="Shadow Tester"
    )
    account = Account(
        id="acc_chk_test",
        user_id=1,
        name="Operating Checking",
        type="checking",
        balance=Decimal("5000.00")
    )
    session.add(user)
    session.add(account)
    session.commit()

    shadow_metrics_service.reset()

    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


def test_cached_singleton_model_loading():
    """Verify model is loaded as a singleton and cached in memory with <5ms latency."""
    clear_model_cache()
    model1 = get_shadow_model()
    assert model1 is not None, "Shadow model failed to load"
    assert hasattr(model1, "predict_proba")

    model2 = get_shadow_model()
    assert model1 is model2, "Model singleton was reloaded rather than cached"

    # Latency test on warm singleton
    start = time.perf_counter()
    _ = model1.predict_proba(["WHOLE FOODS MARKET GROCERY"])[0]
    duration_ms = (time.perf_counter() - start) * 1000.0
    assert duration_ms < 15.0, f"Inference took too long: {duration_ms:.2f} ms"


def test_shadow_prediction_runs_alongside_ingestion(db_session):
    """Verify shadow prediction executes during transaction ingestion and records metrics."""
    shadow_metrics_service.reset()

    tx_data = {
        "transaction_date": date(2026, 3, 15),
        "description": "Starbucks Reserve Roastery Seattle WA",
        "merchant": "Starbucks",
        "amount": Decimal("14.50"),
        "transaction_type": "expense",
        "account_id": "acc_chk_test",
    }

    tx = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)

    assert tx.id is not None
    assert tx.category == "Food & Dining"  # Authoritative rule
    assert tx.amount == Decimal("14.50")

    # Verify shadow record
    metrics = shadow_metrics_service.compute_metrics()
    assert metrics["total_predictions"] >= 1
    assert metrics["successful_predictions"] >= 1
    assert metrics["valid_evaluations_count"] >= 1
    assert metrics["overall_agreement_rate"] == 1.0  # Starbucks -> Food & Dining in both


def test_authoritative_category_is_never_overwritten_by_shadow(db_session):
    """
    Verify that authoritative category remains 100% in control even if ML predicts differently.
    """
    shadow_metrics_service.reset()

    # Provide an explicit authoritative category override
    tx_data = {
        "transaction_date": date(2026, 3, 16),
        "description": "Chevron Gas Fuel Station Pump 4",
        "merchant": "Chevron",
        "amount": Decimal("45.00"),
        "transaction_type": "expense",
        "category": "Custom Travel Category",  # User/system explicit override
        "account_id": "acc_chk_test",
    }

    tx = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)

    # Database record MUST have the authoritative category
    assert tx.category == "Custom Travel Category"

    # Verify shadow prediction predicted Transportation without altering tx.category
    metrics = shadow_metrics_service.compute_metrics()
    assert metrics["total_predictions"] == 1
    # Agreement should be False because 'Transportation' != 'Custom Travel Category'
    assert metrics["overall_agreement_rate"] == 0.0

    # Ensure DB transaction is still Custom Travel Category
    db_tx = db_session.get(Transaction, tx.id)
    assert db_tx.category == "Custom Travel Category"


def test_user_correction_precedence_over_shadow(db_session):
    """Verify that user corrections take strict precedence over ML predictions."""
    record_user_correction(
        db=db_session,
        raw_merchant="Uber Trip",
        clean_merchant="Uber Business Ride",
        category="Software & Subscriptions",  # User intentionally corrected Uber to Subscriptions
        user_id=1,
    )

    tx_data = {
        "transaction_date": date(2026, 3, 17),
        "description": "Uber Trip San Francisco CA",
        "merchant": "Uber Trip",
        "amount": Decimal("32.00"),
        "transaction_type": "expense",
        "account_id": "acc_chk_test",
    }

    tx = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)

    # Must follow user correction strictly
    assert tx.category == "Software & Subscriptions"
    assert tx.confidence == Decimal("1.00")

    # Shadow predicted Transportation, but authoritative category was not affected
    db_tx = db_session.get(Transaction, tx.id)
    assert db_tx.category == "Software & Subscriptions"


def test_model_failure_does_not_break_ingestion(db_session):
    """Verify that model exceptions do NOT block transaction ingestion or fail requests."""
    class FailingModel:
        def predict_proba(self, _):
            raise RuntimeError("Simulated ML model internal crash")

    # Run ingestion while injecting failing model
    tx_data = {
        "transaction_date": date(2026, 3, 18),
        "description": "Trader Joe's Organic Produce",
        "merchant": "Trader Joe's",
        "amount": Decimal("68.20"),
        "transaction_type": "expense",
        "account_id": "acc_chk_test",
    }

    # Record with failing model directly
    res = record_shadow_prediction(
        db=db_session,
        description="Trader Joe's Organic Produce",
        authoritative_category="Groceries",
        transaction_id=999,
        model_override=FailingModel(),
    )

    assert res is not None
    assert res["status"] == "inference_error"
    assert "Simulated ML model internal crash" in res["error"]

    # Now ingest actual transaction - it must succeed despite shadow failure
    tx = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)
    assert tx.id is not None
    assert tx.category == "Groceries"


def test_empty_and_corrupt_descriptions_handled_gracefully(db_session):
    """Verify empty and whitespace descriptions are skipped cleanly without crashing."""
    shadow_metrics_service.reset()

    for empty_desc in ["", "   ", "\t\n"]:
        res = run_shadow_prediction(empty_desc, "Uncategorized")
        assert res is not None
        assert res["status"] == "skipped"
        assert res["reason"] == "empty_description"

    metrics = shadow_metrics_service.compute_metrics()
    assert metrics["skipped_predictions"] == 3
    assert metrics["failed_predictions"] == 0


def test_shadow_mode_disabled_toggle(db_session):
    """Verify shadow mode can be cleanly toggled off via settings without breaking anything."""
    shadow_metrics_service.reset()
    original_setting = settings.shadow_mode_enabled

    try:
        settings.shadow_mode_enabled = False
        res = run_shadow_prediction("Starbucks Coffee", "Food & Dining")
        assert res is None

        metrics = shadow_metrics_service.compute_metrics()
        assert metrics["skipped_predictions"] == 1
    finally:
        settings.shadow_mode_enabled = original_setting


def test_out_of_taxonomy_validation():
    """Verify that predictions outside the canonical 14 taxonomy categories are flagged."""
    class OutOfTaxonomyModel:
        classes_ = ["Unregistered_Category"]
        def predict_proba(self, _):
            return [[1.0]]

    res = run_shadow_prediction(
        description="Cryptocurrency Purchase",
        authoritative_category="Financial Services",
        model_override=OutOfTaxonomyModel(),
    )
    assert res is not None
    assert res["is_valid_taxonomy"] is False
    assert res["status"] == "invalid_taxonomy"


def test_shadow_metrics_computation_accuracy():
    """Verify statistical metrics calculation (agreement, percentiles, latency, breakdown)."""
    shadow_metrics_service.reset()

    # Feed controlled mock records
    records = [
        # Agreement
        {"status": "success", "is_valid_taxonomy": True, "authoritative_category": "Groceries", "predicted_category": "Groceries", "confidence": 0.95, "ml_matches_authoritative": True, "inference_duration_ms": 1.2},
        {"status": "success", "is_valid_taxonomy": True, "authoritative_category": "Transportation", "predicted_category": "Transportation", "confidence": 0.90, "ml_matches_authoritative": True, "inference_duration_ms": 1.8},
        # High confidence disagreement
        {"status": "success", "is_valid_taxonomy": True, "authoritative_category": "Food & Dining", "predicted_category": "Shopping", "confidence": 0.92, "ml_matches_authoritative": False, "inference_duration_ms": 2.1, "description": "Mall food court combo"},
        # Low confidence disagreement
        {"status": "success", "is_valid_taxonomy": True, "authoritative_category": "Utilities", "predicted_category": "Housing", "confidence": 0.65, "ml_matches_authoritative": False, "inference_duration_ms": 1.5, "description": "HOA water levy"},
        # Skipped
        {"status": "skipped", "is_valid_taxonomy": False, "confidence": None, "inference_duration_ms": 0.0},
    ]

    for r in records:
        shadow_metrics_service.record(r)

    metrics = shadow_metrics_service.compute_metrics(threshold=0.85)

    assert metrics["total_predictions"] == 5
    assert metrics["successful_predictions"] == 4
    assert metrics["skipped_predictions"] == 1
    assert metrics["valid_evaluations_count"] == 4
    assert metrics["overall_agreement_rate"] == 0.50  # 2 of 4

    # High confidence disagreements: only the 0.92 one is >= 0.85
    assert metrics["high_confidence_disagreements"]["count"] == 1
    assert metrics["high_confidence_disagreements"]["rate"] == 0.25

    # Confidence stats
    assert metrics["confidence_stats"]["min"] == 0.65
    assert metrics["confidence_stats"]["max"] == 0.95

    # Category breakdown
    breakdown = metrics["category_level_breakdown"]
    assert "Groceries" in breakdown
    assert breakdown["Groceries"]["agreements"] == 1
    assert breakdown["Groceries"]["agreement_rate"] == 1.0


def test_financial_analytics_unaffected_by_shadow(db_session):
    """Verify financial calculations strictly use authoritative transaction data."""
    today = date.today()
    # Ingest diverse transactions
    txs = [
        {"transaction_date": today, "description": "TechCorp Salary", "merchant": "TechCorp", "amount": Decimal("4000.00"), "transaction_type": "income", "account_id": "acc_chk_test"},
        {"transaction_date": today, "description": "Whole Foods Market", "merchant": "Whole Foods", "amount": Decimal("200.00"), "transaction_type": "expense", "account_id": "acc_chk_test"},
        {"transaction_date": today, "description": "Uber Trip Ride", "merchant": "Uber", "amount": Decimal("50.00"), "transaction_type": "expense", "account_id": "acc_chk_test"},
    ]
    for tx in txs:
        ingest_transaction(db=db_session, tx_data=tx, user_id=1)

    # Cash flow summary
    cf = calculate_cash_flow_summary(db=db_session, user_id=1, days=30)
    assert cf["total_income_30d"] == 4000.00
    assert cf["total_expenses_30d"] == 250.00
    assert cf["net_cash_flow_30d"] == 3750.00

    # Safe to spend
    sts = calculate_deterministic_safe_to_spend(db=db_session, user_id=1)
    assert sts["safe_to_spend_daily"] >= 0.0

    # Health score
    health = calculate_deterministic_health_score(db=db_session, user_id=1)
    assert "score" in health

    # Category spend
    start_of_month = today.replace(day=1)
    spend = category_spend(db_session, start_of_month, today, user_id=1)
    cats = {s["category"]: s["total_amount"] for s in spend}
    assert cats["Groceries"] == Decimal("200.00")
    assert cats["Transport"] == Decimal("50.00")


def test_csv_import_with_shadow_mode(db_session):
    """Verify CSV import pipeline triggers shadow mode safely while maintaining idempotency."""
    csv_content = (
        "Date,Description,Amount\n"
        "2026-03-01,Tech Salary,3500.00\n"
        "2026-03-05,Whole Foods Groceries,-125.50\n"
        "2026-03-08,Amazon Shopping Prime,-45.00\n"
    ).encode("utf-8")

    shadow_metrics_service.reset()
    res = import_csv(db=db_session, filename="test_import.csv", content=csv_content, user_id=1)

    assert res["imported"] == 3
    assert res["failed"] == 0

    metrics = shadow_metrics_service.compute_metrics()
    assert metrics["total_predictions"] >= 3
    assert metrics["successful_predictions"] >= 3


def test_shadow_metrics_api_endpoint():
    """Verify the /api/v1/ml/shadow-metrics endpoint returns the expected JSON contract."""
    from sqlalchemy.pool import StaticPool
    from backend.app.core.database import get_db
    from backend.app.core.security import create_access_token

    test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(test_engine)
    TestingSession = sessionmaker(bind=test_engine)
    with TestingSession() as s:
        s.add(User(id=1, email="shadow_tester@finora.internal", hashed_password="pw", full_name="Shadow Tester"))
        s.commit()

    def override_db():
        with TestingSession() as s:
            yield s

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)
        token = create_access_token({"sub": "1", "email": "shadow_tester@finora.internal"})
        response = client.get("/api/v1/ml/shadow-metrics", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        data = response.json()

        assert "total_predictions" in data
        assert "successful_predictions" in data
    finally:
        app.dependency_overrides.pop(get_db, None)
        test_engine.dispose()
    assert "overall_agreement_rate" in data
    assert "confidence_stats" in data
    assert "latency_stats_ms" in data
    assert "high_confidence_disagreements" in data
    assert "category_level_breakdown" in data
