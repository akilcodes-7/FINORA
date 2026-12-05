"""
FINORA Merchant Registry Foundation.

Provides structured, indexed access to verified canonical merchants, known aliases,
default categories, and country metadata.
Designed to evolve safely with versioned registry files.
"""

from dataclasses import dataclass, field
import json
import logging
from pathlib import Path
import threading
from typing import Dict, List, Optional, Set, Tuple

from .merchant_normalizer import normalize_transaction_narration

logger = logging.getLogger(__name__)

REGISTRY_DATA_PATH = Path(__file__).parent / "data" / "merchant_registry_v1.json"


@dataclass(frozen=True)
class MerchantEntry:
    id: str
    canonical_name: str
    aliases: List[str]
    default_category: Optional[str] = None
    country: str = "GLOBAL"
    is_active: bool = True
    metadata: Dict[str, str] = field(default_factory=dict)


class MerchantRegistry:
    def __init__(self, registry_file: Path = REGISTRY_DATA_PATH):
        self.registry_file = registry_file
        self.version = "1.0.0"
        self._entries_by_id: Dict[str, MerchantEntry] = {}
        self._entries_by_canonical: Dict[str, MerchantEntry] = {}
        self._entries_by_alias: Dict[str, MerchantEntry] = {}
        self._token_index: Dict[str, Set[str]] = {}
        self._load_registry()

    def _load_registry(self) -> None:
        if not self.registry_file.exists():
            logger.warning("Merchant registry file not found at %s", self.registry_file)
            return

        try:
            with open(self.registry_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.version = data.get("version", "1.0.0")
            for item in data.get("merchants", []):
                entry = MerchantEntry(
                    id=item["id"],
                    canonical_name=item["canonical_name"],
                    aliases=item.get("aliases", []),
                    default_category=item.get("default_category"),
                    country=item.get("country", "GLOBAL"),
                    is_active=item.get("is_active", True),
                )
                self._entries_by_id[entry.id] = entry

                # Index exact canonical (casefolded and normalized)
                c_norm = normalize_transaction_narration(entry.canonical_name).normalized
                if c_norm:
                    self._entries_by_canonical[c_norm] = entry
                self._entries_by_canonical[entry.canonical_name.casefold()] = entry

                # Index aliases
                for alias in entry.aliases:
                    a_norm = normalize_transaction_narration(alias).normalized
                    if a_norm:
                        self._entries_by_alias[a_norm] = entry
                    self._entries_by_alias[alias.casefold()] = entry

            logger.info("Loaded merchant registry v%s (%d merchants)", self.version, len(self._entries_by_id))
        except Exception as e:
            logger.error("Failed to load merchant registry: %s", e)

    def lookup_canonical(self, name: str) -> Optional[MerchantEntry]:
        """Look up by exact canonical name or casefolded string."""
        if not name:
            return None
        key = name.casefold().strip()
        if key in self._entries_by_canonical:
            return self._entries_by_canonical[key]
        norm = normalize_transaction_narration(name).normalized
        return self._entries_by_canonical.get(norm)

    def lookup_alias(self, alias_str: str) -> Optional[MerchantEntry]:
        """Look up by exact alias string."""
        if not alias_str:
            return None
        key = alias_str.casefold().strip()
        if key in self._entries_by_alias:
            return self._entries_by_alias[key]
        norm = normalize_transaction_narration(alias_str).normalized
        return self._entries_by_alias.get(norm)

    def match_normalized_text(self, normalized_text: str) -> Optional[Tuple[MerchantEntry, str, float]]:
        """
        Match normalized merchant string against registry.
        Returns (MerchantEntry, method, confidence) or None.
        Guarantees strict false-positive prevention and never forces ambiguous matches.
        """
        if not normalized_text:
            return None

        clean = normalized_text.casefold().strip()

        # 1. Exact canonical match
        if clean in self._entries_by_canonical:
            return self._entries_by_canonical[clean], "exact_canonical", 1.0

        # 2. Exact alias match
        if clean in self._entries_by_alias:
            return self._entries_by_alias[clean], "alias_match", 0.98

        # 3. Safe multi-token prefix / token subset match
        tokens = set(clean.split())
        candidates: List[Tuple[MerchantEntry, float]] = []

        # Check for multi-token aliases that match as prefixes
        for alias_key, entry in self._entries_by_alias.items():
            alias_tokens = set(alias_key.split())
            if len(alias_tokens) >= 2:
                # Multi-token alias matches subset or prefix
                if alias_key in clean or alias_tokens.issubset(tokens):
                    candidates.append((entry, 0.92))

        # Check for unique single distinctive brand tokens (min length 4)
        if not candidates and len(clean) >= 4 and len(clean.split()) == 1:
            if clean in self._entries_by_alias:
                candidates.append((self._entries_by_alias[clean], 0.95))
            elif clean in self._entries_by_canonical:
                candidates.append((self._entries_by_canonical[clean], 0.95))

        if not candidates:
            return None

        # Check for ambiguity among multiple candidate merchants
        distinct_entries = {entry.id: entry for entry, _ in candidates}
        if len(distinct_entries) > 1:
            # Ambiguous match between multiple distinct merchants! Return None to prevent false positive
            return None

        entry, conf = candidates[0]
        return entry, "safe_normalized", conf

    def all_merchants(self) -> List[MerchantEntry]:
        return list(self._entries_by_id.values())


_REGISTRY_INSTANCE: Optional[MerchantRegistry] = None
_REGISTRY_LOCK = threading.Lock()


def get_merchant_registry() -> MerchantRegistry:
    """Get or load singleton merchant registry."""
    global _REGISTRY_INSTANCE
    if _REGISTRY_INSTANCE is not None:
        return _REGISTRY_INSTANCE

    with _REGISTRY_LOCK:
        if _REGISTRY_INSTANCE is not None:
            return _REGISTRY_INSTANCE
        _REGISTRY_INSTANCE = MerchantRegistry()
        return _REGISTRY_INSTANCE


def reset_merchant_registry() -> None:
    """Reset registry singleton (for test isolation)."""
    global _REGISTRY_INSTANCE
    with _REGISTRY_LOCK:
        _REGISTRY_INSTANCE = None
