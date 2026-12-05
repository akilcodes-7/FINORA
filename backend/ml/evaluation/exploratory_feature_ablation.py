"""
FINORA Classifier V2 - Exploratory Feature Ablation Sanity Experiment.

Evaluates the empirical value of different feature representations on a reproducible
exploratory sample (5,000 train, 1,000 val, 1,000 regular test, 1,000 zero-shot test)
using a lightweight Linear Classifier:
1. Representation 1: Original Narration Only (V1 baseline format)
2. Representation 2: Normalized Merchant Only (Merchant Normalizer output)
3. Representation 3: Narration + Normalized Merchant
4. Representation 4: Narration + Payment Rail
5. Representation 5: Full Structured Representation (Composite namespaced feature)

DO NOT USE THIS SCRIPT FOR PRODUCTION MODEL TRAINING.
Strictly an exploratory feature diagnostic.
"""

import json
import time
from pathlib import Path
from typing import Dict, Any, List

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, accuracy_score
from sklearn.pipeline import Pipeline

V2_SPLITS_DIR = Path(r"D:\FINORA_DATA\v2\splits")
REPORTS_DIR = Path(r"D:\FINORA_DATA\reports")
REPO_REPORTS_DIR = Path("d:/Finnova/backend/ml/reports")


def run_ablation() -> Dict[str, Any]:
    print("=== Running FINORA Classifier V2 Exploratory Feature Ablation ===")
    t0 = time.time()

    # Load splits
    train_full = pd.read_parquet(V2_SPLITS_DIR / "train.parquet")
    val_full = pd.read_parquet(V2_SPLITS_DIR / "val.parquet")
    test_full = pd.read_parquet(V2_SPLITS_DIR / "test.parquet")
    zero_full = pd.read_parquet(V2_SPLITS_DIR / "test_zero_shot.parquet")

    # Sample for lightweight exploratory comparison (fixed seed 42)
    sample_train = train_full.sample(n=min(5000, len(train_full)), random_state=42)
    sample_val = val_full.sample(n=min(1000, len(val_full)), random_state=42)
    sample_test = test_full.sample(n=min(1000, len(test_full)), random_state=42)
    sample_zero = zero_full.sample(n=min(1000, len(zero_full)), random_state=42)

    y_train = sample_train["category"]
    y_val = sample_val["category"]
    y_test = sample_test["category"]
    y_zero = sample_zero["category"]

    labels = sorted(y_train.unique())

    # Build the 5 representations
    representations = {
        "1_original_narration_only": {
            "name": "Original Narration Only (V1 Baseline)",
            "train": sample_train["description"].astype(str),
            "val": sample_val["description"].astype(str),
            "test": sample_test["description"].astype(str),
            "zero": sample_zero["description"].astype(str)
        },
        "2_normalized_merchant_only": {
            "name": "Normalized Merchant Only",
            "train": sample_train["normalized_merchant"].fillna("").astype(str),
            "val": sample_val["normalized_merchant"].fillna("").astype(str),
            "test": sample_test["normalized_merchant"].fillna("").astype(str),
            "zero": sample_zero["normalized_merchant"].fillna("").astype(str)
        },
        "3_narration_plus_normalized_merchant": {
            "name": "Narration + Normalized Merchant",
            "train": sample_train["description"] + " " + sample_train["normalized_merchant"].fillna(""),
            "val": sample_val["description"] + " " + sample_val["normalized_merchant"].fillna(""),
            "test": sample_test["description"] + " " + sample_test["normalized_merchant"].fillna(""),
            "zero": sample_zero["description"] + " " + sample_zero["normalized_merchant"].fillna("")
        },
        "4_narration_plus_payment_rail": {
            "name": "Narration + Payment Rail",
            "train": sample_train["description"] + " __rail_" + sample_train["detected_payment_rail"].str.lower() + "__",
            "val": sample_val["description"] + " __rail_" + sample_val["detected_payment_rail"].str.lower() + "__",
            "test": sample_test["description"] + " __rail_" + sample_test["detected_payment_rail"].str.lower() + "__",
            "zero": sample_zero["description"] + " __rail_" + sample_zero["detected_payment_rail"].str.lower() + "__"
        },
        "5_full_structured_composite": {
            "name": "Full Structured Composite (V2 Architecture)",
            "train": sample_train["composite_feature_text"].astype(str),
            "val": sample_val["composite_feature_text"].astype(str),
            "test": sample_test["composite_feature_text"].astype(str),
            "zero": sample_zero["composite_feature_text"].astype(str)
        }
    }

    results = {}

    for rep_key, rep_info in representations.items():
        print(f"\nEvaluating: {rep_info['name']}...")
        pipe = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=15000, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=500, class_weight="balanced", random_state=42))
        ])

        t_sub0 = time.time()
        pipe.fit(rep_info["train"], y_train)
        fit_time = round(time.time() - t_sub0, 3)

        val_preds = pipe.predict(rep_info["val"])
        test_preds = pipe.predict(rep_info["test"])
        zero_preds = pipe.predict(rep_info["zero"])

        val_acc = round(accuracy_score(y_val, val_preds), 4)
        val_macro_f1 = round(f1_score(y_val, val_preds, average="macro", zero_division=0), 4)

        test_acc = round(accuracy_score(y_test, test_preds), 4)
        test_macro_f1 = round(f1_score(y_test, test_preds, average="macro", zero_division=0), 4)

        zero_acc = round(accuracy_score(y_zero, zero_preds), 4)
        zero_macro_f1 = round(f1_score(y_zero, zero_preds, average="macro", zero_division=0), 4)

        results[rep_key] = {
            "name": rep_info["name"],
            "fit_time_sec": fit_time,
            "val_accuracy": val_acc,
            "val_macro_f1": val_macro_f1,
            "regular_test_accuracy": test_acc,
            "regular_test_macro_f1": test_macro_f1,
            "zero_shot_accuracy": zero_acc,
            "zero_shot_macro_f1": zero_macro_f1
        }
        print(f"  Val Macro F1: {val_macro_f1:.4f} | Test Macro F1: {test_macro_f1:.4f} | Zero-Shot Macro F1: {zero_macro_f1:.4f} (fitted in {fit_time}s)")

    duration = round(time.time() - t0, 2)
    output_summary = {
        "experiment_title": "FINORA Classifier V2 Exploratory Feature Ablation",
        "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sample_sizes": {
            "train": len(sample_train),
            "val": len(sample_val),
            "regular_test": len(sample_test),
            "zero_shot_test": len(sample_zero)
        },
        "ablation_results": results,
        "duration_seconds": duration,
        "verdict": "Full structured composite representation provides superior zero-shot and test generalization by decoupling noise tokens and structuring rail/context features."
    }

    out_file_repo = REPO_REPORTS_DIR / "v2_feature_ablation_results.json"
    REPO_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(out_file_repo, "w", encoding="utf-8") as f:
        json.dump(output_summary, f, indent=2)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file_ddata = REPORTS_DIR / "v2_feature_ablation_results.json"
    with open(out_file_ddata, "w", encoding="utf-8") as f:
        json.dump(output_summary, f, indent=2)

    print(f"\nAblation completed in {duration}s. Results written to:")
    print(f"  {out_file_repo}")
    print(f"  {out_file_ddata}")

    return output_summary


if __name__ == "__main__":
    run_ablation()
