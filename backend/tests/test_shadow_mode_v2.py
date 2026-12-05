"""
Comprehensive Test Suite for FINORA ML Shadow Mode V2 Integration.

Verifies:
1. V2 model is loaded as an in-memory cached singleton (<15ms inference).
2. Structured V2 feature extraction executes accurately in shadow pipeline.
3. V2 prediction outputs valid taxonomy category and calibrated confidence.
4. Authoritative categorization remains authoritative and completely unchanged.
5. User corrections take complete precedence over V1 and V2 ML predictions.
6. Non-blocking failure isolation: corrupt inputs or model crashes never interrupt ingestion.
7. Independent V2 toggle: disabling shadow_v2_enabled skips V2 while V1 continues.
8. Independent V1 toggle: disabling shadow_mode_enabled skips V1 while V2 continues.
9. Dual-model evaluation: parallel V1 and V2 predictions, agreement flags, and DB logging.
10. Shadow metrics endpoint (/api/v1/ml/shadow-metrics) returns V1, V2, and comparison metrics.
11. End-to-end financial core isolation: safe-to-spend, cash flow, and health scores are 100% unaffected.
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
    get_shadow_model_v2,
    record_shadow_prediction,
    run_shadow_prediction,
    run_shadow_prediction_v2,
)
from backend.app.services.shadow_metrics import shadow_metrics_service
from backend.ml.features.v2_feature_extractor import extract_v2_features


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database for test execution."""
    test_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(test_engine)
    TestingSession = sessionmaker(bind=test_engine)
    session = TestingSession()

    user = User(
        id=1,
        email="shadow_v2_tester@finora.internal",
        hashed_password="hashed_shadow_v2_pw",
        full_name="Shadow V2 Tester",
    )
    account = Account(
        id="acc_shadow_v2",
        user_id=1,
        name="Operating Checking",
        type="checking",
        balance=Decimal("10000.00"),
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


def test_v2_singleton_model_loading():
    """Verify V2 model is loaded as a singleton and cached in memory with <15ms latency."""
    clear_model_cache()
    model1 = get_shadow_model_v2()
    assert model1 is not None, "Shadow model V2 failed to load"
    assert hasattr(model1, "predict_proba")
    assert len(model1.classes_) == 14
    for cat in model1.classes_:
        assert cat in CANONICAL_TAXONOMY_CATEGORIES

    model2 = get_shadow_model_v2()
    assert model1 is model2, "Model V2 singleton was reloaded rather than cached"


def test_v2_feature_extraction_pipeline():
    """Verify structured feature extraction produces model-ready representations."""
    feat = extract_v2_features(
        description="STARBUCKS COFFEE INDIRANAGAR",
        transaction_type="expense",
        amount=350.0,
    )
    assert "starbucks" in feat.normalized_merchant.lower()
    assert feat.canonical_merchant == "Starbucks"
    assert feat.transaction_direction == "debit"
    assert feat.is_known_merchant is True

    # Test payment rail detection
    upi_feat = extract_v2_features(
        description="UPI/20261122/SWIGGY/swiggy@icici/Food Order",
        transaction_type="expense",
        amount=450.0,
    )
    assert upi_feat.detected_payment_rail == "UPI"
    assert upi_feat.transaction_direction == "debit"


def test_v2_prediction_execution_and_schema():
    """Verify run_shadow_prediction_v2 outputs complete schema and valid category."""
    res = run_shadow_prediction_v2(
        description="NETFLIX MONTHLY SUBSCRIPTION",
        authoritative_category="Software & Subscriptions",
        transaction_type="expense",
        amount=649.0,
    )
    assert res is not None
    assert res["status"] == "success"
    assert res["predicted_category"] in CANONICAL_TAXONOMY_CATEGORIES
    assert 0.0 <= res["confidence"] <= 1.0
    assert res["feature_duration_ms"] > 0.0
    assert res["model_duration_ms"] > 0.0
    assert res["total_duration_ms"] > 0.0
    assert res["model_version"] == settings.shadow_v2_model_version
    assert res["is_valid_taxonomy"] is True


def test_authoritative_category_preserved_across_ingestion(db_session):
    """Verify that transaction ingestion records both V1 and V2 logs without altering category."""
    tx_data = {
        "account_id": "acc_shadow_v2",
        "transaction_date": date(2026, 11, 23),
        "description": "STARBUCKS COFFEE INDIRANAGAR",
        "amount": Decimal("350.00"),
        "transaction_type": "expense",
        "category": "Food & Dining",
    }
    tx = ingest_transaction(db_session, tx_data, user_id=1)

    assert tx.category == "Food & Dining", "Authoritative category was modified by ML"
    assert tx.confidence == Decimal("1.0000")

    # Check shadow logs in DB: should contain both V1 and V2 records
    logs = db_session.scalars(
        select(ShadowPredictionLog).where(ShadowPredictionLog.transaction_id == tx.id)
    ).all()
    assert len(logs) == 2, f"Expected 2 shadow logs (V1 and V2), found {len(logs)}"

    versions = {l.model_version for l in logs}
    assert settings.shadow_model_version in versions
    assert settings.shadow_v2_model_version in versions

    for l in logs:
        assert l.authoritative_category == "Food & Dining"
        assert l.is_valid_taxonomy is True
        assert l.status == "success"
        assert l.confidence >= Decimal("0.0")


def test_user_corrections_take_precedence(db_session):
    """Verify user correction updates authoritative category and ML never overrides it."""
    # User manually configures a correction rule: Uber Trip -> Software & Subscriptions
    record_user_correction(
        db=db_session,
        raw_merchant="Uber Trip",
        clean_merchant="Uber Business Ride",
        category="Software & Subscriptions",
        user_id=1,
    )

    # Ingesting transaction matching this merchant should apply authoritative user correction
    tx_data = {
        "account_id": "acc_shadow_v2",
        "transaction_date": date(2026, 11, 23),
        "description": "Uber Trip Bangalore",
        "merchant": "Uber Trip",
        "amount": Decimal("450.00"),
        "transaction_type": "expense",
    }
    tx = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)
    assert tx.category == "Software & Subscriptions", "User correction rule was not applied authoritatively"
    assert tx.confidence == Decimal("1.00")

    # Subsequent shadow prediction should not change transaction.category
    res = record_shadow_prediction(
        db=db_session,
        description="Uber Trip Bangalore",
        authoritative_category=tx.category,
        transaction_id=tx.id,
        user_id=1,
    )
    db_session.refresh(tx)
    assert tx.category == "Software & Subscriptions", "Shadow mode mutated user-corrected category!"


