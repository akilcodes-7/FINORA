"""
FINORA Shadow Classification Service.

Integrates the trained transaction classifiers in SHADOW MODE:
- Loads models as in-memory cached singletons (thread-safe, zero reload overhead).
- Supports parallel shadow evaluation of V1 (Linear SVM) and V2 (Multi-Channel SVM + Merchant Intelligence).
- Performs inference alongside authoritative categorization without altering authoritative categories.
- Tracks agreement (Rule vs V1, Rule vs V2, V1 vs V2), confidence, latencies, and taxonomy boundaries.
- Records shadow metrics for live observation and evaluation.
- Strict isolation: any failure, exception, or corrupted input fails gracefully and NEVER
  interrupts transaction creation, CSV ingestion, or financial calculations.
"""

import logging
from pathlib import Path
import threading
import time
from decimal import Decimal
from typing import Any, Dict, Optional, Set
import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from ..core.config import settings
from .shadow_metrics import shadow_metrics_service
from backend.ml.features.v2_feature_extractor import extract_v2_features

logger = logging.getLogger(__name__)

CANONICAL_TAXONOMY_CATEGORIES: Set[str] = {
    "Agriculture",
    "Education",
    "Financial Services",
    "Food & Dining",
    "Groceries",
    "Health & Fitness",
    "Housing",
    "Income",
    "Lifestyle & Entertainment",
    "Shopping",
    "Software & Subscriptions",
    "Transportation",
    "Uncategorized",
    "Utilities",
}

# V1 Singleton Cache
_MODEL_CACHE: Optional[Any] = None
_MODEL_VERSION_CACHED: Optional[str] = None
_MODEL_LOCK = threading.Lock()

# V2 Singleton Cache
_MODEL_V2_CACHE: Optional[Any] = None
_MODEL_V2_VERSION_CACHED: Optional[str] = None
_MODEL_V2_LOCK = threading.Lock()

_V2_MODEL_PATH = Path(__file__).resolve().parents[2] / "ml" / "models" / "transaction_classifier_v2" / "model.joblib"


def get_shadow_model(version: Optional[str] = None) -> Optional[Any]:
    """
    Get or load the cached shadow model V1 singleton.
    Thread-safe and fails gracefully if artifacts are missing or corrupt.
    """
    global _MODEL_CACHE, _MODEL_VERSION_CACHED
    target_version = version or settings.shadow_model_version

    if _MODEL_CACHE is not None and _MODEL_VERSION_CACHED == target_version:
        return _MODEL_CACHE

    with _MODEL_LOCK:
        if _MODEL_CACHE is not None and _MODEL_VERSION_CACHED == target_version:
            return _MODEL_CACHE

        try:
            from backend.ml.inference.categorizer import load_categorizer
            model = load_categorizer(target_version, allow_research=True)
            _MODEL_CACHE = model
            _MODEL_VERSION_CACHED = target_version
            logger.info("Loaded shadow model singleton V1: %s", target_version)
            return _MODEL_CACHE
        except Exception as e:
            logger.warning("Failed to load shadow model V1 '%s': %s", target_version, e)
            return None


def _configure_inference_threads(model: Any) -> None:
    """Ensure in-memory model uses single-thread sequential execution for ultra-low latency single-row inference."""
    try:
        if hasattr(model, "named_steps"):
            prep = model.named_steps.get("preprocessor")
            if prep:
                prep.n_jobs = 1
                if hasattr(prep, "transformers_"):
                    for item in prep.transformers_:
                        trans = item[1]
                        if hasattr(trans, "n_jobs"):
                            trans.n_jobs = 1
                if hasattr(prep, "transformers"):
                    for item in prep.transformers:
                        trans = item[1]
                        if hasattr(trans, "n_jobs"):
                            trans.n_jobs = 1
            clf = model.named_steps.get("clf")
            if clf:
                clf.n_jobs = 1
    except Exception as e:
        logger.debug("Non-critical inference thread configuration note: %s", e)


