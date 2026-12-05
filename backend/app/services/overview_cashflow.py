from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..models import Account, Transaction
from .transaction_analytics import (
    get_merchant_summaries,
    get_payment_rail_breakdown,
    get_transactions_summary,
)

CENT = Decimal("0.01")


def _money(v: Decimal | int | float | None) -> Decimal:
    if v is None:
        return Decimal("0.00")
    d = v if isinstance(v, Decimal) else Decimal(str(v))
    return d.quantize(CENT, rounding=ROUND_HALF_UP)


def _f(v: Decimal | int | float | None) -> float | None:
    if v is None:
        return None
    return float(_money(v))


def _status_filters():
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
    return is_transfer_expr, is_refund_expr, is_needs_review_expr, is_income_expr, is_expense_expr


def _verified_account_balances(db: Session, user_id: int, currency: str | None = None) -> dict[str, Any]:
    stmt = select(
        Account.currency.label("currency"),
        Account.type.label("type"),
        func.count(Account.id).label("cnt"),
        func.coalesce(func.sum(Account.balance), 0).label("bal"),
    ).where(Account.user_id == user_id)
    if currency:
        stmt = stmt.where(Account.currency == currency.strip().upper())
    stmt = stmt.group_by(Account.currency, Account.type)
    rows = db.execute(stmt).mappings().all()
    if not rows:
        return {
            "verified": False,
            "by_currency": {},
            "liquid_balance": None,
            "net_balance": None,
            "missing_reason": "No linked bank accounts found for this user/currency.",
        }

    by_ccy: dict[str, dict[str, Any]] = {}
    for r in rows:
        ccy = (r["currency"] or "USD").upper()
        b = _money(r["bal"])
        entry = by_ccy.setdefault(
            ccy,
            {"currency": ccy, "account_count": 0, "liquid_balance": Decimal("0.00"), "net_balance": Decimal("0.00")},
        )
        entry["account_count"] += int(r["cnt"] or 0)
        entry["net_balance"] += b
        if r["type"] in ("checking", "savings", "high_yield_savings"):
            entry["liquid_balance"] += b

    out_ccy = {
        ccy: {
            "currency": ccy,
            "account_count": v["account_count"],
            "liquid_balance": float(_money(v["liquid_balance"])),
            "net_balance": float(_money(v["net_balance"])),
        }
        for ccy, v in by_ccy.items()
    }
    single = next(iter(out_ccy.values())) if len(out_ccy) == 1 else None
    return {
        "verified": True,
        "by_currency": out_ccy,
        "liquid_balance": single["liquid_balance"] if single else None,
        "net_balance": single["net_balance"] if single else None,
        "missing_reason": None if single else "Multiple account currencies present; see by_currency.",
    }


def _upcoming_recurring_commitments(
    db: Session,
    user_id: int,
    period_start: date,
    period_end: date,
    currency: str | None = None,
) -> list[dict[str, Any]]:
    is_transfer_expr, is_refund_expr, is_needs_review_expr, _, is_expense_expr = _status_filters()
    lookback_start = period_start - timedelta(days=120)
    stmt = (
        select(
            Transaction.merchant.label("merchant"),
            Transaction.currency.label("currency"),
            func.max(Transaction.category).label("category"),
            func.avg(Transaction.amount).label("avg_amount"),
            func.max(Transaction.transaction_date).label("last_date"),
            func.count(Transaction.id).label("occurrences"),
            func.max(Transaction.id).label("latest_tx_id"),
        )
        .where(Transaction.user_id == user_id)
        .where(Transaction.is_recurring == True)
        .where(is_expense_expr)
        .where(~is_transfer_expr)
        .where(~is_refund_expr)
        .where(~is_needs_review_expr)
        .where(Transaction.transaction_date >= lookback_start)
        .where(Transaction.transaction_date <= period_end)
    )
    if currency:
        stmt = stmt.where(Transaction.currency == currency.strip().upper())
    stmt = stmt.group_by(Transaction.merchant, Transaction.currency).order_by(func.avg(Transaction.amount).desc()).limit(10)
    rows = db.execute(stmt).mappings().all()

    items = []
    for r in rows:
        last_d = r["last_date"]
        already_paid_in_period = last_d is not None and last_d >= period_start
        items.append({
            "merchant": r["merchant"],
            "currency": (r["currency"] or "USD").upper(),
            "category": r["category"],
            "estimated_amount": _f(r["avg_amount"]),
            "last_paid_date": last_d.isoformat() if last_d else None,
            "already_paid_in_period": already_paid_in_period,
            "occurrences_120d": int(r["occurrences"] or 0),
            "supporting_transaction_id": int(r["latest_tx_id"]),
        })
    return items