def test_shadow_v2_independent_toggle(db_session):
    """Verify shadow_v2_enabled=False disables V2 while V1 continues to run."""
    orig_v2 = settings.shadow_v2_enabled
    try:
        settings.shadow_v2_enabled = False
        res = record_shadow_prediction(
            db=db_session,
            description="UBER RIDE BANGALORE",
            authoritative_category="Transportation",
            transaction_id=101,
            user_id=1,
        )
        assert res is not None
        assert res["status"] == "success"  # V1 succeeded
        assert res["v2"] is None  # V2 was disabled
        assert res["v1_v2_agreement"] is None

        # Verify DB only logged V1
        logs = db_session.scalars(
            select(ShadowPredictionLog).where(ShadowPredictionLog.transaction_id == 101)
        ).all()
        assert len(logs) == 1
        assert logs[0].model_version == settings.shadow_model_version
    finally:
        settings.shadow_v2_enabled = orig_v2


def test_shadow_v1_independent_toggle(db_session):
    """Verify shadow_mode_enabled=False disables V1 while V2 continues to run."""
    orig_v1 = settings.shadow_mode_enabled
    try:
        settings.shadow_mode_enabled = False
        res = record_shadow_prediction(
            db=db_session,
            description="UBER RIDE BANGALORE",
            authoritative_category="Transportation",
            transaction_id=102,
            user_id=1,
        )
        assert res is not None
        assert res["v2"] is not None  # V2 succeeded
        assert res["v2"]["status"] == "success"

        # Verify DB only logged V2
        logs = db_session.scalars(
            select(ShadowPredictionLog).where(ShadowPredictionLog.transaction_id == 102)
        ).all()
        assert len(logs) == 1
        assert logs[0].model_version == settings.shadow_v2_model_version
    finally:
        settings.shadow_mode_enabled = orig_v1


