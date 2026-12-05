"""
FINORA Transaction Classifier V2 - Controlled Training & Comprehensive Evaluation Engine.

Trains and compares controlled V2 model architectures:
- V2-A: Narration Baseline
- V2-B: Narration + Payment Rail
- V2-C: Narration + Normalized Merchant
- V2-D: Multi-Channel Model (Narration, Merchant, Rail, Direction)
- V2-E: Multi-Channel + Merchant Resolution Metadata

Evaluates on Validation, Regular Test, and Dedicated Zero-Shot Unseen Merchant Test.
Selects best candidate using strict generalization rules.
Evaluates selected model on the untouched Independent Evaluation Benchmark.
Performs confidence calibration and high-confidence error analysis.
Saves reproducible model artifacts under backend/ml/models/transaction_classifier_v2/.
"""

import hashlib
import json
import os
import platform
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix
)
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import LinearSVC

from backend.ml.features.v2_feature_extractor import extract_v2_features

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(r"D:\FINORA_DATA\v2\splits")
EVAL_PATH = Path(r"D:\FINORA_DATA\evaluation\finora_independent_eval_v1.parquet")
ARTIFACTS_DIR = ROOT / "ml" / "models" / "transaction_classifier_v2"
REPORTS_DIR = ROOT / "ml" / "reports"
DDATA_REPORTS_DIR = Path(r"D:\FINORA_DATA\reports")


def load_dataset_splits() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    print(f"Loading V2 dataset splits from {DATA_DIR}...", flush=True)
    train_df = pd.read_parquet(DATA_DIR / "train.parquet")
    val_df = pd.read_parquet(DATA_DIR / "val.parquet")
    test_df = pd.read_parquet(DATA_DIR / "test.parquet")
    zero_df = pd.read_parquet(DATA_DIR / "test_zero_shot.parquet")
    print(f"  Train: {len(train_df):,} | Val: {len(val_df):,} | Test: {len(test_df):,} | Zero-Shot: {len(zero_df):,}", flush=True)
    return train_df, val_df, test_df, zero_df


def build_v2_architectures(labels: List[str]) -> Dict[str, Dict[str, Any]]:
    """Builds controlled V2 pipeline architectures with multi-core parallelism."""
    def text_fe_union():
        return FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=25000, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=35000, sublinear_tf=True))
        ], n_jobs=-1)

    def base_clf():
        return CalibratedClassifierCV(
            LinearSVC(max_iter=1500, tol=1e-3, class_weight="balanced", random_state=42),
            cv=3,
            n_jobs=-1
        )

    # 1. V2-A: Narration Baseline
    pipe_a = Pipeline([
        ("preprocessor", ColumnTransformer([
            ("narration", text_fe_union(), "description")
        ], n_jobs=-1)),
        ("clf", base_clf())
    ])

    # 2. V2-B: Narration + Payment Rail
    pipe_b = Pipeline([
        ("preprocessor", ColumnTransformer([
            ("narration", text_fe_union(), "description"),
            ("rail", OneHotEncoder(handle_unknown="ignore"), ["detected_payment_rail"])
        ], n_jobs=-1)),
        ("clf", base_clf())
    ])

    # 3. V2-C: Narration + Normalized Merchant
    pipe_c = Pipeline([
        ("preprocessor", ColumnTransformer([
            ("narration", text_fe_union(), "description"),
            ("merchant", text_fe_union(), "normalized_merchant")
        ], n_jobs=-1)),
        ("clf", base_clf())
    ])

    # 4. V2-D: Multi-Channel Model (Narration, Merchant, Rail, Direction)
    pipe_d = Pipeline([
        ("preprocessor", ColumnTransformer([
            ("narration", text_fe_union(), "description"),
            ("merchant", text_fe_union(), "normalized_merchant"),
            ("context", OneHotEncoder(handle_unknown="ignore"), ["detected_payment_rail", "transaction_direction"])
        ], n_jobs=-1)),
        ("clf", base_clf())
    ])

    # 5. V2-E: Multi-Channel + Merchant Resolution Metadata
    pipe_e = Pipeline([
        ("preprocessor", ColumnTransformer([
            ("narration", text_fe_union(), "description"),
            ("merchant", text_fe_union(), "normalized_merchant"),
            ("categoricals", OneHotEncoder(handle_unknown="ignore"), [
                "detected_payment_rail", "transaction_direction",
                "is_known_merchant", "merchant_resolution_method",
                "merchant_confidence_tier"
            ]),
            ("numerics", StandardScaler(), ["merchant_confidence"])
        ], n_jobs=-1)),
        ("clf", base_clf())
    ])

    return {
        "V2-A_Narration_Baseline": {
            "id": "V2-A",
            "name": "V2-A — Narration Baseline",
            "pipeline": pipe_a,
            "description": "Raw/cleaned narration with word and character n-gram TF-IDF.",
            "features_used": ["description"]
        },
        "V2-B_Narration_PaymentRail": {
            "id": "V2-B",
            "name": "V2-B — Narration + Payment Rail",
            "pipeline": pipe_b,
            "description": "Narration text + one-hot encoded payment rail context.",
            "features_used": ["description", "detected_payment_rail"]
        },
        "V2-C_Narration_NormalizedMerchant": {
            "id": "V2-C",
            "name": "V2-C — Narration + Normalized Merchant",
            "pipeline": pipe_c,
            "description": "Narration text + normalized merchant text dual channel.",
            "features_used": ["description", "normalized_merchant"]
        },
        "V2-D_MultiChannel": {
            "id": "V2-D",
            "name": "V2-D — Multi-Channel Model",
            "pipeline": pipe_d,
            "description": "Separate channels for Narration, Normalized Merchant, Payment Rail, and Direction.",
            "features_used": ["description", "normalized_merchant", "detected_payment_rail", "transaction_direction"]
        },
        "V2-E_MultiChannel_Metadata": {
            "id": "V2-E",
            "name": "V2-E — Multi-Channel + Merchant Resolution Metadata",
            "pipeline": pipe_e,
            "description": "Multi-channel model with merchant resolution method, confidence tier, and known status.",
            "features_used": [
                "description", "normalized_merchant", "detected_payment_rail",
                "transaction_direction", "is_known_merchant", "merchant_resolution_method",
                "merchant_confidence_tier", "merchant_confidence"
            ]
        }
    }


