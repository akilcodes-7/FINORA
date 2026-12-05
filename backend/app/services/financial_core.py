from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import Account, Transaction, Goal, Budget
from ..intelligence.recurring import detect_recurring
from .services_common import money

def _currency_summary(txs: list[Transaction], accounts: list[Account]) -> dict:
    ccys = sorted({(getattr(t, "currency", None) or "USD").upper() for t in txs} | {(getattr(a, "currency", None) or "USD").upper() for a in accounts})
    if not ccys:
        return {"currency": "USD", "currencies": [], "mixed_currency": False, "currency_note": None}
    if len(ccys) == 1:
        return {"currency": ccys[0], "currencies": ccys, "mixed_currency": False, "currency_note": None}
    return {
        "currency": None,
        "currencies": ccys,
        "mixed_currency": True,
        "currency_note": f"Multiple currencies present ({', '.join(ccys)}); no exchange-rate conversion is available.",
    }

def get_user_accounts(db: Session, user_id: int | None = None) -> list[Account]:
    q = select(Account)
    if user_id is not None:
        q = q.where(Account.user_id == user_id)
    return list(db.scalars(q).all())

def get_user_transactions(db: Session, user_id: int | None = None, start_date: date | None = None, end_date: date | None = None) -> list[Transaction]:
    q = select(Transaction)
    if user_id is not None:
        q = q.where(Transaction.user_id == user_id)
    if start_date:
        q = q.where(Transaction.transaction_date >= start_date)
    if end_date:
        q = q.where(Transaction.transaction_date <= end_date)
    return list(db.scalars(q.order_by(Transaction.transaction_date.desc())).all())

