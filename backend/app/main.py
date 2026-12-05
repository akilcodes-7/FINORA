from calendar import monthrange
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, List, Optional
import json
import os

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, select, func, or_, text
from sqlalchemy.orm import Session

from .core.config import settings
from .core.database import Base, engine, get_db
from .core.init_db import init_database
from .core.security import get_password_hash, verify_password, create_access_token
from .core.dependencies import SESSION_COOKIE_NAME, get_current_user, get_optional_current_user
from . import models
from .schemas import (
    UserRegister, UserLogin, UserOut, Token,
    AccountIn, AccountOut,
    TransactionIn, TransactionOut, TransactionCorrectionIn, BulkTransactionCorrectionIn,
    BudgetIn, BudgetOut, BudgetScenarioIn,
    GoalIn, GoalOut, Contribution,
    SimulationIn, AriaAsk
)
from .services import (
    analytics, category_spend, dedupe_key, categorize, import_csv, money
)
from .services.pipeline import (
    DuplicateTransactionError,
    ingest_transaction,
    reconcile_transaction_delete,
    reconcile_transaction_update,
    record_user_correction,
    resolve_merchant_and_category,
    compute_dedupe_key,
)
from .services.financial_core import (
    calculate_cash_flow_summary,
    calculate_deterministic_safe_to_spend,
    calculate_deterministic_health_score,
    run_deterministic_savings_simulation,
    get_user_accounts,
    get_user_transactions,
)
from .services.aria_copilot import aria_service

from .intelligence.recurring import detect_recurring
from .intelligence.anomalies import detect_large_transaction, detect_category_spike
from .intelligence.insights import rank_insights
from .intelligence.query import parse_financial_query
from .intelligence.aria_fallback import format_fallback
from .intelligence.behavior import analyze_behavior
from .intelligence.forecasting import forecast_month_end
from .intelligence.data_quality import assess_transaction_quality

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Validate security configuration before initializing database or serving traffic
    settings.validate_security_settings()
    # Initialize SQLite database with tables, migrations, and seed data
    init_database()
    yield

app = FastAPI(
    title="FINORA Financial Intelligence Platform API",
    version="1.0.0",
    description="Deterministic financial calculation engine, transaction intelligence pipeline, and ARIA copilot.",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "request_error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"detail": detail}, headers=exc.headers)

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "code": "validation_error",
                "message": "Request validation failed",
                "errors": jsonable_encoder(exc.errors()),
            }
        },
    )

def not_found(message: str = "Resource not found"):
    raise HTTPException(status_code=404, detail={"code": "not_found", "message": message})

def tx_out(t: models.Transaction) -> TransactionOut:
    return TransactionOut.model_validate(t)

# ==========================================
# 1. COMPATIBILITY ROUTES (/api/*)
# ==========================================

@app.get("/api/health")
def api_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        dialect = db.get_bind().dialect.name if db.get_bind() is not None else "unknown"
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail={"code": "database_unavailable", "message": "Database connectivity check failed"},
        ) from e
    return {
        "status": "healthy",
        "service": "Finora Financial Intelligence Core",
        "version": "1.0.0",
        "database": f"{dialect}_persistent",
    }

