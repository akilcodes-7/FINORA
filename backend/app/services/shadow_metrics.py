"""
Shadow Evaluation Metrics Service for FINORA.

Tracks, computes, and reports live and historical metrics on ML model performance
in shadow mode, including:
- Parallel evaluation of V1 (Linear SVM) and V2 (Multi-Channel SVM + Merchant Intelligence)
- Rule-to-ML agreement rates (Rule vs V1, Rule vs V2)
- Model-to-model agreement rates (V1 vs V2)
- Failure and fallback rates
- Latency percentiles (feature extraction, model inference, total)
- Confidence distribution percentiles
- High-confidence disagreement tracking (Rule vs Model and V1 vs V2)
- Category-level agreement and disagreement breakdown
"""

import threading
from collections import deque
from decimal import Decimal
from typing import Any, Dict, List, Optional
import numpy as np
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..core.config import settings


def _calc_stats(values: List[float], round_digits: int = 4) -> Dict[str, float]:
    if not values:
        return {"min": 0.0, "max": 0.0, "mean": 0.0, "median": 0.0, "p90": 0.0, "p95": 0.0}
    arr = np.array(values, dtype=float)
    return {
        "min": round(float(np.min(arr)), round_digits),
        "max": round(float(np.max(arr)), round_digits),
        "mean": round(float(np.mean(arr)), round_digits),
        "median": round(float(np.median(arr)), round_digits),
        "p90": round(float(np.percentile(arr, 90)), round_digits),
        "p95": round(float(np.percentile(arr, 95)), round_digits),
    }


