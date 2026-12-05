import io
from datetime import date
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import SessionLocal
from backend.app.core.init_db import init_database
from backend.app import models
from backend.app.core.security import create_access_token, get_password_hash


@pytest.fixture
def auth_users():
    db = SessionLocal()
    try:
        init_database(db)
        u1 = db.query(models.User).filter(models.User.email == "phase2_u1@finora.test").first()
        if not u1:
            u1 = models.User(
                email="phase2_u1@finora.test",
                hashed_password=get_password_hash("TestPass123!"),
                is_active=True,
            )
            db.add(u1)
            db.flush()
        u2 = db.query(models.User).filter(models.User.email == "phase2_u2@finora.test").first()
        if not u2:
            u2 = models.User(
                email="phase2_u2@finora.test",
                hashed_password=get_password_hash("TestPass123!"),
                is_active=True,
            )
            db.add(u2)
            db.flush()
        db.commit()
        db.refresh(u1)
        db.refresh(u2)
        t1 = create_access_token({"sub": str(u1.id)})
        t2 = create_access_token({"sub": str(u2.id)})
        yield (u1.id, {"Authorization": f"Bearer {t1}"}, u2.id, {"Authorization": f"Bearer {t2}"})
    finally:
        # Clean up created transactions for these test users
        u1_row = db.query(models.User).filter(models.User.email == "phase2_u1@finora.test").first()
        u2_row = db.query(models.User).filter(models.User.email == "phase2_u2@finora.test").first()
        for u in (u1_row, u2_row):
            if u:
                db.query(models.ShadowPredictionLog).filter(models.ShadowPredictionLog.user_id == u.id).delete()
                db.query(models.UserCorrection).filter(models.UserCorrection.user_id == u.id).delete()
                db.query(models.Transaction).filter(models.Transaction.user_id == u.id).delete()
                db.query(models.ImportBatch).filter(models.ImportBatch.user_id == u.id).delete()
        db.commit()
        db.close()


