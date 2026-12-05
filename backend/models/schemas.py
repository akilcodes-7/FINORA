from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import date, datetime

class Transaction(BaseModel):
    id: str
    date: str
    amount: float
    description: str
    category: str
    merchant: str
    account_id: str
    account_name: str
    is_recurring: bool = False
    status: str = "completed"  # completed, pending
    tags: List[str] = []
    notes: Optional[str] = None

class Account(BaseModel):
    id: str
    name: str
    type: str  # checking, high_yield_savings, investment, credit
    balance: float
    institution: str
    mask: str
    apr: Optional[float] = None

class Goal(BaseModel):
    id: str
    title: str
    category: str  # emergency, investment, retirement, property, lifestyle
    target_amount: float
    current_amount: float
    target_date: str
    monthly_contribution: float
    priority: str = "medium"  # low, medium, high
    status: str = "active"  # active, completed, paused

class Subscription(BaseModel):
    id: str
    name: str
    category: str
    amount: float
    billing_cycle: str = "monthly"  # monthly, annual
    next_billing_date: str
    status: str = "active"  # active, flagged_unused, cancelled
    annual_cost: float
    detected_usage: str = "frequent"  # frequent, low, idle

class CategorySpend(BaseModel):
    category: str
    amount: float
    percentage: float
    previous_period_amount: float
    change_pct: float
    budget: float

class HealthScoreBreakdown(BaseModel):
    metric: str
    score: int  # 0 to 100
    weight: float
    status: str  # excellent, good, fair, needs_attention
    comment: str

class FinancialHealthScore(BaseModel):
    score: int  # 0 to 100
    grade: str  # A+, A, B, C, D
    summary: str
    breakdowns: List[HealthScoreBreakdown]
    strengths: List[str]
    growth_areas: List[str]

class SimulationRequest(BaseModel):
    current_savings: float = 48500.0
    monthly_income: float = 8500.0
    monthly_expenses: float = 4650.0
    extra_monthly_savings: float = 500.0
    annual_return_rate: float = 7.5  # percentage e.g. 7.5%
    inflation_rate: float = 2.5
    projection_months: int = 60
    expense_reduction_pct: float = 5.0
    major_purchase_amount: float = 0.0
    major_purchase_month: int = 0

class ProjectionMonth(BaseModel):
    month: int
    label: str
    baseline_balance: float
    simulated_balance: float
    baseline_invested_returns: float
    simulated_invested_returns: float
    inflation_adjusted_value: float

class SimulationResponse(BaseModel):
    projections: List[ProjectionMonth]
    projected_net_worth_diff: float
    months_to_financial_independence: int
    baseline_runway_months: float
    simulated_runway_months: float
    safe_to_spend_daily: float
    safe_to_spend_monthly: float
    recommendations: List[str]

class CashFlowSummary(BaseModel):
    total_income_30d: float
    total_expenses_30d: float
    net_cash_flow_30d: float
    savings_rate_pct: float
    safe_to_spend_today: float
    projected_month_end_balance: float
    burn_rate_daily: float
    runway_months: float

class AIChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, str]]] = None

class AIChatResponse(BaseModel):
    response: str
    grounded_metrics: Dict[str, Any] = Field(default_factory=dict)
    suggested_followups: List[str] = Field(default_factory=list)
    provider: str = "finora-deterministic-intelligence"
    timestamp: str
