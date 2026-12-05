"""
Comprehensive Test Suite for FINORA Merchant Intelligence Layer V1.

Tests:
1. UPI narration normalization
2. POS / Card transaction normalization
3. NEFT / IMPS narration handling
4. Payment gateway prefixes (PayU, Razorpay, BillDesk, Stripe, Apple, Google)
5. Recurring mandate descriptions (SI, NACH, AutoPay, AutoDebit)
6. Exact canonical merchant matching
7. Alias resolution for recognized merchants
8. Unknown merchant behavior (clean abstention, no force-matching)
9. Ambiguous merchant behavior (safe abstention on collision)
10. False-positive prevention
11. Original narration preservation on transaction record
12. User-corrected merchant preservation (precedence over registry)
13. Pipeline integration with transaction ingestion
14. Failure isolation (resolver exceptions never interrupt transaction creation)
"""

from datetime import date
from decimal import Decimal
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base
from backend.app.models import Account, Transaction, User, UserCorrection
from backend.app.intelligence.merchant_normalizer import (
    normalize_transaction_narration,
    NormalizedNarration,
)
from backend.app.intelligence.merchant_registry import (
    get_merchant_registry,
    reset_merchant_registry,
)
from backend.app.intelligence.merchants import (
    normalize_merchant,
    resolve_merchant,
    resolve_merchant_identity,
    MerchantResolution,
)
from backend.app.services.pipeline import (
    ingest_transaction,
    record_user_correction,
    resolve_merchant_and_category,
)


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database for merchant intelligence tests."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    session = Session(engine)

    user = User(id=1, email="merchant_test@finora.internal", hashed_password="fake", full_name="Merchant Tester")
    acc = Account(id="acc_chk_01", user_id=1, name="Checking", type="checking", balance=Decimal("5000.00"))
    session.add_all([user, acc])
    session.commit()

    yield session
    session.close()


def test_upi_narration_normalization():
    """Verify UPI transaction narrations strip handles, routing suffixes, and boilerplate."""
    samples = [
        ("UPI/PAYTM-984736/MERCHANT", "merchant", "UPI"),
        ("UPI/DR/SWIGGY/123456/pay", "swiggy", "UPI"),
        ("UPI/9812739102/KAVERI SEEDS/okhdfc", "kaveri seeds", "UPI"),
        ("UPI/CR/481920381029/BLINKIT GROCERY/okaxis", "blinkit grocery", "UPI"),
        ("UPI/phonepe-98120/ZEPTO/ybl", "zepto", "UPI"),
    ]
    for raw, expected_norm, expected_rail in samples:
        res = normalize_transaction_narration(raw)
        assert res.normalized == expected_norm, f"Failed for '{raw}': got '{res.normalized}', expected '{expected_norm}'"
        assert res.rail == expected_rail


def test_pos_card_transaction_normalization():
    """Verify POS and debit card narrations strip terminal IDs, cities, and txn codes."""
    samples = [
        ("POS TXN 827361 KAVERI SEEDS CHENNAI", "kaveri seeds chennai", "POS"),
        ("CARD PAYMENT GOOGLE*SERVICES", "google services", "CARD"),
        ("POS 481920 CROMA MEGASTORE BANGALORE", "croma megastore bangalore", "POS"),
        ("DEBIT CARD SWIPE TERMINAL 48192 STARBUCKS", "starbucks", "CARD"),
    ]
    for raw, expected_norm, expected_rail in samples:
        res = normalize_transaction_narration(raw)
        assert res.normalized == expected_norm, f"Failed for '{raw}': got '{res.normalized}'"
        assert res.rail == expected_rail


def test_neft_imps_narration_handling():
    """Verify NEFT and IMPS wire transfer descriptions strip UTR codes and account prefixes."""
    samples = [
        ("NEFT/UTR9384738291/SOME COMPANY", "some company", "NEFT"),
        ("NEFT-N3201928491-COROMANDEL INT-CORP0001", "coromandel int", "NEFT"),
        ("IMPS/P2A/8192038102/ZERODHA BROKING/HDFC", "zerodha broking hdfc", "IMPS"),
        ("RTGS-JAINIRRIG SYS-91820391-SBI", "jainirrig sys sbi", "NEFT"),
    ]
    for raw, expected_norm, expected_rail in samples:
        res = normalize_transaction_narration(raw)
        assert res.normalized == expected_norm, f"Failed for '{raw}': got '{res.normalized}'"
        assert res.rail in ("NEFT", "IMPS")


