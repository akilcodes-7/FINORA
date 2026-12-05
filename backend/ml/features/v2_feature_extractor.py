"""
FINORA Transaction Classifier V2 - Feature Extraction Engine.

Implements feature extraction for Classifier V2 using Merchant Intelligence V1:
- Extracts cleaned narration, normalized merchant, merchant sub-tokens.
- Resolves canonical merchant identity, confidence tier, and resolution method.
- Detects payment rail, banking prefix, transaction direction, and domain context tokens.
- Constructs model-ready composite representations while strictly preventing label leakage.
"""

import re
import unicodedata
from typing import Dict, List, Optional, Tuple, Any
import pandas as pd

from backend.app.intelligence.merchant_normalizer import (
    NormalizedNarration,
    normalize_transaction_narration,
    BOILERPLATE_TOKENS,
)
from backend.app.intelligence.merchants import (
    MerchantResolution,
    resolve_merchant_identity,
)
from backend.app.intelligence.merchant_registry import get_merchant_registry
from .feature_schema import V2FeatureRecord, V2_CORE_FEATURE_COLUMNS

# Domain context keywords to capture structural cues without leaking categories
DOMAIN_CONTEXT_KEYWORDS = {
    # Financial Services / Lending
    "loan", "emi", "interest", "principal", "repayment", "overdue", "charges", "fees", "penalty",
    "brokerage", "demat", "mutual", "fund", "sip", "atm", "cash", "withdrawal",
    # Income / Payroll / Investment
    "salary", "wages", "payroll", "stipend", "honorarium", "dividend", "bonus", "incentive",
    "refund", "cashback", "reimbursement", "interest_credit",
    # Housing / Rent
    "rent", "maintenance", "society", "deposit", "mortgage", "property_tax",
    # Utilities
    "electricity", "power", "light_bill", "water", "gas", "png", "lpg", "cylinder",
    "fiber", "broadband", "postpaid", "prepaid", "recharge", "dth",
    # Healthcare
    "clinic", "hospital", "doctor", "consultation", "diagnostics", "pathology", "pharmacy",
    "medical", "chemist", "insurance", "mediclaim", "premium",
    # Education
    "tuition", "school", "college", "university", "fees", "exam", "coaching", "hostel",
    # Transportation
    "metro", "subway", "train", "ticket", "bus", "toll", "fastag", "cng", "petrol", "diesel", "fuel",
    # Agriculture
    "seeds", "fertilizer", "pesticides", "urea", "dap", "irrigation", "pump", "tractor",
    "harvester", "mandi", "apmc", "kisan", "cultivation", "produce", "crop", "chawl",
    # Software & SaaS
    "subscription", "hosting", "cloud", "saas", "license", "api"
}

# Regex to detect banking direction indicators
RE_CREDIT = re.compile(r"\b(?:CR|CREDIT|RECEIVED|DEPOSIT|DISBURSAL|REFUND|SALARY)\b", re.I)
RE_DEBIT = re.compile(r"\b(?:DR|DEBIT|PAID|PAYMENT|PURCHASE|WITHDRAWAL|SPENT)\b", re.I)

# Regex to extract banking narration prefix
RE_BANKING_PREFIX = re.compile(
    r"^(UPI|NEFT|IMPS|RTGS|NACH|SI/NACH|AUTODEBIT|AUTOPAY|ECS|ACH(?:\s*[CD]R)?|POS|EDC|ATM|CARD PAYMENT|GATEWAY)",
    re.I
)


def extract_banking_prefix(raw: str) -> str:
    """Extracts leading rail or banking transaction prefix."""
    if not raw:
        return "NONE"
    match = RE_BANKING_PREFIX.match(raw.strip())
    if match:
        prefix = match.group(1).upper()
        if "ACH" in prefix:
            return "ACH"
        if "SI" in prefix or "NACH" in prefix or "AUTO" in prefix:
            return "NACH"
        if "POS" in prefix or "EDC" in prefix:
            return "POS"
        return prefix
    return "NONE"


def infer_transaction_direction(
    raw: str,
    transaction_type: Optional[str] = None,
    amount: Optional[float] = None
) -> str:
    """
    Infers direction ('debit', 'credit', or 'unknown') from narration tokens or transaction metadata.
    Avoids 1-to-1 mapping with 'Income' category since credits can be refunds or transfers.
    """
    if transaction_type:
        tt = str(transaction_type).strip().lower()
        if tt == "income":
            return "credit"
        elif tt == "expense":
            return "debit"
        elif tt == "transfer":
            # For transfers, look at raw tokens or default to debit
            pass

    if raw:
        # Check explicit narration markers
        if re.search(r"\b(?:CR|CREDIT|RECEIVED|DISBURSAL|REFUND)\b", raw, re.I):
            return "credit"
        if re.search(r"\b(?:DR|DEBIT|PAID|PURCHASE|WITHDRAWAL)\b", raw, re.I):
            return "debit"

    if amount is not None:
        if amount < 0:
            return "debit"

    return "debit"  # default banking assumption for retail expenses


def extract_context_tokens(text: str) -> List[str]:
    """Finds informative domain context words in the narration text."""
    if not text:
        return []
    words = re.findall(r"[a-z_]+", text.lower())
    found = []
    for w in words:
        if w in DOMAIN_CONTEXT_KEYWORDS and w not in found:
            found.append(w)
    return found


