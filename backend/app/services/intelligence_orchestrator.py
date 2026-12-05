"""
FINORA Shared Financial Intelligence Orchestrator (Phase 1).

Coordinates:
  1. Authoritative Financial Engine (deterministic ledger & calculations)
  2. FINORA ML Intelligence (shadow-mode V2 classifier & behavioral signals)
  3. Gemini AI Provider (bounded, validated contextual reasoning)

Preserves strict user isolation, conflict visibility, uncertainty tracking,
and zero mutation of authoritative financial facts by ML or LLM outputs.
"""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Literal
import uuid

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.config import settings
from ..intelligence.recurring import analyze_recurring_intelligence
from ..models import Budget, Goal
from .ai_provider import AIProvider, get_ai_provider
from .aria_copilot import aria_service
from .financial_core import (
    calculate_cash_flow_summary,
    calculate_deterministic_health_score,
    calculate_deterministic_safe_to_spend,
    get_user_accounts,
    get_user_transactions,
    run_deterministic_savings_simulation,
)
from .pipeline import resolve_merchant_and_category
from .shadow_classifier import get_shadow_model, get_shadow_model_v2, run_shadow_prediction_v2
from .transaction_intelligence import classify_statement_row
from . import analytics, category_spend, money


class MLSignal(BaseModel):
    model_version: str
    status: str
    predicted_category: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    abstained: bool = False
    is_valid_taxonomy: bool = False
    shadow_only: bool = True


class AIInterpretationSignal(BaseModel):
    provider: str
    model: str
    status: str  # "success", "skipped", "unavailable", "rate_limited", "invalid", "error"
    category: str | None = None
    normalized_merchant: str | None = None
    semantic_hint: str | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    reasoning: str | None = None
    summary_text: str | None = None
    cached: bool = False


class ConflictRecord(BaseModel):
    field: str
    source_a: str
    value_a: str
    source_b: str
    value_b: str
    resolution: str


class SourceProvenance(BaseModel):
    deterministic_engine: str = "finora-deterministic-core-v1"
    ml_model: str | None = None
    ai_provider: str | None = None
    ai_model: str | None = None
    user_id: int
    generated_at: str


class OrchestratedIntelligenceResponse(BaseModel):
    request_id: str
    intelligence_type: Literal[
        "transaction_interpretation",
        "financial_overview",
        "budget_assessment",
        "safe_to_spend",
        "insights_summary",
        "goal_scenario",
        "orion_query",
    ]
    result: dict[str, Any]
    authoritative_facts: dict[str, Any]
    ml_prediction: MLSignal | None = None
    ai_interpretation: AIInterpretationSignal | None = None
    evidence: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    uncertainty: list[str] = Field(default_factory=list)
    conflicts: list[ConflictRecord] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    requires_review: bool = False
    source_provenance: SourceProvenance


