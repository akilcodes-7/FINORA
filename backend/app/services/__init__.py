import csv, hashlib, io, re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import Transaction

CENT = Decimal("0.01")
def money(v: Decimal) -> Decimal: return v.quantize(CENT, rounding=ROUND_HALF_UP)

RULES = [("salary", "Income"), ("payroll", "Income"), ("grocery", "Groceries"), ("supermarket", "Groceries"), ("restaurant", "Dining"), ("cafe", "Dining"), ("fuel", "Transport"), ("uber", "Transport"), ("electricity", "Utilities"), ("amazon", "Shopping")]
def categorize(text: str, typ: str) -> str:
    if typ == "income": return "Income"
    s = text.casefold()
    return next((cat for key, cat in RULES if key in s), "Uncategorized")

def dedupe_key(d: date, desc: str, merchant: str, amount: Decimal, typ: str, user_id: int | None = None) -> str:
    parts = [d.isoformat(), re.sub(r"\s+", " ", desc.casefold()).strip(), merchant.casefold().strip(), str(money(amount)), typ]
    if user_id is not None:
        parts.insert(0, str(user_id))
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode()).hexdigest()

ALIASES = {
    "date": ("date", "transaction date", "posted date", "posting date", "txn date", "value date"),
    "description": ("description", "narration", "details", "memo", "transaction description", "particulars"),
    "merchant": ("merchant", "merchant name", "payee", "counterparty"),
    "transaction_type": ("transaction type", "type", "tx type", "dr/cr", "drcr"),
    "amount": ("amount", "transaction amount"),
    "debit": ("debit", "withdrawal", "withdrawals", "dr"),
    "credit": ("credit", "deposit", "deposits", "cr"),
    "currency": ("currency", "ccy", "curr"),
    "payment_method": ("payment method", "method", "mode", "channel"),
    "reference_id": ("reference id", "reference", "ref id", "utr", "rrn", "txn id", "transaction id"),
}

EXPLICIT_TYPE_MAP = {
    "income": ("income", False, False),
    "cr": ("income", False, False),
    "credit": ("income", False, False),
    "expense": ("expense", False, False),
    "dr": ("expense", False, False),
    "debit": ("expense", False, False),
    "transfer": ("expense", True, False),
    "refund": ("income", False, True),
}
def parse_date(value: str) -> date:
    s = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d %b %Y", "%d-%b-%Y"):
        try: return datetime.strptime(s, fmt).date()
        except ValueError: pass
    raise ValueError("invalid date; use ISO or a common day/month/year format")

def parse_amount(value: str) -> Decimal:
    s = value.strip().replace("₹", "").replace("INR", "").replace(",", "").replace(" ", "")
    if s.startswith("(") and s.endswith(")"): s = "-" + s[1:-1]
    try: amount = Decimal(s).quantize(CENT)
    except Exception as e: raise ValueError("invalid amount") from e
    if not amount.is_finite() or amount == 0: raise ValueError("amount must be a finite non-zero value")
    return amount

def _detect_currency_from_raw(raw: str) -> str | None:
    s = raw.strip()
    if "₹" in s or "INR" in s.upper():
        return "INR"
    if "$" in s or "USD" in s.upper():
        return "USD"
    return None

def _find_refund_target(
    db: Session,
    desc: str,
    refund_amt: Decimal,
    user_id: int | None,
) -> Transaction | None:
    """Attempt reliable refund linkage via reference_id mentioned in narration."""
    m = re.search(r"\bref(?:erence)?\s*[:#]?\s*([A-Za-z0-9_-]{6,})\b", desc, re.IGNORECASE)
    if not m:
        return None
    ref_id = m.group(1).strip()
    q = select(Transaction).where(
        Transaction.reference_id == ref_id,
        Transaction.transaction_type == "expense",
        Transaction.is_transfer == False,
        Transaction.is_refund == False,
    )
    if user_id is not None:
        q = q.where(Transaction.user_id == user_id)
    original = db.scalar(q)
    if not original:
        return None
    already_refunded = sum(
        (
            money(r.amount)
            for r in db.scalars(
                select(Transaction).where(
                    Transaction.refund_of_transaction_id == original.id,
                    Transaction.is_refund == True,
                )
            ).all()
        ),
        Decimal("0.00"),
    )
    if money(original.amount) - already_refunded >= money(refund_amt):
        return original
    return None

