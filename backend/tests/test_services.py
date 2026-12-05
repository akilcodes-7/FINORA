from datetime import date
from decimal import Decimal
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.core.database import Base
from app.services import parse_date, parse_amount, categorize, import_csv, analytics
from app.models import Transaction

def db_session():
    engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return Session(engine)

def test_decimal_and_indian_amount_parsing():
    assert parse_amount("₹1,23,456.78")==Decimal("123456.78")
    assert parse_amount("(1,200.00)")==Decimal("-1200.00")
    assert parse_date("31/01/2026")==date(2026,1,31)
    assert categorize("Amazon purchase","expense")=="Shopping"

def test_csv_import_is_idempotent_and_reports_bad_rows():
    db=db_session();content=b"Date,Description,Amount\n2026-01-01,Salary,50000\n2026-01-01,Salary,50000\nnope,Invalid,2\n"
    first=import_csv(db,"transactions.csv",content);second=import_csv(db,"transactions.csv",content)
    assert (first["imported"],first["duplicates"],first["failed"])==(1,1,1)
    assert (second["imported"],second["duplicates"],second["failed"])==(0,2,1)
    assert first["errors"][0]["row"]==4

def test_analytics_does_not_invent_balance():
    db=db_session();db.add(Transaction(transaction_date=date(2026,1,1),description="Pay",merchant="Employer",amount=Decimal("1000"),transaction_type="income",category="Income",dedupe_key="a"));db.commit()
    result=analytics(db,date(2026,1,1),date(2026,1,31))
    assert result["total_income"]==Decimal("1000.00") and result["balance"] is None
