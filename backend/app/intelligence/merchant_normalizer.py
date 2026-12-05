"""
Merchant Narration Normalizer for FINORA.

Robustly extracts, strips boilerplate identifiers, and normalizes merchant text from
messy banking narrations across Indian and international payment rails:
- UPI: UPI/, UPI-, VPA handles, provider handles (paytm-1234, etc.), bank routing suffixes (/okhdfc, /paytm, /ybl)
- POS: POS, POS TXN, EDC, SWIPE, TERMINAL, terminal IDs, transaction codes
- Gateways: PAYU*, RAZORPAY*, BILLDESK*, CCAVENUE*, CASHFREE*, PAYTM*, PAYPAL*, STRIPE*, MSFT*
- Bank transfers: NEFT, IMPS, RTGS, CMS, UTR codes, remitter routing
- Mandates: NACH, SI/NACH, SI, AUTOPAY, AUTODEBIT, ECS, ACH CR, ACH DR
- Cards & ATM: CARD PAYMENT, DEBIT CARD, CREDIT CARD, ATM WDL, CASH WDL
"""

from dataclasses import dataclass
import re
import unicodedata
from typing import Optional, Tuple

BOILERPLATE_TOKENS = {
    "upi", "imps", "neft", "rtgs", "pos", "edc", "dr", "cr", "pmt", "pay", "paid",
    "payment", "debit", "credit", "transfer", "txn", "transaction", "ref", "reference",
    "terminal", "swipe", "inv", "invoice", "ord", "order", "sub", "chg", "charge",
    "charges", "fee", "fees", "val", "batch", "inst"
}

# Detection and removal of rail prefixes
RAIL_PATTERNS = [
    ("GATEWAY", re.compile(r"^(?:PAYU|RAZORPAY|BILLDESK|CCAVENUE|CASHFREE|PAYTM|PAYPAL|STRIPE|MSFT)[*\s/:-]+", re.I)),
    ("GATEWAY", re.compile(r"^APPLE\.COM/BILL\s*", re.I)),
    ("GATEWAY", re.compile(r"^GOOGLE\*(?:CLOUD SERVICES|YOUTUBE PREMIUM|SERVICES)?\s*", re.I)),
    ("NACH", re.compile(r"^(?:SI/NACH|NACH|SI|AUTOPAY|AUTODEBIT|ECS|ACH\s*(?:CR|DR)?)[/\s*:-]+", re.I)),
    ("NEFT", re.compile(r"^(?:NEFT|RTGS|CMS|CMP)[/\s*:-]+", re.I)),
    ("IMPS", re.compile(r"^IMPS[/\s*:-]+", re.I)),
    ("UPI", re.compile(r"^UPI[/\s*:-]+", re.I)),
    ("POS", re.compile(r"^(?:POS|EDC)[/\s*:-]+", re.I)),
    ("CARD", re.compile(r"^(?:CARD PAYMENT|DEBIT CARD|CREDIT CARD)[/\s*:-]+", re.I)),
    ("ATM", re.compile(r"^(?:ATM WDL|CASH WDL|ATM CASH)[/\s*:-]+", re.I)),
]

# Patterns for sub-codes, terminal numbers, and reference numbers
RE_SUB_CODES = re.compile(r"\b(?:DR|CR|P2M|P2A|P2P|TXN|SALE|PURCHASE|SWIPE|TERMINAL)[/\s*:-]+", re.I)
RE_HANDLE_PREFIX = re.compile(r"\b(?:PAYTM|PHONEPE|GPAY|BHARATPE|AIRTEL|AMAZON)[-_]\d+\b", re.I)
# Alphanumeric reference code must contain at least one digit and be >= 6 chars
RE_UTR_CODE = re.compile(r"\b(?:UTR[-_#\s]*[A-Z0-9]+|[A-Z]{4}\d{6,}|(?=[A-Z0-9]*\d)[A-Z0-9]{7,})\b", re.I)
RE_MASKED_NUM = re.compile(r"\b\d*[xX]{2,}\d*\b")
RE_LONG_NUMBER = re.compile(r"\b\d{4,}\b")
RE_VPA = re.compile(r"\b[\w.+-]+@[\w.-]+\b", re.I)
RE_BANK_UPI_SUFFIX = re.compile(r"/(?:okhdfc|okhdfcbank|okaxis|okicici|oksbi|paytm|ybl|ibl|axl|sbi|icici|hdfcbank|airtel|barodampay|federal|kotak)\b", re.I)
RE_DOMAIN_SUFFIX = re.compile(r"\b(?:G\.CO/HELPPAY|HELP\.UBER\.COM|WWW\.[A-Z0-9.-]+\.[A-Z]{2,}|[A-Z0-9.-]+\.COM)\b", re.I)
RE_SPECIAL_PUNCT = re.compile(r"[*_/#:;.,\\|\(\)\[\]\{\}\"\'`~-]")


@dataclass(frozen=True)
class NormalizedNarration:
    raw: str
    normalized: str
    rail: str
    tokens: Tuple[str, ...]

    def __str__(self) -> str:
        return self.normalized


def normalize_transaction_narration(description: Optional[str]) -> NormalizedNarration:
    """
    Cleans raw banking descriptions into normalized merchant strings.
    Guaranteed safe on empty, None, or malformed inputs.
    """
    if not description or not str(description).strip():
        return NormalizedNarration(raw="", normalized="", rail="UNKNOWN", tokens=())

    raw_text = str(description).strip()
    norm = unicodedata.normalize("NFKC", raw_text)

    # 1. Detect and strip primary payment rail
    detected_rail = "UNKNOWN"
    for rail_name, pattern in RAIL_PATTERNS:
        if pattern.search(norm):
            detected_rail = rail_name
            norm = pattern.sub(" ", norm)
            break

    # 2. Strip UPI bank suffix, domains, VPAs
    norm = RE_BANK_UPI_SUFFIX.sub(" ", norm)
    norm = RE_DOMAIN_SUFFIX.sub(" ", norm)
    norm = RE_VPA.sub(" ", norm)

    # 3. Strip provider transaction handles (e.g. PAYTM-984736) and sub-codes
    norm = RE_HANDLE_PREFIX.sub(" ", norm)
    norm = RE_SUB_CODES.sub(" ", norm)

    # 4. Strip UTR references, masked cards, and long identifiers
    norm = RE_UTR_CODE.sub(" ", norm)
    norm = RE_MASKED_NUM.sub(" ", norm)
    norm = RE_LONG_NUMBER.sub(" ", norm)

    # 5. Clean punctuation and casing
    norm = norm.casefold()
    norm = RE_SPECIAL_PUNCT.sub(" ", norm)

    # 6. Token extraction & boilerplate removal
    words = [w.strip() for w in norm.split() if w.strip()]

    meaningful = []
    for w in words:
        if w in BOILERPLATE_TOKENS:
            continue
        meaningful.append(w)

    # If all tokens were stripped as boilerplate, fall back to non-empty original alpha words
    if not meaningful and words:
        meaningful = [w for w in words if w.isalpha()]

    normalized_str = " ".join(meaningful).strip()

    return NormalizedNarration(
        raw=raw_text,
        normalized=normalized_str,
        rail=detected_rail,
        tokens=tuple(meaningful)
    )