def test_phase2_indian_merchants_provenance_and_analytics(auth_users):
    _, h1, _, h2 = auth_users
    client = TestClient(app)

    # 1. Import CSV with Indian merchants, refund, transfer, and NEEDS_REVIEW
    csv_content = "\n".join([
        "date,description,debit,credit,currency,payment_method,reference_id",
        "2026-05-01,NEFT/CR/ACME INDIA/SALARY MAY,,100000.00,INR,NEFT,P2REF001",
        "2026-05-02,UPI/A2B ADYAR ANANDA BHAVAN/P2M/1001,450.00,,INR,UPI,P2REF002",
        "2026-05-03,UPI/NILGIRIS SUPERMARKET/P2M/1002,1200.00,,INR,UPI,P2REF003",
        "2026-05-04,BILLPAY/MSEDCL/ELECTRICITY BILL,2300.00,,INR,BILLPAY,P2REF004",
        "2026-05-05,UPI/ACT FIBERNET BROADBAND/P2M,1199.00,,INR,UPI,P2REF005",
        "2026-05-06,UPI/DISNEY+ HOTSTAR/SUBSCRIPTION,299.00,,INR,UPI,P2REF006",
        "2026-05-07,UPI/IRCTC RAIL TICKET/P2M,1500.00,,INR,UPI,P2REF007",
        "2026-05-08,UPI/NILGIRIS SUPERMARKET/REFUND REVERSAL,,200.00,INR,UPI,P2REF008",
        "2026-05-09,IMPS/INTERNAL TRANSFER TO SAVINGS,5000.00,,INR,IMPS,P2REF009",
        "2026-05-10,UPI/UNKNOWN VENDOR XYZ991/P2M,750.00,,INR,UPI,P2REF010",
    ])
    resp = client.post(
        "/api/v1/transactions/import",
        headers=h1,
        files={"file": ("phase2_test.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    imp = resp.json()
    assert imp["imported"] == 10

    # 2. Verify SQL-aggregated summary
    sum_resp = client.get("/api/v1/transactions/summary?currency=INR", headers=h1)
    assert sum_resp.status_code == 200
    s = sum_resp.json()
    assert s["total_count"] == 10
    assert s["mixed_currency"] is False
    assert s["summary"]["income_total"] == pytest.approx(100000.0)
    # Gross expenses: 450 + 1200 + 2300 + 1199 + 299 + 1500 + 750 = 7698; minus 200 refund = 7498 (transfer 5000 excluded)
    assert s["summary"]["gross_expense_total"] == pytest.approx(7698.0)
    assert s["summary"]["refund_total"] == pytest.approx(200.0)
    assert s["summary"]["net_expense_total"] == pytest.approx(7498.0)
    assert s["summary"]["transfer_total"] == pytest.approx(5000.0)
    assert s["uncategorized_count"] == 1

    # 3. Verify Merchant summaries & detail
    m_resp = client.get("/api/v1/transactions/merchants?currency=INR", headers=h1)
    assert m_resp.status_code == 200
    merchants = {m["merchant"]: m for m in m_resp.json()["items"]}
    assert "Adyar Ananda Bhavan" in merchants
    assert merchants["Adyar Ananda Bhavan"]["primary_category"] == "Food & Dining"
    assert "Nilgiris" in merchants
    assert merchants["Nilgiris"]["net_spend"] == pytest.approx(1000.0)  # 1200 - 200 refund

    md_resp = client.get("/api/v1/transactions/merchants/MSEDCL?currency=INR", headers=h1)
    assert md_resp.status_code == 200
    assert md_resp.json()["merchant"] == "MSEDCL"
    assert md_resp.json()["by_currency"]["INR"]["gross_expense"] == pytest.approx(2300.0)

    # 4. Verify Payment rails breakdown
    rail_resp = client.get("/api/v1/transactions/payment-rails?currency=INR", headers=h1)
    assert rail_resp.status_code == 200
    rails = {r["payment_rail"]: r for r in rail_resp.json()["items"]}
    assert rails["UPI"]["transaction_count"] == 7
    assert rails["NEFT"]["income_total"] == pytest.approx(100000.0)
    assert rails["IMPS"]["transfer_total"] == pytest.approx(5000.0)

    # 5. Review queue + detail intelligence + correction + cross-user isolation
    rq = client.get("/api/v1/transactions/review-queue", headers=h1).json()
    assert rq["count"] == 1
    unk_tx = rq["items"][0]
    assert unk_tx["classification_source"] == "manual_review"

    intel_resp = client.get(f"/api/v1/transactions/{unk_tx['id']}/intelligence", headers=h1)
    assert intel_resp.status_code == 200
    intel = intel_resp.json()
    assert intel["original_narration"] == "UPI/UNKNOWN VENDOR XYZ991/P2M"
    assert intel["payment_rail"] == "UPI"
    assert intel["review_status"]["review_required"] is True

    # Cross-user 403 check
    assert client.get(f"/api/v1/transactions/{unk_tx['id']}/intelligence", headers=h2).status_code == 403
    assert client.post(
        "/api/v1/transactions/bulk-correct",
        headers=h2,
        json={"transaction_ids": [unk_tx["id"]], "category": "Shopping"},
    ).status_code == 403

    # Correct with subcategory, is_business, ai_action, confirm_direction
    corr_resp = client.post(
        f"/api/v1/transactions/{unk_tx['id']}/correct",
        headers=h1,
        json={
            "clean_merchant": "Local Hardware Store",
            "category": "Shopping",
            "subcategory": "Office Supplies",
            "is_business": True,
            "ai_action": "reject",
            "confirm_direction": "EXPENSE",
        },
    )
    assert corr_resp.status_code == 200
    corr = corr_resp.json()
    assert corr["merchant"] == "Local Hardware Store"
    assert corr["category"] == "Shopping"
    assert corr["subcategory"] == "Office Supplies"
    assert corr["is_business"] is True
    assert corr["ai_suggestion_status"] == "rejected"
    assert corr["classification_source"] == "user_correction"
    assert corr["review_required"] is False


def test_phase2_bulk_correct_and_single_ingest_provenance(auth_users):
    _, h1, _, _ = auth_users
    client = TestClient(app)

    r1 = client.post(
        "/api/v1/transactions",
        headers=h1,
        json={
            "transaction_date": "2026-05-11",
            "description": "UPI/PHARMEASY/P2M/9001",
            "merchant": "",
            "amount": "640.00",
            "transaction_type": "expense",
            "category": "Uncategorized",
            "payment_method": "UPI",
        },
    )
    assert r1.status_code == 201, r1.text
    t1 = r1.json()
    assert t1["merchant"] == "PharmEasy"
    assert t1["category"] == "Healthcare"
    assert t1["subcategory"] == "Pharmacy"
    assert t1["classification_source"] == "verified_merchant"

    r2 = client.post(
        "/api/v1/transactions",
        headers=h1,
        json={
            "transaction_date": "2026-05-12",
            "description": "UPI/FASTAG TOLL/NHAI/9002",
            "merchant": "",
            "amount": "150.00",
            "transaction_type": "expense",
            "category": "Uncategorized",
            "payment_method": "UPI",
        },
    )
    assert r2.status_code == 201
    t2 = r2.json()
    assert t2["category"] == "Transport"
    assert t2["subcategory"] == "Toll & Highway"

    bulk_resp = client.post(
        "/api/v1/transactions/bulk-correct",
        headers=h1,
        json={
            "transaction_ids": [t1["id"], t2["id"]],
            "category": "Business Expense",
            "subcategory": "Reimbursable",
            "is_business": True,
            "ai_action": "confirm",
        },
    )
    assert bulk_resp.status_code == 200
    body = bulk_resp.json()
    assert body["updated_count"] == 2
    for item in body["items"]:
        assert item["category"] == "Business Expense"
        assert item["subcategory"] == "Reimbursable"
        assert item["is_business"] is True
        assert item["ai_suggestion_status"] == "confirmed"
        assert item["classification_source"] == "user_correction"
