"""
Independent Transaction Intelligence Benchmark Evaluation Engine.

Rigorously benchmarks:
A. The ML classifier (transaction_classifier_v1)
B. The existing deterministic rule/heuristic categorizer
C. Combined agreement & complementarity analysis

Computes:
- Accuracy, Macro F1, Weighted F1
- Per-category precision, recall, F1, and support
- Confusion matrices
- Agreement rate and confidence percentiles
- High-confidence failure analysis
- Slice evaluations: unfamiliar merchants, ambiguous narrations, payment rails
- Error analysis and failure patterns
"""

import csv
import json
import os
import shutil
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from backend.app.services.pipeline import resolve_merchant_and_category
from backend.app.services.shadow_classifier import (
    CANONICAL_TAXONOMY_CATEGORIES,
    get_shadow_model,
)

EVAL_DATASET_PATH = Path("backend/ml/evaluation/datasets/finora_independent_eval_v1.parquet")
REPORTS_DIR = Path("backend/ml/evaluation/reports")
MIRROR_REPORTS_DIR = Path(r"D:\FINORA_DATA\reports")

TAXONOMY_CATEGORIES = sorted(list(CANONICAL_TAXONOMY_CATEGORIES))

DETERMINISTIC_TAXONOMY_MAP = {
    "Transport": "Transportation",
    "Subscription": "Software & Subscriptions",
    "Cloud Infrastructure": "Software & Subscriptions",
    "Technology": "Shopping",
    "Dining": "Food & Dining",
    "Travel": "Transportation",
}


def normalize_deterministic_category(cat: str) -> str:
    """Standardize legacy deterministic category labels into canonical taxonomy."""
    return DETERMINISTIC_TAXONOMY_MAP.get(cat, cat)