def import_csv(
    db: Session,
    filename: str,
    content: bytes,
    user_id: int | None = None,
    default_currency: str | None = None,
) -> dict:
    from ..models import ImportBatch
    from .transaction_intelligence import classify_statement_row
    try: text = content.decode("utf-8-sig")
    except UnicodeDecodeError: raise ValueError("CSV must be UTF-8 encoded")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames: raise ValueError("CSV header row is required")
    norm = {re.sub(r"[^a-z]", "", h.casefold()): h for h in reader.fieldnames if h}
    cols = {key: next((norm.get(re.sub(r"[^a-z]", "", a)) for a in aliases if norm.get(re.sub(r"[^a-z]", "", a))), None) for key, aliases in ALIASES.items()}
    if not cols["description"] and cols["merchant"]:
        cols["description"] = cols["merchant"]
    if not cols["date"] or not (cols["amount"] or cols["debit"] or cols["credit"]) or not cols["description"]:
        raise ValueError("CSV requires date, description and amount or debit/credit columns")
    confirmed_ccy = default_currency.strip().upper() if default_currency and re.fullmatch(r"[A-Za-z]{3}", default_currency.strip()) else None
    batch = ImportBatch(filename=(filename or "upload.csv")[:255], user_id=user_id, currency=confirmed_ccy or "USD")
    db.add(batch)
    db.flush()
    summary = {
        "total_rows": 0,
        "imported": 0,
        "duplicates": 0,
        "failed": 0,
        "errors": [],
        "batch_id": batch.id,
        "type_counts": {"INCOME": 0, "EXPENSE": 0, "TRANSFER": 0, "REFUND": 0, "NEEDS_REVIEW": 0},
        "currencies": {},
        "linked_refunds": 0,
        "unlinked_refunds": 0,
    }
    from .pipeline import compute_dedupe_key, resolve_merchant_and_category
    prepared_rows = []
    unique_ai_tasks: dict[tuple[str, str, str | None, str], tuple[str, str, str | None, str]] = {}

    for line, row in enumerate(reader, 2):
        if not any((v or "").strip() for v in row.values()): continue
        summary["total_rows"] += 1
        try:
            d = parse_date(row.get(cols["date"], ""))
            desc = (row.get(cols["description"]) or "").strip()
            if not desc: raise ValueError("description is required")

            raw_amt_str = (row.get(cols["amount"]) or "") if cols["amount"] else ""
            raw_deb_str = (row.get(cols["debit"]) or "") if cols["debit"] else ""
            raw_cred_str = (row.get(cols["credit"]) or "") if cols["credit"] else ""

            debit = abs(parse_amount(raw_deb_str)) if cols["debit"] and raw_deb_str.strip() else None
            credit = abs(parse_amount(raw_cred_str)) if cols["credit"] and raw_cred_str.strip() else None
            if cols["amount"] and raw_amt_str.strip():
                raw_amount = parse_amount(raw_amt_str)
            else:
                raw_amount = (credit or Decimal(0)) if credit else -(debit or Decimal(0))
            if raw_amount == 0: raise ValueError("amount or debit/credit value is required")

            explicit_type = row.get(cols["transaction_type"]) if cols["transaction_type"] else None
            cls = classify_statement_row(
                description=desc,
                raw_amount=raw_amount,
                debit=debit,
                credit=credit,
                explicit_type=explicit_type,
            )
            typ = cls.transaction_type
            is_transfer = cls.is_transfer
            is_refund = cls.is_refund
            classification_status = cls.classification_status

            # Currency preservation (explicit column -> symbol -> user-confirmed -> fallback USD)
            if cols["currency"]:
                raw_ccy = (row.get(cols["currency"]) or "").strip().upper()
                if not raw_ccy or not re.fullmatch(r"[A-Z]{3}", raw_ccy):
                    raise ValueError(f"invalid currency code '{raw_ccy}'")
                currency = raw_ccy
            else:
                inferred_ccy = _detect_currency_from_raw(raw_amt_str or raw_cred_str or raw_deb_str)
                currency = inferred_ccy or confirmed_ccy or "USD"

            raw_merchant = (row.get(cols["merchant"]) or "").strip()[:200] if cols["merchant"] else ""
            merchant_input = raw_merchant or desc[:200]
            payment_method = (row.get(cols["payment_method"]) or "").strip()[:100] if cols["payment_method"] else None
            if payment_method == "":
                payment_method = None
            reference_id = (row.get(cols["reference_id"]) or "").strip()[:128] if cols["reference_id"] else None
            if reference_id == "":
                reference_id = None

            if is_transfer:
                clean_m = raw_merchant or desc[:200]
                auth_cat = "Transfer"
                conf = Decimal("1.00")
                review_req = False
                evidence = f"deterministic:{cls.reason}"
                cls_source = "deterministic_rule"
                ai_key = None
            elif classification_status == "NEEDS_REVIEW":
                clean_m = raw_merchant or desc[:200]
                auth_cat = "Uncategorized"
                conf = cls.confidence
                review_req = True
                evidence = f"needs_review:{cls.reason}"
                cls_source = "manual_review"
                ai_key = None
            else:
                from .pipeline import map_method_to_classification_source
                clean_m, auth_cat, conf, method, review_req = resolve_merchant_and_category(
                    description=desc,
                    raw_merchant=merchant_input,
                    transaction_type=typ,
                    db=db,
                    user_id=user_id,
                )
                evidence = f"deterministic:{cls.reason}|cat:{method}"
                cls_source = map_method_to_classification_source(method)
                ai_key = None
                if auth_cat == "Uncategorized":
                    ai_key = (
                        re.sub(r"\s+", " ", desc.casefold()).strip(),
                        re.sub(r"\s+", " ", merchant_input.casefold()).strip(),
                        payment_method.casefold().strip() if payment_method else None,
                        classification_status,
                    )
                    unique_ai_tasks.setdefault(ai_key, (desc, merchant_input, payment_method, classification_status))

            prepared_rows.append({
                "line": line,
                "date": d,
                "desc": desc,
                "raw_amount": raw_amount,
                "currency": currency,
                "typ": typ,
                "classification_status": classification_status,
                "is_transfer": is_transfer,
                "is_refund": is_refund,
                "raw_merchant": raw_merchant,
                "clean_m": clean_m,
                "auth_cat": auth_cat,
                "conf": conf,
                "review_req": review_req,
                "evidence": evidence,
                "cls_source": cls_source,
                "payment_method": payment_method,
                "reference_id": reference_id,
                "ai_key": ai_key,
            })
        except (ValueError, TypeError) as e:
            summary["failed"] += 1; summary["errors"].append({"row": line, "error": str(e)})

    # Deduplicated, bounded-concurrency AI resolution for unique ambiguous items only
    ai_results: dict[tuple[str, str, str | None, str], Any] = {}
    ai_provider_name = ""
    ai_model_name = ""
    if unique_ai_tasks:
        try:
            from .ai_provider import get_ai_provider
            ai_provider = get_ai_provider()
            if ai_provider.is_configured():
                ai_provider_name = ai_provider.provider_name
                ai_model_name = ai_provider.model_name
                workers = min(4, len(unique_ai_tasks))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    fut_map = {
                        pool.submit(
                            ai_provider.interpret_transaction,
                            description=args[0],
                            raw_merchant=args[1],
                            payment_method=args[2],
                            deterministic_type=args[3],
                            user_id=user_id,
                        ): k
                        for k, args in unique_ai_tasks.items()
                    }
                    for fut in as_completed(fut_map):
                        k = fut_map[fut]
                        try:
                            ai_results[k] = fut.result()
                        except Exception:
                            ai_results[k] = None
        except Exception:
            pass

    from .pipeline import derive_subcategory
    for item in prepared_rows:
        try:
            clean_m = item["clean_m"]
            auth_cat = item["auth_cat"]
            conf = item["conf"]
            review_req = item["review_req"]
            evidence = item["evidence"]
            cls_source = item["cls_source"]
            ai_suggestion_status = None
            ai_key = item["ai_key"]

            if ai_key is not None and ai_key in ai_results:
                ai_res = ai_results[ai_key]
                if ai_res is not None and ai_res.confidence >= 0.75 and ai_res.category != "Uncategorized":
                    auth_cat = ai_res.category
                    if not item["raw_merchant"] and ai_res.normalized_merchant:
                        clean_m = ai_res.normalized_merchant
                    conf = Decimal(str(round(ai_res.confidence, 2)))
                    review_req = False
                    cls_source = "gemini_suggestion"
                    ai_suggestion_status = "pending"
                    evidence = f"hybrid_ai:{ai_provider_name}:{ai_model_name}:{ai_res.reasoning[:120]}"
                elif ai_res is not None:
                    review_req = True
                    cls_source = "manual_review"
                    ai_suggestion_status = "abstained"
                    evidence = f"ai_low_conf:{ai_provider_name}:{ai_res.confidence:.2f}"

            d = item["date"]
            desc = item["desc"]
            raw_amount = item["raw_amount"]
            currency = item["currency"]
            typ = item["typ"]
            classification_status = item["classification_status"]
            is_transfer = item["is_transfer"]
            is_refund = item["is_refund"]
            raw_merchant = item["raw_merchant"]
            payment_method = item["payment_method"]
            reference_id = item["reference_id"]

            refund_target = None
            if is_refund:
                refund_target = _find_refund_target(db, desc, abs(raw_amount), user_id)
                if refund_target and auth_cat == "Uncategorized":
                    auth_cat = refund_target.category

            key = compute_dedupe_key(
                d,
                desc,
                clean_m,
                abs(raw_amount),
                f"{typ}:{classification_status}",
                user_id=user_id,
                reference_id=reference_id,
            )
            if db.scalar(select(Transaction.id).where(Transaction.dedupe_key == key)):
                summary["duplicates"] += 1; continue

            subcat = derive_subcategory(auth_cat, desc, raw_merchant or clean_m)
            tx = Transaction(
                user_id=user_id,
                transaction_date=d,
                description=desc[:500],
                merchant=(raw_merchant or clean_m)[:200],
                amount=abs(raw_amount),
                currency=currency,
                transaction_type=typ,
                classification_status=classification_status,
                category=auth_cat[:100],
                subcategory=subcat[:100] if subcat else None,
                classification_source=cls_source[:40] if cls_source else None,
                ai_suggestion_status=ai_suggestion_status,
                payment_method=payment_method,
                reference_id=reference_id,
                notes=evidence[:500],
                is_transfer=is_transfer,
                is_refund=is_refund,
                refund_of_transaction_id=refund_target.id if refund_target else None,
                confidence=conf,
                review_required=review_req,
                import_batch_id=batch.id,
                dedupe_key=key
            )
            db.add(tx)
            db.flush()
            summary["imported"] += 1
            summary["type_counts"][classification_status] += 1
            summary["currencies"][currency] = summary["currencies"].get(currency, 0) + 1
            if is_refund:
                if refund_target:
                    summary["linked_refunds"] += 1
                else:
                    summary["unlinked_refunds"] += 1
            try:
                from .shadow_classifier import record_shadow_prediction
                record_shadow_prediction(
                    db=db,
                    description=desc,
                    authoritative_category=auth_cat,
                    transaction_id=tx.id,
                    user_id=user_id,
                    transaction_type=typ,
                    amount=float(abs(raw_amount)),
                )
            except Exception:
                pass
        except (ValueError, TypeError) as e:
            summary["failed"] += 1; summary["errors"].append({"row": item["line"], "error": str(e)})
    if len(summary["currencies"]) == 1:
        batch.currency = next(iter(summary["currencies"].keys()))
    elif len(summary["currencies"]) > 1:
        batch.currency = "MIXED"
    batch.imported_count = summary["imported"]
    batch.skipped_count = summary["duplicates"]
    batch.failed_count = summary["failed"]
    db.commit()
    return summary

