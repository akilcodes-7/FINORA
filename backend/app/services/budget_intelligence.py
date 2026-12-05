from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..models import Budget, Transaction
from .financial_core import calculate_deterministic_safe_to_spend

CENT = Decimal("0.01")


def _money(v: Decimal | int | float | None) -> Decimal:
    if v is None:
        return Decimal("0.00")
    d = v if isinstance(v, Decimal) else Decimal(str(v))
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def _period_bounds(period: str, ref: date) -> tuple[date, int, int]:
    """Return (period_start, elapsed_days, total_days_in_period)."""
    if period == "weekly":
        start = ref - timedelta(days=ref.weekday())
        elapsed = (ref - start).days + 1
        return start, max(1, elapsed), 7
    if period == "yearly":
        start = ref.replace(month=1, day=1)
        elapsed = (ref - start).days + 1
        is_leap = (ref.year % 4 == 0 and ref.year % 100 != 0) or (ref.year % 400 == 0)
        return start, max(1, elapsed), 366 if is_leap else 365
    start = ref.replace(day=1)
    total_days = monthrange(ref.year, ref.month)[1]
    return start, max(1, ref.day), total_days


def _status_filters():
    status_col = func.upper(func.coalesce(Transaction.classification_status, "EXPENSE"))
    is_transfer_expr = (Transaction.is_transfer == True) | (status_col == "TRANSFER")
    is_refund_expr = (Transaction.is_refund == True) | (status_col == "REFUND")
    is_needs_review_expr = status_col == "NEEDS_REVIEW"
    is_expense_expr = (~is_transfer_expr) & (~is_refund_expr) & (~is_needs_review_expr) & (
        (status_col == "EXPENSE") & (Transaction.transaction_type == "expense")
    )
    return is_transfer_expr, is_refund_expr, is_needs_review_expr, is_expense_expr