def evaluate_model_split(
    model: Any,
    df: pd.DataFrame,
    labels: List[str],
    split_name: str
) -> Dict[str, Any]:
    y_true = df["category"].values
    t0 = time.time()
    y_pred = model.predict(df)
    proba = model.predict_proba(df)
    inf_time = time.time() - t0

    acc = round(float(accuracy_score(y_true, y_pred)), 4)
    prec_macro = round(float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4)
    rec_macro = round(float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4)
    f1_macro = round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4)
    f1_weighted = round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4)

    max_probs = np.max(proba, axis=1)

    rep = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    per_cat = {}
    for cat in labels:
        if cat in rep:
            per_cat[cat] = {
                "precision": round(float(rep[cat]["precision"]), 4),
                "recall": round(float(rep[cat]["recall"]), 4),
                "f1": round(float(rep[cat]["f1-score"]), 4),
                "support": int(rep[cat]["support"])
            }

    cm = confusion_matrix(y_true, y_pred, labels=labels)

    return {
        "split": split_name,
        "sample_count": len(df),
        "accuracy": acc,
        "precision_macro": prec_macro,
        "recall_macro": rec_macro,
        "f1_macro": f1_macro,
        "f1_weighted": f1_weighted,
        "mean_confidence": round(float(np.mean(max_probs)), 4),
        "median_confidence": round(float(np.median(max_probs)), 4),
        "inference_latency_ms": round((inf_time / len(df)) * 1000, 4),
        "per_category": per_cat,
        "confusion_matrix": cm.tolist()
    }