def get_shadow_model_v2(model_path: Optional[Path] = None) -> Optional[Any]:
    """
    Get or load the cached shadow model V2 singleton.
    Thread-safe and fails gracefully if artifacts are missing or corrupt.
    """
    global _MODEL_V2_CACHE, _MODEL_V2_VERSION_CACHED
    target_path = model_path or _V2_MODEL_PATH
    target_version = settings.shadow_v2_model_version

    if _MODEL_V2_CACHE is not None and _MODEL_V2_VERSION_CACHED == target_version:
        return _MODEL_V2_CACHE

    with _MODEL_V2_LOCK:
        if _MODEL_V2_CACHE is not None and _MODEL_V2_VERSION_CACHED == target_version:
            return _MODEL_V2_CACHE

        try:
            if not target_path.exists():
                logger.warning("Shadow model V2 artifact not found at: %s", target_path)
                return None
            model = joblib.load(target_path)
            _configure_inference_threads(model)
            _MODEL_V2_CACHE = model
            _MODEL_V2_VERSION_CACHED = target_version
            logger.info("Loaded shadow model singleton V2: %s", target_version)
            return _MODEL_V2_CACHE
        except Exception as e:
            logger.warning("Failed to load shadow model V2 '%s': %s", target_version, e)
            return None


def clear_model_cache() -> None:
    """Clear cached singletons for both V1 and V2 (for tests)."""
    global _MODEL_CACHE, _MODEL_VERSION_CACHED
    global _MODEL_V2_CACHE, _MODEL_V2_VERSION_CACHED
    with _MODEL_LOCK:
        _MODEL_CACHE = None
        _MODEL_VERSION_CACHED = None
    with _MODEL_V2_LOCK:
        _MODEL_V2_CACHE = None
        _MODEL_V2_VERSION_CACHED = None


