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
def phase4_users():
    db = SessionLocal()
    try:
        init_database(db)
        u1 = db.query(models.User).filter(models.User.email == "phase4_u1@finora.test").first()
        if not u1:
            u1 = models.User(email="phase4_u1@finora.test", hashed_password=get_password_hash("TestPass123!"), is_active=True)
            db.add(u1)
            db.flush()
        u2 = db.query(models.User).filter(models.User.email == "phase4_u2@finora.test").first()
        if not u2:
            u2 = models.User(email="phase4_u2@finora.test", hashed_password=get_password_hash("TestPass123!"), is_active=True)
            db.add(u2)
            db.flush()
        db.commit()
        db.refresh(u1)
        db.refresh(u2)
        t1 = create_access_token({"sub": str(u1.id)})
        t2 = create_access_token({"sub": str(u2.id)})
        yield (db, u1.id, {"Authorization": f"Bearer {t1}"}, u2.id, {"Authorization": f"Bearer {t2}"})
    finally:
        for email in ("phase4_u1@finora.test", "phase4_u2@finora.test"):
            u = db.query(models.User).filter(models.User.email == email).first()
            if u:
                db.query(models.ShadowPredictionLog).filter(models.ShadowPredictionLog.user_id == u.id).delete()
                db.query(models.Transaction).filter(models.Transaction.user_id == u.id).delete()
                db.query(models.Budget).filter(models.Budget.user_id == u.id).delete()
                db.query(models.Goal).filter(models.Goal.user_id == u.id).delete()
                db.query(models.Account).filter(models.Account.user_id == u.id).delete()
        db.commit()
        db.close()