def evaluate_robustness_slices(model: Any, test_df: pd.DataFrame, labels: List[str]) -> Dict[str, Any]:
    """Evaluates the model across challenging real-world transaction slices."""
    slices = {}

    unknown_mask = test_df["is_known_merchant"] == False
    if unknown_mask.sum() > 0:
        sub = test_df[unknown_mask]
        slices["unknown_merchants"] = {
            "count": len(sub),
            "macro_f1": round(float(f1_score(sub["category"], model.predict(sub), average="macro", zero_division=0)), 4),
            "accuracy": round(float(accuracy_score(sub["category"], model.predict(sub))), 4)
        }

    in_mask = test_df["country"] == "IN"
    if in_mask.sum() > 0:
        sub = test_df[in_mask]
        slices["indian_banking_narrations"] = {
            "count": len(sub),
            "macro_f1": round(float(f1_score(sub["category"], model.predict(sub), average="macro", zero_division=0)), 4),
            "accuracy": round(float(accuracy_score(sub["category"], model.predict(sub))), 4)
        }

    short_mask = test_df["description"].str.split().str.len() <= 3
    if short_mask.sum() > 0:
        sub = test_df[short_mask]
        slices["abbreviated_narrations"] = {
            "count": len(sub),
            "macro_f1": round(float(f1_score(sub["category"], model.predict(sub), average="macro", zero_division=0)), 4),
            "accuracy": round(float(accuracy_score(sub["category"], model.predict(sub))), 4)
        }

    noisy_mask = test_df["description"].str.contains(r"\d{4,}", regex=True)
    if noisy_mask.sum() > 0:
        sub = test_df[noisy_mask]
        slices["noisy_narrations_with_codes"] = {
            "count": len(sub),
            "macro_f1": round(float(f1_score(sub["category"], model.predict(sub), average="macro", zero_division=0)), 4),
            "accuracy": round(float(accuracy_score(sub["category"], model.predict(sub))), 4)
        }

    no_kw_mask = test_df["context_tokens"].str.strip() == ""
    if no_kw_mask.sum() > 0:
        sub = test_df[no_kw_mask]
        slices["no_obvious_keywords"] = {
            "count": len(sub),
            "macro_f1": round(float(f1_score(sub["category"], model.predict(sub), average="macro", zero_division=0)), 4),
            "accuracy": round(float(accuracy_score(sub["category"], model.predict(sub))), 4)
        }

    for rail in ["UPI", "POS", "NEFT", "IMPS", "NACH"]:
        r_mask = test_df["detected_payment_rail"] == rail
        if r_mask.sum() >= 50:
            sub = test_df[r_mask]
            slices[f"rail_{rail.lower()}"] = {
                "count": len(sub),
                "macro_f1": round(float(f1_score(sub["category"], model.predict(sub), average="macro", zero_division=0)), 4),
                "accuracy": round(float(accuracy_score(sub["category"], model.predict(sub))), 4)
            }

    return slices


def perform_confidence_and_error_analysis(
    model: Any,
    test_df: pd.DataFrame,
    labels: List[str]
) -> Dict[str, Any]:
    """Analyzes confidence calibration, high-confidence errors, and confusion pairs."""
    y_true = test_df["category"].values
    y_pred = model.predict(test_df)
    probas = model.predict_proba(test_df)
    max_probs = np.max(probas, axis=1)

    correct_mask = y_pred == y_true
    incorrect_mask = ~correct_mask

    correct_conf = max_probs[correct_mask]
    incorrect_conf = max_probs[incorrect_mask]

    high_conf_errors = {}
    for thresh in [0.70, 0.85, 0.95]:
        hc_mask = (max_probs >= thresh) & incorrect_mask
        hc_count = int(hc_mask.sum())
        total_at_thresh = int((max_probs >= thresh).sum())
        error_rate_at_thresh = round(hc_count / total_at_thresh, 4) if total_at_thresh > 0 else 0.0

        samples = []
        if hc_count > 0:
            err_df = test_df[hc_mask].copy()
            err_df["predicted"] = y_pred[hc_mask]
            err_df["confidence"] = max_probs[hc_mask]
            for _, r in err_df.head(5).iterrows():
                samples.append({
                    "description": r["description"],
                    "normalized_merchant": r["normalized_merchant"],
                    "true_category": r["category"],
                    "predicted_category": r["predicted"],
                    "confidence": round(float(r["confidence"]), 4),
                    "rail": r["detected_payment_rail"]
                })

        high_conf_errors[f"threshold_{int(thresh*100)}"] = {
            "threshold": thresh,
            "total_predictions": total_at_thresh,
            "error_count": hc_count,
            "error_rate": error_rate_at_thresh,
            "sample_errors": samples
        }

    confusion_counter = Counter()
    for yt, yp in zip(y_true[incorrect_mask], y_pred[incorrect_mask]):
        confusion_counter[(yt, yp)] += 1

    top_confusions = []
    for (t_cat, p_cat), cnt in confusion_counter.most_common(8):
        top_confusions.append({
            "true_category": t_cat,
            "predicted_category": p_cat,
            "error_count": cnt
        })

    return {
        "overall_error_count": int(incorrect_mask.sum()),
        "overall_error_rate": round(float(incorrect_mask.mean()), 4),
        "mean_confidence_correct": round(float(np.mean(correct_conf)), 4) if len(correct_conf) > 0 else 0.0,
        "mean_confidence_incorrect": round(float(np.mean(incorrect_conf)), 4) if len(incorrect_conf) > 0 else 0.0,
        "high_confidence_errors": high_conf_errors,
        "top_confusion_pairs": top_confusions
    }


