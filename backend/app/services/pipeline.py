import re
import hashlib
from datetime import date
from decimal import Decimal
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session
from ..models import Transaction, Account, UserCorrection
from ..intelligence.merchants import normalize_merchant, resolve_merchant
from .services_common import money

CANONICAL_MERCHANT_CATEGORIES = {
    "whole foods market": ("Groceries", Decimal("0.95")),
    "trader joe's": ("Groceries", Decimal("0.95")),
    "safeway": ("Groceries", Decimal("0.95")),
    "supermarket": ("Groceries", Decimal("0.90")),
    "blue bottle coffee": ("Food & Dining", Decimal("0.95")),
    "starbucks": ("Food & Dining", Decimal("0.95")),
    "swiggy": ("Food & Dining", Decimal("0.95")),
    "zomato": ("Food & Dining", Decimal("0.95")),
    "door dash": ("Food & Dining", Decimal("0.95")),
    "uber eats": ("Food & Dining", Decimal("0.95")),
    "sweetgreen": ("Food & Dining", Decimal("0.95")),
    "equinox": ("Health & Fitness", Decimal("0.95")),
    "apple services": ("Subscription", Decimal("0.95")),
    "apple": ("Technology", Decimal("0.90")),
    "spotify": ("Subscription", Decimal("0.95")),
    "netflix": ("Subscription", Decimal("0.95")),
    "google storage": ("Subscription", Decimal("0.95")),
    "aws": ("Cloud Infrastructure", Decimal("0.95")),
    "amazon web services": ("Cloud Infrastructure", Decimal("0.95")),
    "amazon": ("Shopping", Decimal("0.90")),
    "uber": ("Transport", Decimal("0.95")),
    "lyft": ("Transport", Decimal("0.95")),
    "city transit": ("Transport", Decimal("0.95")),
    "mta": ("Transport", Decimal("0.95")),
    "chevron": ("Transport", Decimal("0.90")),
    "iocl": ("Transport", Decimal("0.95")),
    "indian oil": ("Transport", Decimal("0.95")),
    "hpcl": ("Transport", Decimal("0.95")),
    "bpcl": ("Transport", Decimal("0.95")),
    "youtube premium": ("Subscription", Decimal("0.95")),
    "tnpdcl": ("Utilities", Decimal("0.95")),
    "tneb": ("Utilities", Decimal("0.95")),
    "airtel": ("Utilities", Decimal("0.90")),
    "jiofiber": ("Utilities", Decimal("0.90")),
    "salary": ("Income", Decimal("1.00")),
    "payroll": ("Income", Decimal("1.00")),
    "consulting fee": ("Income", Decimal("0.95")),
    "dividend": ("Income", Decimal("0.95")),
    "interest paid": ("Income", Decimal("0.95")),
}

TRANSFER_KEYWORDS = {"transfer", "xfer", "internal transfer", "wire transfer", "ach transfer", "card payment"}
REFUND_KEYWORDS = {"refund", "reversal", "returned", "chargeback", "credit adjustment"}

def compute_dedupe_key(
    d: date,
    desc: str,
    merchant: str,
    amount: Decimal,
    typ: str,
    user_id: int | None = None,
    reference_id: str | None = None,
) -> str:
    user_str = str(user_id) if user_id is not None else "0"
    parts = [
        user_str,
        d.isoformat(),
        re.sub(r"\s+", " ", desc.casefold()).strip(),
        merchant.casefold().strip(),
        str(money(amount)),
        typ,
    ]
    if reference_id and reference_id.strip():
        parts.append(reference_id.strip().casefold())
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode()).hexdigest()