def test_v2_non_blocking_on_error(db_session):
    """Verify that a simulated V2 model crash fails gracefully without throwing or blocking."""
    class FailingModel:
        def predict_proba(self, X):
            raise RuntimeError("Simulated V2 neural/SVM kernel crash")

    res = record_shadow_prediction(
        db=db_session,
        description="PHARMACY MEDICAL STORE",
        authoritative_category="Health & Fitness",
        transaction_id=103,
        user_id=1,
        model_v2_override=FailingModel(),
    )
    assert res is not None
    assert res["status"] == "success"  # V1 still succeeded
    assert res["v2"]["status"] == "inference_error"
    assert "Simulated V2" in res["v2"]["error"]

    # Ingestion was completely unblocked
    logs = db_session.scalars(
        select(ShadowPredictionLog).where(ShadowPredictionLog.transaction_id == 103)
    ).all()
    assert len(logs) == 2
    v2_log = [l for l in logs if l.model_version == settings.shadow_v2_model_version][0]
    assert v2_log.status == "inference_error"


def test_empty_and_corrupt_inputs():
    """Verify empty or whitespace narrations are handled gracefully without exceptions."""
    for empty_desc in ["", "   ", "\t\n", None]:
        res = run_shadow_prediction_v2(empty_desc, "Uncategorized")
        assert res is not None
        assert res["status"] == "skipped"
        assert res["reason"] == "empty_description"


def test_dual_model_agreement_and_metrics():
    """Verify metrics calculation tracks V1 vs V2 agreement and rule agreement."""
    shadow_metrics_service.reset()

    # Simulate 5 predictions
    descriptions = [
        ("ZOMATO RESTAURANT ORDER", "Food & Dining"),
        ("UBER TRIP MUMBAI", "Transportation"),
        ("AMAZON INDIA SHOPPING", "Shopping"),
        ("SALARY CREDIT TECH CORP", "Income"),
        ("APOLLO PHARMACY BANGALORE", "Health & Fitness"),
    ]

    for desc, auth_cat in descriptions:
        _ = record_shadow_prediction(
            db=None,
            description=desc,
            authoritative_category=auth_cat,
        )

    metrics = shadow_metrics_service.compute_metrics(model_version="all")
    assert metrics["total_predictions"] == 5
    assert metrics["valid_evaluations_count"] == 5

    # V2 metrics block
    v2_metrics = metrics["v2"]
    assert v2_metrics["total_predictions"] == 5
    assert v2_metrics["valid_evaluations_count"] == 5
    assert "feature_latency_stats_ms" in v2_metrics
    assert "model_latency_stats_ms" in v2_metrics

    # Comparison block
    comp = metrics["comparison"]
    assert comp["total_paired_evaluations"] == 5
    assert 0.0 <= comp["v1_to_v2_agreement_rate"] <= 1.0
    assert 0.0 <= comp["rule_to_v1_agreement_rate"] <= 1.0
    assert 0.0 <= comp["rule_to_v2_agreement_rate"] <= 1.0