class IntelligenceOrchestrator:
    """Central backend orchestrator combining Deterministic, ML, and AI layers."""

    @staticmethod
    def _require_user(user_id: int | None) -> int:
        if user_id is None or user_id <= 0:
            raise PermissionError("Authenticated user context is required")
        return int(user_id)

    @staticmethod
    def _provenance(
        uid: int,
        ml_version: str | None = None,
        ai_provider: AIProvider | None = None,
    ) -> SourceProvenance:
        return SourceProvenance(
            ml_model=ml_version,
            ai_provider=ai_provider.provider_name if ai_provider else None,
            ai_model=ai_provider.model_name if ai_provider else None,
            user_id=uid,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    def orchestrate_transaction_interpretation(
        self,
        db: Session | None,
        user_id: int | None,
        description: str,
        raw_amount: Decimal | None,
        debit: Decimal | None = None,
        credit: Decimal | None = None,
        explicit_type: str | None = None,
        raw_merchant: str = "",
        payment_method: str | None = None,
        currency: str = "USD",
        allow_ai: bool = True,
        ai_provider_override: AIProvider | None = None,
    ) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        req_id = str(uuid.uuid4())
        evidence: list[str] = []
        uncertainty: list[str] = []
        conflicts: list[ConflictRecord] = []
        warnings: list[str] = []

        # 1. Authoritative Deterministic Direction & Category
        cls = classify_statement_row(
            description=description,
            raw_amount=raw_amount,
            debit=debit,
            credit=credit,
            explicit_type=explicit_type,
        )
        evidence.append(f"deterministic_direction:{cls.reason}")

        if cls.is_transfer:
            det_merchant = raw_merchant.strip() or description.strip()[:200]
            det_cat = "Transfer"
            det_conf = float(cls.confidence)
            det_method = "transfer_rule"
            det_review = False
        elif cls.classification_status == "NEEDS_REVIEW":
            det_merchant = raw_merchant.strip() or description.strip()[:200]
            det_cat = "Uncategorized"
            det_conf = float(cls.confidence)
            det_method = "needs_review_rule"
            det_review = True
            uncertainty.append("Transaction direction is ambiguous; manual user confirmation required.")
        else:
            clean_m, auth_cat, conf_dec, det_method, det_review = resolve_merchant_and_category(
                description=description,
                raw_merchant=raw_merchant or description,
                transaction_type=cls.transaction_type,
                db=db,
                user_id=uid,
            )
            det_merchant = clean_m
            det_cat = auth_cat
            det_conf = float(conf_dec)
            evidence.append(f"deterministic_category:{det_method}")

        authoritative_facts = {
            "amount": float(abs(raw_amount)) if raw_amount is not None else float(debit or credit or Decimal("0.00")),
            "currency": (currency or "USD").upper(),
            "transaction_type": cls.transaction_type,
            "classification_status": cls.classification_status,
            "is_transfer": cls.is_transfer,
            "is_refund": cls.is_refund,
            "authoritative_category": det_cat,
            "normalized_merchant": det_merchant,
        }

        # 2. FINORA ML Signal (strictly shadow mode)
        amt_float = authoritative_facts["amount"]
        ml_raw = run_shadow_prediction_v2(
            description=description,
            authoritative_category=det_cat,
            transaction_type=cls.transaction_type,
            amount=amt_float,
            user_id=uid,
        )
        ml_signal: MLSignal | None = None
        if ml_raw is not None:
            ml_conf = ml_raw.get("confidence")
            ml_cat = ml_raw.get("predicted_category")
            abstained = ml_cat is None or ml_cat == "Uncategorized" or (ml_conf is not None and ml_conf < 0.60)
            ml_signal = MLSignal(
                model_version=str(ml_raw.get("model_version") or settings.shadow_v2_model_version),
                status=str(ml_raw.get("status") or "unknown"),
                predicted_category=ml_cat,
                confidence=float(ml_conf) if ml_conf is not None else None,
                abstained=abstained,
                is_valid_taxonomy=bool(ml_raw.get("is_valid_taxonomy", False)),
                shadow_only=True,
            )
            if ml_cat and det_cat != "Uncategorized" and ml_cat != det_cat:
                conflicts.append(
                    ConflictRecord(
                        field="category",
                        source_a="deterministic",
                        value_a=det_cat,
                        source_b=f"ml:{ml_signal.model_version}",
                        value_b=ml_cat,
                        resolution="Preserved deterministic category; ML remains shadow-only.",
                    )
                )

        # 3. Determine if Gemini is needed (only for ambiguous / Uncategorized non-transfer items)
        ai_signal: AIInterpretationSignal | None = None
        provider = ai_provider_override or get_ai_provider()
        needs_ai = allow_ai and det_cat == "Uncategorized" and not cls.is_transfer
        suggested_cat = det_cat
        suggested_merchant = det_merchant
        final_conf: float | None = det_conf
        requires_review = det_review

        if needs_ai:
            if not provider.is_configured():
                ai_signal = AIInterpretationSignal(
                    provider=provider.provider_name,
                    model=provider.model_name,
                    status="unavailable",
                )
                uncertainty.append("AI provider unconfigured; deterministic fallback retained.")
            else:
                before_hits = provider.stats.cache_hits if hasattr(provider, "stats") else 0
                before_rl = provider.stats.rate_limited if hasattr(provider, "stats") else 0
                ai_res = provider.interpret_transaction(
                    description=description,
                    raw_merchant=raw_merchant,
                    payment_method=payment_method,
                    deterministic_type=cls.classification_status,
                    user_id=uid,
                )
                after_hits = provider.stats.cache_hits if hasattr(provider, "stats") else 0
                after_rl = provider.stats.rate_limited if hasattr(provider, "stats") else 0
                if ai_res is None:
                    status_str = "rate_limited" if after_rl > before_rl else "error"
                    ai_signal = AIInterpretationSignal(
                        provider=provider.provider_name,
                        model=provider.model_name,
                        status=status_str,
                    )
                    warnings.append(f"AI interpretation unavailable ({status_str}); deterministic fallback used.")
                    uncertainty.append("Ambiguous transaction could not be interpreted by AI.")
                    requires_review = True
                else:
                    ai_signal = AIInterpretationSignal(
                        provider=provider.provider_name,
                        model=provider.model_name,
                        status="success",
                        category=ai_res.category,
                        normalized_merchant=ai_res.normalized_merchant,
                        semantic_hint=ai_res.semantic_hint,
                        confidence=ai_res.confidence,
                        reasoning=ai_res.reasoning,
                        cached=after_hits > before_hits,
                    )
                    evidence.append(f"ai:{provider.provider_name}:{provider.model_name}:{ai_res.reasoning}")

                    # Never allow AI semantic_hint to overwrite authoritative direction
                    if ai_res.semantic_hint != cls.classification_status:
                        conflicts.append(
                            ConflictRecord(
                                field="transaction_direction",
                                source_a="deterministic",
                                value_a=cls.classification_status,
                                source_b=f"ai:{provider.provider_name}",
                                value_b=ai_res.semantic_hint,
                                resolution="Preserved authoritative deterministic direction.",
                            )
                        )
                    if ml_signal and ml_signal.predicted_category and ml_signal.predicted_category != ai_res.category:
                        conflicts.append(
                            ConflictRecord(
                                field="category",
                                source_a=f"ml:{ml_signal.model_version}",
                                value_a=ml_signal.predicted_category,
                                source_b=f"ai:{provider.provider_name}",
                                value_b=ai_res.category,
                                resolution="Conflict preserved; manual review flagged if confidence is low.",
                            )
                        )

                    if ai_res.confidence >= 0.75 and ai_res.category != "Uncategorized" and cls.classification_status != "NEEDS_REVIEW":
                        suggested_cat = ai_res.category
                        if ai_res.normalized_merchant and not raw_merchant.strip():
                            suggested_merchant = ai_res.normalized_merchant
                        final_conf = round(ai_res.confidence, 2)
                        requires_review = False
                    else:
                        requires_review = True
                        final_conf = round(ai_res.confidence, 2)
                        uncertainty.append("AI suggestion confidence below threshold or transaction needs review.")
        else:
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="skipped",
            )

        return OrchestratedIntelligenceResponse(
            request_id=req_id,
            intelligence_type="transaction_interpretation",
            result={
                "classification_status": cls.classification_status,
                "suggested_category": suggested_cat,
                "suggested_merchant": suggested_merchant,
                "is_hypothetical": False,
            },
            authoritative_facts=authoritative_facts,
            ml_prediction=ml_signal,
            ai_interpretation=ai_signal,
            evidence=evidence,
            confidence=final_conf,
            uncertainty=uncertainty,
            conflicts=conflicts,
            warnings=warnings,
            requires_review=requires_review,
            source_provenance=self._provenance(
                uid,
                ml_version=ml_signal.model_version if ml_signal else None,
                ai_provider=provider if needs_ai else None,
            ),
        )

    def orchestrate_financial_overview(
        self,
        db: Session,
        user_id: int | None,
        start_date: date | None = None,
        end_date: date | None = None,
        currency: str | None = None,
        include_ai_summary: bool = False,
        ai_provider_override: AIProvider | None = None,
    ) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        today = date.today()
        s_date = start_date or today.replace(day=1)
        e_date = end_date or today

        from .overview_cashflow import get_cash_flow_forecast, get_overview_intelligence

        ov_intel = get_overview_intelligence(db, uid, start_date=s_date, end_date=e_date, currency=currency)
        ov = analytics(db, s_date, e_date, user_id=uid)
        cf = calculate_cash_flow_summary(db, user_id=uid)
        sts = calculate_deterministic_safe_to_spend(db, user_id=uid)
        health = calculate_deterministic_health_score(db, user_id=uid, currency=currency)
        forecast = get_cash_flow_forecast(db, uid, currency=currency)

        uncertainty: list[str] = []
        warnings: list[str] = []
        if not ov_intel["account_balances"].get("verified", False):
            uncertainty.append("No linked bank accounts; opening/liquid account balances are unavailable.")
        if ov_intel.get("mixed_currency"):
            warnings.append("Mixed currencies detected; top-level cross-currency totals are withheld. See by_currency.")
        if (ov_intel.get("needs_review_count") or 0) > 0:
            uncertainty.append(f"{ov_intel['needs_review_count']} NEEDS_REVIEW transactions excluded from trusted totals.")
        if health.get("status") == "insufficient_data":
            uncertainty.append("Financial Health Score unavailable due to insufficient data or mixed currencies.")

        evidence_refs = ["authoritative_sql_ledger:overview", "authoritative_ledger:safe_to_spend", "authoritative_sql_ledger:forecast"]
        for rec in ov_intel.get("upcoming_recurring_commitments", [])[:3]:
            if rec.get("supporting_transaction_id"):
                evidence_refs.append(f"transaction:{rec['supporting_transaction_id']}")

        facts = {
            "overview": ov,
            "overview_intelligence": ov_intel,
            "cash_flow_30d": cf,
            "safe_to_spend": sts,
            "health_score": health.get("score"),
            "health_grade": health.get("grade"),
            "health_status": health.get("status"),
            "forecast": forecast,
        }

        provider = ai_provider_override or get_ai_provider()
        ai_signal: AIInterpretationSignal | None = None
        if include_ai_summary and provider.is_configured() and not ov_intel.get("mixed_currency"):
            summary_ctx = {
                "period": f"{s_date.isoformat()} to {e_date.isoformat()}",
                "currency": ov_intel.get("currency"),
                "income": ov_intel.get("total_income"),
                "gross_expenses": ov_intel.get("gross_expenses"),
                "refunds": ov_intel.get("refunds"),
                "net_expenses": ov_intel.get("net_expenses"),
                "net_cash_flow": ov_intel.get("net_cash_flow"),
                "top_categories": ov_intel.get("top_categories", [])[:3],
                "period_over_period": ov_intel.get("period_over_period"),
                "safe_to_spend_daily": sts.get("safe_to_spend_daily"),
                "account_balance_known": ov_intel["account_balances"].get("verified"),
                "supporting_refs": evidence_refs,
            }
            txt = provider.generate_grounded_summary(
                "Explain why spending changed, summarize key cash-flow patterns, and compare against the previous period using only the provided facts.",
                summary_ctx,
            )
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="success" if txt else "error",
                summary_text=txt,
            )
        elif include_ai_summary and not provider.is_configured():
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="unavailable",
                summary_text=None,
            )

        return OrchestratedIntelligenceResponse(
            request_id=str(uuid.uuid4()),
            intelligence_type="financial_overview",
            result={"summary": facts, "is_hypothetical": False},
            authoritative_facts=facts,
            ai_interpretation=ai_signal,
            evidence=evidence_refs,
            confidence=None,
            uncertainty=uncertainty,
            warnings=warnings,
            requires_review=(ov_intel.get("needs_review_count") or 0) > 0,
            source_provenance=self._provenance(uid, ai_provider=provider if include_ai_summary else None),
        )

    def orchestrate_budget_assessment(
        self,
        db: Session,
        user_id: int | None,
        currency: str | None = None,
        include_ai_summary: bool = False,
        ai_provider_override: AIProvider | None = None,
    ) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        from .budget_intelligence import get_budget_intelligence

        intel = get_budget_intelligence(db, user_id=uid, currency=currency)
        evidence_refs = ["authoritative_sql_ledger:budgets"]
        for b in intel.get("budgets", []):
            for tid in b.get("supporting_transaction_ids", []):
                evidence_refs.append(f"transaction:{tid}")

        uncertainty: list[str] = []
        warnings: list[str] = []
        if intel.get("status") == "empty":
            uncertainty.append("No budgets configured for this user/currency.")
        if intel.get("mixed_currency"):
            warnings.append("Mixed currencies detected across budgets; top-level cross-currency totals are withheld.")
        for b in intel.get("budgets", []):
            if b.get("over_budget"):
                warnings.append(f"Budget exceeded for {b['category']} ({b['currency']}).")
            elif b.get("budget_appears_unrealistic"):
                uncertainty.append(f"Budget limit for {b['category']} is >25% below 90-day historical monthly average.")

        provider = ai_provider_override or get_ai_provider()
        ai_signal: AIInterpretationSignal | None = None
        if include_ai_summary and provider.is_configured() and intel.get("status") == "ok" and not intel.get("mixed_currency"):
            ctx = {
                "currency": intel.get("currency"),
                "summary": intel.get("summary"),
                "budgets": [
                    {
                        "category": b["category"],
                        "limit": b["limit_amount"],
                        "actual_spending": b["actual_spending"],
                        "projected_end": b["projected_period_end_spending"],
                        "projected_overspend": b["projected_overspending"],
                        "historical_monthly_avg": b["historical_monthly_avg"],
                        "unrealistic": b["budget_appears_unrealistic"],
                        "adherence": b["adherence_status"],
                        "supporting_transaction_ids": b["supporting_transaction_ids"],
                    }
                    for b in intel.get("budgets", [])
                ],
            }
            txt = provider.generate_grounded_summary(
                "Explain budget status, which categories are exceeding or projected to exceed limits, whether any budget appears unrealistic vs history, and concrete expense reduction opportunities using only the provided facts.",
                ctx,
            )
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="success" if txt else "error",
                summary_text=txt,
            )
        elif include_ai_summary and not provider.is_configured():
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="unavailable",
                summary_text=None,
            )

        return OrchestratedIntelligenceResponse(
            request_id=str(uuid.uuid4()),
            intelligence_type="budget_assessment",
            result={"budget_intelligence": intel, "is_hypothetical": False},
            authoritative_facts={"budget_intelligence": intel},
            ai_interpretation=ai_signal,
            evidence=evidence_refs,
            confidence=None,
            uncertainty=uncertainty,
            warnings=warnings,
            requires_review=False,
            source_provenance=self._provenance(uid, ai_provider=provider if include_ai_summary else None),
        )

    def orchestrate_safe_to_spend_assessment(
        self,
        db: Session,
        user_id: int | None,
        currency: str | None = None,
        include_ai_summary: bool = False,
        ai_provider_override: AIProvider | None = None,
    ) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        sts = calculate_deterministic_safe_to_spend(db, user_id=uid, currency=currency)
        uncertainty: list[str] = []
        warnings: list[str] = []
        if not sts.get("account_balance_known"):
            uncertainty.append("No linked bank accounts; verified account liquidity is unavailable (null).")
        if sts.get("mixed_currency"):
            warnings.append("Mixed currencies detected; specify a currency filter for Safe-to-Spend headroom.")

        provider = ai_provider_override or get_ai_provider()
        ai_signal: AIInterpretationSignal | None = None
        if include_ai_summary and provider.is_configured() and not sts.get("mixed_currency"):
            txt = provider.generate_grounded_summary(
                "Explain Safe-to-Spend daily/monthly discretionary headroom, unpaid vs paid recurring commitments, and whether account liquidity is verified using only the provided facts.",
                sts,
            )
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="success" if txt else "error",
                summary_text=txt,
            )
        elif include_ai_summary and not provider.is_configured():
            ai_signal = AIInterpretationSignal(
                provider=provider.provider_name,
                model=provider.model_name,
                status="unavailable",
                summary_text=None,
            )

        return OrchestratedIntelligenceResponse(
            request_id=str(uuid.uuid4()),
            intelligence_type="safe_to_spend",
            result={"safe_to_spend": sts, "is_hypothetical": False},
            authoritative_facts={"safe_to_spend": sts},
            ai_interpretation=ai_signal,
            evidence=["authoritative_ledger:safe_to_spend"],
            confidence=None,
            uncertainty=uncertainty,
            warnings=warnings,
            requires_review=False,
            source_provenance=self._provenance(uid, ai_provider=provider if include_ai_summary else None),
        )

    def orchestrate_insights_summary(self, db: Session, user_id: int | None) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        txs = get_user_transactions(db, uid)
        exp_rows = [
            {"date": t.transaction_date, "amount": t.amount, "merchant": t.merchant, "description": t.description, "category": t.category}
            for t in txs
            if t.transaction_type == "expense" and not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"
        ]
        recurring = analyze_recurring_intelligence(exp_rows)
        return OrchestratedIntelligenceResponse(
            request_id=str(uuid.uuid4()),
            intelligence_type="insights_summary",
            result={"recurring_count": len(recurring), "is_hypothetical": False},
            authoritative_facts={"recurring_candidates": recurring[:20]},
            evidence=["recurring_intelligence:6_state"],
            uncertainty=[] if exp_rows else ["Insufficient expense history for recurring detection."],
            source_provenance=self._provenance(uid),
        )

    def orchestrate_goal_and_scenario(
        self,
        db: Session,
        user_id: int | None,
        simulation_params: dict[str, Any],
    ) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        goals = list(db.scalars(select(Goal).where(Goal.user_id == uid)).all())
        sim = run_deterministic_savings_simulation(simulation_params)
        return OrchestratedIntelligenceResponse(
            request_id=str(uuid.uuid4()),
            intelligence_type="goal_scenario",
            result={"simulation": sim, "is_hypothetical": True},
            authoritative_facts={"goal_count": len(goals)},
            evidence=["deterministic_simulator"],
            uncertainty=["Simulation uses hypothetical assumptions and is not guaranteed."],
            source_provenance=self._provenance(uid),
        )

    def orchestrate_orion_query(
        self,
        db: Session,
        user_id: int | None,
        question: str,
    ) -> OrchestratedIntelligenceResponse:
        uid = self._require_user(user_id)
        ans = aria_service.answer_query(question, db, uid)
        return OrchestratedIntelligenceResponse(
            request_id=str(uuid.uuid4()),
            intelligence_type="orion_query",
            result={"response": ans["response"], "suggested_followups": ans.get("suggested_followups", []), "is_hypothetical": False},
            authoritative_facts=ans.get("grounded_metrics", {}),
            evidence=[f"orion:{ans.get('provider', 'unknown')}"],
            source_provenance=self._provenance(uid),
        )

    def get_health_status(self) -> dict[str, Any]:
        provider = get_ai_provider()
        v1_loaded = get_shadow_model() is not None
        v2_loaded = get_shadow_model_v2() is not None
        ai_health = provider.health_check()
        return {
            "orchestrator": "ready",
            "deterministic_engine": "ready",
            "ml": {
                "v1_enabled": settings.shadow_mode_enabled,
                "v1_model": settings.shadow_model_version,
                "v1_available": v1_loaded,
                "v2_enabled": settings.shadow_v2_enabled,
                "v2_model": settings.shadow_v2_model_version,
                "v2_available": v2_loaded,
                "authority": "shadow_only",
            },
            "ai": ai_health,
        }


intelligence_orchestrator = IntelligenceOrchestrator()
