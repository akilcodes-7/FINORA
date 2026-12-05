from dataclasses import dataclass
from decimal import Decimal
import re

EXPLICIT_TYPE_MAP = {
    "income": ("income", False, False, False, "INCOME"),
    "cr": ("income", False, False, False, "INCOME"),
    "credit": ("income", False, False, False, "INCOME"),
    "expense": ("expense", False, False, False, "EXPENSE"),
    "dr": ("expense", False, False, False, "EXPENSE"),
    "debit": ("expense", False, False, False, "EXPENSE"),
    "transfer": ("expense", True, False, False, "TRANSFER"),
    "refund": ("income", False, True, False, "REFUND"),
    "unknown": ("expense", False, False, True, "NEEDS_REVIEW"),
    "needs_review": ("expense", False, False, True, "NEEDS_REVIEW"),
}

TRANSFER_PATTERNS = (
    r"\binternal transfer\b",
    r"\bown account\b",
    r"\bself\b",
    r"\brd instalment\b",
    r"\bsip\b",
    r"\bcredit card bill\b",
    r"\bcard payment\b",
    r"\bcc payment\b",
    r"\btransfer to savings\b",
    r"\btransfer from own\b",
    r"\bxfer\b",
)

REFUND_PATTERNS = (
    r"\brefund\b",
    r"\breversal\b",
    r"\breturned\b",
    r"\bchargeback\b",
    r"\bcredit adjustment\b",
)

INCOME_PATTERNS = (
    r"\bsalary\b",
    r"\bpayroll\b",
    r"\binterest credit\b",
    r"\bdividend\b",
    r"\bbonus\b",
    r"/cr/",
    r"\bneft/cr\b",
    r"\bimps/cr\b",
    r"\brtgs/cr\b",
)

EXPENSE_PATTERNS = (
    r"\bupi/",
    r"/p2m\b",
    r"\bpos/",
    r"\batm\b",
    r"\bwithdrawal\b",
    r"\bbillpay\b",
    r"/dr/",
    r"\bnach/dr\b",
    r"\bach/dr\b",
)


@dataclass(frozen=True)
class ClassificationResult:
    transaction_type: str  # "income" or "expense"
    classification_status: str  # "INCOME", "EXPENSE", "TRANSFER", "REFUND", "NEEDS_REVIEW"
    is_transfer: bool
    is_refund: bool
    review_required: bool
    confidence: Decimal
    reason: str


def _matches_any(text: str, patterns: tuple[str, ...]) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def classify_statement_row(
    description: str,
    raw_amount: Decimal | None,
    debit: Decimal | None = None,
    credit: Decimal | None = None,
    explicit_type: str | None = None,
) -> ClassificationResult:
    """
    Deterministic transaction direction & ledger semantics classifier.
    Priority:
      1. Explicit transaction_type column
      2. Explicit debit/credit columns (with transfer/refund narration checks)
      3. Signed amount + deterministic narration signals; ambiguous positive
         amounts are marked NEEDS_REVIEW instead of defaulting to INCOME.
    """
    desc = (description or "").strip()

    if explicit_type is not None:
        key = explicit_type.strip().casefold()
        if not key:
            raise ValueError("transaction_type is required when transaction_type column is present")
        if key not in EXPLICIT_TYPE_MAP:
            raise ValueError(
                f"unsupported transaction_type '{key}'; expected INCOME, EXPENSE, TRANSFER, REFUND, or NEEDS_REVIEW"
            )
        typ, is_transfer, is_refund, review_req, status = EXPLICIT_TYPE_MAP[key]
        return ClassificationResult(
            transaction_type=typ,
            classification_status=status,
            is_transfer=is_transfer,
            is_refund=is_refund,
            review_required=review_req,
            confidence=Decimal("0.40") if review_req else Decimal("1.00"),
            reason=f"explicit_type:{status}",
        )

    if debit is not None and debit > 0 and (credit is None or credit == 0):
        if _matches_any(desc, TRANSFER_PATTERNS):
            return ClassificationResult("expense", "TRANSFER", True, False, False, Decimal("0.95"), "debit_transfer_rule")
        return ClassificationResult("expense", "EXPENSE", False, False, False, Decimal("0.98"), "debit_column")

    if credit is not None and credit > 0 and (debit is None or debit == 0):
        if _matches_any(desc, REFUND_PATTERNS):
            return ClassificationResult("income", "REFUND", False, True, False, Decimal("0.95"), "credit_refund_rule")
        if _matches_any(desc, TRANSFER_PATTERNS):
            return ClassificationResult("expense", "TRANSFER", True, False, False, Decimal("0.95"), "credit_transfer_rule")
        return ClassificationResult("income", "INCOME", False, False, False, Decimal("0.98"), "credit_column")

    if raw_amount is None or raw_amount == 0:
        raise ValueError("amount or debit/credit value is required")

    if raw_amount < 0:
        if _matches_any(desc, TRANSFER_PATTERNS):
            return ClassificationResult("expense", "TRANSFER", True, False, False, Decimal("0.95"), "negative_transfer_rule")
        return ClassificationResult("expense", "EXPENSE", False, False, False, Decimal("0.95"), "negative_amount")

    # Positive amount without explicit type or debit/credit columns:
    if _matches_any(desc, REFUND_PATTERNS):
        return ClassificationResult("income", "REFUND", False, True, False, Decimal("0.92"), "positive_refund_rule")
    if _matches_any(desc, TRANSFER_PATTERNS):
        return ClassificationResult("expense", "TRANSFER", True, False, False, Decimal("0.92"), "positive_transfer_rule")
    if _matches_any(desc, INCOME_PATTERNS):
        return ClassificationResult("income", "INCOME", False, False, False, Decimal("0.92"), "positive_income_rule")
    if _matches_any(desc, EXPENSE_PATTERNS):
        return ClassificationResult("expense", "EXPENSE", False, False, False, Decimal("0.90"), "positive_expense_rule")

    # Never silently classify an ambiguous positive amount as INCOME
    return ClassificationResult("expense", "NEEDS_REVIEW", False, False, True, Decimal("0.40"), "ambiguous_positive_amount")