def extract_v2_features(
    description: Optional[str],
    transaction_type: Optional[str] = None,
    amount: Optional[float] = None,
    user_aliases: Optional[Dict[str, str]] = None,
) -> V2FeatureRecord:
    """
    Extracts complete, structured V2 feature representation from a single transaction.
    Thread-safe and guaranteed non-crashing on missing or malformed inputs.
    """
    raw_str = str(description).strip() if description else ""

    if not raw_str:
        return V2FeatureRecord(
            raw_narration="",
            cleaned_narration="",
            normalized_merchant="",
            merchant_tokens="",
            canonical_merchant="__UNKNOWN__",
            merchant_aliases="",
            is_known_merchant=False,
            merchant_resolution_method="unresolved",
            merchant_confidence=0.0,
            merchant_confidence_tier="NONE",
            detected_payment_rail="UNKNOWN",
            banking_prefix="NONE",
            transaction_direction="unknown",
            context_tokens="",
            composite_feature_text="__empty__"
        )

    # 1. Syntactic cleaning
    norm_nfkc = unicodedata.normalize("NFKC", raw_str)
    cleaned_narration = re.sub(r"\s+", " ", norm_nfkc.lower()).strip()

    # 2. Merchant Normalization via Merchant Intelligence V1
    norm_res: NormalizedNarration = normalize_transaction_narration(raw_str)
    norm_merchant = norm_res.normalized
    merchant_tokens_str = " ".join(norm_res.tokens)
    detected_rail = norm_res.rail

    # 3. Identity Resolution via Merchant Registry
    res: MerchantResolution = resolve_merchant_identity(
        description=raw_str,
        raw_merchant=norm_merchant,
        user_aliases=user_aliases
    )

    canonical_name = res.canonical if (res.canonical and res.is_known) else "__UNKNOWN__"
    is_known = bool(res.is_known and res.canonical)
    res_method = res.method if res.method else ("unresolved" if not is_known else "exact_canonical")
    res_conf = round(float(res.confidence), 4)

    # Confidence tier binning
    if res_conf >= 0.90:
        conf_tier = "HIGH"
    elif res_conf >= 0.70:
        conf_tier = "MEDIUM"
    elif res_conf > 0.0:
        conf_tier = "LOW"
    else:
        conf_tier = "NONE"

    # Registry aliases lookup if known
    aliases_str = ""
    if is_known and canonical_name != "__UNKNOWN__":
        reg = get_merchant_registry()
        entry = reg.lookup_canonical(canonical_name)
        if entry and entry.aliases:
            aliases_str = "|".join(entry.aliases)

    # 4. Context & Rail Extraction
    banking_prefix = extract_banking_prefix(raw_str)
    direction = infer_transaction_direction(raw_str, transaction_type, amount)
    ctx_tokens = extract_context_tokens(f"{cleaned_narration} {norm_merchant}")
    ctx_tokens_str = " ".join(ctx_tokens)

    # 5. Composite Model-Ready Text Construction
    # Structured representation avoiding token collision
    tokens_composite = []
    
    # Core merchant representation (primary semantic signal)
    if norm_merchant:
        tokens_composite.append(norm_merchant)
    elif cleaned_narration:
        tokens_composite.append(cleaned_narration)
    else:
        tokens_composite.append("__unknown_merchant__")

    # Atomic namespaced structural tokens
    tokens_composite.append(f"__rail_{detected_rail.lower()}__")
    tokens_composite.append(f"__dir_{direction.lower()}__")
    tokens_composite.append(f"__known_{'yes' if is_known else 'no'}__")
    tokens_composite.append(f"__tier_{conf_tier.lower()}__")
    tokens_composite.append(f"__method_{res_method.lower()}__")

    if is_known and canonical_name != "__UNKNOWN__":
        # Clean canonical slug for atomic token
        canon_slug = re.sub(r"[^a-z0-9]+", "_", canonical_name.lower()).strip("_")
        tokens_composite.append(f"__canon_{canon_slug}__")

    if ctx_tokens_str:
        tokens_composite.append(ctx_tokens_str)

    composite_text = " ".join(tokens_composite)

    return V2FeatureRecord(
        raw_narration=raw_str,
        cleaned_narration=cleaned_narration,
        normalized_merchant=norm_merchant,
        merchant_tokens=merchant_tokens_str,
        canonical_merchant=canonical_name,
        merchant_aliases=aliases_str,
        is_known_merchant=is_known,
        merchant_resolution_method=res_method,
        merchant_confidence=res_conf,
        merchant_confidence_tier=conf_tier,
        detected_payment_rail=detected_rail,
        banking_prefix=banking_prefix,
        transaction_direction=direction,
        context_tokens=ctx_tokens_str,
        composite_feature_text=composite_text
    )


def extract_features_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extracts structured V2 features across an entire pandas DataFrame.
    Returns DataFrame containing original columns enriched with all V2_CORE_FEATURE_COLUMNS.
    """
    records = []
    has_type = "transaction_type" in df.columns
    has_amt = "amount" in df.columns

    for idx, row in enumerate(df.itertuples(index=False)):
        desc = getattr(row, "description", None)
        ttype = getattr(row, "transaction_type", None) if has_type else None
        amt = getattr(row, "amount", None) if has_amt else None

        feat = extract_v2_features(
            description=desc,
            transaction_type=ttype,
            amount=amt
        )
        records.append(feat.to_dict())

    feat_df = pd.DataFrame(records)
    # Combine original non-overlapping columns with extracted features
    for col in feat_df.columns:
        df[col] = feat_df[col].values

    return df