def run_benchmark():
    print("=" * 70)
    print("FINORA INDEPENDENT TRANSACTION INTELLIGENCE BENCHMARK")
    print("=" * 70)

    # 1. Load Evaluation Dataset
    assert EVAL_DATASET_PATH.exists(), f"Evaluation dataset not found at {EVAL_DATASET_PATH}"
    df = pd.read_parquet(EVAL_DATASET_PATH)
    n_records = len(df)
    print(f"Loaded {n_records:,} independent evaluation records.")

    y_true = df["category"].tolist()

    # 2. Evaluate ML Classifier
    print("\n--- Evaluating ML Classifier (transaction_classifier_v1) ---")
    model = get_shadow_model("transaction_classifier_v1")
    assert model is not None, "Model failed to load"

    descriptions = df["description"].tolist()

    t_start = time.perf_counter()
    probs = model.predict_proba(descriptions)
    ml_duration = time.perf_counter() - t_start

    ml_preds = []
    ml_confs = []
    for p in probs:
        best_idx = int(np.argmax(p))
        ml_preds.append(str(model.classes_[best_idx]))
        ml_confs.append(float(p[best_idx]))

    ml_acc = accuracy_score(y_true, ml_preds)
    ml_macro_f1 = f1_score(y_true, ml_preds, average="macro", zero_division=0)
    ml_weighted_f1 = f1_score(y_true, ml_preds, average="weighted", zero_division=0)
    ml_latency_ms = (ml_duration / n_records) * 1000.0

    print(f"ML Accuracy:    {ml_acc * 100:.2f}%")
    print(f"ML Macro F1:    {ml_macro_f1:.4f}")
    print(f"ML Weighted F1: {ml_weighted_f1:.4f}")
    print(f"Avg Latency:    {ml_latency_ms:.2f} ms/tx")

    # 3. Evaluate Deterministic Categorizer
    print("\n--- Evaluating Deterministic Categorizer ---")
    raw_det_preds = []
    norm_det_preds = []
    det_confs = []
    det_methods = []

    t_start = time.perf_counter()
    for _, row in df.iterrows():
        desc = str(row["description"])
        raw_m = str(row.get("raw_merchant", ""))
        t_type = str(row.get("transaction_type", "expense"))

        # Resolve via existing deterministic pipeline logic
        clean_m, cat, conf, method, rev = resolve_merchant_and_category(
            description=desc,
            raw_merchant=raw_m,
            transaction_type=t_type,
            db=None,  # No user correction override in baseline test
        )
        raw_det_preds.append(cat)
        norm_det_preds.append(normalize_deterministic_category(cat))
        det_confs.append(float(conf))
        det_methods.append(method)

    det_duration = time.perf_counter() - t_start
    det_latency_ms = (det_duration / n_records) * 1000.0

    # Deterministic metrics (standardized taxonomy)
    det_acc = accuracy_score(y_true, norm_det_preds)
    det_macro_f1 = f1_score(y_true, norm_det_preds, average="macro", zero_division=0)
    det_weighted_f1 = f1_score(y_true, norm_det_preds, average="weighted", zero_division=0)

    print(f"Deterministic Accuracy:    {det_acc * 100:.2f}%")
    print(f"Deterministic Macro F1:    {det_macro_f1:.4f}")
    print(f"Deterministic Weighted F1: {det_weighted_f1:.4f}")
    print(f"Avg Latency:               {det_latency_ms:.2f} ms/tx")

    # Method distribution for deterministic
    method_counts = Counter(det_methods)
    print("\nDeterministic Resolution Method Breakdown:")
    for mth, cnt in method_counts.items():
        print(f"  {mth:<25}: {cnt:>4} ({cnt/n_records*100:.1f}%)")

    # 4. Agreement and Complementarity Analysis
    agreements = [ml == det for ml, det in zip(ml_preds, norm_det_preds)]
    agreement_rate = sum(agreements) / n_records

    ml_correct = [ml == t for ml, t in zip(ml_preds, y_true)]
    det_correct = [det == t for det, t in zip(norm_det_preds, y_true)]

    ml_only_wins = sum(m and not d for m, d in zip(ml_correct, det_correct))
    det_only_wins = sum(d and not m for m, d in zip(ml_correct, det_correct))
    both_correct = sum(m and d for m, d in zip(ml_correct, det_correct))
    both_failed = sum(not m and not d for m, d in zip(ml_correct, det_correct))

    print("\n--- System Agreement & Complementarity ---")
    print(f"ML vs Deterministic Agreement Rate: {agreement_rate * 100:.2f}%")
    print(f"Both Systems Correct:               {both_correct:>4} ({both_correct/n_records*100:.1f}%)")
    print(f"ML Correct, Deterministic Wrong:    {ml_only_wins:>4} ({ml_only_wins/n_records*100:.1f}%)")
    print(f"Deterministic Correct, ML Wrong:    {det_only_wins:>4} ({det_only_wins/n_records*100:.1f}%)")
    print(f"Both Systems Failed:                {both_failed:>4} ({both_failed/n_records*100:.1f}%)")

    # 5. Hybrid Theoretical Cascades (Analysis Only)
    # Strategy 1: High-confidence ML (>=0.85) -> else fallback to Deterministic
    hybrid_preds_high = [ml if c >= 0.85 else det for ml, c, det in zip(ml_preds, ml_confs, norm_det_preds)]
    hybrid_acc_high = accuracy_score(y_true, hybrid_preds_high)
    hybrid_f1_high = f1_score(y_true, hybrid_preds_high, average="macro", zero_division=0)

    # Strategy 2: Deterministic canonical/rule match -> else ML prediction
    hybrid_preds_rule_first = [det if m in ("canonical_rule", "income_rule") and det != "Uncategorized" else ml for det, m, ml in zip(norm_det_preds, det_methods, ml_preds)]
    hybrid_acc_rule = accuracy_score(y_true, hybrid_preds_rule_first)
    hybrid_f1_rule = f1_score(y_true, hybrid_preds_rule_first, average="macro", zero_division=0)

    print(f"\nTheoretical Hybrid Strategy A (ML >= 0.85 else Det): Acc {hybrid_acc_high*100:.2f}%, Macro F1 {hybrid_f1_high:.4f}")
    print(f"Theoretical Hybrid Strategy B (Rule first else ML):   Acc {hybrid_acc_rule*100:.2f}%, Macro F1 {hybrid_f1_rule:.4f}")

    # 6. Detailed Per-Category Performance
    labels = TAXONOMY_CATEGORIES
    ml_rep = classification_report(y_true, ml_preds, labels=labels, output_dict=True, zero_division=0)
    det_rep = classification_report(y_true, norm_det_preds, labels=labels, output_dict=True, zero_division=0)

    category_comparison = []
    for cat in labels:
        category_comparison.append({
            "category": cat,
            "support": int(ml_rep[cat]["support"]),
            "ml_precision": round(ml_rep[cat]["precision"], 4),
            "ml_recall": round(ml_rep[cat]["recall"], 4),
            "ml_f1": round(ml_rep[cat]["f1-score"], 4),
            "det_precision": round(det_rep[cat]["precision"], 4),
            "det_recall": round(det_rep[cat]["recall"], 4),
            "det_f1": round(det_rep[cat]["f1-score"], 4),
            "f1_delta_ml_minus_det": round(ml_rep[cat]["f1-score"] - det_rep[cat]["f1-score"], 4)
        })

    # 7. Confusion Matrices
    ml_cm = confusion_matrix(y_true, ml_preds, labels=labels).tolist()
    det_cm = confusion_matrix(y_true, norm_det_preds, labels=labels).tolist()

    # 8. Scenario & Payment Rail Slices
    scenario_metrics = {}
    for scn in df["scenario_tag"].unique():
        sub_mask = (df["scenario_tag"] == scn)
        sub_true = df.loc[sub_mask, "category"].tolist()
        sub_ml = [ml_preds[i] for i, m in enumerate(sub_mask) if m]
        sub_det = [norm_det_preds[i] for i, m in enumerate(sub_mask) if m]
        scenario_metrics[scn] = {
            "count": int(sum(sub_mask)),
            "ml_accuracy": round(accuracy_score(sub_true, sub_ml), 4),
            "ml_macro_f1": round(f1_score(sub_true, sub_ml, average="macro", zero_division=0), 4),
            "det_accuracy": round(accuracy_score(sub_true, sub_det), 4),
            "det_macro_f1": round(f1_score(sub_true, sub_det, average="macro", zero_division=0), 4),
        }

    rail_metrics = {}
    for rail in df["rail"].unique():
        sub_mask = (df["rail"] == rail)
        sub_true = df.loc[sub_mask, "category"].tolist()
        sub_ml = [ml_preds[i] for i, m in enumerate(sub_mask) if m]
        sub_det = [norm_det_preds[i] for i, m in enumerate(sub_mask) if m]
        rail_metrics[rail] = {
            "count": int(sum(sub_mask)),
            "ml_accuracy": round(accuracy_score(sub_true, sub_ml), 4),
            "ml_macro_f1": round(f1_score(sub_true, sub_ml, average="macro", zero_division=0), 4),
            "det_accuracy": round(accuracy_score(sub_true, sub_det), 4),
            "det_macro_f1": round(f1_score(sub_true, sub_det, average="macro", zero_division=0), 4),
        }

    # Keyword vs Keywordless Slice
    kw_mask = df["has_explicit_category_keyword"] == True
    kw_true = df.loc[kw_mask, "category"].tolist()
    kw_ml = [ml_preds[i] for i, m in enumerate(kw_mask) if m]
    kw_det = [norm_det_preds[i] for i, m in enumerate(kw_mask) if m]

    no_kw_mask = df["has_explicit_category_keyword"] == False
    no_kw_true = df.loc[no_kw_mask, "category"].tolist()
    no_kw_ml = [ml_preds[i] for i, m in enumerate(no_kw_mask) if m]
    no_kw_det = [norm_det_preds[i] for i, m in enumerate(no_kw_mask) if m]

    keyword_slice = {
        "with_category_keywords": {
            "count": int(sum(kw_mask)),
            "ml_accuracy": round(accuracy_score(kw_true, kw_ml), 4),
            "det_accuracy": round(accuracy_score(kw_true, kw_det), 4),
        },
        "without_category_keywords (unfamiliar merchant handles)": {
            "count": int(sum(no_kw_mask)),
            "ml_accuracy": round(accuracy_score(no_kw_true, no_kw_ml), 4),
            "det_accuracy": round(accuracy_score(no_kw_true, no_kw_det), 4),
        }
    }

    # 9. Error Analysis
    # High-confidence ML errors
    high_conf_errors = []
    for idx, (t, p, c) in enumerate(zip(y_true, ml_preds, ml_confs)):
        if t != p and c >= 0.85:
            high_conf_errors.append({
                "description": df.iloc[idx]["description"],
                "true_category": t,
                "ml_predicted": p,
                "confidence": round(c, 4),
                "scenario": df.iloc[idx]["scenario_tag"],
                "rail": df.iloc[idx]["rail"],
            })

    # Most common confusion pairs for ML
    confusion_pairs = defaultdict(int)
    for t, p in zip(y_true, ml_preds):
        if t != p:
            confusion_pairs[(t, p)] += 1

    top_confusion_pairs = [
        {"true_category": k[0], "predicted_category": k[1], "count": v}
        for k, v in sorted(confusion_pairs.items(), key=lambda x: x[1], reverse=True)[:15]
    ]

    # Deterministic failure breakdown
    det_fallbacks_to_uncat = sum(1 for t, d in zip(y_true, norm_det_preds) if t != "Uncategorized" and d == "Uncategorized")

    # Curate representative examples
    ml_advantage_samples = []
    det_advantage_samples = []
    both_failed_samples = []

    for idx, (t, m, d) in enumerate(zip(y_true, ml_preds, norm_det_preds)):
        row = df.iloc[idx]
        item = {
            "description": row["description"],
            "true_category": t,
            "ml_predicted": m,
            "ml_confidence": round(ml_confs[idx], 4),
            "deterministic_predicted": d,
            "rail": row["rail"],
            "scenario": row["scenario_tag"],
        }
        if m == t and d != t and len(ml_advantage_samples) < 10:
            ml_advantage_samples.append(item)
        elif d == t and m != t and len(det_advantage_samples) < 10:
            det_advantage_samples.append(item)
        elif m != t and d != t and len(both_failed_samples) < 10:
            both_failed_samples.append(item)

    # 10. Assemble Master Metrics JSON
    master_metrics = {
        "benchmark_metadata": {
            "evaluation_name": "FINORA Independent Transaction Intelligence Benchmark v1",
            "date": "2026-11-22",
            "eval_dataset": str(EVAL_DATASET_PATH),
            "total_records": n_records,
            "ml_model_version": "transaction_classifier_v1",
            "ml_architecture": "Word TF-IDF + Char TF-IDF + Calibrated Linear SVM",
            "taxonomy_classes_count": len(labels),
            "classes": labels,
        },
        "overall_performance": {
            "ml_classifier": {
                "accuracy": round(ml_acc, 4),
                "macro_f1": round(ml_macro_f1, 4),
                "weighted_f1": round(ml_weighted_f1, 4),
                "avg_latency_ms": round(ml_latency_ms, 2),
                "throughput_tx_per_sec": round(n_records / ml_duration, 1),
                "mean_confidence": round(float(np.mean(ml_confs)), 4),
                "median_confidence": round(float(np.median(ml_confs)), 4),
                "p90_confidence": round(float(np.percentile(ml_confs, 90)), 4),
            },
            "deterministic_categorizer": {
                "accuracy": round(det_acc, 4),
                "macro_f1": round(det_macro_f1, 4),
                "weighted_f1": round(det_weighted_f1, 4),
                "avg_latency_ms": round(det_latency_ms, 2),
                "fallback_to_uncategorized_count": det_fallbacks_to_uncat,
                "fallback_to_uncategorized_pct": round(det_fallbacks_to_uncat / n_records * 100, 2),
            },
            "hybrid_theoretical_analysis": {
                "agreement_rate": round(agreement_rate, 4),
                "both_correct_count": both_correct,
                "both_correct_pct": round(both_correct / n_records * 100, 2),
                "ml_only_correct_count": ml_only_wins,
                "ml_only_correct_pct": round(ml_only_wins / n_records * 100, 2),
                "det_only_correct_count": det_only_wins,
                "det_only_correct_pct": round(det_only_wins / n_records * 100, 2),
                "both_failed_count": both_failed,
                "both_failed_pct": round(both_failed / n_records * 100, 2),
                "strategy_high_confidence_ml_fallback_det": {
                    "accuracy": round(hybrid_acc_high, 4),
                    "macro_f1": round(hybrid_f1_high, 4),
                },
                "strategy_rule_first_fallback_ml": {
                    "accuracy": round(hybrid_acc_rule, 4),
                    "macro_f1": round(hybrid_f1_rule, 4),
                }
            }
        },
        "per_category_performance": category_comparison,
        "scenario_slice_performance": scenario_metrics,
        "payment_rail_slice_performance": rail_metrics,
        "keyword_presence_slice": keyword_slice,
        "error_analysis": {
            "ml_high_confidence_errors_count": len(high_conf_errors),
            "ml_high_confidence_errors_rate": round(len(high_conf_errors) / n_records, 4),
            "top_ml_confusion_pairs": top_confusion_pairs,
            "sample_high_confidence_ml_errors": high_conf_errors[:15],
            "sample_ml_advantage_cases": ml_advantage_samples,
            "sample_deterministic_advantage_cases": det_advantage_samples,
            "sample_both_failed_cases": both_failed_samples,
        }
    }

    # 11. Save Deliverable Files
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    metrics_file = REPORTS_DIR / "independent_eval_metrics.json"
    with open(metrics_file, "w", encoding="utf-8") as f:
        json.dump(master_metrics, f, indent=2)

    cat_file = REPORTS_DIR / "category_performance.json"
    with open(cat_file, "w", encoding="utf-8") as f:
        json.dump(category_comparison, f, indent=2)

    cat_csv_file = REPORTS_DIR / "category_performance.csv"
    pd.DataFrame(category_comparison).to_csv(cat_csv_file, index=False)

    ml_cm_file = REPORTS_DIR / "ml_confusion_matrix.json"
    with open(ml_cm_file, "w", encoding="utf-8") as f:
        json.dump({"labels": labels, "matrix": ml_cm}, f, indent=2)

    det_cm_file = REPORTS_DIR / "deterministic_confusion_matrix.json"
    with open(det_cm_file, "w", encoding="utf-8") as f:
        json.dump({"labels": labels, "matrix": det_cm}, f, indent=2)

    err_file = REPORTS_DIR / "error_analysis.json"
    with open(err_file, "w", encoding="utf-8") as f:
        json.dump(master_metrics["error_analysis"], f, indent=2)

    print(f"\nSaved Reports to {REPORTS_DIR}:")
    print(f"  - {metrics_file.name}")
    print(f"  - {cat_file.name} / {cat_csv_file.name}")
    print(f"  - {ml_cm_file.name}")
    print(f"  - {det_cm_file.name}")
    print(f"  - {err_file.name}")

    # Mirror into D:\FINORA_DATA\reports
    try:
        MIRROR_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        for fname in [metrics_file, cat_file, cat_csv_file, ml_cm_file, det_cm_file, err_file]:
            shutil.copy(fname, MIRROR_REPORTS_DIR / fname.name)
        print(f"Successfully mirrored reports to: {MIRROR_REPORTS_DIR}")
    except Exception as e:
        print(f"Mirror note: {e}")

    return master_metrics


if __name__ == "__main__":
    run_benchmark()
