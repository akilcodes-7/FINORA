from datetime import datetime, timezone, date, timedelta
from decimal import Decimal
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session
from .financial_core import (
    calculate_cash_flow_summary,
    calculate_deterministic_safe_to_spend,
    calculate_deterministic_health_score,
    get_user_transactions,
    get_user_accounts,
)
from .ai_provider import get_ai_provider
from ..intelligence.query import parse_financial_query
from ..intelligence.recurring import detect_recurring, analyze_recurring_intelligence
from ..services import analytics, category_spend, money
from ..models import Budget


def _fmt_money(amount: float | Decimal | None, currency: str | None) -> str:
    if amount is None:
        return "Unavailable"
    val = float(amount)
    ccy = (currency or "USD").upper()
    sym = "₹" if ccy == "INR" else ("$" if ccy == "USD" else f"{ccy} ")
    return f"{sym}{val:,.2f}"


class DeterministicAriaAssistant:
    def __init__(self):
        self.provider_id = "finora-orion-hybrid-v2"

    def _detect_currency(self, db: Session, user_id: int | None) -> tuple[str | None, bool, str | None]:
        txs = get_user_transactions(db, user_id)
        accounts = get_user_accounts(db, user_id)
        ccys = sorted(
            {(getattr(t, "currency", None) or "USD").upper() for t in txs}
            | {(getattr(a, "currency", None) or "USD").upper() for a in accounts}
        )
        if not ccys:
            return "USD", False, None
        if len(ccys) == 1:
            return ccys[0], False, None
        return None, True, f"Multiple currencies present ({', '.join(ccys)}); no exchange-rate conversion is available."

    def _maybe_enhance_with_ai(self, question: str, deterministic_text: str, verified_context: dict[str, Any]) -> tuple[str, str]:
        try:
            ai = get_ai_provider()
            if ai.is_configured():
                ai_text = ai.generate_grounded_summary(question, verified_context)
                if ai_text:
                    return ai_text, f"{self.provider_id}+{ai.provider_name}:{ai.model_name}"
        except Exception:
            pass
        return deterministic_text, self.provider_id

    def answer_query(self, message: str, db: Session, user_id: int | None = None) -> dict[str, Any]:
        msg_clean = message.lower().strip()
        now_iso = datetime.now(timezone.utc).isoformat()
        today = date.today()
        ccy, mixed_ccy, ccy_note = self._detect_currency(db, user_id)

        if mixed_ccy:
            return {
                "response": f"Multiple currencies are present in your ledger ({ccy_note}). Please filter or separate by currency because FINORA never combines unconverted currencies.",
                "grounded_metrics": {"mixed_currency": True, "currency_note": ccy_note},
                "suggested_followups": ["What transactions need review?"],
                "provider": self.provider_id,
                "timestamp": now_iso,
            }

        # 1. Safe to Spend Query
        if any(w in msg_clean for w in ["safe to spend", "safe-to-spend", "can i afford", "spend today", "safely spend", "daily budget"]):
            s = calculate_deterministic_safe_to_spend(db, user_id)
            s_ccy = s.get("currency") or ccy or "USD"
            missing = s.get("balance_note") or "None"
            det_text = (
                f"**Reporting Period**: Current month ({today.replace(day=1).isoformat()} to {today.isoformat()}) · **Currency**: {s_ccy}\n\n"
                f"Your verified Safe-to-Spend headroom is **{_fmt_money(s['safe_to_spend_daily'], s_ccy)}/day** "
                f"({_fmt_money(s['safe_to_spend_monthly'], s_ccy)} over the remaining {s['days_remaining_in_month']} days), "
                f"after accounting for {_fmt_money(s['committed_bills'], s_ccy)} in recurring commitments, "
                f"{_fmt_money(s['planned_savings'], s_ccy)} in planned goal savings, and {_fmt_money(s['spent_this_month'], s_ccy)} spent this month.\n\n"
                f"**Uncertainty / Missing Data**: {missing}"
            )
            resp_text, prov = self._maybe_enhance_with_ai(message, det_text, s)
            return {
                "response": resp_text,
                "grounded_metrics": s,
                "suggested_followups": [
                    "What are my recurring subscriptions?",
                    "What is my actual savings rate?",
                    "Which categories need attention?",
                ],
                "provider": prov,
                "timestamp": now_iso,
            }

        # 2. Unusual / Review transactions
        if any(w in msg_clean for w in ["unusual", "review", "flagged", "needs review", "anomal"]):
            txs = get_user_transactions(db, user_id)
            needs_rev = [t for t in txs if getattr(t, "classification_status", None) == "NEEDS_REVIEW" or t.review_required]
            items = [
                {
                    "id": t.id,
                    "date": t.transaction_date.isoformat(),
                    "merchant": t.merchant,
                    "amount": float(t.amount),
                    "currency": getattr(t, "currency", ccy or "USD"),
                    "status": getattr(t, "classification_status", "EXPENSE"),
                }
                for t in needs_rev[:5]
            ]
            det_text = (
                f"**Reporting Period**: Full Ledger · **Currency**: {ccy or 'USD'}\n\n"
                f"You have **{len(needs_rev)} transactions** flagged for review (`NEEDS_REVIEW` or low-confidence categorization)."
                + (f" Top item: **{items[0]['merchant']}** ({_fmt_money(items[0]['amount'], items[0]['currency'])} on {items[0]['date']})." if items else " No transactions currently require manual confirmation.")
            )
            resp_text, prov = self._maybe_enhance_with_ai(message, det_text, {"needs_review_count": len(needs_rev), "items": items})
            return {
                "response": resp_text,
                "grounded_metrics": {"needs_review_count": len(needs_rev), "items": items},
                "suggested_followups": ["What is my actual income this month?", "Which categories need attention?"],
                "provider": prov,
                "timestamp": now_iso,
            }

        # 3. Why did my expenses increase? / Category attention
        if any(w in msg_clean for w in ["increase", "higher", "attention", "overspend", "budget"]):
            cur_start = today - timedelta(days=30)
            prev_end = cur_start - timedelta(days=1)
            prev_start = prev_end - timedelta(days=30)
            cur_ov = analytics(db, cur_start, today, user_id=user_id)
            prev_ov = analytics(db, prev_start, prev_end, user_id=user_id)
            cur_cats = category_spend(db, cur_start, today, user_id=user_id)
            prev_cats = {c["category"]: Decimal(str(c["total_amount"])) for c in category_spend(db, prev_start, prev_end, user_id=user_id)}
            deltas = sorted(
                [
                    {
                        "category": c["category"],
                        "current": float(c["total_amount"]),
                        "previous": float(prev_cats.get(c["category"], Decimal("0.00"))),
                        "delta": float(Decimal(str(c["total_amount"])) - prev_cats.get(c["category"], Decimal("0.00"))),
                    }
                    for c in cur_cats
                ],
                key=lambda x: x["delta"],
                reverse=True,
            )
            cur_exp = float(cur_ov["total_expenses"] or 0)
            prev_exp = float(prev_ov["total_expenses"] or 0)
            diff = cur_exp - prev_exp
            top_driver = deltas[0] if deltas else None
            det_text = (
                f"**Reporting Period**: {cur_start.isoformat()} to {today.isoformat()} vs prior 30 days · **Currency**: {ccy or 'USD'}\n\n"
                f"Your net expenses changed by **{'+' if diff >= 0 else ''}{_fmt_money(diff, ccy)}** "
                f"({_fmt_money(cur_exp, ccy)} vs {_fmt_money(prev_exp, ccy)} prior)."
                + (f" Largest category driver: **{top_driver['category']}** ({_fmt_money(top_driver['current'], ccy)}, {'+' if top_driver['delta'] >= 0 else ''}{_fmt_money(top_driver['delta'], ccy)})." if top_driver else "")
            )
            ctx = {"current_expenses": cur_exp, "previous_expenses": prev_exp, "delta": diff, "top_categories": deltas[:5], "currency": ccy}
            resp_text, prov = self._maybe_enhance_with_ai(message, det_text, ctx)
            return {
                "response": resp_text,
                "grounded_metrics": ctx,
                "suggested_followups": ["What are my recurring subscriptions?", "How much can I safely spend?"],
                "provider": prov,
                "timestamp": now_iso,
            }

        # 4. Financial Health Query
        if any(w in msg_clean for w in ["financial health", "health score", "score", "grade", "runway"]):
            h = calculate_deterministic_health_score(db, user_id)
            return {
                "response": f"**Currency**: {ccy or 'USD'}\n\nYour FINORA Financial Health Score is **{h['score']}/100 (Grade {h['grade']})**. {h['summary']}",
                "grounded_metrics": h,
                "suggested_followups": ["What is my actual savings rate?", "What is my safe-to-spend?"],
                "provider": self.provider_id,
                "timestamp": now_iso,
            }

        # 5. Cash Flow / Income / Savings Rate
        if any(w in msg_clean for w in ["cash flow", "burn rate", "income", "expenses", "net savings", "savings rate"]):
            cf = calculate_cash_flow_summary(db, user_id)
            cf_ccy = cf.get("currency") or ccy or "USD"
            missing = cf.get("balance_note") or "None"
            det_text = (
                f"**Reporting Period**: Last 30 days ({(today - timedelta(days=30)).isoformat()} to {today.isoformat()}) · **Currency**: {cf_ccy}\n\n"
                f"Verified Income: **{_fmt_money(cf['total_income_30d'], cf_ccy)}** · "
                f"Net Expenses (refund-adjusted, transfers excluded): **{_fmt_money(cf['total_expenses_30d'], cf_ccy)}** · "
                f"Net Savings: **{_fmt_money(cf['net_cash_flow_30d'], cf_ccy)}** (**{cf['savings_rate_pct']}%** savings rate).\n\n"
                f"**Uncertainty / Missing Data**: {missing}"
            )
            resp_text, prov = self._maybe_enhance_with_ai(message, det_text, cf)
            return {
                "response": resp_text,
                "grounded_metrics": cf,
                "suggested_followups": ["How much did I spend on food?", "What are my recurring subscriptions?", "How much can I safely spend?"],
                "provider": prov,
                "timestamp": now_iso,
            }

        # 6. Subscriptions / Recurring Payments (NEVER fabricate fake counts or amounts)
        if any(w in msg_clean for w in ["subscription", "subscriptions", "recurring", "bills"]):
            txs = get_user_transactions(db, user_id)
            rows = [
                {"date": t.transaction_date, "amount": t.amount, "merchant": t.merchant, "description": t.description, "category": t.category}
                for t in txs
                if t.transaction_type == "expense" and not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"
            ]
            detected = detect_recurring(rows)
            sub_count = len(detected)
            annual_sum = sum((item["annualized_cost"] for item in detected), Decimal("0"))
            det_text = (
                f"**Reporting Period**: Full Ledger · **Currency**: {ccy or 'USD'}\n\n"
                + (
                    f"Detected **{sub_count} recurring commitments** (subscriptions & fixed bills), totaling **{_fmt_money(money(annual_sum), ccy)}/year**."
                    if sub_count > 0
                    else "No confirmed subscriptions or recurring bills have enough cadence evidence in your ledger yet (0 detected)."
                )
            )
            ctx = {
                "currency": ccy or "USD",
                "subscription_count": sub_count,
                "annualized_cost": float(money(annual_sum)),
                "detected_items": [
                    {
                        "merchant": d["merchant"],
                        "classification": d["classification"],
                        "frequency": d["frequency"],
                        "amount": float(money(d["average_amount"])),
                        "confidence": d["confidence"],
                    }
                    for d in detected[:10]
                ],
            }
            resp_text, prov = self._maybe_enhance_with_ai(message, det_text, ctx)
            return {
                "response": resp_text,
                "grounded_metrics": ctx,
                "suggested_followups": ["How much can I safely spend?", "Which categories need attention?"],
                "provider": prov,
                "timestamp": now_iso,
            }

        # 7. Natural Language Query Parser (strictly user-scoped!)
        try:
            plan = parse_financial_query(message, today=today)
            if plan.intent == "category_spending":
                start = today.replace(day=1)
                spends = category_spend(db, start, today, user_id=user_id)
                cat_match = next((s for s in spends if plan.category.lower() in s["category"].lower()), None)
                amt = float(cat_match["total_amount"]) if cat_match else 0.0
                cnt = cat_match["transaction_count"] if cat_match else 0
                det_text = (
                    f"**Reporting Period**: {start.isoformat()} to {today.isoformat()} · **Currency**: {ccy or 'USD'}\n\n"
                    f"You spent **{_fmt_money(amt, ccy)}** on **{cat_match['category'] if cat_match else plan.category}** across **{cnt}** verified transactions."
                )
                return {
                    "response": det_text,
                    "grounded_metrics": {"category": plan.category, "total_amount": amt, "transaction_count": cnt, "currency": ccy or "USD"},
                    "suggested_followups": ["What is my actual income this month?", "What is my safe to spend today?"],
                    "provider": self.provider_id,
                    "timestamp": now_iso,
                }
            elif plan.intent == "transactions_over_amount":
                txs = [
                    t for t in get_user_transactions(db, user_id)
                    if t.amount >= plan.minimum_amount and not t.is_transfer
                ]
                return {
                    "response": f"**Currency**: {ccy or 'USD'}\n\nFound **{len(txs)} transactions** >= **{_fmt_money(plan.minimum_amount, ccy)}** in your ledger.",
                    "grounded_metrics": {
                        "threshold": float(plan.minimum_amount),
                        "count": len(txs),
                        "currency": ccy or "USD",
                        "transactions": [
                            {"date": t.transaction_date.isoformat(), "merchant": t.merchant, "amount": float(t.amount)}
                            for t in txs[:5]
                        ],
                    },
                    "suggested_followups": ["What is my cash flow summary?"],
                    "provider": self.provider_id,
                    "timestamp": now_iso,
                }
        except Exception:
            pass

        # 8. Grounded Default Fallback
        cf = calculate_cash_flow_summary(db, user_id)
        cf_ccy = cf.get("currency") or ccy or "USD"
        det_text = (
            f"**Reporting Period**: Last 30 days · **Currency**: {cf_ccy}\n\n"
            f"I am **ORION**, FINORA's intelligence assistant. Based on your verified ledger: "
            f"30d Income is **{_fmt_money(cf['total_income_30d'], cf_ccy)}**, Net Expenses are **{_fmt_money(cf['total_expenses_30d'], cf_ccy)}**, "
            f"and Safe-to-Spend is **{_fmt_money(cf['safe_to_spend_today'], cf_ccy)}/day**."
        )
        resp_text, prov = self._maybe_enhance_with_ai(message, det_text, cf)
        return {
            "response": resp_text,
            "grounded_metrics": cf,
            "suggested_followups": [
                "What is my actual income this month?",
                "How much did I spend on food?",
                "What are my recurring subscriptions?",
                "What unusual transactions should I review?",
            ],
            "provider": prov,
            "timestamp": now_iso,
        }


aria_service = DeterministicAriaAssistant()