def _calc_lat_stats(values: List[float]) -> Dict[str, float]:
    if not values:
        return {"min_ms": 0.0, "max_ms": 0.0, "mean_ms": 0.0, "median_ms": 0.0, "p90_ms": 0.0, "p95_ms": 0.0}
    arr = np.array(values, dtype=float)
    return {
        "min_ms": round(float(np.min(arr)), 3),
        "max_ms": round(float(np.max(arr)), 3),
        "mean_ms": round(float(np.mean(arr)), 3),
        "median_ms": round(float(np.median(arr)), 3),
        "p90_ms": round(float(np.percentile(arr, 90)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
    }


class ShadowMetricsStore:
    def __init__(self, max_records: int = 10000):
        self._lock = threading.Lock()
        self.max_records = max_records
        # V1 records
        self._records: deque = deque(maxlen=max_records)
        self._total_calls = 0
        self._successful_calls = 0
        self._skipped_calls = 0
        self._failed_calls = 0

        # V2 records
        self._v2_records: deque = deque(maxlen=max_records)
        self._v2_total_calls = 0
        self._v2_successful_calls = 0
        self._v2_skipped_calls = 0
        self._v2_failed_calls = 0

        # Dual / comparison records
        self._dual_records: deque = deque(maxlen=max_records)

    def record(self, entry: Dict[str, Any]) -> None:
        """Record a V1 evaluation event thread-safely."""
        with self._lock:
            self._total_calls += 1
            status = entry.get("status", "success")
            if status == "success":
                self._successful_calls += 1
            elif status in ("skipped", "disabled"):
                self._skipped_calls += 1
            else:
                self._failed_calls += 1

            self._records.append(entry)

    def record_v2(self, entry: Dict[str, Any]) -> None:
        """Record a V2 evaluation event thread-safely."""
        with self._lock:
            self._v2_total_calls += 1
            status = entry.get("status", "success")
            if status == "success":
                self._v2_successful_calls += 1
            elif status in ("skipped", "disabled"):
                self._v2_skipped_calls += 1
            else:
                self._v2_failed_calls += 1

            self._v2_records.append(entry)

    def record_dual(
        self,
        v1_entry: Optional[Dict[str, Any]],
        v2_entry: Optional[Dict[str, Any]],
        user_id: Optional[int] = None,
    ) -> None:
        """Record a parallel dual-model evaluation event."""
        if not v1_entry and not v2_entry:
            return

        with self._lock:
            dual_event = {
                "user_id": user_id if user_id is not None else (v1_entry or v2_entry or {}).get("user_id"),
                "description": (v1_entry or v2_entry or {}).get("description", ""),
                "authoritative_category": (v1_entry or v2_entry or {}).get("authoritative_category", ""),
                "v1": v1_entry,
                "v2": v2_entry,
            }
            v1_valid = v1_entry and v1_entry.get("status") == "success"
            v2_valid = v2_entry and v2_entry.get("status") == "success"

            dual_event["v1_valid"] = bool(v1_valid)
            dual_event["v2_valid"] = bool(v2_valid)

            if v1_valid and v2_valid:
                v1_cat = v1_entry.get("predicted_category")
                v2_cat = v2_entry.get("predicted_category")
                auth_cat = (v1_entry or v2_entry).get("authoritative_category")
                dual_event["v1_v2_agreement"] = bool(v1_cat == v2_cat)
                dual_event["rule_v1_agreement"] = bool(auth_cat == v1_cat)
                dual_event["rule_v2_agreement"] = bool(auth_cat == v2_cat)
            else:
                dual_event["v1_v2_agreement"] = None
                dual_event["rule_v1_agreement"] = None
                dual_event["rule_v2_agreement"] = None

            self._dual_records.append(dual_event)

    def reset(self) -> None:
        """Reset all in-memory records and counters (for testing)."""
        with self._lock:
            self._records.clear()
            self._total_calls = 0
            self._successful_calls = 0
            self._skipped_calls = 0
            self._failed_calls = 0

            self._v2_records.clear()
            self._v2_total_calls = 0
            self._v2_successful_calls = 0
            self._v2_skipped_calls = 0
            self._v2_failed_calls = 0

            self._dual_records.clear()

    def _compute_single_model_metrics(
        self,
        records: List[Dict[str, Any]],
        total: int,
        successful: int,
        skipped: int,
        failed: int,
        threshold: float,
        is_v2: bool = False,
    ) -> Dict[str, Any]:
        """Compute metrics for a single model's record stream."""
        valid_predictions = [r for r in records if r.get("status") == "success" and r.get("is_valid_taxonomy", True)]
        n_valid = len(valid_predictions)

        failure_rate = round(failed / total, 4) if total > 0 else 0.0
        skip_rate = round(skipped / total, 4) if total > 0 else 0.0

        if n_valid == 0:
            res: Dict[str, Any] = {
                "total_predictions": total,
                "successful_predictions": successful,
                "skipped_predictions": skipped,
                "failed_predictions": failed,
                "valid_evaluations_count": 0,
                "failure_rate": failure_rate,
                "skip_rate": skip_rate,
                "overall_agreement_rate": 0.0,
                "confidence_stats": {
                    "min": 0.0, "max": 0.0, "mean": 0.0, "median": 0.0, "p90": 0.0, "p95": 0.0
                },
                "latency_stats_ms": {
                    "min_ms": 0.0, "max_ms": 0.0, "mean_ms": 0.0, "median_ms": 0.0, "p90_ms": 0.0, "p95_ms": 0.0
                },
                "high_confidence_disagreements": {
                    "threshold": threshold,
                    "count": 0,
                    "rate": 0.0,
                    "sample": []
                },
                "category_level_breakdown": {}
            }
            if is_v2:
                res["feature_latency_stats_ms"] = _calc_lat_stats([])
                res["model_latency_stats_ms"] = _calc_lat_stats([])
            return res

        agreements = [r for r in valid_predictions if r.get("ml_matches_authoritative") is True]
        overall_agreement_rate = round(len(agreements) / n_valid, 4)

        confidences = [float(r["confidence"]) for r in valid_predictions if r.get("confidence") is not None]
        conf_stats = _calc_stats(confidences, round_digits=4)

        latencies = [float(r["inference_duration_ms"]) for r in valid_predictions if r.get("inference_duration_ms") is not None]
        lat_stats = _calc_lat_stats(latencies)

        high_conf_disagreements = [
            r for r in valid_predictions
            if not r.get("ml_matches_authoritative") and float(r.get("confidence", 0.0)) >= threshold
        ]
        high_conf_count = len(high_conf_disagreements)
        high_conf_rate = round(high_conf_count / n_valid, 4)

        sample_disagreements = [
            {
                "description": r.get("description", ""),
                "authoritative_category": r.get("authoritative_category", ""),
                "predicted_category": r.get("predicted_category", ""),
                "confidence": round(float(r.get("confidence", 0.0)), 4),
                "inference_duration_ms": round(float(r.get("inference_duration_ms", 0.0)), 3),
            }
            for r in high_conf_disagreements[:50]
        ]

        category_breakdown: Dict[str, Dict[str, Any]] = {}
        for r in valid_predictions:
            auth_cat = r.get("authoritative_category", "Unknown")
            pred_cat = r.get("predicted_category", "Unknown")
            is_match = r.get("ml_matches_authoritative", False)

            if auth_cat not in category_breakdown:
                category_breakdown[auth_cat] = {
                    "authoritative_count": 0,
                    "predicted_count": 0,
                    "agreements": 0,
                    "disagreements": 0,
                    "agreement_rate": 0.0,
                }
            if pred_cat not in category_breakdown:
                category_breakdown[pred_cat] = {
                    "authoritative_count": 0,
                    "predicted_count": 0,
                    "agreements": 0,
                    "disagreements": 0,
                    "agreement_rate": 0.0,
                }

            category_breakdown[auth_cat]["authoritative_count"] += 1
            category_breakdown[pred_cat]["predicted_count"] += 1
            if is_match:
                category_breakdown[auth_cat]["agreements"] += 1
            else:
                category_breakdown[auth_cat]["disagreements"] += 1

        for cat, stats in category_breakdown.items():
            tot = stats["authoritative_count"]
            stats["agreement_rate"] = round(stats["agreements"] / tot, 4) if tot > 0 else 0.0

        res = {
            "total_predictions": total,
            "successful_predictions": successful,
            "skipped_predictions": skipped,
            "failed_predictions": failed,
            "valid_evaluations_count": n_valid,
            "failure_rate": failure_rate,
            "skip_rate": skip_rate,
            "overall_agreement_rate": overall_agreement_rate,
            "confidence_stats": conf_stats,
            "latency_stats_ms": lat_stats,
            "high_confidence_disagreements": {
                "threshold": threshold,
                "count": high_conf_count,
                "rate": high_conf_rate,
                "sample": sample_disagreements,
            },
            "category_level_breakdown": category_breakdown,
        }

        if is_v2:
            feat_latencies = [float(r["feature_duration_ms"]) for r in valid_predictions if r.get("feature_duration_ms") is not None]
            model_latencies = [float(r["model_duration_ms"]) for r in valid_predictions if r.get("model_duration_ms") is not None]
            res["feature_latency_stats_ms"] = _calc_lat_stats(feat_latencies)
            res["model_latency_stats_ms"] = _calc_lat_stats(model_latencies)

        return res

    def compute_v2_metrics(self, threshold: Optional[float] = None, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Compute V2 shadow metrics from in-memory records."""
        conf_threshold = threshold if threshold is not None else settings.shadow_v2_high_confidence_threshold
        with self._lock:
            records = list(self._v2_records)
            total = self._v2_total_calls
            successful = self._v2_successful_calls
            skipped = self._v2_skipped_calls
            failed = self._v2_failed_calls

        if user_id is not None:
            records = [r for r in records if r.get("user_id") == user_id]
            total = len(records)
            successful = sum(1 for r in records if r.get("status") == "success")
            skipped = sum(1 for r in records if r.get("status") in ("skipped", "disabled"))
            failed = total - successful - skipped

        return self._compute_single_model_metrics(
            records=records,
            total=total,
            successful=successful,
            skipped=skipped,
            failed=failed,
            threshold=conf_threshold,
            is_v2=True,
        )

    def compute_comparison_metrics(self, threshold: Optional[float] = None, user_id: Optional[int] = None) -> Dict[str, Any]:
        """Compute parallel comparison metrics between V1 and V2."""
        conf_threshold = threshold if threshold is not None else settings.shadow_high_confidence_threshold

        with self._lock:
            dual_records = list(self._dual_records)

        if user_id is not None:
            dual_records = [d for d in dual_records if d.get("user_id") == user_id]

        valid_pairs = [d for d in dual_records if d.get("v1_valid") and d.get("v2_valid")]
        n_pairs = len(valid_pairs)

        if n_pairs == 0:
            return {
                "total_paired_evaluations": 0,
                "v1_to_v2_agreement_rate": 0.0,
                "rule_to_v1_agreement_rate": 0.0,
                "rule_to_v2_agreement_rate": 0.0,
                "v1_mean_confidence": 0.0,
                "v2_mean_confidence": 0.0,
                "v1_median_confidence": 0.0,
                "v2_median_confidence": 0.0,
                "v1_v2_high_confidence_disagreements": {
                    "threshold": conf_threshold,
                    "count": 0,
                    "rate": 0.0,
                    "sample": [],
                },
                "category_agreement_matrix": {},
            }

        v1_v2_agreements = sum(1 for d in valid_pairs if d.get("v1_v2_agreement") is True)
        rule_v1_agreements = sum(1 for d in valid_pairs if d.get("rule_v1_agreement") is True)
        rule_v2_agreements = sum(1 for d in valid_pairs if d.get("rule_v2_agreement") is True)

        v1_confs = [float(d["v1"]["confidence"]) for d in valid_pairs if d["v1"].get("confidence") is not None]
        v2_confs = [float(d["v2"]["confidence"]) for d in valid_pairs if d["v2"].get("confidence") is not None]

        # High confidence disagreements between V1 and V2
        high_conf_v1_v2_disagreements = [
            d for d in valid_pairs
            if not d.get("v1_v2_agreement")
            and float(d["v1"].get("confidence", 0.0)) >= conf_threshold
            and float(d["v2"].get("confidence", 0.0)) >= conf_threshold
        ]

        sample_v1_v2_disagreements = [
            {
                "description": d.get("description", ""),
                "authoritative_category": d.get("authoritative_category", ""),
                "v1_predicted": d["v1"].get("predicted_category", ""),
                "v1_confidence": round(float(d["v1"].get("confidence", 0.0)), 4),
                "v2_predicted": d["v2"].get("predicted_category", ""),
                "v2_confidence": round(float(d["v2"].get("confidence", 0.0)), 4),
            }
            for d in high_conf_v1_v2_disagreements[:50]
        ]

        # Category agreement matrix: (v1_cat, v2_cat) -> count
        matrix: Dict[str, Dict[str, int]] = {}
        for d in valid_pairs:
            c1 = d["v1"].get("predicted_category", "Unknown")
            c2 = d["v2"].get("predicted_category", "Unknown")
            if c1 not in matrix:
                matrix[c1] = {}
            matrix[c1][c2] = matrix[c1].get(c2, 0) + 1

        return {
            "total_paired_evaluations": n_pairs,
            "v1_to_v2_agreement_rate": round(v1_v2_agreements / n_pairs, 4),
            "rule_to_v1_agreement_rate": round(rule_v1_agreements / n_pairs, 4),
            "rule_to_v2_agreement_rate": round(rule_v2_agreements / n_pairs, 4),
            "v1_mean_confidence": round(float(np.mean(v1_confs)), 4) if v1_confs else 0.0,
            "v2_mean_confidence": round(float(np.mean(v2_confs)), 4) if v2_confs else 0.0,
            "v1_median_confidence": round(float(np.median(v1_confs)), 4) if v1_confs else 0.0,
            "v2_median_confidence": round(float(np.median(v2_confs)), 4) if v2_confs else 0.0,
            "v1_v2_high_confidence_disagreements": {
                "threshold": conf_threshold,
                "count": len(high_conf_v1_v2_disagreements),
                "rate": round(len(high_conf_v1_v2_disagreements) / n_pairs, 4),
                "sample": sample_v1_v2_disagreements,
            },
            "category_agreement_matrix": matrix,
        }

    def compute_metrics(
        self,
        threshold: Optional[float] = None,
        model_version: str = "all",
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Compute shadow metrics from in-memory records.
        Maintains backward compatibility: top-level keys match V1 metrics.
        Includes 'v2' and 'comparison' sections when model_version is 'all'.
        """
        conf_threshold = threshold if threshold is not None else settings.shadow_high_confidence_threshold

        if model_version.lower() in ("v2", "transaction_classifier_v2"):
            return self.compute_v2_metrics(threshold=conf_threshold, user_id=user_id)

        with self._lock:
            records = list(self._records)
            total = self._total_calls
            successful = self._successful_calls
            skipped = self._skipped_calls
            failed = self._failed_calls

        if user_id is not None:
            records = [r for r in records if r.get("user_id") == user_id]
            total = len(records)
            successful = sum(1 for r in records if r.get("status") == "success")
            skipped = sum(1 for r in records if r.get("status") in ("skipped", "disabled"))
            failed = total - successful - skipped

        v1_metrics = self._compute_single_model_metrics(
            records=records,
            total=total,
            successful=successful,
            skipped=skipped,
            failed=failed,
            threshold=conf_threshold,
            is_v2=False,
        )

        if model_version.lower() in ("v1", "transaction_classifier_v1"):
            return v1_metrics

        # 'all' - add v2 and comparison blocks while preserving all v1 top-level keys
        v1_metrics["v2"] = self.compute_v2_metrics(threshold=conf_threshold, user_id=user_id)
        v1_metrics["comparison"] = self.compute_comparison_metrics(threshold=conf_threshold, user_id=user_id)
        return v1_metrics

    def compute_db_metrics(
        self,
        db: Session,
        threshold: Optional[float] = None,
        model_version: str = "all",
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Compute metrics aggregated directly from DB ShadowPredictionLog table."""
        from ..models import ShadowPredictionLog

        conf_threshold = threshold if threshold is not None else settings.shadow_high_confidence_threshold

        q = select(ShadowPredictionLog)
        if user_id is not None:
            q = q.where(ShadowPredictionLog.user_id == user_id)
        logs = db.scalars(q).all()
        if not logs:
            return self.compute_metrics(threshold=conf_threshold, model_version=model_version, user_id=user_id)

        v1_logs = [l for l in logs if l.model_version == settings.shadow_model_version]
        v2_logs = [l for l in logs if l.model_version == settings.shadow_v2_model_version]

        def _metrics_from_logs(log_subset: List[ShadowPredictionLog], is_v2: bool = False) -> Dict[str, Any]:
            total = len(log_subset)
            valid = [l for l in log_subset if l.status == "success" and l.is_valid_taxonomy]
            n_valid = len(valid)

            if total == 0 or n_valid == 0:
                res = {
                    "total_predictions": total,
                    "successful_predictions": len([l for l in log_subset if l.status == "success"]),
                    "skipped_predictions": len([l for l in log_subset if l.status in ("skipped", "disabled")]),
                    "failed_predictions": len([l for l in log_subset if l.status not in ("success", "skipped", "disabled")]),
                    "valid_evaluations_count": n_valid,
                    "failure_rate": 0.0,
                    "skip_rate": 0.0,
                    "overall_agreement_rate": 0.0,
                    "confidence_stats": {"min": 0.0, "max": 0.0, "mean": 0.0, "median": 0.0, "p90": 0.0, "p95": 0.0},
                    "latency_stats_ms": {"min_ms": 0.0, "max_ms": 0.0, "mean_ms": 0.0, "median_ms": 0.0, "p90_ms": 0.0, "p95_ms": 0.0},
                    "high_confidence_disagreements": {"threshold": conf_threshold, "count": 0, "rate": 0.0, "sample": []},
                    "category_level_breakdown": {},
                }
                if is_v2:
                    res["feature_latency_stats_ms"] = _calc_lat_stats([])
                    res["model_latency_stats_ms"] = _calc_lat_stats([])
                return res

            agreements = [l for l in valid if l.ml_matches_authoritative]
            confidences = [float(l.confidence) for l in valid if l.confidence is not None]
            latencies = [float(l.inference_duration_ms) for l in valid if l.inference_duration_ms is not None]

            high_conf = [
                l for l in valid
                if not l.ml_matches_authoritative and float(l.confidence or 0.0) >= conf_threshold
            ]

            category_breakdown: Dict[str, Dict[str, Any]] = {}
            for l in valid:
                auth_cat = l.authoritative_category or "Unknown"
                pred_cat = l.predicted_category or "Unknown"
                is_match = bool(l.ml_matches_authoritative)

                if auth_cat not in category_breakdown:
                    category_breakdown[auth_cat] = {
                        "authoritative_count": 0,
                        "predicted_count": 0,
                        "agreements": 0,
                        "disagreements": 0,
                        "agreement_rate": 0.0,
                    }
                if pred_cat not in category_breakdown:
                    category_breakdown[pred_cat] = {
                        "authoritative_count": 0,
                        "predicted_count": 0,
                        "agreements": 0,
                        "disagreements": 0,
                        "agreement_rate": 0.0,
                    }

                category_breakdown[auth_cat]["authoritative_count"] += 1
                category_breakdown[pred_cat]["predicted_count"] += 1
                if is_match:
                    category_breakdown[auth_cat]["agreements"] += 1
                else:
                    category_breakdown[auth_cat]["disagreements"] += 1

            for cat, stats in category_breakdown.items():
                tot = stats["authoritative_count"]
                stats["agreement_rate"] = round(stats["agreements"] / tot, 4) if tot > 0 else 0.0

            res = {
                "total_predictions": total,
                "successful_predictions": len([l for l in log_subset if l.status == "success"]),
                "skipped_predictions": len([l for l in log_subset if l.status in ("skipped", "disabled")]),
                "failed_predictions": len([l for l in log_subset if l.status not in ("success", "skipped", "disabled")]),
                "valid_evaluations_count": n_valid,
                "failure_rate": round(len([l for l in log_subset if l.status not in ("success", "skipped", "disabled")]) / total, 4),
                "skip_rate": round(len([l for l in log_subset if l.status in ("skipped", "disabled")]) / total, 4),
                "overall_agreement_rate": round(len(agreements) / n_valid, 4),
                "confidence_stats": _calc_stats(confidences, 4),
                "latency_stats_ms": _calc_lat_stats(latencies),
                "high_confidence_disagreements": {
                    "threshold": conf_threshold,
                    "count": len(high_conf),
                    "rate": round(len(high_conf) / n_valid, 4),
                    "sample": [
                        {
                            "description": l.description,
                            "authoritative_category": l.authoritative_category,
                            "predicted_category": l.predicted_category,
                            "confidence": round(float(l.confidence or 0.0), 4),
                            "inference_duration_ms": round(float(l.inference_duration_ms or 0.0), 3),
                        }
                        for l in high_conf[:50]
                    ],
                },
                "category_level_breakdown": category_breakdown,
            }
            return res

        if model_version.lower() in ("v2", "transaction_classifier_v2"):
            return _metrics_from_logs(v2_logs, is_v2=True)

        v1_res = _metrics_from_logs(v1_logs, is_v2=False)
        if model_version.lower() in ("v1", "transaction_classifier_v1"):
            return v1_res

        # model_version == 'all'
        v1_res["v2"] = _metrics_from_logs(v2_logs, is_v2=True)

        # Dual comparison from DB by matching transaction_id
        v1_by_tx = {l.transaction_id: l for l in v1_logs if l.transaction_id is not None and l.status == "success"}
        v2_by_tx = {l.transaction_id: l for l in v2_logs if l.transaction_id is not None and l.status == "success"}
        common_tx_ids = set(v1_by_tx.keys()) & set(v2_by_tx.keys())

        if common_tx_ids:
            n_pairs = len(common_tx_ids)
            agree_count = sum(1 for tx_id in common_tx_ids if v1_by_tx[tx_id].predicted_category == v2_by_tx[tx_id].predicted_category)
            rule_v1_count = sum(1 for tx_id in common_tx_ids if v1_by_tx[tx_id].ml_matches_authoritative)
            rule_v2_count = sum(1 for tx_id in common_tx_ids if v2_by_tx[tx_id].ml_matches_authoritative)
            v1_confs = [float(v1_by_tx[tx_id].confidence or 0.0) for tx_id in common_tx_ids]
            v2_confs = [float(v2_by_tx[tx_id].confidence or 0.0) for tx_id in common_tx_ids]

            v1_res["comparison"] = {
                "total_paired_evaluations": n_pairs,
                "v1_to_v2_agreement_rate": round(agree_count / n_pairs, 4),
                "rule_to_v1_agreement_rate": round(rule_v1_count / n_pairs, 4),
                "rule_to_v2_agreement_rate": round(rule_v2_count / n_pairs, 4),
                "v1_mean_confidence": round(float(np.mean(v1_confs)), 4) if v1_confs else 0.0,
                "v2_mean_confidence": round(float(np.mean(v2_confs)), 4) if v2_confs else 0.0,
                "v1_median_confidence": round(float(np.median(v1_confs)), 4) if v1_confs else 0.0,
                "v2_median_confidence": round(float(np.median(v2_confs)), 4) if v2_confs else 0.0,
            }
        else:
            v1_res["comparison"] = self.compute_comparison_metrics(threshold=conf_threshold)

        # Compare predictions against eventual user-corrected categories
        from ..models import Transaction
        all_tx_ids = list({l.transaction_id for l in logs if l.transaction_id is not None})
        corrected_samples = []
        v1_corr_total = 0
        v1_corr_match = 0
        v2_corr_total = 0
        v2_corr_match = 0

        if all_tx_ids:
            txs = db.scalars(select(Transaction).where(Transaction.id.in_(all_tx_ids))).all()
            tx_cat_map = {t.id: t.category for t in txs}

            for tx_id in all_tx_ids:
                current_cat = tx_cat_map.get(tx_id)
                if not current_cat:
                    continue
                l1 = v1_by_tx.get(tx_id)
                l2 = v2_by_tx.get(tx_id)
                initial_auth = (l2 or l1).authoritative_category if (l2 or l1) else None
                if initial_auth and current_cat != initial_auth:
                    if l1:
                        v1_corr_total += 1
                        if l1.predicted_category == current_cat:
                            v1_corr_match += 1
                    if l2:
                        v2_corr_total += 1
                        if l2.predicted_category == current_cat:
                            v2_corr_match += 1
                    if len(corrected_samples) < 20:
                        corrected_samples.append({
                            "transaction_id": tx_id,
                            "initial_authoritative_category": initial_auth,
                            "eventual_corrected_category": current_cat,
                            "v1_predicted": l1.predicted_category if l1 else None,
                            "v2_predicted": l2.predicted_category if l2 else None,
                            "v1_matched_correction": (l1.predicted_category == current_cat) if l1 else None,
                            "v2_matched_correction": (l2.predicted_category == current_cat) if l2 else None,
                        })

        v1_res["eventual_user_correction_comparison"] = {
            "corrected_transactions_count": max(v1_corr_total, v2_corr_total),
            "v1_matches_correction_rate": round(v1_corr_match / v1_corr_total, 4) if v1_corr_total > 0 else 0.0,
            "v2_matches_correction_rate": round(v2_corr_match / v2_corr_total, 4) if v2_corr_total > 0 else 0.0,
            "samples": corrected_samples,
        }

        return v1_res


shadow_metrics_service = ShadowMetricsStore()