def resolve_merchant_and_category(
    description: str,
    raw_merchant: str,
    transaction_type: str,
    db: Session,
    user_id: int | None = None,
) -> tuple[str, str, Decimal, str, bool]:
    """
    Multi-tier resolution:
    1. User corrections (highest priority)
    2. Income short-circuit
    3. Merchant Intelligence Layer (exact, alias, and safe normalized matching)
    4. Canonical merchant rules
    5. Keyword heuristics fallback
    6. Uncategorized with review required
    """
    clean_norm = normalize_merchant(raw_merchant or description)
    
    # 1. User corrections lookup (highest priority)
    if user_id and db is not None:
        try:
            correction = db.scalar(
                select(UserCorrection)
                .where(
                    UserCorrection.user_id == user_id,
                    UserCorrection.raw_merchant == clean_norm
                )
            )
            if not correction:
                user_corrs = db.scalars(
                    select(UserCorrection).where(UserCorrection.user_id == user_id)
                ).all()
                for c in user_corrs:
                    if c.raw_merchant and (c.raw_merchant in clean_norm or c.raw_merchant == (raw_merchant or "").strip().casefold()):
                        correction = c
                        break
            if correction:
                return (correction.clean_merchant, correction.category, Decimal("1.00"), "user_correction", False)
        except Exception:
            pass

    # 2. Income short-circuit (do NOT short-circuit refunds so they resolve to original expense category)
    is_refund_hint = any(k in description.casefold() for k in REFUND_KEYWORDS)
    if transaction_type == "income" and not is_refund_hint:
        clean_m = raw_merchant.strip() if raw_merchant else (description.strip() or "Income")
        return (clean_m, "Income", Decimal("1.00"), "income_rule", False)

    # Merchant Intelligence Resolution (non-blocking)
    resolved = None
    try:
        from ..intelligence.merchants import resolve_merchant_identity
        resolved = resolve_merchant_identity(description=description, raw_merchant=raw_merchant)
    except Exception:
        resolved = None

    # 3. Canonical matching (Tier 2 rules)
    norm_desc = description.casefold().strip()
    for m_key, (cat, conf) in CANONICAL_MERCHANT_CATEGORIES.items():
        if m_key in clean_norm or m_key in norm_desc:
            clean_m = resolved.canonical if (resolved and resolved.is_known and resolved.canonical) else (raw_merchant.strip() if raw_merchant else m_key.title())
            return (clean_m, cat, conf, "canonical_rule", conf < Decimal("0.70"))

    # 4. Merchant Registry category fallback (for new verified merchants like BESCOM, Myntra, Kaveri Seeds)
    if resolved and resolved.is_known and resolved.canonical and resolved.category:
        clean_m = resolved.canonical
        cat = resolved.category
        conf = Decimal(str(round(resolved.confidence, 2)))
        return (clean_m, cat, conf, f"merchant_registry_{resolved.method}", conf < Decimal("0.70"))

    # 5. Keyword heuristics (including Indian banking narration patterns)
    clean_fallback = raw_merchant.strip() if raw_merchant else (resolved.normalized.title() if (resolved and resolved.normalized) else "")
    if any(k in norm_desc for k in ("grocery", "market", "food store", "supermarket", "kirana", "provision", "dairy", "vegetables", "fruits", "nilgiris")):
        return (clean_fallback or "Grocery Store", "Groceries", Decimal("0.85"), "heuristic", False)
    if any(k in norm_desc for k in ("cafe", "coffee", "bistro", "restaurant", "burger", "pizza", "dining", "bakery", "sweets", "bhavan", "darshini", "mess", "tiffin", "hotel")):
        return (clean_fallback or "Dining", "Food & Dining", Decimal("0.85"), "heuristic", False)
    if any(k in norm_desc for k in ("uber", "lyft", "taxi", "metro", "subway", "transit", "gas", "fuel", "petrol", "diesel", "pump", "fastag", "toll", "ola", "rapido")):
        return (clean_fallback or "Transit", "Transport", Decimal("0.85"), "heuristic", False)
    if any(k in norm_desc for k in ("electricity", "eb bill", "water bill", "broadband", "fibernet", "recharge", "postpaid", "prepaid", "dth", "gas bill")):
        return (clean_fallback or "Utility Provider", "Utilities", Decimal("0.85"), "heuristic", False)
    if any(k in norm_desc for k in ("pharmacy", "medicals", "chemist", "hospital", "clinic", "diagnostic", "apollo", "medplus", "lab test")):
        return (clean_fallback or "Healthcare Provider", "Healthcare", Decimal("0.85"), "heuristic", False)
    if any(k in norm_desc for k in ("fertilizer", "fertiliser", "seeds", "pesticide", "agri", "kisan", "tractors", "drip irrigation")):
        return (clean_fallback or "Agri Supplier", "Agriculture", Decimal("0.85"), "heuristic", False)
    if any(k in norm_desc for k in ("sub", "subscription", "recurring", "monthly fee", "membership", "ott", "streaming")):
        return (clean_fallback or "Subscription Service", "Subscription", Decimal("0.80"), "heuristic", False)
    if any(k in norm_desc for k in ("flight", "airline", "hotel", "airbnb", "booking", "irctc", "railway", "train ticket", "bus ticket")):
        return (clean_fallback or "Travel Provider", "Travel", Decimal("0.85"), "heuristic", False)

    # 6. Fallback / Review required
    if resolved and resolved.normalized:
        clean_m = resolved.normalized.title()
    else:
        clean_m = raw_merchant.strip() if raw_merchant else (description.strip()[:100] or "Merchant")
    return (clean_m, "Uncategorized", Decimal("0.50"), "fallback", True)