def run_shadow_prediction(
    description: str,
    authoritative_category: str,
    model_override: Optional[Any] = None,
    version_override: Optional[str] = None,
    user_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Execute V1 shadow inference on a transaction description.
    Strictly isolated and safe: never throws exceptions.
    """
    if not settings.shadow_mode_enabled:
        shadow_metrics_service.record({
            "status": "disabled",
            "description": description,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": None,
            "inference_duration_ms": 0.0,
            "model_version": version_override or settings.shadow_model_version,
            "is_valid_taxonomy": False,
        })
        return None

    desc = (description or "").strip()
    if not desc:
        record = {
            "status": "skipped",
            "reason": "empty_description",
            "description": description,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": False,
            "inference_duration_ms": 0.0,
            "model_version": version_override or settings.shadow_model_version,
            "is_valid_taxonomy": False,
        }
        shadow_metrics_service.record(record)
        return record

    model = model_override or get_shadow_model(version_override)
    if model is None:
        record = {
            "status": "model_unavailable",
            "reason": "model_could_not_be_loaded",
            "description": desc,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": False,
            "inference_duration_ms": 0.0,
            "model_version": version_override or settings.shadow_model_version,
            "is_valid_taxonomy": False,
        }
        shadow_metrics_service.record(record)
        return record

    start_time = time.perf_counter()
    try:
        if hasattr(model, "predict_proba"):
            probs = model.predict_proba([desc])[0]
            best_idx = int(np.argmax(probs))
            predicted_category = str(model.classes_[best_idx])
            confidence = float(probs[best_idx])
        elif hasattr(model, "predict"):
            predicted_category = str(model.predict([desc])[0])
            confidence = 1.0
        else:
            raise TypeError("Model lacks predict or predict_proba method")

        duration_ms = round((time.perf_counter() - start_time) * 1000.0, 3)

        # Validate taxonomy boundaries
        is_valid_taxonomy = predicted_category in CANONICAL_TAXONOMY_CATEGORIES
        status = "success" if is_valid_taxonomy else "invalid_taxonomy"

        # Compare with authoritative category
        ml_matches_authoritative = (predicted_category == authoritative_category)

        record = {
            "status": status,
            "user_id": user_id,
            "description": desc,
            "authoritative_category": authoritative_category,
            "predicted_category": predicted_category,
            "confidence": confidence,
            "ml_matches_authoritative": ml_matches_authoritative,
            "inference_duration_ms": duration_ms,
            "model_version": version_override or settings.shadow_model_version,
            "is_valid_taxonomy": is_valid_taxonomy,
        }
        shadow_metrics_service.record(record)
        return record

    except Exception as e:
        duration_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
        logger.warning("Shadow prediction V1 failed for '%s': %s", desc, e)
        record = {
            "status": "inference_error",
            "error": str(e),
            "description": desc,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": False,
            "inference_duration_ms": duration_ms,
            "model_version": version_override or settings.shadow_model_version,
            "is_valid_taxonomy": False,
        }
        shadow_metrics_service.record(record)
        return record


def run_shadow_prediction_v2(
    description: str,
    authoritative_category: str,
    transaction_type: Optional[str] = None,
    amount: Optional[float] = None,
    model_override: Optional[Any] = None,
    version_override: Optional[str] = None,
    user_aliases: Optional[Dict[str, str]] = None,
    user_id: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Execute V2 shadow inference using Multi-Channel architecture & Merchant Intelligence.
    Extracts structured features, formats DataFrame, and runs calibrated SVM prediction.
    Strictly isolated and safe: never throws exceptions.
    """
    if not settings.shadow_v2_enabled:
        shadow_metrics_service.record_v2({
            "status": "disabled",
            "description": description,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": None,
            "feature_duration_ms": 0.0,
            "model_duration_ms": 0.0,
            "inference_duration_ms": 0.0,
            "total_duration_ms": 0.0,
            "model_version": version_override or settings.shadow_v2_model_version,
            "is_valid_taxonomy": False,
        })
        return None

    desc = (description or "").strip()
    if not desc:
        record = {
            "status": "skipped",
            "reason": "empty_description",
            "description": description,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": False,
            "feature_duration_ms": 0.0,
            "model_duration_ms": 0.0,
            "inference_duration_ms": 0.0,
            "total_duration_ms": 0.0,
            "model_version": version_override or settings.shadow_v2_model_version,
            "is_valid_taxonomy": False,
        }
        shadow_metrics_service.record_v2(record)
        return record

    model = model_override or get_shadow_model_v2()
    if model is None:
        record = {
            "status": "model_unavailable",
            "reason": "model_v2_could_not_be_loaded",
            "description": desc,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": False,
            "feature_duration_ms": 0.0,
            "model_duration_ms": 0.0,
            "inference_duration_ms": 0.0,
            "total_duration_ms": 0.0,
            "model_version": version_override or settings.shadow_v2_model_version,
            "is_valid_taxonomy": False,
        }
        shadow_metrics_service.record_v2(record)
        return record

    t0_feat = time.perf_counter()
    try:
        # Step 1: Feature Extraction
        feat_record = extract_v2_features(
            description=desc,
            transaction_type=transaction_type,
            amount=amount,
            user_aliases=user_aliases,
        )
        feature_duration_ms = round((time.perf_counter() - t0_feat) * 1000.0, 3)

        # Step 2: Model Inference via DataFrame
        t0_model = time.perf_counter()
        df_input = pd.DataFrame([{
            "description": desc,
            "normalized_merchant": feat_record.normalized_merchant,
            "detected_payment_rail": feat_record.detected_payment_rail,
            "transaction_direction": feat_record.transaction_direction,
        }])

        if hasattr(model, "predict_proba"):
            probs = model.predict_proba(df_input)[0]
            best_idx = int(np.argmax(probs))
            predicted_category = str(model.classes_[best_idx])
            confidence = float(probs[best_idx])
        elif hasattr(model, "predict"):
            predicted_category = str(model.predict(df_input)[0])
            confidence = 1.0
        else:
            raise TypeError("Model lacks predict or predict_proba method")

        model_duration_ms = round((time.perf_counter() - t0_model) * 1000.0, 3)
        total_duration_ms = round(feature_duration_ms + model_duration_ms, 3)

        # Validate taxonomy boundaries
        is_valid_taxonomy = predicted_category in CANONICAL_TAXONOMY_CATEGORIES
        status = "success" if is_valid_taxonomy else "invalid_taxonomy"
        ml_matches_authoritative = (predicted_category == authoritative_category)

        record = {
            "status": status,
            "user_id": user_id,
            "description": desc,
            "authoritative_category": authoritative_category,
            "predicted_category": predicted_category,
            "confidence": confidence,
            "ml_matches_authoritative": ml_matches_authoritative,
            "feature_duration_ms": feature_duration_ms,
            "model_duration_ms": model_duration_ms,
            "inference_duration_ms": total_duration_ms,
            "total_duration_ms": total_duration_ms,
            "model_version": version_override or settings.shadow_v2_model_version,
            "is_valid_taxonomy": is_valid_taxonomy,
            "normalized_merchant": feat_record.normalized_merchant,
            "payment_rail": feat_record.detected_payment_rail,
            "direction": feat_record.transaction_direction,
        }
        shadow_metrics_service.record_v2(record)
        return record

    except Exception as e:
        total_duration_ms = round((time.perf_counter() - t0_feat) * 1000.0, 3)
        logger.warning("Shadow prediction V2 failed for '%s': %s", desc, e)
        record = {
            "status": "inference_error",
            "error": str(e),
            "description": desc,
            "authoritative_category": authoritative_category,
            "predicted_category": None,
            "confidence": None,
            "ml_matches_authoritative": False,
            "feature_duration_ms": 0.0,
            "model_duration_ms": 0.0,
            "inference_duration_ms": total_duration_ms,
            "total_duration_ms": total_duration_ms,
            "model_version": version_override or settings.shadow_v2_model_version,
            "is_valid_taxonomy": False,
        }
        shadow_metrics_service.record_v2(record)
        return record


def record_shadow_prediction(
    db: Optional[Session],
    description: str,
    authoritative_category: str,
    transaction_id: Optional[int] = None,
    user_id: Optional[int] = None,
    model_override: Optional[Any] = None,
    transaction_type: Optional[str] = None,
    amount: Optional[float] = None,
    model_v2_override: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    """
    Execute parallel shadow predictions (V1 and V2) and optionally persist audit logs to DB.
    Guaranteed non-blocking: catches and suppresses any DB or execution error.
    Returns combined dictionary preserving V1 top-level keys for backward compatibility,
    enriched with V2 results and agreement metadata.
    """
    # 1. Run V1 prediction
    v1_result = run_shadow_prediction(
        description=description,
        authoritative_category=authoritative_category,
        model_override=model_override,
        user_id=user_id,
    )

    # 2. Run V2 prediction
    v2_result = run_shadow_prediction_v2(
        description=description,
        authoritative_category=authoritative_category,
        transaction_type=transaction_type,
        amount=amount,
        model_override=model_v2_override,
        user_id=user_id,
    )

    # 3. Record dual event for comparison tracking
    shadow_metrics_service.record_dual(v1_result, v2_result, user_id=user_id)

    # 4. Safely persist logs to DB
    if db is not None:
        try:
            from ..models import ShadowPredictionLog

            # Persist V1 log
            if v1_result is not None and settings.shadow_mode_enabled:
                log_v1 = ShadowPredictionLog(
                    transaction_id=transaction_id,
                    user_id=user_id,
                    description=v1_result["description"][:500],
                    authoritative_category=v1_result["authoritative_category"][:100],
                    predicted_category=(v1_result.get("predicted_category") or "None")[:100],
                    confidence=Decimal(str(round(v1_result["confidence"], 4))) if v1_result.get("confidence") is not None else Decimal("0.0000"),
                    ml_matches_authoritative=bool(v1_result.get("ml_matches_authoritative", False)),
                    inference_duration_ms=Decimal(str(v1_result.get("inference_duration_ms", 0.0))),
                    model_version=v1_result.get("model_version", settings.shadow_model_version)[:100],
                    is_valid_taxonomy=bool(v1_result.get("is_valid_taxonomy", False)),
                    status=v1_result.get("status", "unknown")[:50],
                )
                db.add(log_v1)

            # Persist V2 log (avoid duplicating raw narration when linked to transaction_id)
            if v2_result is not None and settings.shadow_v2_enabled:
                stored_desc = "" if transaction_id is not None else v2_result["description"][:500]
                log_v2 = ShadowPredictionLog(
                    transaction_id=transaction_id,
                    user_id=user_id,
                    description=stored_desc,
                    authoritative_category=v2_result["authoritative_category"][:100],
                    predicted_category=(v2_result.get("predicted_category") or "None")[:100],
                    confidence=Decimal(str(round(v2_result["confidence"], 4))) if v2_result.get("confidence") is not None else Decimal("0.0000"),
                    ml_matches_authoritative=bool(v2_result.get("ml_matches_authoritative", False)),
                    inference_duration_ms=Decimal(str(v2_result.get("total_duration_ms", 0.0))),
                    model_version=v2_result.get("model_version", settings.shadow_v2_model_version)[:100],
                    is_valid_taxonomy=bool(v2_result.get("is_valid_taxonomy", False)),
                    status=v2_result.get("status", "unknown")[:50],
                )
                db.add(log_v2)

            db.commit()
        except Exception as e:
            logger.warning("Failed to persist shadow prediction logs: %s", e)
            try:
                db.rollback()
            except Exception:
                pass

    # Construct combined result object
    if v1_result is not None:
        combined = dict(v1_result)
        combined["v2"] = v2_result
        if v1_result.get("status") == "success" and v2_result and v2_result.get("status") == "success":
            combined["v1_v2_agreement"] = bool(v1_result.get("predicted_category") == v2_result.get("predicted_category"))
        else:
            combined["v1_v2_agreement"] = None
        return combined
    elif v2_result is not None:
        combined = dict(v2_result)
        combined["v2"] = v2_result
        combined["v1_v2_agreement"] = None
        return combined

    return None