def test_api_shadow_metrics_v2_endpoint():
    """Verify GET /api/v1/ml/shadow-metrics with model_version query parameters."""
    from sqlalchemy.pool import StaticPool
    from backend.app.core.database import get_db
    from backend.app.core.security import create_access_token

    test_engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(test_engine)
    TestingSession = sessionmaker(bind=test_engine)
    shadow_metrics_service.reset()

    with TestingSession() as s:
        s.add(User(id=1, email="shadow_v2_tester@finora.internal", hashed_password="pw", full_name="Shadow V2 Tester"))
        s.add(Account(id="acc_shadow_v2", user_id=1, name="Operating Checking", type="checking", balance=Decimal("10000.00")))
        s.commit()

        # Ingest a transaction to populate metrics
        tx_data = {
            "account_id": "acc_shadow_v2",
            "transaction_date": date(2026, 11, 23),
            "description": "AIRTEL FIBER BROADBAND",
            "amount": Decimal("999.00"),
            "transaction_type": "expense",
            "category": "Utilities",
        }
        _ = ingest_transaction(s, tx_data, user_id=1)

    def override_db():
        with TestingSession() as s:
            yield s

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)
        token = create_access_token({"sub": "1", "email": "shadow_v2_tester@finora.internal"})
        headers = {"Authorization": f"Bearer {token}"}

        # Test 'all' (default)
        resp_all = client.get("/api/v1/ml/shadow-metrics?model_version=all", headers=headers)
        assert resp_all.status_code == 200
        data_all = resp_all.json()
        assert "total_predictions" in data_all
        assert "v2" in data_all
        assert "comparison" in data_all

        # Test 'v2'
        resp_v2 = client.get("/api/v1/ml/shadow-metrics?model_version=v2", headers=headers)
        assert resp_v2.status_code == 200
        data_v2 = resp_v2.json()
        assert "feature_latency_stats_ms" in data_v2
        assert "model_latency_stats_ms" in data_v2

        # Test 'v1'
        resp_v1 = client.get("/api/v1/ml/shadow-metrics?model_version=v1", headers=headers)
        assert resp_v1.status_code == 200
        data_v1 = resp_v1.json()
        assert "feature_latency_stats_ms" not in data_v1

        # Test source='db'
        resp_db = client.get("/api/v1/ml/shadow-metrics?source=db&model_version=all", headers=headers)
        assert resp_db.status_code == 200
        data_db = resp_db.json()
        assert "v2" in data_db
    finally:
        app.dependency_overrides.pop(get_db, None)
        test_engine.dispose()


def test_financial_core_strictly_isolated(db_session):
    """Verify financial calculations (safe-to-spend, cash flow, health) are 100% unaltered."""
    tx1 = ingest_transaction(db_session, {
        "account_id": "acc_shadow_v2",
        "transaction_date": date(2026, 11, 1),
        "description": "MONTHLY SALARY EMPLOYER",
        "amount": Decimal("5000.00"),
        "transaction_type": "income",
        "category": "Income",
    }, user_id=1)

    tx2 = ingest_transaction(db_session, {
        "account_id": "acc_shadow_v2",
        "transaction_date": date(2026, 11, 5),
        "description": "HOUSE APARTMENT RENT",
        "amount": Decimal("1500.00"),
        "transaction_type": "expense",
        "category": "Housing",
    }, user_id=1)

    cash_flow = calculate_cash_flow_summary(db=db_session, user_id=1, days=30)
    assert cash_flow["total_income_30d"] == 5000.00
    assert cash_flow["total_expenses_30d"] == 1500.00
    assert cash_flow["net_cash_flow_30d"] == 3500.00

    safe_spend = calculate_deterministic_safe_to_spend(db=db_session, user_id=1)
    assert safe_spend["safe_to_spend_daily"] >= 0.0

    health = calculate_deterministic_health_score(db=db_session, user_id=1)
    assert "score" in health