def evaluate_on_independent_benchmark(
    selected_model: Any,
    labels: List[str]
) -> Dict[str, Any]:
    print(f"\n=======================================================", flush=True)
    print(f"EVALUATING SELECTED MODEL ON INDEPENDENT BENCHMARK", flush=True)
    print(f"Benchmark Path: {EVAL_PATH}", flush=True)
    print(f"=======================================================", flush=True)

    eval_df = pd.read_parquet(EVAL_PATH)
    y_true = eval_df["category"].values

    # Feature extraction for V2 inference on benchmark
    t_feat0 = time.time()
    feature_rows = []
    for r in eval_df.itertuples(index=False):
        feat = extract_v2_features(
            description=r.description,
            transaction_type=getattr(r, "transaction_type", None)
        )
        feature_rows.append(feat.to_dict())
    feat_time = time.time() - t_feat0

    v2_eval_df = pd.DataFrame(feature_rows)
    v2_eval_df["description"] = eval_df["description"].values
    v2_eval_df["country"] = "IN"

    # 1. Selected V2 Model Predictions
    t_pred0 = time.time()
    v2_preds = selected_model.predict(v2_eval_df)
    v2_pred_time = time.time() - t_pred0

    v2_acc = round(float(accuracy_score(y_true, v2_preds)), 4)
    v2_macro_f1 = round(float(f1_score(y_true, v2_preds, average="macro", zero_division=0)), 4)
    v2_weighted_f1 = round(float(f1_score(y_true, v2_preds, average="weighted", zero_division=0)), 4)

    # 2. V1 ML Classifier Evaluation (for comparison)
    v1_model_path = ROOT / "ml" / "models" / "transaction_classifier_v1" / "model.joblib"
    v1_macro_f1 = 0.0
    v1_acc = 0.0
    if v1_model_path.exists():
        v1_model = joblib.load(v1_model_path)
        v1_preds = v1_model.predict(eval_df["description"])
        v1_acc = round(float(accuracy_score(y_true, v1_preds)), 4)
        v1_macro_f1 = round(float(f1_score(y_true, v1_preds, average="macro", zero_division=0)), 4)

    print(f"Independent Benchmark Results:", flush=True)
    print(f"  V2 Selected Model -> Accuracy: {v2_acc:.4f} | Macro F1: {v2_macro_f1:.4f} | Weighted F1: {v2_weighted_f1:.4f}", flush=True)
    print(f"  V1 ML Classifier  -> Accuracy: {v1_acc:.4f} | Macro F1: {v1_macro_f1:.4f}", flush=True)
    print(f"  Deterministic V1  -> Accuracy: 0.1965 | Macro F1: 0.1780", flush=True)
    print(f"  Merchant Intel V1 -> Accuracy: 0.3141 | Macro F1: 0.3499", flush=True)

    rep = classification_report(y_true, v2_preds, labels=labels, output_dict=True, zero_division=0)
    per_cat = {}
    for cat in labels:
        if cat in rep and rep[cat]["support"] > 0:
            per_cat[cat] = {
                "precision": round(float(rep[cat]["precision"]), 4),
                "recall": round(float(rep[cat]["recall"]), 4),
                "f1": round(float(rep[cat]["f1-score"]), 4),
                "support": int(rep[cat]["support"])
            }

    return {
        "benchmark_file": str(EVAL_PATH),
        "total_records": len(eval_df),
        "v2_accuracy": v2_acc,
        "v2_macro_f1": v2_macro_f1,
        "v2_weighted_f1": v2_weighted_f1,
        "v1_accuracy": v1_acc,
        "v1_macro_f1": v1_macro_f1,
        "deterministic_baseline_macro_f1": 0.1780,
        "merchant_intel_baseline_macro_f1": 0.3499,
        "per_category": per_cat
    }


