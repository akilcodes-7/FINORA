from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..models import Transaction


def _apply_common_filters(
    stmt,
    user_id: int,
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    stmt = stmt.where(Transaction.user_id == user_id)
    if currency:
        stmt = stmt.where(Transaction.currency == currency.strip().upper())
    if start_date:
        stmt = stmt.where(Transaction.transaction_date >= start_date)
    if end_date:
        stmt = stmt.where(Transaction.transaction_date <= end_date)
    return stmt


def _to_float(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, Decimal):
        return float(round(val, 2))
    return float(round(Decimal(str(val)), 2))


def get_transactions_summary(
    db: Session,
    user_id: int,
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """
    SQL-aggregated transaction intelligence summary.
    - Never loads full transaction rows into memory.
    - Separates figures strictly by currency.
    - Excludes TRANSFER and NEEDS_REVIEW from spend/income totals.
    - Offsets gross expense by linked/detected REFUND totals (clamped >= 0).
    """
    status_col = func.upper(func.coalesce(Transaction.classification_status, "EXPENSE"))
    is_transfer_expr = (Transaction.is_transfer == True) | (status_col == "TRANSFER")
    is_refund_expr = (Transaction.is_refund == True) | (status_col == "REFUND")
    is_needs_review_expr = status_col == "NEEDS_REVIEW"
    is_income_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "INCOME") | (Transaction.transaction_type == "income")
    )
    is_expense_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "EXPENSE") & (Transaction.transaction_type == "expense")
    )

    agg_stmt = _apply_common_filters(
        select(
            Transaction.currency.label("currency"),
            func.count(Transaction.id).label("total_count"),
            func.sum(case((is_income_expr, 1), else_=0)).label("income_count"),
            func.sum(case((is_expense_expr, 1), else_=0)).label("expense_count"),
            func.sum(case((is_transfer_expr, 1), else_=0)).label("transfer_count"),
            func.sum(case((is_refund_expr, 1), else_=0)).label("refund_count"),
            func.sum(case((is_needs_review_expr, 1), else_=0)).label("needs_review_count"),
            func.sum(case((Transaction.category == "Uncategorized", 1), else_=0)).label("uncategorized_count"),
            func.sum(case((Transaction.review_required == True, 1), else_=0)).label("review_required_count"),
            func.sum(case((Transaction.ai_suggestion_status == "pending", 1), else_=0)).label("ai_pending_count"),
            func.coalesce(func.sum(case((is_income_expr, Transaction.amount), else_=0)), 0).label("income_total"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense_total"),
            func.coalesce(func.sum(case((is_transfer_expr, Transaction.amount), else_=0)), 0).label("transfer_total"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund_total"),
            func.coalesce(func.sum(case((is_needs_review_expr, Transaction.amount), else_=0)), 0).label("needs_review_total"),
        ).group_by(Transaction.currency),
        user_id=user_id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
    )
    rows = db.execute(agg_stmt).mappings().all()

    by_currency: dict[str, dict[str, Any]] = {}
    counts_by_status = {"INCOME": 0, "EXPENSE": 0, "TRANSFER": 0, "REFUND": 0, "NEEDS_REVIEW": 0}
    total_count = 0
    uncategorized_count = 0
    review_required_count = 0
    ai_pending_count = 0

    for r in rows:
        ccy = r["currency"] or "USD"
        gross_exp = Decimal(str(r["gross_expense_total"] or 0))
        refund_tot = Decimal(str(r["refund_total"] or 0))
        net_exp = max(Decimal("0.00"), gross_exp - refund_tot)
        inc_tot = Decimal(str(r["income_total"] or 0))

        c_inc = int(r["income_count"] or 0)
        c_exp = int(r["expense_count"] or 0)
        c_trf = int(r["transfer_count"] or 0)
        c_ref = int(r["refund_count"] or 0)
        c_rev = int(r["needs_review_count"] or 0)
        c_tot = int(r["total_count"] or 0)

        counts_by_status["INCOME"] += c_inc
        counts_by_status["EXPENSE"] += c_exp
        counts_by_status["TRANSFER"] += c_trf
        counts_by_status["REFUND"] += c_ref
        counts_by_status["NEEDS_REVIEW"] += c_rev
        total_count += c_tot
        uncategorized_count += int(r["uncategorized_count"] or 0)
        review_required_count += int(r["review_required_count"] or 0)
        ai_pending_count += int(r["ai_pending_count"] or 0)

        by_currency[ccy] = {
            "currency": ccy,
            "total_count": c_tot,
            "income_total": _to_float(inc_tot),
            "gross_expense_total": _to_float(gross_exp),
            "refund_total": _to_float(refund_tot),
            "net_expense_total": _to_float(net_exp),
            "transfer_total": _to_float(r["transfer_total"]),
            "needs_review_total": _to_float(r["needs_review_total"]),
            "net_cash_flow": _to_float(inc_tot - net_exp),
            "counts": {
                "INCOME": c_inc,
                "EXPENSE": c_exp,
                "TRANSFER": c_trf,
                "REFUND": c_ref,
                "NEEDS_REVIEW": c_rev,
            },
        }

    # Category breakdown via SQL group_by (excludes TRANSFER and NEEDS_REVIEW)
    cat_stmt = _apply_common_filters(
        select(
            Transaction.currency.label("currency"),
            Transaction.category.label("category"),
            func.count(Transaction.id).label("tx_count"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund_amount"),
        )
        .where(~is_transfer_expr)
        .where(~is_needs_review_expr)
        .where(is_expense_expr | is_refund_expr)
        .group_by(Transaction.currency, Transaction.category)
        .order_by(func.sum(case((is_expense_expr, Transaction.amount), else_=0)).desc()),
        user_id=user_id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
    )
    cat_rows = db.execute(cat_stmt).mappings().all()
    category_breakdown = []
    for cr in cat_rows:
        g_exp = Decimal(str(cr["gross_expense"] or 0))
        r_amt = Decimal(str(cr["refund_amount"] or 0))
        category_breakdown.append({
            "currency": cr["currency"] or "USD",
            "category": cr["category"],
            "count": int(cr["tx_count"] or 0),
            "gross_expense": _to_float(g_exp),
            "refund_total": _to_float(r_amt),
            "net_expense": _to_float(max(Decimal("0.00"), g_exp - r_amt)),
        })

    currencies = sorted(by_currency.keys())
    mixed_currency = len(currencies) > 1
    primary_summary = by_currency[currencies[0]] if len(currencies) == 1 else None

    return {
        "total_count": total_count,
        "currencies": currencies,
        "mixed_currency": mixed_currency,
        "counts_by_status": counts_by_status,
        "uncategorized_count": uncategorized_count,
        "needs_review_count": review_required_count,
        "ai_pending_count": ai_pending_count,
        "summary": primary_summary,
        "by_currency": by_currency,
        "category_breakdown": category_breakdown,
    }


def get_merchant_summaries(
    db: Session,
    user_id: int,
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """SQL-aggregated per-merchant spending and frequency summaries."""
    status_col = func.upper(func.coalesce(Transaction.classification_status, "EXPENSE"))
    is_transfer_expr = (Transaction.is_transfer == True) | (status_col == "TRANSFER")
    is_refund_expr = (Transaction.is_refund == True) | (status_col == "REFUND")
    is_needs_review_expr = status_col == "NEEDS_REVIEW"
    is_expense_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "EXPENSE") & (Transaction.transaction_type == "expense")
    )

    stmt = _apply_common_filters(
        select(
            Transaction.merchant.label("merchant"),
            Transaction.currency.label("currency"),
            func.max(Transaction.category).label("primary_category"),
            func.count(Transaction.id).label("transaction_count"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund_total"),
            func.max(Transaction.transaction_date).label("last_transaction_date"),
            func.max(case((Transaction.is_recurring == True, 1), else_=0)).label("has_recurring"),
        )
        .where(~is_transfer_expr)
        .where(Transaction.merchant != "")
        .group_by(Transaction.merchant, Transaction.currency)
        .order_by(func.sum(case((is_expense_expr, Transaction.amount), else_=0)).desc())
        .limit(limit),
        user_id=user_id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
    )
    if search:
        stmt = stmt.where(Transaction.merchant.ilike(f"%{search.strip()}%"))

    rows = db.execute(stmt).mappings().all()
    items = []
    for r in rows:
        g_exp = Decimal(str(r["gross_expense"] or 0))
        r_tot = Decimal(str(r["refund_total"] or 0))
        items.append({
            "merchant": r["merchant"],
            "currency": r["currency"] or "USD",
            "primary_category": r["primary_category"],
            "transaction_count": int(r["transaction_count"] or 0),
            "gross_expense": _to_float(g_exp),
            "refund_total": _to_float(r_tot),
            "net_spend": _to_float(max(Decimal("0.00"), g_exp - r_tot)),
            "last_transaction_date": r["last_transaction_date"].isoformat() if r["last_transaction_date"] else None,
            "is_recurring": bool(r["has_recurring"]),
        })
    return {"items": items, "count": len(items)}


def get_merchant_detail(
    db: Session,
    user_id: int,
    merchant_name: str,
    currency: str | None = None,
) -> dict[str, Any] | None:
    """SQL-aggregated merchant intelligence detail + recent transactions."""
    target = merchant_name.strip().casefold()
    base_filter = (Transaction.user_id == user_id) & (func.lower(Transaction.merchant) == target)
    if currency:
        base_filter = base_filter & (Transaction.currency == currency.strip().upper())

    status_col = func.upper(func.coalesce(Transaction.classification_status, "EXPENSE"))
    is_transfer_expr = (Transaction.is_transfer == True) | (status_col == "TRANSFER")
    is_refund_expr = (Transaction.is_refund == True) | (status_col == "REFUND")
    is_needs_review_expr = status_col == "NEEDS_REVIEW"
    is_expense_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "EXPENSE") & (Transaction.transaction_type == "expense")
    )

    agg_rows = db.execute(
        select(
            Transaction.currency.label("currency"),
            func.min(Transaction.merchant).label("merchant"),
            func.count(Transaction.id).label("transaction_count"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund_total"),
            func.min(Transaction.transaction_date).label("first_seen"),
            func.max(Transaction.transaction_date).label("last_seen"),
            func.max(case((Transaction.is_recurring == True, 1), else_=0)).label("has_recurring"),
        )
        .where(base_filter)
        .group_by(Transaction.currency)
    ).mappings().all()

    if not agg_rows:
        return None

    by_currency = {}
    canonical_name = agg_rows[0]["merchant"]
    total_count = 0
    is_recurring = False
    for r in agg_rows:
        ccy = r["currency"] or "USD"
        g_exp = Decimal(str(r["gross_expense"] or 0))
        r_tot = Decimal(str(r["refund_total"] or 0))
        total_count += int(r["transaction_count"] or 0)
        is_recurring = is_recurring or bool(r["has_recurring"])
        by_currency[ccy] = {
            "currency": ccy,
            "transaction_count": int(r["transaction_count"] or 0),
            "gross_expense": _to_float(g_exp),
            "refund_total": _to_float(r_tot),
            "net_spend": _to_float(max(Decimal("0.00"), g_exp - r_tot)),
            "first_seen": r["first_seen"].isoformat() if r["first_seen"] else None,
            "last_seen": r["last_seen"].isoformat() if r["last_seen"] else None,
        }

    cats = db.execute(
        select(
            Transaction.category.label("category"),
            Transaction.subcategory.label("subcategory"),
            func.count(Transaction.id).label("count"),
        )
        .where(base_filter)
        .group_by(Transaction.category, Transaction.subcategory)
        .order_by(func.count(Transaction.id).desc())
    ).mappings().all()

    recent_txs = db.scalars(
        select(Transaction)
        .where(base_filter)
        .order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
        .limit(25)
    ).all()

    return {
        "merchant": canonical_name,
        "total_count": total_count,
        "is_recurring": is_recurring,
        "by_currency": by_currency,
        "categories": [
            {"category": c["category"], "subcategory": c["subcategory"], "count": int(c["count"])}
            for c in cats
        ],
        "recent_transactions": [
            {
                "id": t.id,
                "transaction_date": t.transaction_date.isoformat(),
                "description": t.description,
                "amount": _to_float(t.amount),
                "currency": t.currency,
                "classification_status": t.classification_status,
                "category": t.category,
                "subcategory": t.subcategory,
                "payment_method": t.payment_method,
            }
            for t in recent_txs
        ],
    }


def get_payment_rail_breakdown(
    db: Session,
    user_id: int,
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """SQL-aggregated payment rail (UPI/IMPS/NEFT/RTGS/Card/ATM/etc.) breakdown."""
    rail_col = func.coalesce(Transaction.payment_method, "Unspecified")
    status_col = func.upper(func.coalesce(Transaction.classification_status, "EXPENSE"))
    is_transfer_expr = (Transaction.is_transfer == True) | (status_col == "TRANSFER")
    is_refund_expr = (Transaction.is_refund == True) | (status_col == "REFUND")
    is_needs_review_expr = status_col == "NEEDS_REVIEW"
    is_income_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "INCOME") | (Transaction.transaction_type == "income")
    )
    is_expense_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "EXPENSE") & (Transaction.transaction_type == "expense")
    )

    stmt = _apply_common_filters(
        select(
            rail_col.label("payment_rail"),
            Transaction.currency.label("currency"),
            func.count(Transaction.id).label("transaction_count"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("expense_total"),
            func.coalesce(func.sum(case((is_income_expr, Transaction.amount), else_=0)), 0).label("income_total"),
            func.coalesce(func.sum(case((is_transfer_expr, Transaction.amount), else_=0)), 0).label("transfer_total"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund_total"),
        )
        .group_by(rail_col, Transaction.currency)
        .order_by(func.count(Transaction.id).desc()),
        user_id=user_id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
    )
    rows = db.execute(stmt).mappings().all()
    items = [
        {
            "payment_rail": r["payment_rail"],
            "currency": r["currency"] or "USD",
            "transaction_count": int(r["transaction_count"] or 0),
            "expense_total": _to_float(r["expense_total"]),
            "income_total": _to_float(r["income_total"]),
            "transfer_total": _to_float(r["transfer_total"]),
            "refund_total": _to_float(r["refund_total"]),
        }
        for r in rows
    ]
    return {"items": items, "count": len(items)}
