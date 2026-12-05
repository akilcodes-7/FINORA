from datetime import date, timedelta
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import SessionLocal
from backend.app.core.init_db import init_database
from backend.app.core.security import create_access_token, get_password_hash
from backend.app import models


@pytest.fixture
def phase3_users():
    db = SessionLocal()
    try:
        init_database(db)
        u1 = db.query(models.User).filter(models.User.email == "phase3_u1@finora.test").first()
        if not u1:
            u1 = models.User(email="phase3_u1@finora.test", hashed_password=get_password_hash("TestPass123!"), is_active=True)
            db.add(u1)
            db.flush()
        u2 = db.query(models.User).filter(models.User.email == "phase3_u2@finora.test").first()
        if not u2:
            u2 = models.User(email="phase3_u2@finora.test", hashed_password=get_password_hash("TestPass123!"), is_active=True)
            db.add(u2)
            db.flush()
        db.commit()
        db.refresh(u1)
        db.refresh(u2)
        t1 = create_access_token({"sub": str(u1.id)})
        t2 = create_access_token({"sub": str(u2.id)})
        yield (db, u1.id, {"Authorization": f"Bearer {t1}"}, u2.id, {"Authorization": f"Bearer {t2}"})
    finally:
        for email in ("phase3_u1@finora.test", "phase3_u2@finora.test"):
            u = db.query(models.User).filter(models.User.email == email).first()
            if u:
                db.query(models.ShadowPredictionLog).filter(models.ShadowPredictionLog.user_id == u.id).delete()
                db.query(models.Transaction).filter(models.Transaction.user_id == u.id).delete()
                db.query(models.Account).filter(models.Account.user_id == u.id).delete()
                db.query(models.Budget).filter(models.Budget.user_id == u.id).delete()
        db.commit()
        db.close()