def map_method_to_classification_source(method: str | None) -> str:
    """Map internal resolver method string to canonical classification_source provenance."""
    if not method:
        return "deterministic_rule"
    m = method.casefold()
    if m == "user_correction":
        return "user_correction"
    if m.startswith("merchant_registry") or m == "canonical_rule":
        return "verified_merchant"
    if m.startswith("gemini") or m.startswith("hybrid_ai") or m == "ai_suggestion":
        return "gemini_suggestion"
    if m.startswith("ml"):
        return "ml_suggestion"
    if m in {"fallback", "manual_review", "needs_review"}:
        return "manual_review"
    return "deterministic_rule"


def derive_subcategory(category: str, description: str = "", merchant: str = "") -> str | None:
    """Deterministically derive a clean subcategory from category + narration without overriding category."""
    cat = (category or "").strip()
    text_l = f"{description} {merchant}".casefold()
    if cat == "Food & Dining":
        if any(k in text_l for k in ("swiggy", "zomato", "uber eats", "door dash", "delivery")):
            return "Food Delivery"
        if any(k in text_l for k in ("coffee", "cafe", "starbucks", "bakery", "tea")):
            return "Coffee & Cafe"
        return "Dining Out"
    if cat == "Groceries":
        if any(k in text_l for k in ("blinkit", "zepto", "instamart", "bbnow", "bigbasket")):
            return "Quick Commerce"
        return "Supermarket & Kirana"
    if cat == "Transport":
        if any(k in text_l for k in ("petrol", "diesel", "fuel", "iocl", "bpcl", "hpcl", "indian oil", "pump")):
            return "Fuel"
        if any(k in text_l for k in ("fastag", "toll", "nhai")):
            return "Toll & Highway"
        if any(k in text_l for k in ("uber", "ola", "rapido", "lyft", "cab", "auto", "taxi")):
            return "Ride Hailing"
        return "Transit & Commute"
    if cat == "Utilities":
        if any(k in text_l for k in ("tneb", "tnpdcl", "bescom", "msedcl", "electricity", "eb bill", "power")):
            return "Electricity"
        if any(k in text_l for k in ("airtel", "jio", "act ", "fibernet", "broadband", "recharge", "mobile")):
            return "Telecom & Broadband"
        return "Civic & Utility Bills"
    if cat == "Healthcare":
        if any(k in text_l for k in ("pharmacy", "medplus", "1mg", "pharmeasy", "chemist", "apollo pharmacy")):
            return "Pharmacy"
        return "Medical & Clinic"
    if cat == "Subscription":
        if any(k in text_l for k in ("netflix", "spotify", "hotstar", "youtube", "prime")):
            return "Streaming & Media"
        return "Software & Cloud"
    if cat == "Travel":
        if any(k in text_l for k in ("irctc", "rail", "train")):
            return "Rail Travel"
        if any(k in text_l for k in ("flight", "airline", "indigo", "air india", "makemytrip")):
            return "Flights & Booking"
        return "Lodging & Travel"
    if cat == "Agriculture":
        if any(k in text_l for k in ("fertilizer", "fertiliser", "coromandel", "gromor")):
            return "Fertilizers & Crop Inputs"
        if any(k in text_l for k in ("seed", "kaveri")):
            return "Seeds & Nursery"
        return "Agri Supplies"
    if cat == "Shopping":
        if any(k in text_l for k in ("croma", "electronics", "apple")):
            return "Electronics & Retail"
        if any(k in text_l for k in ("myntra", "nykaa", "ajio", "fashion")):
            return "Apparel & Personal Care"
        return "Online & General Retail"
    if cat == "Income":
        if any(k in text_l for k in ("salary", "payroll")):
            return "Salary"
        if any(k in text_l for k in ("dividend", "interest")):
            return "Investment & Interest"
        return "Other Income"
    if cat in {"Transfer", "Financial Services"}:
        return "Transfers & Payments"
    return None

