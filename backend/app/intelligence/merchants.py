"""
FINORA Merchant Intelligence Layer V1.

Provides high-accuracy merchant normalization, identity resolution, alias mapping,
and payment rail detection from messy banking narrations.
Protects against false positives through unambiguous token matching and conservative abstention.
"""

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
from typing import Dict, Optional, Tuple

from .merchant_normalizer import (
    NormalizedNarration,
    normalize_transaction_narration,
    BOILERPLATE_TOKENS,
    RAIL_PATTERNS,
)
from .merchant_registry import get_merchant_registry, MerchantEntry

# Backward-compatibility alias
BOILERPLATE = BOILERPLATE_TOKENS
RAIL_PREFIX = re.compile(r"^(?:upi|imps|neft|rtgs|pos|ach|ecs)[/\s:-]+", re.I)
VPA = re.compile(r"\b[\w.+-]+@[\w.-]+\b", re.I)
LONG_ID = re.compile(r"\b\d{4,}\b")


@dataclass(frozen=True)
class MerchantResolution:
    raw: str
    normalized: str
    canonical: Optional[str]
    confidence: float
    method: str
    alternatives: Tuple[Tuple[str, float], ...] = ()
    is_known: bool = False
    category: Optional[str] = None
    rail: str = "UNKNOWN"

    @property
    def is_resolved(self) -> bool:
        return self.canonical is not None and self.confidence >= 0.70


def normalize_merchant(description: str) -> str:
    """Extract and clean merchant string from transaction narration."""
    norm = normalize_transaction_narration(description)
    return norm.normalized


def resolve_merchant(
    description: str,
    aliases: Optional[Dict[str, str]] = None,
    *,
    threshold: float = 0.92,
    min_margin: float = 0.10
) -> MerchantResolution:
    """
    Resolve merchant using user aliases and sequence matching.
    Preserves exact backward compatibility with existing tests and callers.
    """
    norm_res = normalize_transaction_narration(description)
    normalized = norm_res.normalized
    alias_map = aliases or {}

    # 1. Exact alias match from user/provided dictionary
    exact = {normalize_merchant(alias): canonical for alias, canonical in alias_map.items()}
    if normalized in exact and normalized:
        return MerchantResolution(
            raw=description,
            normalized=normalized,
            canonical=exact[normalized],
            confidence=1.0,
            method="user_alias",
            is_known=True,
            rail=norm_res.rail,
        )

    # 2. Fuzzy alias evaluation if provided
    candidates = []
    for alias, canonical in alias_map.items():
        key = normalize_merchant(alias)
        if not key:
            continue
        score = SequenceMatcher(None, normalized, key).ratio()
        candidates.append((canonical, score))

    if candidates:
        best_by_canonical: Dict[str, float] = {}
        for name, score in candidates:
            best_by_canonical[name] = max(score, best_by_canonical.get(name, 0))
        ranked = sorted(best_by_canonical.items(), key=lambda x: x[1], reverse=True)
        best = ranked[0]
        second = ranked[1][1] if len(ranked) > 1 else 0.0

        if best[1] >= threshold and (best[1] - second) >= min_margin:
            return MerchantResolution(
                raw=description,
                normalized=normalized,
                canonical=best[0],
                confidence=best[1],
                method="fuzzy_alias",
                alternatives=tuple((n, s) for n, s in ranked[:3]),
                is_known=True,
                rail=norm_res.rail,
            )
        else:
            return MerchantResolution(
                raw=description,
                normalized=normalized,
                canonical=None,
                confidence=best[1],
                method="ambiguous",
                alternatives=tuple((n, s) for n, s in ranked[:3]),
                is_known=False,
                rail=norm_res.rail,
            )

    # 3. Fallback to canonical seed registry lookup if no user alias matched
    return resolve_merchant_identity(description=description, user_aliases=aliases)


def resolve_merchant_identity(
    description: str,
    raw_merchant: str = "",
    user_aliases: Optional[Dict[str, str]] = None,
) -> MerchantResolution:
    """
    Foundational Merchant Identity Resolution engine for FINORA.
    Maps normalized merchant text to canonical identities via:
    1. User corrections / user-provided aliases
    2. Exact canonical matches in the merchant registry
    3. Exact alias matches in the merchant registry
    4. Safe normalized token matches with anti-ambiguity guardrails
    5. Clean abstention for unknown or ambiguous merchants
    """
    target_str = (raw_merchant or description or "").strip()
    norm_res = normalize_transaction_narration(target_str)
    normalized = norm_res.normalized

    if not normalized:
        return MerchantResolution(
            raw=target_str,
            normalized="",
            canonical=None,
            confidence=0.0,
            method="unresolved",
            is_known=False,
            rail=norm_res.rail,
        )

    # 1. User Aliases / Corrections check
    if user_aliases:
        alias_clean = {normalize_merchant(a): c for a, c in user_aliases.items()}
        if normalized in alias_clean:
            return MerchantResolution(
                raw=target_str,
                normalized=normalized,
                canonical=alias_clean[normalized],
                confidence=1.0,
                method="user_alias",
                is_known=True,
                rail=norm_res.rail,
            )

    # 2. Canonical Merchant Registry Lookup
    registry = get_merchant_registry()
    match_result = registry.match_normalized_text(normalized)

    if match_result:
        entry, method, conf = match_result
        return MerchantResolution(
            raw=target_str,
            normalized=normalized,
            canonical=entry.canonical_name,
            confidence=conf,
            method=method,
            is_known=True,
            category=entry.default_category,
            rail=norm_res.rail,
        )

    # 3. Unknown Merchant (clean abstention, never force-matching)
    return MerchantResolution(
        raw=target_str,
        normalized=normalized,
        canonical=None,
        confidence=0.0,
        method="unresolved",
        is_known=False,
        rail=norm_res.rail,
    )