def test_phase4_budgets_safetospend_scenarios_and_isolation(phase4_users):
    db, u1_id, h1, u2_id, h2 = phase4_users
    client = TestClient(app)
    today = date.today()
    last_month_1 = (today.replace(day=1) - timedelta(days=25))
    last_month_2 = (today.replace(day=1) - timedelta(days=55))
    last_month_3 = (today.replace(day=1) - timedelta(days=85))

    # 1. Empty state check for u2
    empty_b = client.get("/api/v1/budgets/intelligence", headers=h2).json()
    assert empty_b["authoritative_facts"]["budget_intelligence"]["status"] == "empty"
    empty_sts = client.get("/api/v1/analytics/safe-to-spend/intelligence?include_ai_summary=true", headers=h2).json()
    assert empty_sts["authoritative_facts"]["safe_to_spend"]["verified_account_liquidity"]["verified"] is False
    assert empty_sts["authoritative_facts"]["safe_to_spend"]["verified_account_liquidity"]["liquid_cash_available"] is None
    assert empty_sts["ai_interpretation"]["status"] == "unavailable"

    # 2. Create INR & USD budgets for u1
    b_inr = client.post(
        "/api/v1/budgets",
        headers=h1,
        json={"category": "Groceries", "limit_amount": "5000.00", "currency": "INR", "period": "monthly"},
    )
    assert b_inr.status_code == 201, b_inr.text
    b_inr_id = b_inr.json()["id"]

    # Same category in USD is allowed (currency-separated!)
    b_usd = client.post(
        "/api/v1/budgets",
        headers=h1,
        json={"category": "Groceries", "limit_amount": "300.00", "currency": "USD", "period": "monthly"},
    )
    assert b_usd.status_code == 201, b_usd.text
    b_usd_id = b_usd.json()["id"]

    # Duplicate (category, currency) returns 409
    assert client.post(
        "/api/v1/budgets",
        headers=h1,
        json={"category": "Groceries", "limit_amount": "4000.00", "currency": "INR", "period": "monthly"},
    ).status_code == 409

    # Cross-user update/delete returns 403
    assert client.put(
        f"/api/v1/budgets/{b_inr_id}",
        headers=h2,
        json={"category": "Groceries", "limit_amount": "100.00", "currency": "INR", "period": "monthly"},
    ).status_code == 403
    assert client.delete(f"/api/v1/budgets/{b_inr_id}", headers=h2).status_code == 403

    # 3. Seed INR transactions: income, groceries (Decimal precision + refund), transfer, NEEDS_REVIEW,
    #    plus paid recurring (Netflix this month) & unpaid recurring (Airtel last 2 months, not yet paid this month)
    db.add_all([
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Salary INR", merchant="Acme India",
            amount=Decimal("50000.00"), currency="INR", transaction_type="income",
            classification_status="INCOME", category="Income", dedupe_key="p4_inc_1",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Nilgiris 1", merchant="Nilgiris",
            amount=Decimal("1000.33"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Groceries", dedupe_key="p4_g_1",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Nilgiris 2", merchant="Nilgiris",
            amount=Decimal("2000.67"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Groceries", dedupe_key="p4_g_2",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Nilgiris Refund", merchant="Nilgiris",
            amount=Decimal("500.00"), currency="INR", transaction_type="income", is_refund=True,
            classification_status="REFUND", category="Groceries", dedupe_key="p4_g_ref",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Transfer Groceries", merchant="Self",
            amount=Decimal("9000.00"), currency="INR", transaction_type="expense", is_transfer=True,
            classification_status="TRANSFER", category="Groceries", dedupe_key="p4_trf",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Needs Review Groceries", merchant="Unknown",
            amount=Decimal("4000.00"), currency="INR", transaction_type="expense", review_required=True,
            classification_status="NEEDS_REVIEW", category="Groceries", dedupe_key="p4_rev",
        ),
        # USD Groceries must NOT leak into INR Groceries budget
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Whole Foods", merchant="Whole Foods",
            amount=Decimal("100.00"), currency="USD", transaction_type="expense",
            classification_status="EXPENSE", category="Groceries", dedupe_key="p4_usd_g",
        ),
        # Already paid recurring this month (Netflix 649 every 30 days, paid today) -> must NOT be double-counted in unpaid_recurring
        models.Transaction(
            user_id=u1_id, transaction_date=today - timedelta(days=60), description="Netflix", merchant="Netflix",
            amount=Decimal("649.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Subscription", dedupe_key="p4_nf_1",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today - timedelta(days=30), description="Netflix", merchant="Netflix",
            amount=Decimal("649.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Subscription", dedupe_key="p4_nf_2",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=today, description="Netflix", merchant="Netflix",
            amount=Decimal("649.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Subscription", dedupe_key="p4_nf_3",
        ),
        # Unpaid recurring this month (Airtel 999 in prior 3 months, not yet paid this month)
        models.Transaction(
            user_id=u1_id, transaction_date=last_month_3, description="Airtel", merchant="Airtel",
            amount=Decimal("999.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Utilities", dedupe_key="p4_air_0",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=last_month_2, description="Airtel", merchant="Airtel",
            amount=Decimal("999.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Utilities", dedupe_key="p4_air_1",
        ),
        models.Transaction(
            user_id=u1_id, transaction_date=last_month_1, description="Airtel", merchant="Airtel",
            amount=Decimal("999.00"), currency="INR", transaction_type="expense",
            classification_status="EXPENSE", category="Utilities", dedupe_key="p4_air_2",
        ),
    ])
    db.commit()

    # 4. Verify Budget Intelligence (INR)
    bi_resp = client.get("/api/v1/budgets/intelligence?currency=INR&include_ai_summary=true", headers=h1)
    assert bi_resp.status_code == 200, bi_resp.text
    bi_data = bi_resp.json()
    bi = bi_data["authoritative_facts"]["budget_intelligence"]
    assert bi["currency"] == "INR"
    assert bi["mixed_currency"] is False
    g_b = bi["budgets"][0]
    assert Decimal(str(g_b["gross_spending"])) == Decimal("3001.00")  # 1000.33 + 2000.67
    assert Decimal(str(g_b["refund_amount"])) == Decimal("500.00")
    assert Decimal(str(g_b["actual_spending"])) == Decimal("2501.00")  # 3001.00 - 500.00
    assert Decimal(str(g_b["remaining_amount"])) == Decimal("2499.00") # 5000.00 - 2501.00
    assert g_b["daily_velocity"] > 0
    assert g_b["projected_period_end_spending"] >= 2501.0
    assert bi_data["ai_interpretation"]["status"] == "unavailable"

    # Mixed-currency budgets without filter withhold combined totals
    mix_bi = client.get("/api/v1/budgets/intelligence", headers=h1).json()["authoritative_facts"]["budget_intelligence"]
    assert mix_bi["mixed_currency"] is True
    assert mix_bi["summary"] is None
    assert "INR" in mix_bi["by_currency"] and "USD" in mix_bi["by_currency"]

    # 5. Safe-to-Spend (INR): checks unpaid vs already-paid recurring and missing bank balance
    sts_inr = client.get("/api/v1/analytics/safe-to-spend?currency=INR", headers=h1).json()
    assert sts_inr["currency"] == "INR"
    assert sts_inr["verified_account_liquidity"]["verified"] is False
    assert sts_inr["verified_account_liquidity"]["liquid_cash_available"] is None
    assert sts_inr["estimated_discretionary_headroom"]["is_bank_balance"] is False
    assert sts_inr["spent_this_month"] == pytest.approx(3150.0)  # 2501.00 Groceries + 649.00 Netflix
    assert sts_inr["committed_bills"] == pytest.approx(999.0)    # Airtel unpaid; Netflix NOT double-counted!
    assert len(sts_inr["unpaid_recurring_commitments"]) == 1
    assert len(sts_inr["paid_recurring_commitments"]) == 1

    # 6. Hypothetical Scenario Simulation (read-only, never mutates DB!)
    sim_resp = client.post(
        "/api/v1/budgets/simulate",
        headers=h1,
        json={
            "currency": "INR",
            "expense_reduction_pct": "10.00",
            "extra_monthly_savings": "2000.00",
            "recurring_adjustment": "-200.00",
            "budget_limit_overrides": {"Groceries": "4500.00"},
        },
    )
    assert sim_resp.status_code == 200, sim_resp.text
    sim = sim_resp.json()
    assert sim["is_hypothetical"] is True
    assert sim["proposed"]["spent_this_month"] < sim["current"]["spent_this_month"]
    assert sim["proposed"]["unpaid_recurring_commitments"] == pytest.approx(799.0)
    assert sim["budget_comparisons"][0]["proposed_limit"] == pytest.approx(4500.0)

    # Confirm DB budget limit was NOT modified by simulation
    persisted = client.get("/api/v1/budgets?currency=INR", headers=h1).json()
    assert Decimal(str(persisted[0]["limit_amount"])) == Decimal("5000.00")

    # 7. Update & Delete Budget
    upd = client.put(
        f"/api/v1/budgets/{b_usd_id}",
        headers=h1,
        json={"category": "Groceries", "limit_amount": "350.00", "currency": "USD", "period": "weekly"},
    )
    assert upd.status_code == 200
    assert Decimal(str(upd.json()["limit_amount"])) == Decimal("350.00")
    assert upd.json()["period"] == "weekly"
    assert client.delete(f"/api/v1/budgets/{b_usd_id}", headers=h1).status_code == 204