def detect_transfers_and_refunds(
    description: str,
    amount: Decimal,
    transaction_type: str,
) -> tuple[bool, bool]:
    """Detect if transaction is an internal transfer or a refund."""
    d_lower = description.casefold()
    is_transfer = any(k in d_lower for k in TRANSFER_KEYWORDS)
    is_refund = (amount < 0 and transaction_type == "expense") or any(k in d_lower for k in REFUND_KEYWORDS)
    return is_transfer, is_refund

def _compute_signed_delta(amount: Decimal, transaction_type: str) -> Decimal:
    """Return signed balance effect (+amount for income/credit, -amount for expense/debit)."""
    amt = money(abs(amount))
    return amt if transaction_type == "income" else -amt


def _is_postgresql(db: Session) -> bool:
    """Detect whether the active SQLAlchemy session is bound to PostgreSQL."""
    try:
        bind = db.get_bind()
        return bind is not None and bind.dialect.name == "postgresql"
    except Exception:
        return False


def _acquire_sqlite_write_lock(db: Session) -> None:
    """
    On SQLite, upgrade to an immediate write transaction BEFORE reading balances or
    refund sums so concurrent threads serialize cleanly instead of hitting TOCTOU races.
    """
    try:
        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "sqlite" and not db.in_transaction():
            db.execute(text("BEGIN IMMEDIATE"))
    except Exception:
        pass


def _lock_accounts_deterministically(db: Session, account_ids: list[str | None]) -> dict[str, Account]:
    """
    Fetch (and on PostgreSQL, row-lock with SELECT ... FOR UPDATE) accounts in
    deterministic sorted ID order to prevent deadlocks during concurrent transfers/updates.
    On SQLite, relies on database-level write serialization + connection busy timeout.
    """
    unique_ids = sorted({aid for aid in account_ids if aid})
    if not unique_ids:
        return {}

    q = select(Account).where(Account.id.in_(unique_ids)).order_by(Account.id.asc())
    if _is_postgresql(db):
        q = q.with_for_update()

    rows = db.scalars(q).all()
    return {acc.id: acc for acc in rows}


def _validate_and_lock_refund_target(
    db: Session,
    refund_of_transaction_id: int | None,
    refund_amount: Decimal,
    is_refund: bool,
    user_id: int | None,
    current_tx_id: int | None = None,
) -> Transaction | None:
    """
    Validate explicit refund linkage and remaining refundable amount using Decimal arithmetic.
    On PostgreSQL, locks the original purchase row with FOR UPDATE to serialize concurrent refunds.
    """
    if refund_of_transaction_id is None:
        return None
    if not is_refund:
        raise ValueError("refund_of_transaction_id can only be set on refund transactions")
    if current_tx_id is not None and refund_of_transaction_id == current_tx_id:
        raise ValueError("A transaction cannot refund itself")

    q = select(Transaction).where(Transaction.id == refund_of_transaction_id)
    if _is_postgresql(db):
        q = q.with_for_update()
    original = db.scalar(q)

    if not original:
        raise ValueError("Original transaction for refund not found")
    if user_id is not None and original.user_id != user_id:
        raise PermissionError("Access denied to original transaction")
    if original.is_refund:
        raise ValueError("A refund cannot reference another refund")
    if original.is_transfer:
        raise ValueError("Internal transfers are not eligible for refund linking")
    if original.transaction_type != "expense":
        raise ValueError("Only expense transactions are eligible for refund")

    linked_q = select(Transaction).where(
        Transaction.refund_of_transaction_id == original.id,
        Transaction.is_refund == True,
    )
    if current_tx_id is not None:
        linked_q = linked_q.where(Transaction.id != current_tx_id)

    already_refunded = sum((money(r.amount) for r in db.scalars(linked_q).all()), Decimal("0.00"))
    remaining_refundable = money(original.amount) - already_refunded
    req_amt = money(abs(refund_amount))

    if req_amt > remaining_refundable:
        raise ValueError(
            f"Refund amount {req_amt} exceeds remaining refundable amount {remaining_refundable}"
        )
    return original