@app.get("/api/accounts")
def api_accounts(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    accounts = get_user_accounts(db, user_id)
    return [
        {
            "id": a.id,
            "name": a.name,
            "type": a.type,
            "balance": float(a.balance),
            "currency": getattr(a, "currency", "USD"),
            "institution": a.institution,
            "mask": a.mask,
            "apr": float(a.apr) if a.apr is not None else None,
        }
        for a in accounts
    ]

@app.get("/api/transactions")
def api_transactions(
    category: Optional[str] = None,
    account_id: Optional[str] = None,
    is_recurring: Optional[bool] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    user_id = current_user.id if current_user else None
    q = select(models.Transaction)
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    if category and category != "All":
        q = q.where(models.Transaction.category.ilike(f"%{category}%"))
    if account_id:
        q = q.where(models.Transaction.account_id == account_id)
    if is_recurring is not None:
        q = q.where(models.Transaction.is_recurring == is_recurring)
    if search:
        s = f"%{search}%"
        q = q.where(
            models.Transaction.description.ilike(s) |
            models.Transaction.merchant.ilike(s) |
            models.Transaction.category.ilike(s)
        )
    rows = db.scalars(q.order_by(models.Transaction.transaction_date.desc(), models.Transaction.id.desc())).all()
    return [
        {
            "id": str(t.id),
            "date": t.transaction_date.isoformat(),
            "amount": float(t.amount if t.transaction_type == "income" else -t.amount),
            "currency": getattr(t, "currency", "USD"),
            "transaction_type": t.transaction_type,
            "classification_status": getattr(t, "classification_status", "EXPENSE"),
            "description": t.description,
            "category": t.category,
            "merchant": t.merchant,
            "account_id": t.account_id,
            "account_name": t.account_name or "CSV Statement (Unlinked)",
            "payment_method": t.payment_method,
            "reference_id": t.reference_id,
            "is_recurring": t.is_recurring,
            "is_transfer": t.is_transfer,
            "is_refund": t.is_refund,
            "refund_of_transaction_id": t.refund_of_transaction_id,
            "status": t.status,
            "tags": [t.category.lower()] if t.category else [],
            "notes": t.notes or "",
        }
        for t in rows
    ]

@app.post("/api/transactions")
def api_create_transaction(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    user_id = current_user.id if current_user else None
    amt = abs(Decimal(str(payload.get("amount", "0"))))
    raw_amt = float(payload.get("amount", 0))
    t_type = "income" if raw_amt > 0 else "expense"
    try:
        t_date = date.fromisoformat(payload.get("date", date.today().isoformat()))
    except Exception:
        t_date = date.today()

    try:
        tx = ingest_transaction(
            db=db,
            tx_data={
                "transaction_date": t_date,
                "description": payload.get("description", "Transaction"),
                "merchant": payload.get("merchant", ""),
                "amount": amt,
                "transaction_type": t_type,
                "category": payload.get("category", "Uncategorized"),
                "account_id": payload.get("account_id"),
                "account_name": payload.get("account_name"),
                "notes": payload.get("notes"),
                "is_recurring": payload.get("is_recurring", False),
            },
            user_id=user_id,
            raise_on_duplicate=True,
        )
    except DuplicateTransactionError as e:
        raise HTTPException(409, detail={"code": "duplicate_transaction", "message": str(e)}) from e
    except PermissionError as e:
        raise HTTPException(403, detail={"code": "forbidden", "message": str(e)}) from e
    except ValueError as e:
        raise HTTPException(422, detail={"code": "invalid_transaction", "message": str(e)}) from e
    return {
        "id": str(tx.id),
        "date": tx.transaction_date.isoformat(),
        "amount": float(tx.amount if tx.transaction_type == "income" else -tx.amount),
        "description": tx.description,
        "category": tx.category,
        "merchant": tx.merchant,
        "account_id": tx.account_id or "acc_chk_01",
        "account_name": tx.account_name or "Operating Treasury",
        "is_recurring": tx.is_recurring,
        "status": tx.status,
        "tags": [tx.category.lower()] if tx.category else [],
        "notes": tx.notes or "",
    }

@app.get("/api/categories")
def api_categories(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    today = date.today()
    start = today.replace(day=1)
    prev_end = start - timedelta(days=1)
    prev_start = prev_end.replace(day=1)

    cur_spend = category_spend(db, start, today, user_id=user_id)
    prev_spend = {s["category"]: s["total_amount"] for s in category_spend(db, prev_start, prev_end, user_id=user_id)}
    
    budgets_q = select(models.Budget)
    if user_id is not None:
        budgets_q = budgets_q.where(models.Budget.user_id == user_id)
    budgets = {b.category: b.limit_amount for b in db.scalars(budgets_q).all()}

    results = []
    for s in cur_spend:
        cat = s["category"]
        amt = float(s["total_amount"])
        pct = float(s["percentage"])
        prev_amt = float(prev_spend.get(cat, Decimal("0.00")))
        chg = round((amt - prev_amt) / prev_amt * 100, 1) if prev_amt > 0 else 0.0
        budget_amt = float(budgets.get(cat, Decimal("1000.00")))
        results.append({
            "category": cat,
            "amount": amt,
            "percentage": pct,
            "previous_period_amount": prev_amt,
            "change_pct": chg,
            "budget": budget_amt,
        })
    return results

@app.get("/api/goals")
def api_goals(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    q = select(models.Goal)
    if user_id is not None:
        q = q.where(models.Goal.user_id == user_id)
    goals = list(db.scalars(q).all())
    return [
        {
            "id": f"goal_{g.id}",
            "title": g.title or g.name,
            "category": g.category,
            "target_amount": float(g.target_amount),
            "current_amount": float(g.current_amount),
            "target_date": g.target_date.isoformat() if g.target_date else "2027-01-01",
            "monthly_contribution": float(g.monthly_contribution),
            "priority": g.priority,
            "status": g.status,
        }
        for g in goals
    ]

@app.post("/api/goals")
def api_create_goal(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    user_id = current_user.id if current_user else None
    t_date = None
    if payload.get("target_date"):
        try:
            t_date = date.fromisoformat(payload["target_date"])
        except Exception:
            pass
    g = models.Goal(
        user_id=user_id,
        name=payload.get("title") or payload.get("name", "Goal"),
        title=payload.get("title") or payload.get("name", "Goal"),
        category=payload.get("category", "emergency"),
        target_amount=Decimal(str(payload.get("target_amount", 1000))),
        current_amount=Decimal(str(payload.get("current_amount", 0))),
        target_date=t_date,
        monthly_contribution=Decimal(str(payload.get("monthly_contribution", 100))),
        priority=payload.get("priority", "medium"),
        status=payload.get("status", "active"),
    )
    db.add(g)
    db.commit()
    db.refresh(g)
    return {
        "id": f"goal_{g.id}",
        "title": g.title,
        "category": g.category,
        "target_amount": float(g.target_amount),
        "current_amount": float(g.current_amount),
        "target_date": g.target_date.isoformat() if g.target_date else "2027-01-01",
        "monthly_contribution": float(g.monthly_contribution),
        "priority": g.priority,
        "status": g.status,
    }

@app.get("/api/subscriptions")
def api_subscriptions(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    txs = get_user_transactions(db, user_id)
    expense_txs = [
        {"date": t.transaction_date, "amount": t.amount, "merchant": t.merchant, "description": t.description, "category": t.category}
        for t in txs if t.transaction_type == "expense" and not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"
    ]
    detected = detect_recurring(expense_txs)
    if detected:
        return [
            {
                "id": f"sub_{idx+1}",
                "name": d["merchant"],
                "category": "Software" if "ai" in d["merchant"].lower() or "cloud" in d["merchant"].lower() else "Subscription",
                "amount": float(money(d["average_amount"])),
                "billing_cycle": d["frequency"],
                "next_billing_date": (date.today() + timedelta(days=14)).isoformat(),
                "status": "active",
                "annual_cost": float(money(d["annualized_cost"])),
                "detected_usage": "frequent",
            }
            for idx, d in enumerate(detected)
        ]
    recurring_flagged = [t for t in txs if t.transaction_type == "expense" and t.is_recurring and not t.is_transfer]
    return [
        {
            "id": f"sub_{t.id}",
            "name": t.merchant or t.description,
            "category": t.category,
            "amount": float(money(t.amount)),
            "billing_cycle": "monthly",
            "next_billing_date": (t.transaction_date + timedelta(days=30)).isoformat(),
            "status": "active",
            "annual_cost": float(money(t.amount * Decimal("12"))),
            "detected_usage": "frequent",
        }
        for t in recurring_flagged
    ]

@app.get("/api/financial-health")
def api_financial_health(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    return calculate_deterministic_health_score(db, user_id)

@app.get("/api/cash-flow")
def api_cash_flow(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    return calculate_cash_flow_summary(db, user_id)

@app.post("/api/simulate")
def api_simulate(params: dict, current_user: models.User = Depends(get_current_user)):
    return run_deterministic_savings_simulation(params)

@app.post("/api/chat")
def api_chat(payload: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    msg = payload.get("message", "")
    return aria_service.answer_query(msg, db, user_id)


# ==========================================
# 2. VERSIONED API ROUTES (/api/v1/*)
# ==========================================

# --- Auth Endpoints ---
@app.post("/api/v1/auth/register", response_model=UserOut, status_code=201)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    if db.scalar(select(models.User.id).where(models.User.email == payload.email)):
        raise HTTPException(409, detail={"code": "user_exists", "message": "A user with this email already exists"})
    user = models.User(
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        full_name=payload.full_name,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@app.post("/api/v1/auth/login")
def login(payload: UserLogin, request: Request, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(models.User).where(models.User.email == payload.email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "invalid_credentials", "message": "Incorrect email or password"}
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "user_inactive", "message": "User account is inactive"}
        )
    access_token = create_access_token(data={"sub": str(user.id), "email": user.email})
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=settings.is_production_like,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    if request.headers.get("x-session-mode", "").lower() == "cookie":
        return {"authenticated": True, "token_type": "cookie"}
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/api/v1/auth/logout")
def logout(response: Response):
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        samesite="lax",
        httponly=True,
        secure=settings.is_production_like,
    )
    return {"status": "logged_out"}

@app.get("/api/v1/auth/me", response_model=UserOut)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user

# --- Account Endpoints ---
@app.get("/api/v1/accounts", response_model=List[AccountOut])
def list_accounts_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    return get_user_accounts(db, user_id)

@app.post("/api/v1/accounts", response_model=AccountOut, status_code=201)
def create_account_v1(payload: AccountIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    if db.get(models.Account, payload.id):
        raise HTTPException(409, detail={"code": "account_exists", "message": "Account with this ID already exists"})
    acc = models.Account(**payload.model_dump(), user_id=user_id)
    db.add(acc)
    db.commit()
    db.refresh(acc)
    return acc

@app.get("/api/v1/accounts/{account_id}", response_model=AccountOut)
def get_account_v1(account_id: str, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    acc = db.get(models.Account, account_id)
    if not acc:
        not_found("Account not found")
    if acc.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied to this account"})
    return acc

@app.delete("/api/v1/accounts/{account_id}", status_code=204)
def delete_account_v1(account_id: str, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    acc = db.get(models.Account, account_id)
    if not acc:
        not_found("Account not found")
    if acc.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied to this account"})
    db.delete(acc)
    db.commit()

# --- Transaction Endpoints ---
@app.get("/api/v1/transactions")
def list_transactions_v1(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    search: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
    merchant: str | None = None,
    transaction_type: str | None = None,
    account_id: str | None = None,
    review_required: bool | None = None,
    sort: str = "transaction_date",
    order: str = "desc"
):
    if sort not in {"transaction_date", "amount", "merchant", "category", "created_at"} or order not in {"asc", "desc"}:
        raise HTTPException(422, detail={"code": "invalid_sort", "message": "Unsupported sort field or order"})
    
    user_id = current_user.id if current_user else None
    q = select(models.Transaction)
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    if start_date:
        q = q.where(models.Transaction.transaction_date >= start_date)
    if end_date:
        q = q.where(models.Transaction.transaction_date <= end_date)
    if category:
        q = q.where(models.Transaction.category.ilike(f"%{category}%"))
    if merchant:
        q = q.where(models.Transaction.merchant.ilike(f"%{merchant}%"))
    if account_id:
        q = q.where(models.Transaction.account_id == account_id)
    if review_required is not None:
        q = q.where(models.Transaction.review_required == review_required)
    if transaction_type:
        if transaction_type not in ("income", "expense"):
            raise HTTPException(422, detail={"code": "invalid_type", "message": "transaction_type must be income or expense"})
        q = q.where(models.Transaction.transaction_type == transaction_type)
    if search:
        s = f"%{search}%"
        q = q.where(models.Transaction.description.ilike(s) | models.Transaction.merchant.ilike(s))
    
    total = len(db.scalars(q).all())
    col = getattr(models.Transaction, sort)
    q = q.order_by(col.desc() if order == "desc" else col.asc()).offset((page - 1) * page_size).limit(page_size)
    return {
        "items": [tx_out(t) for t in db.scalars(q).all()],
        "page": page,
        "page_size": page_size,
        "total": total,
        "pages": (total + page_size - 1) // page_size
    }

@app.post("/api/v1/transactions", response_model=TransactionOut, status_code=201)
def create_transaction_v1(payload: TransactionIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id
    try:
        tx = ingest_transaction(db=db, tx_data=payload.model_dump(), user_id=user_id, raise_on_duplicate=True)
    except DuplicateTransactionError as e:
        raise HTTPException(409, detail={"code": "duplicate_transaction", "message": str(e)}) from e
    except PermissionError as e:
        raise HTTPException(403, detail={"code": "forbidden", "message": str(e)}) from e
    except ValueError as e:
        raise HTTPException(422, detail={"code": "invalid_transaction", "message": str(e)}) from e
    return tx

@app.post("/api/v1/transactions/import")
async def import_transactions_v1(
    file: UploadFile = File(...),
    currency: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(415, detail={"code": "invalid_file_type", "message": "Upload a .csv file"})
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(413, detail={"code": "file_too_large", "message": "CSV exceeds the configured upload limit"})
    try:
        user_id = current_user.id if current_user else None
        return import_csv(db, file.filename, data, user_id=user_id, default_currency=currency)
    except ValueError as e:
        raise HTTPException(422, detail={"code": "invalid_csv", "message": str(e)}) from e

@app.get("/api/v1/transactions/summary")
def transactions_summary_v1(
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.transaction_analytics import get_transactions_summary
    return get_transactions_summary(
        db=db,
        user_id=current_user.id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
    )


@app.get("/api/v1/transactions/merchants")
def transactions_merchants_v1(
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.transaction_analytics import get_merchant_summaries
    return get_merchant_summaries(
        db=db,
        user_id=current_user.id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
        search=search,
        limit=limit,
    )


@app.get("/api/v1/transactions/merchants/{merchant_name}")
def transaction_merchant_detail_v1(
    merchant_name: str,
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.transaction_analytics import get_merchant_detail
    detail = get_merchant_detail(
        db=db,
        user_id=current_user.id,
        merchant_name=merchant_name,
        currency=currency,
    )
    if not detail:
        not_found("Merchant not found")
    return detail


@app.get("/api/v1/transactions/payment-rails")
def transactions_payment_rails_v1(
    currency: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.transaction_analytics import get_payment_rail_breakdown
    return get_payment_rail_breakdown(
        db=db,
        user_id=current_user.id,
        currency=currency,
        start_date=start_date,
        end_date=end_date,
    )


@app.get("/api/v1/transactions/review-queue")
def review_queue(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    q = select(models.Transaction).where(
        (models.Transaction.review_required == True) | (models.Transaction.classification_status == "NEEDS_REVIEW")
    )
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    rows = db.scalars(q.order_by(models.Transaction.transaction_date.desc())).all()
    return {"items": [tx_out(t) for t in rows], "count": len(rows)}


def _apply_correction_to_tx(
    tx: models.Transaction,
    payload: TransactionCorrectionIn | BulkTransactionCorrectionIn,
) -> str:
    from .services.pipeline import derive_subcategory
    clean_merchant = payload.clean_merchant or tx.merchant
    tx.merchant = clean_merchant
    tx.category = payload.category
    tx.subcategory = payload.subcategory if payload.subcategory is not None else derive_subcategory(payload.category, tx.description, clean_merchant)
    if payload.is_business is not None:
        tx.is_business = payload.is_business
    if payload.ai_action == "confirm":
        tx.ai_suggestion_status = "confirmed"
    elif payload.ai_action == "reject":
        tx.ai_suggestion_status = "rejected"
    if payload.confirm_direction is not None:
        d_upper = payload.confirm_direction.upper()
        tx.classification_status = d_upper
        if d_upper == "INCOME":
            tx.transaction_type = "income"
            tx.is_transfer = False
            tx.is_refund = False
        elif d_upper == "EXPENSE":
            tx.transaction_type = "expense"
            tx.is_transfer = False
            tx.is_refund = False
        elif d_upper == "TRANSFER":
            tx.is_transfer = True
            tx.is_refund = False
        elif d_upper == "REFUND":
            tx.is_refund = True
            tx.is_transfer = False
    elif tx.classification_status == "NEEDS_REVIEW":
        tx.classification_status = "INCOME" if tx.transaction_type == "income" else "EXPENSE"
    tx.classification_source = "user_correction"
    tx.confidence = Decimal("1.00")
    tx.review_required = False
    return clean_merchant


@app.post("/api/v1/transactions/bulk-correct")
def bulk_correct_transactions(
    payload: BulkTransactionCorrectionIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    txs = db.scalars(
        select(models.Transaction).where(models.Transaction.id.in_(payload.transaction_ids))
    ).all()
    tx_map = {t.id: t for t in txs}
    missing = [tid for tid in payload.transaction_ids if tid not in tx_map]
    if missing:
        not_found(f"Transactions not found: {missing}")
    for t in txs:
        if t.user_id != current_user.id:
            raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})

    updated = []
    for tid in payload.transaction_ids:
        tx = tx_map[tid]
        clean_merchant = _apply_correction_to_tx(tx, payload)
        record_user_correction(
            db=db,
            raw_merchant=tx.description,
            clean_merchant=clean_merchant,
            category=payload.category,
            transaction_type=tx.transaction_type,
            user_id=current_user.id,
            apply_to_historical=payload.apply_to_historical,
        )
        updated.append(tx)
    db.commit()
    for tx in updated:
        db.refresh(tx)
    return {"updated_count": len(updated), "items": [tx_out(t) for t in updated]}


@app.post("/api/v1/transactions/{transaction_id}/correct")
def correct_transaction(
    transaction_id: int,
    payload: TransactionCorrectionIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    tx = db.get(models.Transaction, transaction_id)
    if not tx:
        not_found("Transaction not found")
    user_id = current_user.id if current_user else tx.user_id
    if tx.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})

    clean_merchant = _apply_correction_to_tx(tx, payload)

    record_user_correction(
        db=db,
        raw_merchant=tx.description,
        clean_merchant=clean_merchant,
        category=payload.category,
        transaction_type=tx.transaction_type,
        user_id=user_id,
        apply_to_historical=payload.apply_to_historical,
    )
    db.commit()
    db.refresh(tx)
    return tx_out(tx)


@app.get("/api/v1/transactions/{transaction_id}/intelligence")
def get_transaction_intelligence_v1(
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    t = db.get(models.Transaction, transaction_id)
    if not t:
        not_found("Transaction not found")
    if t.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})

    from .intelligence.merchants import resolve_merchant_identity
    resolved = resolve_merchant_identity(description=t.description or "", raw_merchant=t.merchant or "")
    desc_u = (t.description or "").upper()
    inferred_rail = next(
        (rail for rail in ("UPI", "IMPS", "NEFT", "RTGS", "POS", "ATM", "BILLPAY", "ACH", "CARD") if rail in desc_u),
        None,
    )
    norm_info = {
        "normalized": resolved.normalized,
        "canonical": resolved.canonical,
        "is_known": resolved.is_known,
        "method": resolved.method,
        "payment_rail": t.payment_method or inferred_rail,
    }

    shadow = db.scalar(
        select(models.ShadowPredictionLog)
        .where(models.ShadowPredictionLog.transaction_id == t.id)
        .order_by(models.ShadowPredictionLog.id.desc())
    )
    ml_prediction = None
    if shadow:
        ml_prediction = {
            "predicted_category": shadow.predicted_category,
            "confidence": float(shadow.confidence) if shadow.confidence is not None else None,
            "model_version": shadow.model_version,
            "agreed_with_authoritative": shadow.ml_matches_authoritative,
        }

    gemini_evidence = None
    if t.notes and (t.notes.startswith("hybrid_ai:") or t.notes.startswith("ai_low_conf:")):
        gemini_evidence = {
            "summary": t.notes,
            "suggestion_status": t.ai_suggestion_status,
        }

    return {
        "transaction_id": t.id,
        "transaction_date": t.transaction_date.isoformat(),
        "original_narration": t.description,
        "normalized_merchant": t.merchant,
        "merchant_normalization": norm_info,
        "amount": float(t.amount),
        "currency": t.currency,
        "transaction_type": t.transaction_type,
        "direction": t.classification_status,
        "category": t.category,
        "subcategory": t.subcategory,
        "is_business": bool(t.is_business),
        "payment_rail": t.payment_method or norm_info.get("payment_rail"),
        "account_id": t.account_id,
        "account_name": t.account_name,
        "reference_id": t.reference_id,
        "refund_linkage": {
            "is_refund": bool(t.is_refund),
            "refund_of_transaction_id": t.refund_of_transaction_id,
        },
        "is_transfer": bool(t.is_transfer),
        "is_recurring": bool(t.is_recurring),
        "ml_prediction": ml_prediction,
        "gemini_evidence": gemini_evidence,
        "ai_suggestion_status": t.ai_suggestion_status,
        "review_status": {
            "review_required": bool(t.review_required),
            "needs_direction_review": t.classification_status == "NEEDS_REVIEW",
        },
        "confidence": float(t.confidence) if t.confidence is not None else None,
        "classification_source": t.classification_source,
        "provenance": {
            "classification_source": t.classification_source,
            "evidence_note": t.notes,
            "import_batch_id": t.import_batch_id,
        },
    }

@app.get("/api/v1/transactions/{transaction_id}", response_model=TransactionOut)
def get_transaction_v1(transaction_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    t = db.get(models.Transaction, transaction_id)
    if not t:
        not_found()
    if t.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    return t

@app.put("/api/v1/transactions/{transaction_id}", response_model=TransactionOut)
def update_transaction_v1(transaction_id: int, payload: TransactionIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    t = db.get(models.Transaction, transaction_id)
    if not t:
        not_found()
    if t.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    try:
        return reconcile_transaction_update(db=db, tx=t, new_data=payload.model_dump(), user_id=current_user.id)
    except PermissionError as e:
        raise HTTPException(403, detail={"code": "forbidden", "message": str(e)}) from e
    except ValueError as e:
        raise HTTPException(422, detail={"code": "invalid_transaction", "message": str(e)}) from e

@app.delete("/api/v1/transactions/{transaction_id}", status_code=204)
def delete_transaction_v1(transaction_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    t = db.get(models.Transaction, transaction_id)
    if not t:
        not_found()
    if t.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    reconcile_transaction_delete(db=db, tx=t, user_id=current_user.id)

# --- Analytics Endpoints ---
@app.get("/api/v1/analytics/overview")
def overview(
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date: date = Query(default_factory=date.today),
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if end_date < start_date:
        raise HTTPException(422, detail={"code": "invalid_date_range", "message": "end_date must be on or after start_date"})
    user_id = current_user.id if current_user else None
    from .services.overview_cashflow import get_overview_intelligence
    intel = get_overview_intelligence(db, user_id=user_id, start_date=start_date, end_date=end_date, currency=currency)
    trusted_count = (
        intel["transaction_count"]
        - intel["counts_by_status"].get("TRANSFER", 0)
        - intel["counts_by_status"].get("NEEDS_REVIEW", 0)
    )
    # Preserve legacy fields from analytics() alongside Phase 3 intelligence fields
    return {
        "start_date": start_date,
        "end_date": end_date,
        "total_income": intel["total_income"],
        "gross_expenses": intel["gross_expenses"],
        "total_expenses": intel["net_expenses"],
        "net_expenses": intel["net_expenses"],
        "refund_total": intel["refunds"],
        "net_savings": intel["net_cash_flow"],
        "net_cash_flow": intel["net_cash_flow"],
        "savings_rate": intel["savings_rate_pct"],
        "transaction_count": trusted_count,
        "total_ledger_entries": intel["transaction_count"],
        "uncategorized_count": intel["uncategorized_count"],
        "needs_review_count": intel["needs_review_count"],
        "balance": intel["account_balances"].get("liquid_balance"),
        "account_balances": intel["account_balances"],
        "upcoming_recurring_commitments": intel["upcoming_recurring_commitments"],
        "top_categories": intel["top_categories"],
        "top_merchants": intel["top_merchants"],
        "period_over_period": intel["period_over_period"],
        "by_currency": intel["by_currency"],
        "currency": intel["currency"],
        "currencies": intel["currencies"],
        "mixed_currency": intel["mixed_currency"],
        "currency_note": (
            f"Multiple currencies present ({', '.join(intel['currencies'])}); no exchange-rate conversion is available."
            if intel["mixed_currency"] else None
        ),
        "missing_data": intel["missing_data"],
        "provenance": intel["provenance"],
    }


@app.get("/api/v1/analytics/overview/intelligence")
def overview_intelligence_v1(
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date: date = Query(default_factory=date.today),
    currency: str | None = None,
    include_ai_summary: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if end_date < start_date:
        raise HTTPException(422, detail={"code": "invalid_date_range", "message": "end_date must be on or after start_date"})
    from .services.intelligence_orchestrator import intelligence_orchestrator
    res = intelligence_orchestrator.orchestrate_financial_overview(
        db=db,
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
        include_ai_summary=include_ai_summary,
    )
    return res.model_dump()


@app.get("/api/v1/analytics/spending-by-category")
def spending(
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date: date = Query(default_factory=date.today),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if end_date < start_date:
        raise HTTPException(422, detail={"code": "invalid_date_range", "message": "end_date must be on or after start_date"})
    user_id = current_user.id if current_user else None
    return category_spend(db, start_date, end_date, user_id=user_id)

@app.get("/api/v1/analytics/cash-flow")
def cash_flow(
    group_by: str = "month",
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date: date = Query(default_factory=date.today),
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if group_by not in {"day", "week", "month"}:
        raise HTTPException(422, detail={"code": "invalid_group", "message": "group_by must be day, week, or month"})
    if end_date < start_date:
        raise HTTPException(422, detail={"code": "invalid_date_range", "message": "end_date must be on or after start_date"})
    user_id = current_user.id if current_user else None
    from .services.overview_cashflow import get_cash_flow_intelligence
    cf = get_cash_flow_intelligence(db, user_id=user_id, group_by=group_by, start_date=start_date, end_date=end_date, currency=currency)
    if cf["mixed_currency"] and not currency:
        # Flatten currency-tagged buckets so mixed-currency rows are never summed together
        combined = []
        for ccy_rows in cf["series_by_currency"].values():
            combined.extend(ccy_rows)
        return sorted(combined, key=lambda x: (x["period"], x["currency"]))
    return cf["series"]


@app.get("/api/v1/analytics/cash-flow/intelligence")
def cash_flow_intelligence_v1(
    group_by: str = "month",
    start_date: date = Query(default_factory=lambda: date.today().replace(day=1)),
    end_date: date = Query(default_factory=date.today),
    currency: str | None = None,
    include_ai_summary: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if group_by not in {"day", "week", "month"}:
        raise HTTPException(422, detail={"code": "invalid_group", "message": "group_by must be day, week, or month"})
    if end_date < start_date:
        raise HTTPException(422, detail={"code": "invalid_date_range", "message": "end_date must be on or after start_date"})
    from .services.overview_cashflow import get_cash_flow_intelligence
    cf = get_cash_flow_intelligence(
        db=db,
        user_id=current_user.id,
        group_by=group_by,
        start_date=start_date,
        end_date=end_date,
        currency=currency,
    )
    ai_summary = None
    if include_ai_summary and not cf["mixed_currency"]:
        from .services.ai_provider import get_ai_provider
        provider = get_ai_provider()
        if provider.is_configured():
            txt = provider.generate_grounded_summary(
                "Summarize cash-flow movements, top category/merchant drivers, and period-over-period changes using only the provided facts.",
                {
                    "period": cf["period"],
                    "currency": cf["currency"],
                    "summary": cf["summary_by_currency"].get(cf["currency"]) if cf["currency"] else None,
                    "top_categories": cf["category_contribution"][:3],
                    "top_merchants": cf["merchant_contribution"][:3],
                    "period_comparison": cf["period_comparison"],
                },
            )
            ai_summary = {
                "provider": provider.provider_name,
                "model": provider.model_name,
                "status": "success" if txt else "error",
                "summary_text": txt,
            }
        else:
            ai_summary = {"provider": provider.provider_name, "model": provider.model_name, "status": "unavailable", "summary_text": None}
    cf["ai_interpretation"] = ai_summary
    return cf

@app.get("/api/v1/analytics/safe-to-spend")
def get_safe_to_spend_v1(
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    user_id = current_user.id if current_user else None
    return calculate_deterministic_safe_to_spend(db, user_id, currency=currency)


@app.get("/api/v1/analytics/safe-to-spend/intelligence")
def get_safe_to_spend_intelligence_v1(
    currency: str | None = None,
    include_ai_summary: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.intelligence_orchestrator import intelligence_orchestrator
    res = intelligence_orchestrator.orchestrate_safe_to_spend_assessment(
        db=db,
        user_id=current_user.id,
        currency=currency,
        include_ai_summary=include_ai_summary,
    )
    return res.model_dump()

@app.get("/api/v1/analytics/financial-health")
def get_financial_health_v1(
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    user_id = current_user.id if current_user else None
    return calculate_deterministic_health_score(db, user_id, currency=currency)

# --- Budgets ---
def budget_row(b: models.Budget, db: Session, user_id: int | None = None) -> BudgetOut:
    from .services.budget_intelligence import compute_budget_metrics
    m = compute_budget_metrics(db, b, user_id=user_id)
    return BudgetOut(
        id=m["id"],
        user_id=m["user_id"],
        category=m["category"],
        limit_amount=m["limit_amount"],
        currency=m["currency"],
        period=m["period"],
        actual_spending=m["actual_spending"],
        remaining_amount=m["remaining_amount"],
        utilization_percentage=m["utilization_percentage"],
        over_budget=m["over_budget"],
        warning=m["warning"],
        gross_spending=m["gross_spending"],
        refund_amount=m["refund_amount"],
        daily_velocity=m["daily_velocity"],
        monthly_velocity=m["monthly_velocity"],
        projected_period_end_spending=m["projected_period_end_spending"],
        projected_overspending=m["projected_overspending"],
        adherence_status=m["adherence_status"],
    )

@app.get("/api/v1/budgets", response_model=List[BudgetOut])
def list_budgets_v1(
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    user_id = current_user.id if current_user else None
    q = select(models.Budget)
    if user_id is not None:
        q = q.where(models.Budget.user_id == user_id)
    if currency:
        q = q.where(models.Budget.currency == currency.strip().upper())
    return [budget_row(b, db, user_id) for b in db.scalars(q).all()]


@app.get("/api/v1/budgets/intelligence")
def budgets_intelligence_v1(
    currency: str | None = None,
    include_ai_summary: bool = False,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.intelligence_orchestrator import intelligence_orchestrator
    res = intelligence_orchestrator.orchestrate_budget_assessment(
        db=db,
        user_id=current_user.id,
        currency=currency,
        include_ai_summary=include_ai_summary,
    )
    return res.model_dump()


@app.post("/api/v1/budgets/simulate")
def simulate_budget_scenario_v1(
    payload: BudgetScenarioIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.budget_intelligence import simulate_budget_and_cashflow_scenario
    return simulate_budget_and_cashflow_scenario(
        db=db,
        user_id=current_user.id,
        currency=payload.currency,
        expense_reduction_pct=payload.expense_reduction_pct,
        extra_monthly_savings=payload.extra_monthly_savings,
        recurring_adjustment=payload.recurring_adjustment,
        budget_limit_overrides=payload.budget_limit_overrides,
    )

@app.post("/api/v1/budgets", response_model=BudgetOut, status_code=201)
def create_budget_v1(p: BudgetIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    ccy = (p.currency or "USD").strip().upper()
    q = select(models.Budget.id).where(models.Budget.category == p.category, models.Budget.currency == ccy)
    if user_id is not None:
        q = q.where(models.Budget.user_id == user_id)
    if db.scalar(q):
        raise HTTPException(409, detail={"code": "budget_exists", "message": "A budget already exists for this category and currency"})
    data = p.model_dump()
    data["currency"] = ccy
    b = models.Budget(**data, user_id=user_id)
    db.add(b)
    db.commit()
    db.refresh(b)
    return budget_row(b, db, user_id)

@app.put("/api/v1/budgets/{budget_id}", response_model=BudgetOut)
def update_budget_v1(budget_id: int, p: BudgetIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    b = db.get(models.Budget, budget_id)
    if not b:
        not_found()
    if b.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    for k, v in p.model_dump().items():
        setattr(b, k, v)
    db.commit()
    return budget_row(b, db, b.user_id)

@app.delete("/api/v1/budgets/{budget_id}", status_code=204)
def delete_budget_v1(budget_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    b = db.get(models.Budget, budget_id)
    if not b:
        not_found()
    if b.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    db.delete(b)
    db.commit()

# --- Goals ---
def goal_row(g: models.Goal) -> GoalOut:
    remaining = max(Decimal(0), g.target_amount - g.current_amount)
    days = (g.target_date - date.today()).days if g.target_date else None
    months = max(1, (days + 29) // 30) if days is not None else None
    return GoalOut(
        id=g.id,
        user_id=g.user_id,
        name=g.name,
        title=g.title,
        category=g.category,
        target_amount=g.target_amount,
        current_amount=g.current_amount,
        target_date=g.target_date,
        monthly_contribution=g.monthly_contribution,
        priority=g.priority,
        status=g.status,
        remaining_amount=money(remaining),
        progress_percentage=money(min(Decimal(100), g.current_amount * 100 / g.target_amount)) if g.target_amount > 0 else Decimal(0),
        required_monthly_savings=money(remaining / months) if months else None,
        estimated_completion=date.today() if remaining == 0 else None
    )

@app.get("/api/v1/goals", response_model=List[GoalOut])
def list_goals_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    q = select(models.Goal)
    if user_id is not None:
        q = q.where(models.Goal.user_id == user_id)
    return [goal_row(g) for g in db.scalars(q).all()]

@app.post("/api/v1/goals", response_model=GoalOut, status_code=201)
def create_goal_v1(p: GoalIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    g = models.Goal(**p.model_dump(), user_id=user_id)
    db.add(g)
    db.commit()
    db.refresh(g)
    return goal_row(g)

@app.put("/api/v1/goals/{goal_id}", response_model=GoalOut)
def update_goal_v1(goal_id: int, p: GoalIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    g = db.get(models.Goal, goal_id)
    if not g:
        not_found()
    if g.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    for k, v in p.model_dump().items():
        setattr(g, k, v)
    db.commit()
    return goal_row(g)

@app.delete("/api/v1/goals/{goal_id}", status_code=204)
def delete_goal_v1(goal_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    g = db.get(models.Goal, goal_id)
    if not g:
        not_found()
    if g.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    db.delete(g)
    db.commit()

@app.post("/api/v1/goals/{goal_id}/contributions", response_model=GoalOut)
def contribution_v1(goal_id: int, p: Contribution, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    g = db.get(models.Goal, goal_id)
    if not g:
        not_found()
    user_id = current_user.id if current_user else g.user_id
    if g.user_id != current_user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Access denied"})
    g.current_amount += p.amount
    c = models.GoalContribution(goal_id=g.id, user_id=user_id, amount=p.amount, notes=p.notes)
    db.add(c)
    db.commit()
    return goal_row(g)

# --- Simulator ---
@app.post("/api/v1/simulator/savings")
def simulate_v1(p: SimulationIn, current_user: models.User = Depends(get_current_user)):
    out = []
    for c in p.categories:
        saved = money(c.current_monthly_spending * c.reduction_percentage / 100)
        out.append({
            "category": c.category,
            "current_monthly_spending": money(c.current_monthly_spending),
            "reduced_monthly_spending": money(c.current_monthly_spending - saved),
            "monthly_savings": saved,
            "annual_savings": money(saved * 12),
            "projected_savings": money(saved * p.projection_months)
        })
    return {
        "categories": out,
        "monthly_savings": money(sum((x["monthly_savings"] for x in out), Decimal(0))),
        "annual_savings": money(sum((x["annual_savings"] for x in out), Decimal(0))),
        "projected_savings": money(sum((x["projected_savings"] for x in out), Decimal(0))),
        "projection_months": p.projection_months
    }

# --- Insights & Intelligence ---
@app.get("/api/v1/insights/anomalies")
def anomalies_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    today = date.today()
    start = today.replace(day=1)
    prev_end = start - timedelta(days=1)
    prev_start = prev_end.replace(day=1)
    comparable_prev_end = min(prev_end, prev_start + timedelta(days=(today - start).days))

    cur = {x["category"]: x["total_amount"] for x in category_spend(db, start, today, user_id=user_id)}
    old = {x["category"]: x["total_amount"] for x in category_spend(db, prev_start, comparable_prev_end, user_id=user_id)}
    result = []
    for cat, val in cur.items():
        base = old.get(cat, Decimal(0))
        pct = money((val - base) * 100 / base) if base else None
        if pct is not None and pct >= Decimal(settings.anomaly_spike_pct):
            result.append({
                "type": "category_spike",
                "category": cat,
                "severity": "warning",
                "current_amount": val,
                "baseline_amount": base,
                "change_percentage": pct,
                "message": f"{cat} spending is {pct}% higher than the previous month."
            })
    
    b_q = select(models.Budget)
    if user_id is not None:
        b_q = b_q.where(models.Budget.user_id == user_id)
    for b in db.scalars(b_q).all():
        item = budget_row(b, db, user_id)
        if item.over_budget:
            result.append({
                "type": "budget_exceeded",
                "category": b.category,
                "severity": "warning",
                "current_amount": item.actual_spending,
                "baseline_amount": b.limit_amount,
                "message": f"{b.category} spending exceeded its budget."
            })
    
    history_start = start - timedelta(days=365)
    tx_q = select(models.Transaction).where(
        models.Transaction.transaction_type == "expense",
        models.Transaction.transaction_date >= history_start,
        models.Transaction.transaction_date < start
    )
    cur_q = select(models.Transaction).where(
        models.Transaction.transaction_type == "expense",
        models.Transaction.transaction_date >= start,
        models.Transaction.transaction_date <= today
    )
    if user_id is not None:
        tx_q = tx_q.where(models.Transaction.user_id == user_id)
        cur_q = cur_q.where(models.Transaction.user_id == user_id)
    
    history = db.scalars(tx_q).all()
    current = db.scalars(cur_q).all()
    prior_by_category = {}
    for tx in history:
        prior_by_category.setdefault(tx.category, []).append(tx.amount)
    for tx in current:
        detection = detect_large_transaction(tx.amount, prior_by_category.get(tx.category, []))
        if detection["flagged"]:
            result.append({
                **detection,
                "transaction_id": tx.id,
                "transaction_date": tx.transaction_date,
                "category": tx.category,
                "merchant": tx.merchant
            })
    return result

@app.get("/api/v1/insights/subscriptions")
def subscriptions_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    q = select(models.Transaction).where(models.Transaction.transaction_type == "expense")
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    rows = db.scalars(q.order_by(models.Transaction.transaction_date)).all()
    candidates = detect_recurring([{"date": t.transaction_date, "amount": t.amount, "merchant": t.merchant, "description": t.description, "category": t.category} for t in rows])
    return [{**candidate, "average_amount": money(candidate["average_amount"]), "annualized_cost": money(candidate["annualized_cost"])} for candidate in candidates]

@app.get("/api/v1/insights")
def insights_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    items = []
    for a in anomalies_v1(db, current_user):
        actual = a.get("current_amount", a.get("actual_amount", Decimal(0)))
        baseline = a.get("baseline_amount", a.get("baseline_median", Decimal(0)))
        impact = abs(actual - baseline) if actual is not None and baseline is not None else Decimal(0)
        items.append({
            "type": a["type"],
            "title": a.get("category") or a.get("merchant") or "Financial activity",
            "explanation": a["message"],
            "message": a["message"],
            "supporting_data": a,
            "relevant_period": date.today().strftime("%Y-%m"),
            "period": date.today().strftime("%Y-%m"),
            "impact_amount": impact,
            "severity": a.get("severity", "warning"),
            "confidence": a.get("confidence", "high" if a["type"] in {"category_spike", "budget_exceeded"} else "medium"),
            "related_category": a.get("category"),
            "merchant": a.get("merchant"),
            "recommendation": "Review the supporting transactions and adjust plans if this change is expected.",
            "action": "review",
            "status": "new",
            "date": date.today(),
            "values": a
        })
    return rank_insights(items)

@app.get("/api/v1/intelligence/behavior")
def behavior_v1(start_date: date | None = None, end_date: date | None = None, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if start_date and end_date and end_date < start_date:
        raise HTTPException(422, detail={"code": "invalid_date_range", "message": "end_date must be on or after start_date"})
    user_id = current_user.id if current_user else None
    q = select(models.Transaction)
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    if start_date:
        q = q.where(models.Transaction.transaction_date >= start_date)
    if end_date:
        q = q.where(models.Transaction.transaction_date <= end_date)
    rows = db.scalars(q.order_by(models.Transaction.transaction_date)).all()
    return analyze_behavior([{"transaction_date": t.transaction_date, "transaction_type": t.transaction_type, "amount": t.amount, "category": t.category, "merchant": t.merchant} for t in rows])

@app.get("/api/v1/intelligence/data-quality")
def data_quality_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    q = select(models.Transaction).order_by(models.Transaction.transaction_date)
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    rows = db.scalars(q).all()
    return assess_transaction_quality([{"transaction_date": t.transaction_date, "description": t.description, "merchant": t.merchant, "amount": t.amount, "category": t.category} for t in rows])

@app.get("/api/v1/intelligence/forecast")
def spending_forecast_v1(
    category: str | None = None,
    currency: str | None = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.overview_cashflow import get_cash_flow_forecast
    fc = get_cash_flow_forecast(db, user_id=current_user.id, category=category, currency=currency)
    primary_ccy = fc["currency"]
    primary_data = fc["by_currency"].get(primary_ccy) if primary_ccy else None
    cur_spend = primary_data["current_month_spend"] if primary_data else 0.0
    hist_months = primary_data["historical_months_used"] if primary_data else 0
    return {
        **fc,
        "current_month_spend": cur_spend,
        "forecast": {
            "projected_total": fc["projected_expenses"],
            "projected_cash_flow": fc["projected_cash_flow"],
            "uncertainty_range": fc["uncertainty_range"],
            "spending_trend": fc["spending_trend"],
        },
        "historical_months_used": hist_months,
    }

# --- ARIA Copilot ---
@app.post("/api/v1/aria/ask")
def aria_ask_v1(payload: AriaAsk, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    return aria_service.answer_query(payload.question, db, user_id)

@app.post("/api/v1/aria/chat")
def aria_chat_v1(payload: dict, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    user_id = current_user.id if current_user else None
    return aria_service.answer_query(payload.get("message", ""), db, user_id)

# --- ML Shadow Mode Evaluation ---
@app.get("/api/v1/ml/shadow-metrics")
def get_shadow_metrics_v1(
    threshold: Optional[float] = Query(None, description="Confidence threshold for disagreement analysis"),
    source: str = Query("memory", description="Source of metrics: 'memory' or 'db'"),
    model_version: str = Query("all", description="Model version filter: 'all', 'v1', or 'v2'"),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    from .services.shadow_metrics import shadow_metrics_service
    if source == "db":
        return shadow_metrics_service.compute_db_metrics(
            db=db, threshold=threshold, model_version=model_version, user_id=current_user.id
        )
    return shadow_metrics_service.compute_metrics(
        threshold=threshold, model_version=model_version, user_id=current_user.id
    )


# --- AI Provider & Recurring Intelligence ---
@app.get("/api/v1/intelligence/health")
def intelligence_orchestrator_health(current_user: models.User = Depends(get_current_user)):
    from .services.intelligence_orchestrator import intelligence_orchestrator
    return intelligence_orchestrator.get_health_status()


@app.get("/api/v1/ai/health")
def ai_provider_health(current_user: models.User = Depends(get_current_user)):
    from .services.ai_provider import get_ai_provider
    return get_ai_provider().health_check()


@app.get("/api/v1/recurring/intelligence")
def recurring_intelligence_v1(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    from .intelligence.recurring import analyze_recurring_intelligence
    user_id = current_user.id if current_user else None
    q = select(models.Transaction).where(
        models.Transaction.transaction_type == "expense",
        models.Transaction.is_transfer == False,
        models.Transaction.classification_status != "NEEDS_REVIEW",
    )
    if user_id is not None:
        q = q.where(models.Transaction.user_id == user_id)
    rows = db.scalars(q.order_by(models.Transaction.transaction_date)).all()
    items = analyze_recurring_intelligence([
        {"date": t.transaction_date, "amount": t.amount, "merchant": t.merchant, "description": t.description, "category": t.category}
        for t in rows
    ])
    return [
        {**item, "average_amount": money(item["average_amount"]), "annualized_cost": money(item["annualized_cost"])}
        for item in items
    ]


# --- User Financial Data Management (Priority 4) ---
@app.delete("/api/v1/account/financial-data")
def clear_all_financial_data(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Atomically delete all financial data owned by the authenticated user while
    preserving their login account, credentials, shared merchant registry,
    global ML model artifacts, and all other users' data.
    """
    uid = current_user.id
    try:
        shadow_del = db.execute(
            delete(models.ShadowPredictionLog).where(models.ShadowPredictionLog.user_id == uid)
        ).rowcount or 0
        contrib_del = db.execute(
            delete(models.GoalContribution).where(models.GoalContribution.user_id == uid)
        ).rowcount or 0
        goal_del = db.execute(
            delete(models.Goal).where(models.Goal.user_id == uid)
        ).rowcount or 0
        budget_del = db.execute(
            delete(models.Budget).where(models.Budget.user_id == uid)
        ).rowcount or 0
        corr_del = db.execute(
            delete(models.UserCorrection).where(models.UserCorrection.user_id == uid)
        ).rowcount or 0
        tx_del = db.execute(
            delete(models.Transaction).where(models.Transaction.user_id == uid)
        ).rowcount or 0
        batch_del = db.execute(
            delete(models.ImportBatch).where(models.ImportBatch.user_id == uid)
        ).rowcount or 0
        acc_del = db.execute(
            delete(models.Account).where(models.Account.user_id == uid)
        ).rowcount or 0

        counts = {
            "transactions": int(tx_del),
            "import_batches": int(batch_del),
            "accounts": int(acc_del),
            "budgets": int(budget_del),
            "goals": int(goal_del),
            "goal_contributions": int(contrib_del),
            "user_corrections": int(corr_del),
            "shadow_prediction_logs": int(shadow_del),
        }
        db.add(models.DeletionAuditLog(user_id=uid, deleted_counts_json=json.dumps(counts)))
        db.commit()
        return {"status": "cleared", "deleted": counts}
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail={"code": "clear_data_failed", "message": "Failed to clear financial data atomically"},
        ) from e