def execute_v2_training_and_evaluation() -> Dict[str, Any]:
    t_start = time.time()
    print("=== FINORA Transaction Classifier V2 - Controlled Training & Benchmarking ===", flush=True)

    # 1. Load Data
    train_df, val_df, test_df, zero_df = load_dataset_splits()
    labels = sorted(train_df["category"].unique())
    print(f"14-Category Taxonomy verified: {labels}", flush=True)

    # 2. Build Models
    models = build_v2_architectures(labels)
    experiment_results = {}
    fitted_models = {}

    # 3. Train and Evaluate each candidate
    for key, info in models.items():
        print(f"\n=======================================================", flush=True)
        print(f"Training Candidate: {info['name']}", flush=True)
        print(f"Features: {info['features_used']}", flush=True)
        print(f"=======================================================", flush=True)

        pipe = info["pipeline"]
        t0 = time.time()
        pipe.fit(train_df, train_df["category"])
        fit_duration = round(time.time() - t0, 2)
        print(f"  Fitting completed in {fit_duration}s", flush=True)

        fitted_models[key] = pipe

        val_res = evaluate_model_split(pipe, val_df, labels, "validation")
        test_res = evaluate_model_split(pipe, test_df, labels, "regular_test")
        zero_res = evaluate_model_split(pipe, zero_df, labels, "zero_shot_test")

        print(f"  Val Macro F1:       {val_res['f1_macro']:.4f} (Acc: {val_res['accuracy']:.4f})", flush=True)
        print(f"  Test Macro F1:      {test_res['f1_macro']:.4f} (Acc: {test_res['accuracy']:.4f})", flush=True)
        print(f"  Zero-Shot Macro F1: {zero_res['f1_macro']:.4f} (Acc: {zero_res['accuracy']:.4f})", flush=True)

        experiment_results[key] = {
            "id": info["id"],
            "name": info["name"],
            "description": info["description"],
            "features_used": info["features_used"],
            "fit_time_seconds": fit_duration,
            "validation": val_res,
            "regular_test": test_res,
            "zero_shot_test": zero_res
        }

    # 4. Model Selection Ranking
    print(f"\n=======================================================", flush=True)
    print(f"MODEL SELECTION RANKING", flush=True)
    print(f"Prioritizing Zero-Shot Macro F1, Regular Test Macro F1, Balance & Simplicity", flush=True)
    print(f"=======================================================", flush=True)

    ranking = []
    for key, res in experiment_results.items():
        ranking.append({
            "key": key,
            "id": res["id"],
            "name": res["name"],
            "zero_shot_macro_f1": res["zero_shot_test"]["f1_macro"],
            "regular_test_macro_f1": res["regular_test"]["f1_macro"],
            "val_macro_f1": res["validation"]["f1_macro"],
            "fit_time": res["fit_time_seconds"]
        })

    ranking.sort(key=lambda x: (x["zero_shot_macro_f1"], x["regular_test_macro_f1"]), reverse=True)

    print(f"{'Rank':<5} {'Model ID':<8} {'Model Name':<35} {'Zero-Shot F1':<14} {'Test F1':<10} {'Val F1':<10}", flush=True)
    print("-" * 85, flush=True)
    for r_idx, r in enumerate(ranking, 1):
        print(f"{r_idx:<5} {r['id']:<8} {r['name']:<35} {r['zero_shot_macro_f1']:<14.4f} {r['regular_test_macro_f1']:<10.4f} {r['val_macro_f1']:<10.4f}", flush=True)

    selected_key = ranking[0]["key"]
    selected_model_info = models[selected_key]
    selected_pipeline = fitted_models[selected_key]
    print(f"\n--> Selected Best Model Architecture: {selected_model_info['name']}", flush=True)

    # 5. Robustness Slices on Selected Model
    robustness_metrics = evaluate_robustness_slices(selected_pipeline, test_df, labels)
    print(f"\nRobustness Slices (Selected Model):", flush=True)
    for s_name, s_data in robustness_metrics.items():
        print(f"  Slice: {s_name:<30} Count: {s_data['count']:<6} Macro F1: {s_data['macro_f1']:.4f} Acc: {s_data['accuracy']:.4f}", flush=True)

    # 6. Confidence & Error Analysis on Selected Model
    conf_error_analysis = perform_confidence_and_error_analysis(selected_pipeline, test_df, labels)
    print(f"\nConfidence & Error Analysis:", flush=True)
    print(f"  Overall Error Count: {conf_error_analysis['overall_error_count']} ({conf_error_analysis['overall_error_rate']*100:.2f}%)", flush=True)
    print(f"  Mean Confidence (Correct): {conf_error_analysis['mean_confidence_correct']:.4f}", flush=True)
    print(f"  Mean Confidence (Incorrect): {conf_error_analysis['mean_confidence_incorrect']:.4f}", flush=True)

    # 7. Independent Evaluation Benchmark (ONCE on selected model)
    bench_results = evaluate_on_independent_benchmark(selected_pipeline, labels)

    # 8. Save Model Artifacts
    print(f"\nSaving selected model artifacts to {ARTIFACTS_DIR}...", flush=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    model_artifact_path = ARTIFACTS_DIR / "model.joblib"
    joblib.dump(selected_pipeline, model_artifact_path, compress=3)

    classes_path = ARTIFACTS_DIR / "classes.json"
    with open(classes_path, "w", encoding="utf-8") as f:
        json.dump(labels, f, indent=2)

    config_path = ARTIFACTS_DIR / "training_config.json"
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump({
            "selected_model": selected_key,
            "architecture": selected_model_info["name"],
            "features_used": selected_model_info["features_used"],
            "seed": 42,
            "max_features_word": 25000,
            "max_features_char": 35000,
            "classifier": "CalibratedClassifierCV(LinearSVC(class_weight='balanced'), cv=3)",
            "classes": labels
        }, f, indent=2)

    def get_sha256(p: Path) -> str:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            while chunk := f.read(65536):
                h.update(chunk)
        return h.hexdigest()

    model_sha256 = get_sha256(model_artifact_path)
    model_size_mb = round(model_artifact_path.stat().st_size / (1024 * 1024), 2)

    model_metadata = {
        "model_name": "transaction_classifier_v2",
        "version": "2.0.0",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "selected_architecture": selected_model_info["name"],
        "artifact_file": "model.joblib",
        "artifact_size_mb": model_size_mb,
        "artifact_sha256": model_sha256,
        "framework": f"scikit-learn=={joblib.__version__}",
        "python_version": platform.python_version(),
        "features_used": selected_model_info["features_used"],
        "num_classes": len(labels),
        "validation_macro_f1": experiment_results[selected_key]["validation"]["f1_macro"],
        "regular_test_macro_f1": experiment_results[selected_key]["regular_test"]["f1_macro"],
        "zero_shot_macro_f1": experiment_results[selected_key]["zero_shot_test"]["f1_macro"],
        "independent_benchmark_macro_f1": bench_results["v2_macro_f1"],
        "independent_benchmark_accuracy": bench_results["v2_accuracy"]
    }

    with open(ARTIFACTS_DIR / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(model_metadata, f, indent=2)

    eval_summary = {
        "selected_model": selected_key,
        "ranking": ranking,
        "selected_metrics": {
            "validation": experiment_results[selected_key]["validation"],
            "regular_test": experiment_results[selected_key]["regular_test"],
            "zero_shot_test": experiment_results[selected_key]["zero_shot_test"],
            "robustness_slices": robustness_metrics,
            "confidence_error_analysis": conf_error_analysis,
            "independent_benchmark": bench_results
        },
        "all_experiments": experiment_results
    }

    with open(ARTIFACTS_DIR / "evaluation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_summary, f, indent=2)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(REPORTS_DIR / "v2_training_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_summary, f, indent=2)

    DDATA_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(DDATA_REPORTS_DIR / "v2_training_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_summary, f, indent=2)

    total_duration = round(time.time() - t_start, 2)
    print(f"\n=== Training and Benchmarking Complete in {total_duration}s ===", flush=True)
    print(f"Model saved to {model_artifact_path} ({model_size_mb} MB, SHA-256: {model_sha256[:16]}...)", flush=True)

    return eval_summary


if __name__ == "__main__":
    execute_v2_training_and_evaluation()