def _validate_original_purchase_edit(
    db: Session,
    tx: Transaction,
    new_amount: Decimal,
    new_type: str,
    new_is_refund: bool,
    new_is_transfer: bool,
) -> None:
    """Ensure editing an original purchase does not invalidate its existing linked refunds."""
    linked_q = select(Transaction).where(
        Transaction.refund_of_transaction_id == tx.id,
        Transaction.is_refund == True,
    )
    linked = db.scalars(linked_q).all()
    if not linked:
        return
    if new_type != "expense" or new_is_refund or new_is_transfer:
        raise ValueError("Cannot change type/status of a transaction that has linked refunds")
    total_refunded = sum((money(r.amount) for r in linked), Decimal("0.00"))
    if money(abs(new_amount)) < total_refunded:
        raise ValueError(
            f"Purchase amount {money(abs(new_amount))} cannot be less than linked refunds {total_refunded}"
        )


def _apply_account_balance_effect(
    db: Session,
    account_id: str | None,
    transfer_account_id: str | None,
    amount: Decimal,
    transaction_type: str,
    is_transfer: bool,
    user_id: int | None,
    multiplier: int = 1,
) -> str | None:
    """
    Atomically apply (multiplier=1) or reverse (multiplier=-1) balance effect(s)
    on source account and, for internal transfers, destination transfer_account_id.
    Locks accounts in deterministic ID order and verifies ownership of every affected account.
    """
    delta = _compute_signed_delta(amount, transaction_type) * Decimal(multiplier)
    acc_name: str | None = None

    dest_id = transfer_account_id if (is_transfer and transfer_account_id and transfer_account_id != account_id) else None
    locked = _lock_accounts_deterministically(db, [account_id, dest_id])

    if account_id:
        acc = locked.get(account_id)
        if not acc:
            raise ValueError(f"Account '{account_id}' not found")
        if user_id is not None and acc.user_id != user_id:
            raise PermissionError("Access denied to target account")
        acc_name = acc.name
        acc.balance = money(acc.balance + delta)

    if dest_id:
        dest_acc = locked.get(dest_id)
        if not dest_acc:
            raise ValueError(f"Destination transfer account '{dest_id}' not found")
        if user_id is not None and dest_acc.user_id != user_id:
            raise PermissionError("Access denied to destination transfer account")
        dest_acc.balance = money(dest_acc.balance - delta)

    return acc_name


class DuplicateTransactionError(ValueError):
    """Raised when an idempotent transaction already exists and caller requests strict rejection."""