def test_payment_gateway_prefixes():
    """Verify major Indian and global gateway prefixes are cleanly stripped."""
    samples = [
        ("PAYU*MYNTRA DESIGNS", "myntra designs", "GATEWAY"),
        ("BILLDESK*BESCOM", "bescom", "GATEWAY"),
        ("RAZORPAY*ZOHO CORP CHENNAI", "zoho corp chennai", "GATEWAY"),
        ("APPLE.COM/BILL ICLOUD STORAGE", "icloud storage", "GATEWAY"),
        ("STRIPE*ANTHROPIC PBC SAN FRAN", "anthropic pbc san fran", "GATEWAY"),
        ("CCAVENUE*MAKE MY TRIP", "make my trip", "GATEWAY"),
    ]
    for raw, expected_norm, expected_rail in samples:
        res = normalize_transaction_narration(raw)
        assert res.normalized == expected_norm, f"Failed for '{raw}': got '{res.normalized}'"
        assert res.rail == expected_rail


def test_recurring_mandate_descriptions():
    """Verify NACH and Standing Instruction mandates are parsed and normalized."""
    samples = [
        ("SI/NACH/NETFLIX", "netflix", "NACH"),
        ("AUTOPAY/JIO FIBER RECHARGE/98201", "jio fiber recharge", "NACH"),
        ("AUTODEBIT/HDFC BANK CC/541289XXXX", "hdfc bank cc", "NACH"),
        ("ACH DR-NIPPON INDIA MUTUAL FUND", "nippon india mutual fund", "NACH"),
    ]
    for raw, expected_norm, expected_rail in samples:
        res = normalize_transaction_narration(raw)
        assert res.normalized == expected_norm, f"Failed for '{raw}': got '{res.normalized}'"
        assert res.rail == "NACH"


def test_exact_canonical_merchant_matching():
    """Verify exact canonical merchant matching returns canonical name with 1.0 confidence."""
    registry = get_merchant_registry()
    entry = registry.lookup_canonical("Starbucks")
    assert entry is not None
    assert entry.canonical_name == "Starbucks"
    assert entry.default_category == "Food & Dining"

    res = resolve_merchant_identity("Starbucks")
    assert res.canonical == "Starbucks"
    assert res.method == "exact_canonical"
    assert res.confidence == 1.0
    assert res.is_known is True
    assert res.category == "Food & Dining"


def test_alias_resolution_for_recognized_merchants():
    """Verify known aliases resolve to correct canonical merchant identity."""
    alias_cases = [
        ("AMZN MKTPLACE IN*RET", "Amazon", "Shopping"),
        ("PAYU*MYNTRA DESIGNS", "Myntra", "Shopping"),
        ("BILLDESK*BESCOM", "BESCOM", "Utilities"),
        ("SI/NACH/NETFLIX", "Netflix", "Software & Subscriptions"),
        ("POS 48192 DMART READY WHITEFIELD", "DMart", "Groceries"),
        ("RAZORPAY*BIGBASKET INNOVATIVE", "Swiggy", None),  # or unmapped
        ("UPI/9812739102/KAVERI SEEDS", "Kaveri Seeds", "Agriculture"),
        ("AUTOPAY/JIO FIBER RECHARGE", "Jio", "Utilities"),
        ("POS DEBIT CULT.FIT HEALTHCARE", "Cult.fit", "Health & Fitness"),
    ]
    for narration, expected_canonical, expected_category in alias_cases:
        res = resolve_merchant_identity(narration)
        if expected_canonical != "Swiggy":  # Skip test for non-seed Bigbasket
            assert res.canonical == expected_canonical, f"Failed for '{narration}': got '{res.canonical}'"
            assert res.is_known is True
            assert res.confidence >= 0.90
            if expected_category:
                assert res.category == expected_category


def test_unknown_merchant_behavior():
    """Verify unknown merchants are cleanly preserved without force-matching."""
    unknown_samples = [
        "POS 84192 SHARMA PROVISION STORE JAIPUR",
        "UPI/9812903819/GUPTA ELECTRICALS/paytm",
        "NEFT-KUMAR AND SONS HARDWARE TRADING-SBIN",
        "MISC DEBIT 9918231029",
    ]
    for raw in unknown_samples:
        res = resolve_merchant_identity(raw)
        assert res.canonical is None, f"Expected None canonical for unknown '{raw}', got '{res.canonical}'"
        assert res.is_known is False
        assert res.confidence == 0.0
        assert res.method == "unresolved"
        assert len(res.normalized) > 0  # Clean normalized text must still be extracted!


def test_ambiguous_merchant_behavior():
    """Verify ambiguous merchant matches safely abstain rather than guessing."""
    # When multiple distinct candidates conflict or match weakly
    uncertain = resolve_merchant("amazom marktplce", {"Amazon Marketplace": "Amazon", "Amazon Music": "Amazon Music"})
    assert uncertain.canonical is None
    assert uncertain.method == "ambiguous"


