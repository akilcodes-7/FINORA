from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, EmailStr

# Auth Schemas
class UserRegister(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(default="", max_length=200)

class UserLogin(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str

class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

# Account Schemas
class AccountIn(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    type: str = Field(default="checking", max_length=50)  # checking, savings, high_yield_savings, investment, credit
    balance: Decimal = Field(default=Decimal("0.00"), max_digits=14, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    institution: str = Field(default="", max_length=200)
    mask: str = Field(default="••••", max_length=10)
    apr: Decimal | None = None

class AccountOut(AccountIn):
    user_id: int | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# Transaction Schemas
class TransactionIn(BaseModel):
    transaction_date: date
    description: str = Field(min_length=1, max_length=500)
    merchant: str = Field(default="", max_length=200)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    transaction_type: Literal["income", "expense"]
    category: str = Field(min_length=1, max_length=100)
    account_id: str | None = None
    account_name: str | None = None
    payment_method: str | None = None
    reference_id: str | None = Field(default=None, max_length=128)
    notes: str | None = None
    is_recurring: bool = False
    is_transfer: bool = False
    is_refund: bool = False
    transfer_account_id: str | None = None
    refund_of_transaction_id: int | None = None

class TransactionOut(TransactionIn):
    id: int
    user_id: int | None = None
    status: str = "completed"
    classification_status: str = "EXPENSE"
    subcategory: str | None = None
    classification_source: str | None = None
    is_business: bool = False
    ai_suggestion_status: str | None = None
    confidence: Decimal | None = None
    review_required: bool = False
    import_batch_id: int | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class TransactionCorrectionIn(BaseModel):
    clean_merchant: str | None = None
    category: str = Field(min_length=1, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    is_business: bool | None = None
    ai_action: Literal["confirm", "reject"] | None = None
    confirm_direction: Literal["INCOME", "EXPENSE", "TRANSFER", "REFUND"] | None = None
    apply_to_historical: bool = False

class BulkTransactionCorrectionIn(BaseModel):
    transaction_ids: list[int] = Field(min_length=1, max_length=200)
    clean_merchant: str | None = None
    category: str = Field(min_length=1, max_length=100)
    subcategory: str | None = Field(default=None, max_length=100)
    is_business: bool | None = None
    ai_action: Literal["confirm", "reject"] | None = None
    confirm_direction: Literal["INCOME", "EXPENSE", "TRANSFER", "REFUND"] | None = None
    apply_to_historical: bool = False

# Budget Schemas
class BudgetIn(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    limit_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    period: Literal["monthly", "weekly", "yearly"] = "monthly"

class BudgetOut(BudgetIn):
    id: int
    user_id: int | None = None
    actual_spending: Decimal
    remaining_amount: Decimal
    utilization_percentage: Decimal
    over_budget: bool
    warning: bool
    gross_spending: Decimal | None = None
    refund_amount: Decimal | None = None
    daily_velocity: Decimal | None = None
    monthly_velocity: Decimal | None = None
    projected_period_end_spending: Decimal | None = None
    projected_overspending: Decimal | None = None
    adherence_status: str | None = None

class BudgetScenarioIn(BaseModel):
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    expense_reduction_pct: Decimal = Field(default=Decimal("0.00"), ge=0, le=100, max_digits=5, decimal_places=2)
    extra_monthly_savings: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    recurring_adjustment: Decimal = Field(default=Decimal("0.00"), max_digits=14, decimal_places=2)
    budget_limit_overrides: dict[str, Decimal] = Field(default_factory=dict)

# Goal Schemas
class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    title: str | None = None
    category: str = Field(default="emergency", max_length=100)
    target_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    current_amount: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    target_date: date | None = None
    monthly_contribution: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2)
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["active", "completed", "paused"] = "active"

class GoalOut(GoalIn):
    id: int
    user_id: int | None = None
    remaining_amount: Decimal
    progress_percentage: Decimal
    required_monthly_savings: Decimal | None
    estimated_completion: date | None

class Contribution(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    notes: str | None = None

# Simulation Schemas
class SimulationItem(BaseModel):
    category: str
    current_monthly_spending: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    reduction_percentage: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)

class SimulationIn(BaseModel):
    categories: list[SimulationItem] = Field(min_length=1)
    projection_months: int = Field(default=12, ge=1, le=600)

class AriaAsk(BaseModel):
    question: str = Field(min_length=1, max_length=1000)

class ErrorResponse(BaseModel):
    detail: Any
