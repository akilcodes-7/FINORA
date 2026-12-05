import pytest
from datetime import date
from decimal import Decimal
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.models import User, Account, Transaction, UserCorrection
from app.services.pipeline import (
    ingest_transaction,
    record_user_correction,
    resolve_merchant_and_category,
    detect_transfers_and_refunds,
    compute_dedupe_key
)

@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    db = Session(engine)
    
    # Seed user & accounts
    user = User(id=1, email="test@finora.internal", hashed_password="fake", full_name="Tester")
    acc = Account(id="acc_chk_01", user_id=1, name="Checking", type="checking", balance=Decimal("1000.00"))
    db.add_all([user, acc])
    db.commit()
    
    yield db
    db.close()

def test_normalization_and_canonical_matching(db_session):
    clean_m, cat, conf, method, review = resolve_merchant_and_category(
        description="POS/WHOLE FOODS MARKET/SAN FRANCISCO/0023",
        raw_merchant="Whole Foods",
        transaction_type="expense",
        db=db_session,
        user_id=1
    )
    assert cat == "Groceries"
    assert conf >= Decimal("0.90")
    assert review is False

def test_user_correction_precedence_and_historical_update(db_session):
    # 1. Ingest an uncategorized merchant
    tx = ingest_transaction(
        db=db_session,
        tx_data={
            "transaction_date": date(2026, 11, 10),
            "description": "Gizmo Labs Hardware 42",
            "merchant": "Gizmo Labs",
            "amount": Decimal("8.50"),
            "transaction_type": "expense",
            "category": "Uncategorized",
            "account_id": "acc_chk_01"
        },
        user_id=1
    )
    assert tx.category == "Uncategorized"
    
    # 2. Record user correction with apply_to_historical=True
    corr = record_user_correction(
        db=db_session,
        raw_merchant="Gizmo Labs Hardware 42",
        clean_merchant="Gizmo Labs",
        category="Electronics",
        transaction_type="expense",
        user_id=1,
        apply_to_historical=True
    )
    assert corr.clean_merchant == "Gizmo Labs"
    assert corr.category == "Electronics"
    
    # 3. Verify historical transaction was updated
    db_session.refresh(tx)
    assert tx.category == "Electronics"
    assert tx.review_required is False
    
    # 4. Ingest new transaction with same merchant -> uses user correction immediately
    new_tx = ingest_transaction(
        db=db_session,
        tx_data={
            "transaction_date": date(2026, 11, 15),
            "description": "Gizmo Labs Hardware 42",
            "merchant": "",
            "amount": Decimal("12.00"),
            "transaction_type": "expense",
            "account_id": "acc_chk_01"
        },
        user_id=1
    )
    assert new_tx.category == "Electronics"
    assert new_tx.merchant == "Gizmo Labs"

def test_transfer_and_refund_detection():
    is_t1, is_r1 = detect_transfers_and_refunds("Internal Transfer to Savings Vault", Decimal("500.00"), "expense")
    assert is_t1 is True and is_r1 is False
    
    is_t2, is_r2 = detect_transfers_and_refunds("Amazon Marketplace Refund #4829", Decimal("45.00"), "income")
    assert is_t2 is False and is_r2 is True

def test_atomic_account_balance_adjustment(db_session):
    acc = db_session.get(Account, "acc_chk_01")
    assert acc.balance == Decimal("1000.00")
    
    # Ingest expense -> balance drops
    ingest_transaction(
        db=db_session,
        tx_data={
            "transaction_date": date(2026, 11, 1),
            "description": "Grocery run",
            "merchant": "Whole Foods",
            "amount": Decimal("150.00"),
            "transaction_type": "expense",
            "account_id": "acc_chk_01"
        },
        user_id=1
    )
    db_session.refresh(acc)
    assert acc.balance == Decimal("850.00")
    
    # Ingest income -> balance rises
    ingest_transaction(
        db=db_session,
        tx_data={
            "transaction_date": date(2026, 11, 2),
            "description": "Salary deposit",
            "merchant": "Employer Inc",
            "amount": Decimal("3000.00"),
            "transaction_type": "income",
            "account_id": "acc_chk_01"
        },
        user_id=1
    )
    db_session.refresh(acc)
    assert acc.balance == Decimal("3850.00")

def test_deduplication_integrity(db_session):
    tx_data = {
        "transaction_date": date(2026, 11, 5),
        "description": "Netflix Subscription",
        "merchant": "Netflix",
        "amount": Decimal("19.99"),
        "transaction_type": "expense",
        "account_id": "acc_chk_01"
    }
    tx1 = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)
    tx2 = ingest_transaction(db=db_session, tx_data=tx_data, user_id=1)
    assert tx1.id == tx2.id
    
    count = db_session.scalar(select(Transaction.id).where(Transaction.dedupe_key == tx1.dedupe_key))
    assert count is not None