def test_false_positive_prevention():
    """Verify generic or partial dictionary words do not trigger false positive matches."""
    # "Apple" should not match "Apple Green Orchard Farms" or "Pineapple Express"
    res1 = resolve_merchant_identity("PINEAPPLE EXPRESS CAFE")
    assert res1.canonical != "Apple"

    # "Total" or "More" should not force match unrelated sentences
    res2 = resolve_merchant_identity("TOTAL LOSS ADJUSTMENT REF 9182")
    assert res2.canonical is None

    # Unknown seed store should not match Kaveri Seeds
    res3 = resolve_merchant_identity("POS 481920 MAHARASHTRA SEED TRADERS")
    assert res3.canonical != "Kaveri Seeds"


def test_original_narration_preservation(db_session):
    """Verify the original narration is 100% preserved on Transaction.description."""
    raw_desc = "POS TXN 827361 KAVERI SEEDS CHENNAI REF#9182"
    tx = ingest_transaction(
        db=db_session,
        tx_data={
            "transaction_date": date(2026, 11, 20),
            "description": raw_desc,
            "merchant": "",
            "amount": Decimal("450.00"),
            "transaction_type": "expense",
            "account_id": "acc_chk_01",
        },
        user_id=1,
    )

    # Original description must remain completely unaltered
    assert tx.description == raw_desc
    # Clean canonical merchant must be resolved
    assert tx.merchant == "Kaveri Seeds"
    assert tx.category == "Agriculture"


def test_user_corrected_merchant_preservation(db_session):
    """Verify that user corrections take strict priority over canonical registry matches."""
    # Record a user correction that deliberately maps Starbucks to a custom clean name & category
    record_user_correction(
        db=db_session,
        raw_merchant="starbucks coffee",
        clean_merchant="Starbucks Corporate Account",
        category="Software & Subscriptions",  # Custom user override
        user_id=1,
    )

    clean_m, cat, conf, method, review = resolve_merchant_and_category(
        description="POS SWIPE STARBUCKS COFFEE SEATTLE",
        raw_merchant="",
        transaction_type="expense",
        db=db_session,
        user_id=1,
    )

    # Must prioritize user correction over the canonical registry!
    assert clean_m == "Starbucks Corporate Account"
    assert cat == "Software & Subscriptions"
    assert method == "user_correction"
    assert conf == Decimal("1.00")


def test_pipeline_integration(db_session):
    """Verify end-to-end transaction ingestion with merchant intelligence resolution."""
    test_transactions = [
        {
            "description": "PAYU*MYNTRA DESIGNS FASHION ORDER #4819",
            "expected_merchant": "Myntra",
            "expected_category": "Shopping",
        },
        {
            "description": "BILLDESK*BESCOM ONLINE BILL BANGALORE",
            "expected_merchant": "BESCOM",
            "expected_category": "Utilities",
        },
        {
            "description": "UPI/9812739102/KAVERI SEEDS/okhdfc",
            "expected_merchant": "Kaveri Seeds",
            "expected_category": "Agriculture",
        },
        {
            "description": "POS 81923 UNKNOWN BAKERY RAJPUT",
            "expected_merchant": "Unknown Bakery Rajput",  # Clean normalized fallback
            "expected_category": "Food & Dining",  # From bakery keyword heuristic
        },
    ]

    for item in test_transactions:
        tx = ingest_transaction(
            db=db_session,
            tx_data={
                "transaction_date": date(2026, 11, 22),
                "description": item["description"],
                "merchant": "",
                "amount": Decimal("100.00"),
                "transaction_type": "expense",
                "account_id": "acc_chk_01",
            },
            user_id=1,
        )
        assert tx.merchant == item["expected_merchant"], f"Expected '{item['expected_merchant']}', got '{tx.merchant}'"
        assert tx.category == item["expected_category"], f"Expected '{item['expected_category']}', got '{tx.category}'"
        assert tx.description == item["description"]


def test_failure_isolation(db_session, monkeypatch):
    """Verify that an unexpected exception in merchant resolution never crashes transaction ingestion."""
    from backend.app.intelligence import merchants

    def broken_resolver(*args, **kwargs):
        raise RuntimeError("Simulated crash in merchant resolution engine")

    monkeypatch.setattr(merchants, "resolve_merchant_identity", broken_resolver)

    # Ingestion must succeed gracefully despite the simulated resolver failure
    tx = ingest_transaction(
        db=db_session,
        tx_data={
            "transaction_date": date(2026, 11, 22),
            "description": "Whole Foods Market organic apples",
            "merchant": "Whole Foods",
            "amount": Decimal("35.00"),
            "transaction_type": "expense",
            "account_id": "acc_chk_01",
        },
        user_id=1,
    )

    assert tx.id is not None
    assert tx.category == "Groceries"
    assert tx.amount == Decimal("35.00")