def _period_comparison(
    cur_by_ccy: dict[str, dict[str, Any]],
    prev_by_ccy: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    all_ccys = sorted(set(cur_by_ccy.keys()) | set(prev_by_ccy.keys()))
    out: dict[str, Any] = {}
    for ccy in all_ccys:
        cur = cur_by_ccy.get(ccy, {})
        prv = prev_by_ccy.get(ccy, {})
        c_inc = Decimal(str(cur.get("income_total", 0) or 0))
        p_inc = Decimal(str(prv.get("income_total", 0) or 0))
        c_exp = Decimal(str(cur.get("net_expense_total", 0) or 0))
        p_exp = Decimal(str(prv.get("net_expense_total", 0) or 0))
        c_net = Decimal(str(cur.get("net_cash_flow", 0) or 0))
        p_net = Decimal(str(prv.get("net_cash_flow", 0) or 0))

        def pct(c: Decimal, p: Decimal) -> float | None:
            if p == 0:
                return None
            return float(_money((c - p) * Decimal("100") / abs(p)))

        out[ccy] = {
            "currency": ccy,
            "income_delta": float(_money(c_inc - p_inc)),
            "income_delta_pct": pct(c_inc, p_inc),
            "net_expense_delta": float(_money(c_exp - p_exp)),
            "net_expense_delta_pct": pct(c_exp, p_exp),
            "net_cash_flow_delta": float(_money(c_net - p_net)),
            "previous_income_total": float(_money(p_inc)),
            "previous_net_expense_total": float(_money(p_exp)),
            "previous_net_cash_flow": float(_money(p_net)),
        }
    return out


def get_overview_intelligence(
    db: Session,
    user_id: int,
    start_date: date,
    end_date: date,
    currency: str | None = None,
) -> dict[str, Any]:
    cur_summary = get_transactions_summary(db, user_id=user_id, currency=currency, start_date=start_date, end_date=end_date)
    span_days = max(1, (end_date - start_date).days + 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    prev_summary = get_transactions_summary(db, user_id=user_id, currency=currency, start_date=prev_start, end_date=prev_end)

    accounts = _verified_account_balances(db, user_id=user_id, currency=currency)
    recurring = _upcoming_recurring_commitments(db, user_id=user_id, period_start=start_date, period_end=end_date, currency=currency)
    merchants = get_merchant_summaries(db, user_id=user_id, currency=currency, start_date=start_date, end_date=end_date, limit=5)

    by_ccy = {}
    for ccy, s in cur_summary["by_currency"].items():
        inc = Decimal(str(s["income_total"]))
        net_exp = Decimal(str(s["net_expense_total"]))
        savings_rate = float(_money((inc - net_exp) * Decimal("100") / inc)) if inc > 0 else None
        by_ccy[ccy] = {
            **s,
            "savings_rate_pct": savings_rate,
            "account_balances": accounts["by_currency"].get(ccy),
        }

    period_cmp = _period_comparison(cur_summary["by_currency"], prev_summary["by_currency"])
    mixed = cur_summary["mixed_currency"]
    primary_ccy = cur_summary["currencies"][0] if len(cur_summary["currencies"]) == 1 else (currency.upper() if currency else None)
    primary = by_ccy.get(primary_ccy) if primary_ccy else None

    missing_data: list[str] = []
    if not accounts["verified"]:
        missing_data.append("account_balances_unavailable")
    if cur_summary["total_count"] == 0:
        missing_data.append("no_transactions_in_period")
    if mixed:
        missing_data.append("mixed_currency_totals_separated")

    return {
        "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "previous_period": {"start_date": prev_start.isoformat(), "end_date": prev_end.isoformat()},
        "currency": None if mixed else primary_ccy,
        "currencies": cur_summary["currencies"],
        "mixed_currency": mixed,
        "total_income": primary["income_total"] if primary and not mixed else (None if mixed else 0.0),
        "gross_expenses": primary["gross_expense_total"] if primary and not mixed else (None if mixed else 0.0),
        "refunds": primary["refund_total"] if primary and not mixed else (None if mixed else 0.0),
        "net_expenses": primary["net_expense_total"] if primary and not mixed else (None if mixed else 0.0),
        "net_cash_flow": primary["net_cash_flow"] if primary and not mixed else (None if mixed else 0.0),
        "savings_rate_pct": primary["savings_rate_pct"] if primary and not mixed else None,
        "account_balances": accounts if accounts["verified"] else {"verified": False, "liquid_balance": None, "net_balance": None, "by_currency": {}},
        "transaction_count": cur_summary["total_count"],
        "counts_by_status": cur_summary["counts_by_status"],
        "uncategorized_count": cur_summary["uncategorized_count"],
        "needs_review_count": cur_summary["needs_review_count"],
        "upcoming_recurring_commitments": recurring,
        "top_categories": cur_summary["category_breakdown"][:5],
        "top_merchants": merchants["items"][:5],
        "period_over_period": period_cmp,
        "by_currency": by_ccy,
        "missing_data": missing_data,
        "provenance": {
            "source": "authoritative_sql_ledger",
            "transfers_excluded": True,
            "needs_review_excluded": True,
            "refunds_offset_expenses": True,
        },
    }


def get_cash_flow_intelligence(
    db: Session,
    user_id: int,
    group_by: str,
    start_date: date,
    end_date: date,
    currency: str | None = None,
) -> dict[str, Any]:
    is_transfer_expr, is_refund_expr, is_needs_review_expr, is_income_expr, is_expense_expr = _status_filters()

    # SQL-aggregated daily buckets per currency (dialect-agnostic across SQLite and PostgreSQL)
    stmt = (
        select(
            Transaction.transaction_date.label("tx_date"),
            Transaction.currency.label("currency"),
            func.coalesce(func.sum(case((is_income_expr, Transaction.amount), else_=0)), 0).label("income"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund"),
            func.count(Transaction.id).label("tx_count"),
        )
        .where(Transaction.user_id == user_id)
        .where(Transaction.transaction_date >= start_date)
        .where(Transaction.transaction_date <= end_date)
        .where(~is_transfer_expr)
        .where(~is_needs_review_expr)
    )
    if currency:
        stmt = stmt.where(Transaction.currency == currency.strip().upper())
    stmt = stmt.group_by(Transaction.transaction_date, Transaction.currency).order_by(Transaction.transaction_date.asc())
    daily_rows = db.execute(stmt).mappings().all()

    series_by_ccy: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in daily_rows:
        d: date = r["tx_date"]
        ccy = (r["currency"] or "USD").upper()
        if group_by == "day":
            pkey = d.isoformat()
        elif group_by == "week":
            pkey = (d - timedelta(days=d.weekday())).isoformat()
        else:
            pkey = d.strftime("%Y-%m")

        bucket = series_by_ccy[ccy].setdefault(
            pkey,
            {"period": pkey, "currency": ccy, "income": Decimal("0.00"), "gross_expenses": Decimal("0.00"), "refunds": Decimal("0.00"), "count": 0},
        )
        bucket["income"] += _money(r["income"])
        bucket["gross_expenses"] += _money(r["gross_expense"])
        bucket["refunds"] += _money(r["refund"])
        bucket["count"] += int(r["tx_count"] or 0)

    formatted_series_by_ccy: dict[str, list[dict[str, Any]]] = {}
    for ccy, buckets in series_by_ccy.items():
        lst = []
        for pkey in sorted(buckets.keys()):
            b = buckets[pkey]
            net_exp = max(Decimal("0.00"), b["gross_expenses"] - b["refunds"])
            inc = b["income"]
            lst.append({
                "period": pkey,
                "currency": ccy,
                "income": float(_money(inc)),
                "gross_expenses": float(_money(b["gross_expenses"])),
                "refunds": float(_money(b["refunds"])),
                "expenses": float(_money(net_exp)),
                "net": float(_money(inc - net_exp)),
                "transaction_count": b["count"],
            })
        formatted_series_by_ccy[ccy] = lst

    summary = get_transactions_summary(db, user_id=user_id, currency=currency, start_date=start_date, end_date=end_date)
    merchants = get_merchant_summaries(db, user_id=user_id, currency=currency, start_date=start_date, end_date=end_date, limit=15)
    rails = get_payment_rail_breakdown(db, user_id=user_id, currency=currency, start_date=start_date, end_date=end_date)

    span_days = max(1, (end_date - start_date).days + 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    prev_summary = get_transactions_summary(db, user_id=user_id, currency=currency, start_date=prev_start, end_date=prev_end)
    period_cmp = _period_comparison(summary["by_currency"], prev_summary["by_currency"])

    # Historical 6-month trend via SQL daily aggregation rolled up to month
    hist_start = (end_date.replace(day=1) - timedelta(days=180)).replace(day=1)
    hist_stmt = (
        select(
            Transaction.transaction_date.label("tx_date"),
            Transaction.currency.label("currency"),
            func.coalesce(func.sum(case((is_income_expr, Transaction.amount), else_=0)), 0).label("income"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund"),
        )
        .where(Transaction.user_id == user_id)
        .where(Transaction.transaction_date >= hist_start)
        .where(Transaction.transaction_date <= end_date)
        .where(~is_transfer_expr)
        .where(~is_needs_review_expr)
    )
    if currency:
        hist_stmt = hist_stmt.where(Transaction.currency == currency.strip().upper())
    hist_rows = db.execute(hist_stmt.group_by(Transaction.transaction_date, Transaction.currency)).mappings().all()

    hist_by_ccy: dict[str, dict[str, dict[str, Decimal]]] = defaultdict(dict)
    for r in hist_rows:
        ccy = (r["currency"] or "USD").upper()
        mkey = r["tx_date"].strftime("%Y-%m")
        m_b = hist_by_ccy[ccy].setdefault(mkey, {"inc": Decimal("0.00"), "exp": Decimal("0.00"), "ref": Decimal("0.00")})
        m_b["inc"] += _money(r["income"])
        m_b["exp"] += _money(r["gross_expense"])
        m_b["ref"] += _money(r["refund"])

    historical_trends = {
        ccy: [
            {
                "month": mk,
                "income": float(_money(v["inc"])),
                "net_expenses": float(_money(max(Decimal("0.00"), v["exp"] - v["ref"]))),
                "net_cash_flow": float(_money(v["inc"] - max(Decimal("0.00"), v["exp"] - v["ref"]))),
            }
            for mk, v in sorted(months.items())
        ]
        for ccy, months in hist_by_ccy.items()
    }

    mixed = summary["mixed_currency"]
    primary_ccy = summary["currencies"][0] if len(summary["currencies"]) == 1 else (currency.upper() if currency else None)

    return {
        "group_by": group_by,
        "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "currency": None if mixed else primary_ccy,
        "currencies": summary["currencies"],
        "mixed_currency": mixed,
        "series": formatted_series_by_ccy.get(primary_ccy, []) if (primary_ccy and not mixed) else [],
        "series_by_currency": formatted_series_by_ccy,
        "summary_by_currency": summary["by_currency"],
        "category_contribution": summary["category_breakdown"],
        "merchant_contribution": merchants["items"],
        "payment_rail_breakdown": rails["items"],
        "period_comparison": period_cmp,
        "historical_spending_trends": historical_trends,
        "provenance": {
            "source": "authoritative_sql_ledger",
            "transfers_excluded": True,
            "needs_review_excluded": True,
            "refunds_offset_expenses": True,
        },
    }


def get_cash_flow_forecast(
    db: Session,
    user_id: int,
    category: str | None = None,
    currency: str | None = None,
) -> dict[str, Any]:
    today = date.today()
    period_start = today.replace(day=1)
    days_in_month = monthrange(today.year, today.month)[1]
    history_start = (period_start - timedelta(days=365)).replace(day=1)

    is_transfer_expr, is_refund_expr, is_needs_review_expr, is_income_expr, is_expense_expr = _status_filters()
    stmt = (
        select(
            Transaction.transaction_date.label("tx_date"),
            Transaction.currency.label("currency"),
            func.coalesce(func.sum(case((is_income_expr, Transaction.amount), else_=0)), 0).label("income"),
            func.coalesce(func.sum(case((is_expense_expr, Transaction.amount), else_=0)), 0).label("gross_expense"),
            func.coalesce(func.sum(case((is_refund_expr, Transaction.amount), else_=0)), 0).label("refund"),
        )
        .where(Transaction.user_id == user_id)
        .where(Transaction.transaction_date >= history_start)
        .where(Transaction.transaction_date <= today)
        .where(~is_transfer_expr)
        .where(~is_needs_review_expr)
    )
    if category:
        stmt = stmt.where(Transaction.category == category)
    if currency:
        stmt = stmt.where(Transaction.currency == currency.strip().upper())

    rows = db.execute(stmt.group_by(Transaction.transaction_date, Transaction.currency)).mappings().all()

    by_ccy_months: dict[str, dict[str, dict[str, Decimal]]] = defaultdict(dict)
    for r in rows:
        ccy = (r["currency"] or "USD").upper()
        mkey = r["tx_date"].strftime("%Y-%m")
        b = by_ccy_months[ccy].setdefault(mkey, {"inc": Decimal("0.00"), "exp": Decimal("0.00"), "ref": Decimal("0.00")})
        b["inc"] += _money(r["income"])
        b["exp"] += _money(r["gross_expense"])
        b["ref"] += _money(r["refund"])

    cur_key = period_start.strftime("%Y-%m")
    by_currency_forecast: dict[str, dict[str, Any]] = {}

    for ccy, m_map in by_ccy_months.items():
        cur_b = m_map.get(cur_key, {"inc": Decimal("0.00"), "exp": Decimal("0.00"), "ref": Decimal("0.00")})
        cur_exp = max(Decimal("0.00"), cur_b["exp"] - cur_b["ref"])
        cur_inc = cur_b["inc"]

        hist_keys = sorted(k for k in m_map.keys() if k < cur_key)[-12:]
        hist_exps = [max(Decimal("0.00"), m_map[k]["exp"] - m_map[k]["ref"]) for k in hist_keys]
        hist_incs = [m_map[k]["inc"] for k in hist_keys if m_map[k]["inc"] > 0]

        run_rate_exp = (cur_exp / Decimal(str(max(1, today.day)))) * Decimal(str(days_in_month))
        if hist_exps:
            hist_med_exp = Decimal(str(median([float(x) for x in hist_exps])))
            elapsed_ratio = Decimal(str(today.day)) / Decimal(str(days_in_month))
            projected_exp = _money(elapsed_ratio * run_rate_exp + (Decimal("1") - elapsed_ratio) * hist_med_exp)
            low_exp = _money(min(min(hist_exps), projected_exp))
            high_exp = _money(max(max(hist_exps), projected_exp))
            if len(hist_exps) >= 3:
                recent_avg = sum(hist_exps[-2:], Decimal("0.00")) / Decimal("2")
                older_avg = sum(hist_exps[:-2], Decimal("0.00")) / Decimal(str(len(hist_exps) - 2))
                if older_avg > 0 and recent_avg > older_avg * Decimal("1.10"):
                    trend = "increasing"
                elif older_avg > 0 and recent_avg < older_avg * Decimal("0.90"):
                    trend = "decreasing"
                else:
                    trend = "stable"
                conf = "medium"
            else:
                trend = "insufficient_history"
                conf = "low"
        else:
            projected_exp = _money(run_rate_exp)
            low_exp = _money(projected_exp * Decimal("0.85"))
            high_exp = _money(projected_exp * Decimal("1.15"))
            trend = "insufficient_history"
            conf = "low"

        # Never invent guaranteed income: only project income if recorded in MTD or historical months
        if hist_incs:
            hist_med_inc = _money(Decimal(str(median([float(x) for x in hist_incs]))))
            projected_inc = max(cur_inc, hist_med_inc)
        elif cur_inc > 0:
            projected_inc = cur_inc
        else:
            projected_inc = None

        projected_cf = _money(projected_inc - projected_exp) if projected_inc is not None else None

        by_currency_forecast[ccy] = {
            "currency": ccy,
            "current_month_spend": float(_money(cur_exp)),
            "current_month_income": float(_money(cur_inc)),
            "projected_expenses": float(projected_exp),
            "projected_income": float(projected_inc) if projected_inc is not None else None,
            "projected_cash_flow": float(projected_cf) if projected_cf is not None else None,
            "spending_trend": trend,
            "uncertainty_range": {
                "low": float(low_exp),
                "high": float(high_exp),
                "confidence": conf,
            },
            "historical_months_used": len(hist_exps),
        }

    currencies = sorted(by_currency_forecast.keys())
    mixed = len(currencies) > 1
    primary = by_currency_forecast[currencies[0]] if len(currencies) == 1 else None

    return {
        "category": category,
        "horizon_end": today.replace(day=days_in_month).isoformat(),
        "is_hypothetical": True,
        "currency": None if mixed else (currencies[0] if currencies else (currency.upper() if currency else None)),
        "currencies": currencies,
        "mixed_currency": mixed,
        "projected_expenses": primary["projected_expenses"] if primary else None,
        "projected_income": primary["projected_income"] if primary else None,
        "projected_cash_flow": primary["projected_cash_flow"] if primary else None,
        "spending_trend": primary["spending_trend"] if primary else "insufficient_history",
        "uncertainty_range": primary["uncertainty_range"] if primary else None,
        "by_currency": by_currency_forecast,
        "assumptions": [
            "Blends current month-to-date daily expense run-rate with historical monthly median.",
            "Excludes internal transfers and NEEDS_REVIEW transactions; offsets refunds.",
            "Projected income is shown only when historical or current-month income exists.",
        ],
        "limitations": [
            "Projections are hypothetical estimates, not guaranteed future cash flows.",
            "No cross-currency FX conversion is performed.",
        ],
    }