def test_phase3_inr_usd_mixed_refunds_transfers_needs_review_and_balances(phase3_users):
    db, u1_id, h1, u2_id, h2 = phase3_users
    client = TestClient(app)
    today = date.today()
    cur_start = today.replace(day=1)
    prev_day = cur_start - timedelta(days=5)

    # Seed INR transactions for u1 (no linked accounts yet -> missing balance!)
    txs = [
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Salary INR", merchant="Acme India",
            amount=Decimal("100000.00"), currency="INR", transaction_type="income",
            classification_status="INCOME", category="Income", payment_method="NEFT", dedupe_key="p3_inr_1",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="A2B Dining", merchant="Adyar Ananda Bhavan",
            amount=Decimal("1000.33"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Food & Dining", payment_method="UPI", is_recurring=True, dedupe_key="p3_inr_2",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Nilgiris Groceries", merchant="Nilgiris",
            amount=Decimal("2000.67"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Groceries", payment_method="UPI", dedupe_key="p3_inr_3",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Nilgiris Refund", merchant="Nilgiris",
            amount=Decimal("500.00"), currency="INR", transaction_type="income", is_refund=True,
            classification_status="REFUND", category="Groceries", payment_method="UPI", dedupe_key="p3_inr_4",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Internal Transfer", merchant="Self",
            amount=Decimal("25000.00"), currency="INR", transaction_type="expense", is_transfer=True,
            classification_status="TRANSFER", category="Transfer", payment_method="IMPS", dedupe_key="p3_inr_5",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Ambiguous Entry", merchant="Unknown",
            amount=Decimal("999.00"), currency="INR", transaction_type="expense", review_required=True,
            classification_status="NEEDS_REVIEW", category="Uncategorized", payment_method="UPI", dedupe_key="p3_inr_6",
        ),
        # Previous period INR transaction for period-over-period comparison
        models.Transaction(
            user_id=u1_id, transaction_date=prev_day, description="Prev Groceries", merchant="Nilgiris",
            amount=Decimal("1500.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Groceries", payment_method="UPI", dedupe_key="p3_inr_prev",
        ),
    ]
    db.add_all(txs)
    db.commit()

    # 1. INR-only overview (missing account balances)
    ov_r = client.get(f"/api/v1/analytics/overview?start_date={cur_start.isoformat()}&end_date={today.isoformat()}", headers=h1)
    assert ov_r.status_code == 200, ov_r.text
    ov = ov_r.json()
    assert ov["currency"] == "INR"
    assert ov["mixed_currency"] is False
    assert ov["total_income"] == pytest.approx(100000.0)
    assert ov["gross_expenses"] == pytest.approx(3001.0)  # 1000.33 + 2000.67
    assert ov["refund_total"] == pytest.approx(500.0)
    assert ov["net_expenses"] == pytest.approx(2501.0)    # 3001.00 - 500.00 (transfer & NEEDS_REVIEW excluded)
    assert ov["net_cash_flow"] == pytest.approx(97499.0)
    assert ov["needs_review_count"] == 1
    assert ov["uncategorized_count"] == 1
    assert ov["account_balances"]["verified"] is False
    assert ov["account_balances"]["liquid_balance"] is None
    assert "account_balances_unavailable" in ov["missing_data"]
    assert len(ov["upcoming_recurring_commitments"]) == 1
    assert "INR" in ov["period_over_period"]

    # 2. Add a USD transaction -> mixed currency must never sum INR + USD!
    db.add(models.Transaction(
        user_id=u1_id, transaction_date=today, description="AWS Cloud", merchant="Amazon Web Services",
        amount=Decimal("50.00"), currency="USD", transaction_type="expense",
        classification_status="EXPENSE", category="Cloud Infrastructure", payment_method="Card", dedupe_key="p3_usd_1",
    ))
    db.commit()

    mix_ov = client.get(f"/api/v1/analytics/overview?start_date={cur_start.isoformat()}&end_date={today.isoformat()}", headers=h1).json()
    assert mix_ov["mixed_currency"] is True
    assert mix_ov["total_income"] is None
    assert mix_ov["net_expenses"] is None
    assert "INR" in mix_ov["by_currency"] and "USD" in mix_ov["by_currency"]
    assert mix_ov["by_currency"]["USD"]["net_expense_total"] == pytest.approx(50.0)

    # Filtering by currency=USD isolates USD cleanly
    usd_ov = client.get(f"/api/v1/analytics/overview?start_date={cur_start.isoformat()}&end_date={today.isoformat()}&currency=USD", headers=h1).json()
    assert usd_ov["mixed_currency"] is False
    assert usd_ov["currency"] == "USD"
    assert usd_ov["net_expenses"] == pytest.approx(50.0)

    # 3. Mixed currency health score returns insufficient_data unless filtered
    mix_h = client.get("/api/v1/analytics/financial-health", headers=h1).json()
    assert mix_h["status"] == "insufficient_data"
    assert mix_h["score"] is None

    inr_h = client.get("/api/v1/analytics/financial-health?currency=INR", headers=h1).json()
    assert inr_h["status"] == "ok"
    assert inr_h["currency"] == "INR"
    assert 0 <= inr_h["score"] <= 100
    assert "no_linked_accounts" in inr_h["missing_data"]

    # 4. Cash-flow intelligence (day/week/month + rails + category/merchant contribution)
    cf_intel = client.get(
        f"/api/v1/analytics/cash-flow/intelligence?group_by=day&start_date={cur_start.isoformat()}&end_date={today.isoformat()}&currency=INR&include_ai_summary=true",
        headers=h1,
    ).json()
    assert cf_intel["currency"] == "INR"
    assert len(cf_intel["series"]) >= 1
    assert cf_intel["ai_interpretation"]["status"] == "unavailable"  # AI_ENABLED=false in test suite

    # 5. Orchestrated Overview Intelligence (Gemini unavailable graceful degradation)
    orch_ov = client.get(
        f"/api/v1/analytics/overview/intelligence?start_date={cur_start.isoformat()}&end_date={today.isoformat()}&currency=INR&include_ai_summary=true",
        headers=h1,
    ).json()
    assert orch_ov["authoritative_facts"]["overview_intelligence"]["net_expenses"] == pytest.approx(2501.0)
    assert orch_ov["ai_interpretation"]["status"] == "unavailable"

    # 6. Forecast boundaries (USD has no income -> projected_income & projected_cash_flow must be None!)
    fc_usd = client.get("/api/v1/intelligence/forecast?currency=USD", headers=h1).json()
    assert fc_usd["is_hypothetical"] is True
    assert fc_usd["projected_income"] is None
    assert fc_usd["projected_cash_flow"] is None
    assert fc_usd["projected_expenses"] >= 50.0

    # 7. Empty dataset & user isolation for u2
    u2_ov = client.get(f"/api/v1/analytics/overview?start_date={cur_start.isoformat()}&end_date={today.isoformat()}", headers=h2).json()
    assert u2_ov["transaction_count"] == 0
    assert "no_transactions_in_period" in u2_ov["missing_data"]
    u2_h = client.get("/api/v1/analytics/financial-health", headers=h2).json()
    assert u2_h["status"] == "insufficient_data"
    assert u2_h["score"] is None