def ingest_transaction(
    db: Session,
    tx_data: dict,
    user_id: int | None = None,
    commit: bool = True,
    raise_on_duplicate: bool = False,
) -> Transaction:
    """
    Ingest transaction through normalization, deduplication, categorization,
    transfer/refund detection, and atomic account balance update.
    """
    if commit:
        _acquire_sqlite_write_lock(db)

    t_date = tx_data["transaction_date"]
    desc = tx_data["description"].strip()
    raw_m = tx_data.get("merchant", "").strip()
    amt = money(abs(Decimal(str(tx_data["amount"]))))
    if amt <= 0:
        raise ValueError("Transaction amount must be greater than zero")
    t_type = tx_data.get("transaction_type", "expense")
    acc_id = tx_data.get("account_id")
    transfer_acc_id = tx_data.get("transfer_account_id")
    refund_of_id = tx_data.get("refund_of_transaction_id")

    clean_m, cat, conf, method, review_req = resolve_merchant_and_category(
        description=desc,
        raw_merchant=raw_m,
        transaction_type=t_type,
        db=db,
        user_id=user_id,
    )

    # Override category if explicitly provided and not Uncategorized
    explicit_cat = False
    if tx_data.get("category") and tx_data["category"] != "Uncategorized":
        cat = tx_data["category"]
        conf = Decimal("1.00")
        review_req = False
        explicit_cat = True

    det_transfer, det_refund = detect_transfers_and_refunds(desc, amt, t_type)
    is_transfer = bool(tx_data.get("is_transfer", False)) or det_transfer
    is_refund = bool(tx_data.get("is_refund", False)) or det_refund

    if is_transfer:
        classification_status = "TRANSFER"
        if not explicit_cat:
            cat = "Transfer"
            conf = Decimal("1.00")
            review_req = False
    elif is_refund:
        classification_status = "REFUND"
    elif t_type == "income":
        classification_status = "INCOME"
    elif review_req and cat == "Uncategorized":
        classification_status = "NEEDS_REVIEW"
    else:
        classification_status = "EXPENSE"

    if tx_data.get("classification_status"):
        classification_status = str(tx_data["classification_status"]).upper()

    cls_source = tx_data.get("classification_source") or (
        "user_correction" if explicit_cat else map_method_to_classification_source(method)
    )
    subcat = tx_data.get("subcategory") or derive_subcategory(cat, desc, clean_m)
    currency = (tx_data.get("currency") or "USD").strip().upper()[:10]
    reference_id = tx_data.get("reference_id")
    is_business = bool(tx_data.get("is_business", False))
    ai_suggestion_status = tx_data.get("ai_suggestion_status")

    key = compute_dedupe_key(
        t_date,
        desc,
        clean_m,
        amt,
        t_type,
        user_id=user_id,
        reference_id=reference_id,
    )
    existing = db.scalar(select(Transaction).where(Transaction.dedupe_key == key))
    if existing:
        if raise_on_duplicate:
            raise DuplicateTransactionError("An equivalent transaction already exists")
        return existing

    try:
        _validate_and_lock_refund_target(
            db=db,
            refund_of_transaction_id=refund_of_id,
            refund_amount=amt,
            is_refund=is_refund,
            user_id=user_id,
        )

        acc_name = _apply_account_balance_effect(
            db=db,
            account_id=acc_id,
            transfer_account_id=transfer_acc_id,
            amount=amt,
            transaction_type=t_type,
            is_transfer=is_transfer,
            user_id=user_id,
            multiplier=1,
        ) or tx_data.get("account_name")

        tx = Transaction(
            user_id=user_id,
            account_id=acc_id,
            account_name=acc_name,
            transaction_date=t_date,
            description=desc[:500],
            merchant=clean_m[:200],
            amount=amt,
            currency=currency,
            transaction_type=t_type,
            classification_status=classification_status,
            category=cat[:100],
            subcategory=subcat[:100] if subcat else None,
            classification_source=cls_source[:40] if cls_source else None,
            is_business=is_business,
            ai_suggestion_status=ai_suggestion_status,
            payment_method=tx_data.get("payment_method"),
            reference_id=reference_id,
            notes=tx_data.get("notes"),
            is_recurring=tx_data.get("is_recurring", False),
            is_transfer=is_transfer,
            is_refund=is_refund,
            transfer_account_id=transfer_acc_id,
            refund_of_transaction_id=refund_of_id,
            status="completed",
            confidence=conf,
            review_required=review_req,
            import_batch_id=tx_data.get("import_batch_id"),
            dedupe_key=key,
        )
        db.add(tx)
        if commit:
            db.commit()
            db.refresh(tx)
        else:
            db.flush()
    except Exception:
        if commit:
            db.rollback()
        raise

    # Shadow mode prediction (strictly non-blocking & observational)
    try:
        from .shadow_classifier import record_shadow_prediction
        record_shadow_prediction(
            db=db if commit else None,
            description=desc,
            authoritative_category=cat,
            transaction_id=tx.id,
            user_id=user_id,
            transaction_type=t_type,
            amount=float(amt) if amt is not None else None,
        )
    except Exception:
        pass

    return tx