def period_bounds(start: date, end: date):
    if end < start: raise ValueError("end_date must be on or after start_date")
    return start, end

def summarize_currency(rows: list[Transaction], default: str = "USD") -> dict:
    currencies = sorted({(getattr(r, "currency", None) or default).upper() for r in rows})
    if not currencies:
        return {"currency": default, "currencies": [], "mixed_currency": False, "currency_note": None}
    if len(currencies) == 1:
        return {"currency": currencies[0], "currencies": currencies, "mixed_currency": False, "currency_note": None}
    return {
        "currency": None,
        "currencies": currencies,
        "mixed_currency": True,
        "currency_note": f"Multiple currencies present ({', '.join(currencies)}); no exchange-rate conversion is available.",
    }

def analytics(db: Session, start: date, end: date, user_id: int | None = None) -> dict:
    all_q = select(Transaction).where(Transaction.transaction_date >= start, Transaction.transaction_date <= end)
    if user_id is not None:
        all_q = all_q.where(Transaction.user_id == user_id)
    all_rows = db.scalars(all_q).all()
    rows = [t for t in all_rows if not t.is_transfer and getattr(t, "classification_status", None) != "NEEDS_REVIEW"]
    needs_review_count = sum(1 for t in all_rows if getattr(t, "classification_status", None) == "NEEDS_REVIEW")
    ccy_info = summarize_currency(all_rows)
    if ccy_info["mixed_currency"]:
        return {
            "start_date": start,
            "end_date": end,
            "total_income": None,
            "total_expenses": None,
            "net_savings": None,
            "savings_rate": None,
            "transaction_count": len(rows),
            "needs_review_count": needs_review_count,
            "balance": None,
            **ccy_info,
        }
    income = sum((t.amount for t in rows if t.transaction_type == "income" and not t.is_refund), Decimal(0))
    gross_expenses = sum((t.amount for t in rows if t.transaction_type == "expense" and not t.is_refund), Decimal(0))
    refunds = sum((t.amount for t in rows if t.is_refund), Decimal(0))
    unlinked_refunds = sum((1 for t in rows if t.is_refund and t.refund_of_transaction_id is None))
    expenses = max(Decimal(0), gross_expenses - refunds)
    return {
        "start_date": start,
        "end_date": end,
        "total_income": money(income),
        "total_expenses": money(expenses),
        "net_savings": money(income - expenses),
        "savings_rate": money((income - expenses) * 100 / income) if income else None,
        "transaction_count": len(rows),
        "total_ledger_entries": len(all_rows),
        "needs_review_count": needs_review_count,
        "refund_total": money(refunds),
        "unlinked_refund_count": unlinked_refunds,
        "balance": None,
        **ccy_info,
    }

def category_spend(db: Session, start: date, end: date, user_id: int | None = None) -> list[dict]:
    totals = defaultdict(lambda: [Decimal(0), 0])
    q = select(Transaction).where(Transaction.is_transfer == False, Transaction.transaction_date >= start, Transaction.transaction_date <= end)
    if user_id is not None:
        q = q.where(Transaction.user_id == user_id)
    rows = db.scalars(q).all()
    for t in rows:
        if t.is_refund:
            totals[t.category][0] -= t.amount
        elif t.transaction_type == "expense":
            totals[t.category][0] += t.amount
            totals[t.category][1] += 1
    net_totals = {k: [max(Decimal(0), v[0]), v[1]] for k, v in totals.items() if v[0] > 0 or v[1] > 0}
    total = sum((v[0] for v in net_totals.values()), Decimal(0))
    return [{"category": k, "total_amount": money(v[0]), "percentage": money(v[0] * 100 / total) if total else Decimal(0), "transaction_count": v[1]} for k, v in sorted(net_totals.items())]