def _net_income_and_expenses(txs: list[Transaction]) -> tuple[Decimal, Decimal]:
    """
    Compute genuine income and net expenses from trusted ledger transactions:
    - Excludes internal transfers (is_transfer=True) from both income and expenses.
    - Excludes unknown/unconfirmed transactions (classification_status == 'NEEDS_REVIEW').
    - Excludes refunds (is_refund=True) from income.
    - Offsets expenses by refunds (clamped at 0.00).
    """
    trusted = [t for t in txs if not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"]
    income = sum(
        (t.amount for t in trusted if t.transaction_type == "income" and not t.is_refund),
        Decimal("0.00"),
    )
    gross_expenses = sum(
        (t.amount for t in trusted if t.transaction_type == "expense" and not t.is_refund),
        Decimal("0.00"),
    )
    refunds = sum(
        (t.amount for t in trusted if t.is_refund),
        Decimal("0.00"),
    )
    net_expenses = max(Decimal("0.00"), gross_expenses - refunds)
    return money(income), money(net_expenses)


def calculate_cash_flow_summary(db: Session, user_id: int | None = None, days: int = 30) -> dict:
    today = date.today()
    start = today - timedelta(days=days)
    txs = get_user_transactions(db, user_id, start_date=start, end_date=today)

    income, expenses = _net_income_and_expenses(txs)
    net_flow = income - expenses
    savings_rate = (net_flow / income * Decimal("100.00")) if income > 0 else Decimal("0.00")

    accounts = get_user_accounts(db, user_id)
    has_accounts = len(accounts) > 0
    ccy_info = _currency_summary(txs, accounts)
    liquid_cash = sum(
        (a.balance for a in accounts if a.type in ("checking", "savings", "high_yield_savings")),
        Decimal("0.00"),
    )

    burn_daily = (expenses / Decimal(str(max(1, days)))) if expenses > 0 else Decimal("0.00")
    runway_m = (liquid_cash / expenses) if has_accounts and expenses > 0 and liquid_cash > 0 else None

    safe_spend = calculate_deterministic_safe_to_spend(db, user_id)

    return {
        "total_income_30d": None if ccy_info["mixed_currency"] else float(money(income)),
        "total_expenses_30d": None if ccy_info["mixed_currency"] else float(money(expenses)),
        "net_cash_flow_30d": None if ccy_info["mixed_currency"] else float(money(net_flow)),
        "savings_rate_pct": None if ccy_info["mixed_currency"] else float(round(savings_rate, 1)),
        "safe_to_spend_today": safe_spend["safe_to_spend_daily"],
        "projected_month_end_balance": float(money(liquid_cash + net_flow)) if (has_accounts and not ccy_info["mixed_currency"]) else None,
        "account_balance_known": has_accounts,
        "balance_note": None if has_accounts else "Opening account balance is unavailable because no bank accounts are linked.",
        "burn_rate_daily": None if ccy_info["mixed_currency"] else float(round(burn_daily, 2)),
        "runway_months": float(round(runway_m, 1)) if runway_m is not None else None,
        **ccy_info,
    }


def calculate_deterministic_safe_to_spend(
    db: Session,
    user_id: int | None = None,
    currency: str | None = None,
) -> dict:
    today = date.today()
    days_in_m = monthrange(today.year, today.month)[1]
    days_left = max(1, days_in_m - today.day + 1)
    start_of_month = today.replace(day=1)

    accounts = get_user_accounts(db, user_id)
    month_txs = get_user_transactions(db, user_id, start_date=start_of_month, end_date=today)
    all_txs = get_user_transactions(db, user_id)

    if currency:
        ccy_filter = currency.strip().upper()
        accounts = [a for a in accounts if (getattr(a, "currency", None) or "USD").upper() == ccy_filter]
        month_txs = [t for t in month_txs if (getattr(t, "currency", None) or "USD").upper() == ccy_filter]
        all_txs = [t for t in all_txs if (getattr(t, "currency", None) or "USD").upper() == ccy_filter]

    has_accounts = len(accounts) > 0
    liquid_cash = sum(
        (a.balance for a in accounts if a.type in ("checking", "savings", "high_yield_savings")),
        Decimal("0.00"),
    )

    ccy_info = _currency_summary(all_txs, accounts)
    ccy = ccy_info["currency"] or (currency.strip().upper() if currency else "USD")

    # Active goals target monthly contribution (filtered by currency when present)
    g_q = select(Goal).where(Goal.status == "active", Goal.currency == ccy)
    if user_id is not None:
        g_q = g_q.where(Goal.user_id == user_id)
    goals = list(db.scalars(g_q).all())
    monthly_savings_target = sum((g.monthly_contribution for g in goals), Decimal("0.00"))

    # Filter out transfers and NEEDS_REVIEW
    trusted_month_txs = [
        t for t in month_txs
        if not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"
    ]
    month_income, spent_so_far = _net_income_and_expenses(trusted_month_txs)

    # Estimate fixed recurring commitments from actual historical expenses (excluding transfers, refunds, NEEDS_REVIEW)
    expense_rows = [
        {"date": t.transaction_date, "amount": t.amount, "merchant": t.merchant, "description": t.description, "category": t.category}
        for t in all_txs
        if t.transaction_type == "expense"
        and not t.is_transfer
        and not t.is_refund
        and getattr(t, "classification_status", None) != "NEEDS_REVIEW"
    ]
    recurring = detect_recurring(expense_rows)
    # Only deduct recurring commitments not yet paid this month so spent_so_far is never double-counted
    unpaid_recurring = [
        {
            "merchant": r.get("merchant"),
            "estimated_amount": float(money(Decimal(str(r["average_amount"])))),
            "last_paid_date": r["last_transaction"].isoformat() if r.get("last_transaction") else None,
        }
        for r in recurring
        if r.get("last_transaction") is None or r["last_transaction"] < start_of_month
    ]
    paid_recurring = [
        {
            "merchant": r.get("merchant"),
            "estimated_amount": float(money(Decimal(str(r["average_amount"])))),
            "last_paid_date": r["last_transaction"].isoformat() if r.get("last_transaction") else None,
        }
        for r in recurring
        if r.get("last_transaction") is not None and r["last_transaction"] >= start_of_month
    ]
    fixed_bills = sum(
        (Decimal(str(r["estimated_amount"])) for r in unpaid_recurring),
        Decimal("0.00"),
    )

    monthly_budget_pool = month_income
    remaining_discretionary = max(Decimal("0.00"), monthly_budget_pool - fixed_bills - monthly_savings_target - spent_so_far)
    daily_safe = money(remaining_discretionary / Decimal(str(days_left)))
    monthly_safe = money(daily_safe * Decimal(str(days_left)))

    mixed = ccy_info["mixed_currency"]
    balance_note = None if has_accounts else "Opening account balance is unavailable; Safe-to-Spend is computed from this month's net cash flow and recurring commitments."

    return {
        "safe_to_spend_daily": None if mixed else float(daily_safe),
        "safe_to_spend_monthly": None if mixed else float(monthly_safe),
        "liquid_cash_available": float(money(liquid_cash)) if has_accounts else None,
        "account_balance_known": has_accounts,
        "balance_note": balance_note,
        "days_remaining_in_month": days_left,
        "committed_bills": None if mixed else float(money(fixed_bills)),
        "planned_savings": None if mixed else float(money(monthly_savings_target)),
        "spent_this_month": None if mixed else float(money(spent_so_far)),
        "verified_income_this_month": None if mixed else float(money(month_income)),
        "verified_account_liquidity": {
            "verified": has_accounts,
            "liquid_cash_available": float(money(liquid_cash)) if has_accounts else None,
            "note": balance_note,
        },
        "estimated_discretionary_headroom": {
            "daily": None if mixed else float(daily_safe),
            "monthly": None if mixed else float(monthly_safe),
            "basis": "verified_income_minus_actual_spend_unpaid_recurring_and_planned_savings",
            "is_bank_balance": False,
        },
        "unpaid_recurring_commitments": [] if mixed else unpaid_recurring,
        "paid_recurring_commitments": [] if mixed else paid_recurring,
        **ccy_info,
    }


def calculate_deterministic_health_score(
    db: Session,
    user_id: int | None = None,
    currency: str | None = None,
) -> dict:
    today = date.today()
    txs = get_user_transactions(db, user_id, start_date=today - timedelta(days=90), end_date=today)
    accounts = get_user_accounts(db, user_id)

    if currency:
        ccy_filter = currency.strip().upper()
        txs = [t for t in txs if (getattr(t, "currency", None) or "USD").upper() == ccy_filter]
        accounts = [a for a in accounts if (getattr(a, "currency", None) or "USD").upper() == ccy_filter]

    ccy_info = _currency_summary(txs, accounts)
    if ccy_info["mixed_currency"]:
        return {
            "status": "insufficient_data",
            "score": None,
            "grade": None,
            "summary": "Multiple currencies present; specify a currency filter to compute a Financial Health Score.",
            "breakdowns": [],
            "strengths": [],
            "growth_areas": ["Filter by a single currency (e.g. INR or USD) for an accurate score."],
            "missing_data": ["mixed_currency_requires_currency_filter"],
            **ccy_info,
        }

    # Filter out transfers and NEEDS_REVIEW
    trusted_txs = [
        t for t in txs
        if not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"
    ]
    has_accounts = len(accounts) > 0
    if not trusted_txs and not has_accounts:
        return {
            "status": "insufficient_data",
            "score": None,
            "grade": None,
            "summary": "Insufficient financial history and no linked accounts to compute a reliable Financial Health Score.",
            "breakdowns": [],
            "strengths": [],
            "growth_areas": ["Import transactions or link an account to enable Financial Health scoring."],
            "missing_data": ["no_transactions_last_90d", "no_linked_accounts"],
            **ccy_info,
        }

    ccy = ccy_info["currency"] or "USD"
    income, expenses = _net_income_and_expenses(trusted_txs)

    liquid_cash = sum(
        (a.balance for a in accounts if a.type in ("checking", "savings", "high_yield_savings")),
        Decimal("0.00"),
    )
    investments = sum((a.balance for a in accounts if a.type == "investment"), Decimal("0.00"))
    debt = abs(sum((a.balance for a in accounts if a.type == "credit" and a.balance < 0), Decimal("0.00")))

    missing_data: list[str] = []
    if not has_accounts:
        missing_data.append("no_linked_accounts")
    if income <= 0:
        missing_data.append("no_verified_income_90d")

    # 1. Savings Rate Score (Target: 25%+)
    savings_rate = ((income - expenses) / income * Decimal("100.00")) if income > 0 else Decimal("0.00")
    savings_score = min(100, max(0, int(savings_rate * Decimal("3.0"))))

    # 2. Runway Score (only when accounts exist)
    if has_accounts:
        if expenses > 0:
            runway_months = liquid_cash / expenses
        elif liquid_cash > 0:
            runway_months = Decimal("12.0")
        else:
            runway_months = Decimal("0.0")
        runway_score = min(100, max(0, int(runway_months * Decimal("16.0"))))
    else:
        runway_months = None
        runway_score = None

    # 3. Debt / Recurring Commitment Burden
    recurring_exp = sum(
        (t.amount for t in trusted_txs if t.is_recurring and t.transaction_type == "expense" and not t.is_refund),
        Decimal("0.00"),
    )
    if has_accounts and liquid_cash > 0:
        debt_ratio = debt / liquid_cash * Decimal("100.00")
        debt_score = max(0, 100 - int(debt_ratio * Decimal("4.0")))
    elif income > 0:
        rec_ratio = recurring_exp / income * Decimal("100.00")
        debt_score = max(0, 100 - int(rec_ratio * Decimal("1.5")))
    else:
        debt_score = 50

    # 4. Budget Adherence / Wealth Accumulation
    b_q = select(Budget).where(Budget.currency == ccy)
    if user_id is not None:
        b_q = b_q.where(Budget.user_id == user_id)
    budgets = list(db.scalars(b_q).all())
    if has_accounts and (liquid_cash + investments) > 0:
        inv_ratio = investments / (liquid_cash + investments) * Decimal("100.00")
        wealth_score = min(100, max(0, int(inv_ratio * Decimal("1.5"))))
        wealth_metric = "Long-Term Wealth Accumulation"
        wealth_comment = "Equities and long-term capital assets relative to liquid reserves."
    elif budgets:
        total_limit = sum((b.limit_amount for b in budgets), Decimal("0.00"))
        adherence = max(Decimal("0.00"), Decimal("100.00") - ((expenses - total_limit) * Decimal("100.00") / total_limit)) if total_limit > 0 and expenses > total_limit else Decimal("100.00")
        wealth_score = min(100, max(0, int(adherence)))
        wealth_metric = "Budget Adherence"
        wealth_comment = f"90-day net spending vs {len(budgets)} configured {ccy} budget(s)."
    else:
        wealth_score = 50 if income >= expenses else 25
        wealth_metric = "Cash-Flow Stability"
        wealth_comment = "Net cash-flow stability (no investment accounts or budgets linked)."
        missing_data.append("no_budgets_or_investments")

    # Weighted composite over active factors
    active_factors: list[tuple[str, int, float, str]] = [
        ("Savings Rate Efficiency", savings_score, 0.30, f"Saving {float(round(savings_rate, 1))}% of 90-day income."),
        ("Debt & Commitment Burden", debt_score, 0.20, "Credit utilization and recurring commitment load within safe tolerances." if debt_score >= 60 else "High debt or recurring commitment load relative to income/liquidity."),
        (wealth_metric, wealth_score, 0.20, wealth_comment),
    ]
    if runway_score is not None and runway_months is not None:
        active_factors.insert(1, ("Liquid Emergency Runway", runway_score, 0.30, f"{float(round(runway_months, 1))} months of expense coverage."))

    total_w = sum(w for _, _, w, _ in active_factors)
    composite = int(round(sum(sc * (w / total_w) for _, sc, w, _ in active_factors)))

    if composite >= 90:
        grade = "A+"
        summary = "Exceptional financial resilience and capital discipline."
    elif composite >= 80:
        grade = "A"
        summary = "Robust financial standing with ample liquidity and surplus savings."
    elif composite >= 70:
        grade = "B"
        summary = "Sound financial health with opportunities to optimize discretionary spending."
    elif composite >= 60:
        grade = "C"
        summary = "Moderate financial security; build additional emergency runway."
    else:
        grade = "D"
        summary = "Immediate attention required to improve cash flow or reduce commitments."

    breakdowns = [
        {
            "metric": name,
            "score": sc,
            "weight": round(w / total_w, 2),
            "status": "excellent" if sc >= 80 else ("good" if sc >= 60 else "needs_attention"),
            "comment": comment,
        }
        for name, sc, w, comment in active_factors
    ]

    strengths = []
    if has_accounts and liquid_cash > 0:
        strengths.append(f"Verified liquid cash reserves of {ccy} {float(money(liquid_cash)):,.2f}")
    if savings_rate > 0:
        strengths.append(f"Net surplus generating {float(round(savings_rate, 1))}% savings rate")
    if debt == 0 and has_accounts:
        strengths.append("Zero revolving credit card debt carryover")
    if not strengths:
        strengths.append("Transaction ledger active and tracked deterministically")

    growth_areas = []
    if not has_accounts:
        growth_areas.append("Link bank accounts to enable emergency runway and balance verification")
    if savings_rate < Decimal("20.00"):
        growth_areas.append("Target a 20%+ savings rate by trimming top discretionary categories")
    if not growth_areas:
        growth_areas.append("Maintain automated savings and monitor recurring commitments")

    return {
        "status": "ok",
        "score": composite,
        "grade": grade,
        "summary": summary,
        "breakdowns": breakdowns,
        "strengths": strengths,
        "growth_areas": growth_areas,
        "missing_data": missing_data,
        "methodology": "Weighted deterministic composite over observed factors (Savings Rate, Verified Runway, Debt/Commitments, Wealth/Budget Adherence).",
        **ccy_info,
    }

def run_deterministic_savings_simulation(params: dict) -> dict:
    """Run multi-period deterministic financial independence & savings projection using Decimal arithmetic."""
    current_savings = money(Decimal(str(params.get("current_savings", 0.0))))
    monthly_income = money(Decimal(str(params.get("monthly_income", 0.0))))
    monthly_expenses = money(Decimal(str(params.get("monthly_expenses", 0.0))))
    extra_monthly_savings = money(Decimal(str(params.get("extra_monthly_savings", 0.0))))
    annual_return_rate = Decimal(str(params.get("annual_return_rate", 7.5))) / Decimal("100")
    inflation_rate = Decimal(str(params.get("inflation_rate", 2.5))) / Decimal("100")
    projection_months = int(params.get("projection_months", 60))
    expense_reduction_pct = Decimal(str(params.get("expense_reduction_pct", 5.0))) / Decimal("100")
    major_purchase_amount = money(Decimal(str(params.get("major_purchase_amount", 0.0))))
    major_purchase_month = int(params.get("major_purchase_month", 0))

    monthly_r = annual_return_rate / Decimal("12")
    monthly_inf = inflation_rate / Decimal("12")

    baseline_monthly_savings = max(Decimal("0.00"), monthly_income - monthly_expenses)
    reduced_expenses = monthly_expenses * (Decimal("1") - expense_reduction_pct)
    simulated_monthly_savings = max(Decimal("0.00"), monthly_income - reduced_expenses) + extra_monthly_savings

    baseline_bal = current_savings
    simulated_bal = current_savings
    baseline_invested = Decimal("0.00")
    simulated_invested = Decimal("0.00")

    projections = []
    today = date.today()

    for m in range(1, projection_months + 1):
        baseline_growth = baseline_bal * monthly_r
        baseline_invested += baseline_growth
        baseline_bal += baseline_monthly_savings + baseline_growth

        sim_growth = simulated_bal * monthly_r
        simulated_invested += sim_growth
        simulated_bal += simulated_monthly_savings + sim_growth

        if m == major_purchase_month:
            baseline_bal = max(Decimal("0.00"), baseline_bal - major_purchase_amount)
            simulated_bal = max(Decimal("0.00"), simulated_bal - major_purchase_amount)

        inf_factor = (Decimal("1") + monthly_inf) ** m
        inf_adj = simulated_bal / inf_factor

        month_date = today + timedelta(days=m * 30)
        label = month_date.strftime("%b %Y")

        projections.append({
            "month": m,
            "label": label,
            "baseline_balance": float(money(baseline_bal)),
            "simulated_balance": float(money(simulated_bal)),
            "baseline_invested_returns": float(money(baseline_invested)),
            "simulated_invested_returns": float(money(simulated_invested)),
            "inflation_adjusted_value": float(money(inf_adj)),
        })

    net_worth_diff = simulated_bal - baseline_bal
    annual_expenses = monthly_expenses * Decimal("12")
    fi_target = annual_expenses * Decimal("25")  # 4% safe withdrawal rule

    months_to_fi = 120
    if simulated_monthly_savings > 0:
        denom = simulated_monthly_savings + (simulated_bal * monthly_r)
        if denom > 0:
            months_to_fi = max(12, int(fi_target / denom))

    baseline_runway = (current_savings / monthly_expenses) if monthly_expenses > 0 else Decimal("0.0")
    simulated_runway = (current_savings / reduced_expenses) if reduced_expenses > 0 else Decimal("0.0")

    safe_spend_daily = (monthly_income - reduced_expenses - extra_monthly_savings) / Decimal("30")

    return {
        "projections": projections,
        "projected_net_worth_diff": float(money(net_worth_diff)),
        "months_to_financial_independence": min(months_to_fi, 600),
        "baseline_runway_months": float(round(baseline_runway, 1)),
        "simulated_runway_months": float(round(simulated_runway, 1)),
        "safe_to_spend_daily": float(money(max(Decimal("0.00"), safe_spend_daily))),
        "safe_to_spend_monthly": float(money(max(Decimal("0.00"), safe_spend_daily * Decimal("30")))),
        "recommendations": [
            f"Reducing monthly expenses by {int(expense_reduction_pct * 100)}% saves an additional ${float(money((monthly_expenses - reduced_expenses) * 12)):,.2f} annually.",
            f"An extra ${float(money(extra_monthly_savings)):,.2f}/mo invested generates ${float(money(net_worth_diff)):,.2f} incremental wealth over {projection_months} months.",
            f"Estimated runway extended from {float(round(baseline_runway, 1))} to {float(round(simulated_runway, 1))} months.",
        ],
    }