def reconcile_transaction_update(
    db: Session,
    tx: Transaction,
    new_data: dict,
    user_id: int | None = None,
) -> Transaction:
    """
    Atomically update an existing transaction and reconcile old vs new account balances.
    Reverses previous balance effect before applying new effect; rolls back on any error.
    """
    _acquire_sqlite_write_lock(db)
    try:
        _apply_account_balance_effect(
            db=db,
            account_id=tx.account_id,
            transfer_account_id=tx.transfer_account_id,
            amount=tx.amount,
            transaction_type=tx.transaction_type,
            is_transfer=tx.is_transfer,
            user_id=user_id,
            multiplier=-1,
        )

        for k, v in new_data.items():
            setattr(tx, k, v)
        tx.amount = money(abs(Decimal(str(tx.amount))))
        if tx.amount <= 0:
            raise ValueError("Transaction amount must be greater than zero")

        _validate_and_lock_refund_target(
            db=db,
            refund_of_transaction_id=tx.refund_of_transaction_id,
            refund_amount=tx.amount,
            is_refund=tx.is_refund,
            user_id=user_id,
            current_tx_id=tx.id,
        )
        _validate_original_purchase_edit(
            db=db,
            tx=tx,
            new_amount=tx.amount,
            new_type=tx.transaction_type,
            new_is_refund=tx.is_refund,
            new_is_transfer=tx.is_transfer,
        )

        tx.dedupe_key = compute_dedupe_key(
            tx.transaction_date,
            tx.description,
            tx.merchant,
            tx.amount,
            tx.transaction_type,
            user_id=tx.user_id,
        )

        acc_name = _apply_account_balance_effect(
            db=db,
            account_id=tx.account_id,
            transfer_account_id=tx.transfer_account_id,
            amount=tx.amount,
            transaction_type=tx.transaction_type,
            is_transfer=tx.is_transfer,
            user_id=user_id,
            multiplier=1,
        )
        if acc_name:
            tx.account_name = acc_name

        db.commit()
        db.refresh(tx)
        return tx
    except Exception:
        db.rollback()
        raise


def reconcile_transaction_delete(
    db: Session,
    tx: Transaction,
    user_id: int | None = None,
) -> None:
    """Atomically reverse transaction's balance effect(s) and delete the transaction."""
    try:
        _apply_account_balance_effect(
            db=db,
            account_id=tx.account_id,
            transfer_account_id=tx.transfer_account_id,
            amount=tx.amount,
            transaction_type=tx.transaction_type,
            is_transfer=tx.is_transfer,
            user_id=user_id,
            multiplier=-1,
        )
        db.delete(tx)
        db.commit()
    except Exception:
        db.rollback()
        raise

def record_user_correction(
    db: Session,
    raw_merchant: str,
    clean_merchant: str,
    category: str,
    transaction_type: str = "expense",
    user_id: int | None = None,
    apply_to_historical: bool = False,
) -> UserCorrection:
    """Record user categorization correction and optionally update historical transactions."""
    norm_raw = normalize_merchant(raw_merchant)
    
    correction = db.scalar(
        select(UserCorrection).where(
            UserCorrection.user_id == user_id,
            UserCorrection.raw_merchant == norm_raw
        )
    )
    if correction:
        correction.clean_merchant = clean_merchant
        correction.category = category
        correction.transaction_type = transaction_type
        correction.count += 1
    else:
        correction = UserCorrection(
            user_id=user_id,
            raw_merchant=norm_raw,
            clean_merchant=clean_merchant,
            category=category,
            transaction_type=transaction_type,
            count=1,
        )
        db.add(correction)
    
    if apply_to_historical and user_id is not None:
        db.execute(
            update(Transaction)
            .where(
                Transaction.user_id == user_id,
                Transaction.merchant.ilike(f"%{clean_merchant}%") | Transaction.description.ilike(f"%{norm_raw}%")
            )
            .values(category=category, review_required=False, confidence=Decimal("1.00"))
        )
    
    db.commit()
    db.refresh(correction)
    return correction