def compute_budget_metrics(
    db: Session,
    b: Budget,
    user_id: int | None = None,
    ref_date: date | None = None,
) -> dict[str, Any]:
    """SQL-aggregated smart budget metrics for a single Budget record."""
    today = ref_date or date.today()
    start, elapsed_days, total_days = _period_bounds(b.period or "monthly", today)
    ccy = (getattr(b, "currency", None) or "USD").upper()
    uid = user_id if user_id is not None else b.user_id

    is_transfer_expr, is_refund_expr, is_needs_review_expr, is_expense_expr = _status_filters()

    cur_stmt = (
        select(
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund"),
            func.count(Transaction.id).label("tx_count"),
        )
        .where(Transaction.category == b.category)
        .where(Transaction.currency == ccy)
        .where(~is_transfer_expr)
        .where(~is_needs_review_expr)
        .where(Transaction.transaction_date >= start)
        .where(Transaction.transaction_date <= today)
    )
    if uid is not None:
        cur_stmt = cur_stmt.where(Transaction.user_id == uid)
    row = db.execute(cur_stmt).mappings().first()

    gross_spent = _money(row["gross"] if row else 0)
    refund_amt = _money(row["refund"] if row else 0)
    net_spent = max(Decimal("0.00"), _money(gross_spent - refund_amt))
    limit_amt = _money(b.limit_amount)
    remaining = _money(limit_amt - net_spent)
    util_pct = _money(net_spent * Decimal("100") / limit_amt) if limit_amt > 0 else Decimal("0.00")

    daily_vel = _money(net_spent / Decimal(str(elapsed_days)))
    projected_end = _money((net_spent / Decimal(str(elapsed_days))) * Decimal(str(total_days)))
    monthly_vel = (
        projected_end
        if b.period == "monthly"
        else _money(daily_vel * Decimal("30"))
    )
    projected_overspend = max(Decimal("0.00"), _money(projected_end - limit_amt))

    # Historical comparison: prior 90 days before current period start
    hist_start = start - timedelta(days=90)
    hist_end = start - timedelta(days=1)
    hist_stmt = (
        select(
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund"),
            func.count(Transaction.id).label("tx_count"),
        )
        .where(Transaction.category == b.category)
        .where(Transaction.currency == ccy)
        .where(~is_transfer_expr)
        .where(~is_needs_review_expr)
        .where(Transaction.transaction_date >= hist_start)
        .where(Transaction.transaction_date <= hist_end)
    )
    if uid is not None:
        hist_stmt = hist_stmt.where(Transaction.user_id == uid)
    hrow = db.execute(hist_stmt).mappings().first()
    hist_net_90d = max(Decimal("0.00"), _money((hrow["gross"] if hrow else 0)) - _money((hrow["refund"] if hrow else 0)))
    hist_has_data = bool(hrow and int(hrow["tx_count"] or 0) > 0)
    hist_monthly_avg = _money(hist_net_90d / Decimal("3")) if hist_has_data else None
    hist_delta_pct = (
        _money((projected_end - hist_monthly_avg) * Decimal("100") / hist_monthly_avg)
        if (hist_monthly_avg is not None and hist_monthly_avg > 0)
        else None
    )

    # Supporting transaction IDs (top 3 by amount in current period)
    sup_stmt = (
        select(Transaction.id)
        .where(Transaction.category == b.category)
        .where(Transaction.currency == ccy)
        .where(is_expense_expr)
        .where(Transaction.transaction_date >= start)
        .where(Transaction.transaction_date <= today)
    )
    if uid is not None:
        sup_stmt = sup_stmt.where(Transaction.user_id == uid)
    sup_ids = list(db.scalars(sup_stmt.order_by(Transaction.amount.desc()).limit(3)).all())

    over_budget = net_spent > limit_amt
    warning = (net_spent >= limit_amt * Decimal("0.80")) and not over_budget
    if over_budget:
        adherence = "over_budget"
    elif projected_overspend > 0:
        adherence = "projected_overspend"
    elif warning:
        adherence = "warning"
    elif net_spent == 0:
        adherence = "no_spending"
    else:
        adherence = "on_track"

    unrealistic_flag = bool(hist_monthly_avg is not None and hist_monthly_avg > limit_amt * Decimal("1.25"))

    return {
        "id": b.id,
        "user_id": b.user_id,
        "category": b.category,
        "currency": ccy,
        "period": b.period,
        "period_start": start.isoformat(),
        "elapsed_days": elapsed_days,
        "total_days": total_days,
        "limit_amount": limit_amt,
        "gross_spending": gross_spent,
        "refund_amount": refund_amt,
        "actual_spending": net_spent,
        "remaining_amount": remaining,
        "utilization_percentage": util_pct,
        "daily_velocity": daily_vel,
        "monthly_velocity": monthly_vel,
        "projected_period_end_spending": projected_end,
        "projected_overspending": projected_overspend,
        "historical_monthly_avg": hist_monthly_avg,
        "projected_vs_history_pct": hist_delta_pct,
        "budget_appears_unrealistic": unrealistic_flag,
        "over_budget": over_budget,
        "warning": warning,
        "adherence_status": adherence,
        "transaction_count": int(row["tx_count"] or 0) if row else 0,
        "supporting_transaction_ids": sup_ids,
    }