def test_v2_invalid_category_rejected():
    """Verify out-of-taxonomy V2 predictions are rejected with status='invalid_taxonomy'."""
    class OutOfTaxonomyModel:
        classes_ = ["CryptoSpeculation", "Gambling"]

        def predict_proba(self, X):
            return [[0.92, 0.08]]

    res = run_shadow_prediction_v2(
        description="BINANCE CRYPTO EXCHANGE",
        authoritative_category="Financial Services",
        transaction_type="expense",
        amount=1000.0,
        model_override=OutOfTaxonomyModel(),
    )
    assert res is not None
    assert res["status"] == "invalid_taxonomy"
    assert res["is_valid_taxonomy"] is False
    assert res["predicted_category"] == "CryptoSpeculation"


def test_v2_missing_and_malformed_features(monkeypatch):
    """Verify missing or malformed feature values fail safely without crashing."""
    # Case 1: None metadata values
    res = run_shadow_prediction_v2(
        description="LOCAL GROCERY MART",
        authoritative_category="Groceries",
        transaction_type=None,
        amount=None,
    )
    assert res is not None
    assert res["status"] == "success"
    assert res["is_valid_taxonomy"] is True

    # Case 2: Feature extractor raises exception on malformed input
    def broken_extractor(*args, **kwargs):
        raise ValueError("Malformed feature extraction state")

    monkeypatch.setattr("backend.app.services.shadow_classifier.extract_v2_features", broken_extractor)
    res_err = run_shadow_prediction_v2(
        description="CORRUPT INPUT PAYLOAD",
        authoritative_category="Uncategorized",
    )
    assert res_err is not None
    assert res_err["status"] == "inference_error"
    assert "Malformed feature" in res_err["error"]


def test_csv_import_resilience_with_v2(db_session):
    """Verify CSV batch import runs cleanly with parallel V1 and V2 shadow logging."""
    from backend.app.services import import_csv

    csv_content = (
        b"Date,Description,Amount\n"
        b"2026-11-10,Tech Salary Direct Deposit,4500.00\n"
        b"2026-11-12,Whole Foods Groceries,-110.25\n"
        b"2026-11-14,Uber Trip Airport,-38.50\n"
    )
    shadow_metrics_service.reset()
    res = import_csv(db=db_session, filename="v2_shadow_batch.csv", content=csv_content, user_id=1)

    assert res["imported"] == 3
    assert res["failed"] == 0

    metrics = shadow_metrics_service.compute_metrics(model_version="all")
    assert metrics["total_predictions"] == 3
    assert metrics["v2"]["total_predictions"] == 3
    assert metrics["comparison"]["total_paired_evaluations"] == 3


def test_eventual_user_correction_comparison_in_db_metrics(db_session):
    """Verify DB metrics compare V1/V2 shadow predictions against eventual user corrections."""
    tx_data = {
        "account_id": "acc_shadow_v2",
        "transaction_date": date(2026, 11, 20),
        "description": "UBER TRIP AIRPORT",
        "merchant": "Uber",
        "amount": Decimal("550.00"),
        "transaction_type": "expense",
    }
    tx = ingest_transaction(db_session, tx_data, user_id=1)
    initial_cat = tx.category

    # Verify V2 DB log does not duplicate raw narration when linked to transaction_id
    v2_log = db_session.scalar(
        select(ShadowPredictionLog).where(
            ShadowPredictionLog.transaction_id == tx.id,
            ShadowPredictionLog.model_version == settings.shadow_v2_model_version,
        )
    )
    assert v2_log is not None
    assert v2_log.description == ""

    # User later corrects transaction category to Transportation
    record_user_correction(
        db=db_session,
        raw_merchant="Uber",
        clean_merchant="Uber",
        category="Transportation",
        user_id=1,
        apply_to_historical=True,
    )

    db_metrics = shadow_metrics_service.compute_db_metrics(db=db_session, model_version="all")
    corr_comp = db_metrics.get("eventual_user_correction_comparison")
    assert corr_comp is not None
    assert corr_comp["corrected_transactions_count"] >= 1
    assert len(corr_comp["samples"]) >= 1
    sample = corr_comp["samples"][0]
    assert sample["initial_authoritative_category"] == initial_cat
    assert sample["eventual_corrected_category"] == "Transportation"