def get_budget_intelligence(
    db: Session,
    user_id: int,
    currency: str | None = None,
) -> dict[str, Any]:
    q = select(Budget).where(Budget.user_id == user_id)
    if currency:
        q = q.where(Budget.currency == currency.strip().upper())
    budgets = list(db.scalars(q.order_by(Budget.category.asc())).all())

    if not budgets:
        return {
            "status": "empty",
            "currency": currency.strip().upper() if currency else None,
            "currencies": [],
            "mixed_currency": False,
            "budgets": [],
            "by_currency": {},
            "missing_data": ["no_budgets_configured"],
            "provenance": {"source": "authoritative_sql_ledger", "transfers_excluded": True, "needs_review_excluded": True},
        }

    items = [compute_budget_metrics(db, b, user_id=user_id) for b in budgets]
    by_ccy: dict[str, dict[str, Any]] = {}
    for it in items:
        ccy = it["currency"]
        agg = by_ccy.setdefault(
            ccy,
            {
                "currency": ccy,
                "budget_count": 0,
                "total_limit": Decimal("0.00"),
                "total_gross_spending": Decimal("0.00"),
                "total_refunds": Decimal("0.00"),
                "total_net_spending": Decimal("0.00"),
                "total_remaining": Decimal("0.00"),
                "total_projected_overspending": Decimal("0.00"),
                "over_budget_count": 0,
                "warning_count": 0,
            },
        )
        agg["budget_count"] += 1
        agg["total_limit"] += it["limit_amount"]
        agg["total_gross_spending"] += it["gross_spending"]
        agg["total_refunds"] += it["refund_amount"]
        agg["total_net_spending"] += it["actual_spending"]
        agg["total_remaining"] += it["remaining_amount"]
        agg["total_projected_overspending"] += it["projected_overspending"]
        if it["over_budget"]:
            agg["over_budget_count"] += 1
        if it["warning"]:
            agg["warning_count"] += 1

    formatted_by_ccy = {}
    for ccy, a in by_ccy.items():
        lim = a["total_limit"]
        net_sp = a["total_net_spending"]
        formatted_by_ccy[ccy] = {
            "currency": ccy,
            "budget_count": a["budget_count"],
            "total_limit": float(_money(lim)),
            "total_gross_spending": float(_money(a["total_gross_spending"])),
            "total_refunds": float(_money(a["total_refunds"])),
            "total_net_spending": float(_money(net_sp)),
            "total_remaining": float(_money(a["total_remaining"])),
            "overall_utilization_pct": float(_money(net_sp * Decimal("100") / lim)) if lim > 0 else 0.0,
            "total_projected_overspending": float(_money(a["total_projected_overspending"])),
            "over_budget_count": a["over_budget_count"],
            "warning_count": a["warning_count"],
        }

    currencies = sorted(by_ccy.keys())
    mixed = len(currencies) > 1
    serialized_items = [
        {
            **it,
            "limit_amount": float(it["limit_amount"]),
            "gross_spending": float(it["gross_spending"]),
            "refund_amount": float(it["refund_amount"]),
            "actual_spending": float(it["actual_spending"]),
            "remaining_amount": float(it["remaining_amount"]),
            "utilization_percentage": float(it["utilization_percentage"]),
            "daily_velocity": float(it["daily_velocity"]),
            "monthly_velocity": float(it["monthly_velocity"]),
            "projected_period_end_spending": float(it["projected_period_end_spending"]),
            "projected_overspending": float(it["projected_overspending"]),
            "historical_monthly_avg": float(it["historical_monthly_avg"]) if it["historical_monthly_avg"] is not None else None,
            "projected_vs_history_pct": float(it["projected_vs_history_pct"]) if it["projected_vs_history_pct"] is not None else None,
        }
        for it in items
    ]

    return {
        "status": "ok",
        "currency": None if mixed else currencies[0],
        "currencies": currencies,
        "mixed_currency": mixed,
        "summary": None if mixed else formatted_by_ccy[currencies[0]],
        "by_currency": formatted_by_ccy,
        "budgets": serialized_items,
        "missing_data": ["mixed_currency_totals_separated"] if mixed else [],
        "provenance": {
            "source": "authoritative_sql_ledger",
            "transfers_excluded": True,
            "needs_review_excluded": True,
            "refunds_offset_expenses": True,
        },
    }


def simulate_budget_and_cashflow_scenario(
    db: Session,
    user_id: int,
    currency: str | None = None,
    expense_reduction_pct: Decimal = Decimal("0.00"),
    extra_monthly_savings: Decimal = Decimal("0.00"),
    recurring_adjustment: Decimal = Decimal("0.00"),
    budget_limit_overrides: dict[str, Decimal] | None = None,
) -> dict[str, Any]:
    """
    Hypothetical budget & Safe-to-Spend scenario simulator.
    Strictly read-only; never mutates database records. Uses Decimal arithmetic.
    """
    overrides = budget_limit_overrides or {}
    intel = get_budget_intelligence(db, user_id=user_id, currency=currency)
    safe = calculate_deterministic_safe_to_spend(db, user_id=user_id, currency=currency)

    target_ccy = (
        currency.strip().upper()
        if currency
        else (intel["currency"] or safe.get("currency"))
    )
    if intel["mixed_currency"] or safe.get("mixed_currency"):
        return {
            "is_hypothetical": True,
            "status": "mixed_currency",
            "currency": None,
            "currencies": sorted(set(intel.get("currencies", [])) | set(safe.get("currencies", []))),
            "message": "Multiple currencies detected; pass an explicit currency filter to simulate scenarios.",
        }

    red_factor = Decimal("1.00") - (min(Decimal("100.00"), max(Decimal("0.00"), _money(expense_reduction_pct))) / Decimal("100.00"))
    cur_spent = Decimal(str(safe.get("spent_this_month") or 0))
    cur_bills = Decimal(str(safe.get("committed_bills") or 0))
    cur_planned_sav = Decimal(str(safe.get("planned_savings") or 0))
    days_left = max(1, int(safe.get("days_remaining_in_month") or 1))
    cur_monthly_headroom = Decimal(str(safe.get("safe_to_spend_monthly") or 0))
    cur_daily_headroom = Decimal(str(safe.get("safe_to_spend_daily") or 0))

    # Reconstruct monthly income pool from current month discretionary formula
    cur_income = cur_monthly_headroom + cur_bills + cur_planned_sav + cur_spent
    prop_spent = _money(cur_spent * red_factor)
    prop_bills = max(Decimal("0.00"), _money(cur_bills + _money(recurring_adjustment)))
    prop_savings = max(Decimal("0.00"), _money(cur_planned_sav + _money(extra_monthly_savings)))

    prop_monthly_headroom = max(Decimal("0.00"), _money(cur_income - prop_bills - prop_savings - prop_spent))
    prop_daily_headroom = _money(prop_monthly_headroom / Decimal(str(days_left)))

    budget_comparisons = []
    cur_total_limit = Decimal("0.00")
    prop_total_limit = Decimal("0.00")
    cur_total_spent = Decimal("0.00")
    prop_total_spent = Decimal("0.00")

    for b in intel.get("budgets", []):
        b_lim = _money(b["limit_amount"])
        b_sp = _money(b["actual_spending"])
        new_lim = _money(overrides.get(b["category"], b_lim))
        new_sp = _money(b_sp * red_factor)
        cur_total_limit += b_lim
        prop_total_limit += new_lim
        cur_total_spent += b_sp
        prop_total_spent += new_sp
        budget_comparisons.append({
            "category": b["category"],
            "current_limit": float(b_lim),
            "proposed_limit": float(new_lim),
            "current_spending": float(b_sp),
            "proposed_spending": float(new_sp),
            "current_remaining": float(_money(b_lim - b_sp)),
            "proposed_remaining": float(_money(new_lim - new_sp)),
        })

    return {
        "is_hypothetical": True,
        "status": "ok",
        "currency": target_ccy,
        "assumptions": {
            "expense_reduction_pct": float(_money(expense_reduction_pct)),
            "extra_monthly_savings": float(_money(extra_monthly_savings)),
            "recurring_adjustment": float(_money(recurring_adjustment)),
            "budget_limit_overrides": {k: float(_money(v)) for k, v in overrides.items()},
        },
        "current": {
            "spent_this_month": float(_money(cur_spent)),
            "unpaid_recurring_commitments": float(_money(cur_bills)),
            "planned_savings": float(_money(cur_planned_sav)),
            "estimated_discretionary_monthly": float(_money(cur_monthly_headroom)),
            "estimated_discretionary_daily": float(_money(cur_daily_headroom)),
            "total_budget_limit": float(_money(cur_total_limit)),
            "total_budget_spending": float(_money(cur_total_spent)),
        },
        "proposed": {
            "spent_this_month": float(prop_spent),
            "unpaid_recurring_commitments": float(prop_bills),
            "planned_savings": float(prop_savings),
            "estimated_discretionary_monthly": float(prop_monthly_headroom),
            "estimated_discretionary_daily": float(prop_daily_headroom),
            "total_budget_limit": float(_money(prop_total_limit)),
            "total_budget_spending": float(_money(prop_total_spent)),
        },
        "deltas": {
            "spending_delta": float(_money(prop_spent - cur_spent)),
            "savings_delta": float(_money(prop_savings - cur_planned_sav)),
            "discretionary_monthly_delta": float(_money(prop_monthly_headroom - cur_monthly_headroom)),
            "discretionary_daily_delta": float(_money(prop_daily_headroom - cur_daily_headroom)),
        },
        "budget_comparisons": budget_comparisons,
        "note": "Hypothetical simulation only; no database records were modified.",
    }
