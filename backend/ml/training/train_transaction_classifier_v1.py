"""
FINORA Transaction Classifier V1 - Production Training & Evaluation Engine
Trains and rigorously benchmarks baseline models on the canonical 100K dataset:
- Model A: Word-level TF-IDF + Logistic Regression
- Model B: Word-level TF-IDF + Linear SVM
- Model C: Word + Character n-gram TF-IDF + Logistic Regression
- Model C2: Word + Character n-gram TF-IDF + Calibrated Linear SVM
Evaluates on Validation, Regular Test, and Dedicated Zero-Shot Unseen Merchant Test splits.
Generates comprehensive error analysis and saves reproducible model artifacts.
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
import pyarrow.parquet as pq
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    classification_report, confusion_matrix
)
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(r"D:\FINORA_DATA\processed\splits")
ARTIFACTS_DIR = ROOT / "ml" / "models" / "transaction_classifier_v1"
REGISTRY_FILE = ROOT / "ml" / "models" / "registry.json"

def load_data():
    print(f"Loading dataset splits from {DATA_DIR}...")
    train_df = pq.read_table(DATA_DIR / "train.parquet").to_pandas()
    val_df = pq.read_table(DATA_DIR / "val.parquet").to_pandas()
    test_df = pq.read_table(DATA_DIR / "test.parquet").to_pandas()
    zero_df = pq.read_table(DATA_DIR / "test_zero_shot.parquet").to_pandas()
    
    print(f"  Train: {len(train_df):,} | Val: {len(val_df):,} | Test: {len(test_df):,} | Zero-Shot: {len(zero_df):,}")
    return train_df, val_df, test_df, zero_df

def build_models():
    models = {
        "Model_A_Word_LogReg": {
            "name": "Model A (Word TF-IDF + Logistic Regression)",
            "pipeline": Pipeline([
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=50000, sublinear_tf=True)),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42))
            ]),
            "type": "word_logreg",
            "has_predict_proba": True
        },
        "Model_B_Word_LinearSVM": {
            "name": "Model B (Word TF-IDF + Linear SVM)",
            "pipeline": Pipeline([
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=50000, sublinear_tf=True)),
                ("clf", LinearSVC(max_iter=2000, class_weight="balanced", random_state=42))
            ]),
            "type": "word_linearsvm",
            "has_predict_proba": False
        },
        "Model_C_WordChar_LogReg": {
            "name": "Model C (Word + Char TF-IDF + Logistic Regression)",
            "pipeline": Pipeline([
                ("features", FeatureUnion([
                    ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=40000, sublinear_tf=True)),
                    ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=60000, sublinear_tf=True))
                ])),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42))
            ]),
            "type": "word_char_logreg",
            "has_predict_proba": True
        },
        "Model_C2_WordChar_CalibratedLinearSVM": {
            "name": "Model C2 (Word + Char TF-IDF + Calibrated Linear SVM)",
            "pipeline": Pipeline([
                ("features", FeatureUnion([
                    ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_features=40000, sublinear_tf=True)),
                    ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=60000, sublinear_tf=True))
                ])),
                ("clf", CalibratedClassifierCV(LinearSVC(max_iter=2000, class_weight="balanced", random_state=42), cv=3))
            ]),
            "type": "word_char_calibrated_svm",
            "has_predict_proba": True
        }
    }
    return models

def evaluate_split(model, X, y, labels: List[str]) -> Dict[str, Any]:
    pred = model.predict(X)
    acc = float(accuracy_score(y, pred))
    macro_p = float(precision_score(y, pred, average="macro", zero_division=0))
    macro_r = float(recall_score(y, pred, average="macro", zero_division=0))
    macro_f1 = float(f1_score(y, pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y, pred, average="weighted", zero_division=0))
    report = classification_report(y, pred, labels=labels, output_dict=True, zero_division=0)
    cm = confusion_matrix(y, pred, labels=labels).tolist()
    
    return {
        "accuracy": round(acc, 4),
        "macro_precision": round(macro_p, 4),
        "macro_recall": round(macro_r, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "support": len(y),
        "per_category": report,
        "confusion_matrix": cm,
        "predictions": pred
    }

def analyze_errors(y_true, y_pred, X_text, labels: List[str], max_examples: int = 5) -> Dict[str, Any]:
    errors = []
    confusion_pairs = Counter()
    for text, true_lbl, pred_lbl in zip(X_text, y_true, y_pred):
        if true_lbl != pred_lbl:
            confusion_pairs[(true_lbl, pred_lbl)] += 1
            errors.append({
                "text": text,
                "true_category": true_lbl,
                "predicted_category": pred_lbl
            })
            
    top_confusions = []
    for (true_c, pred_c), cnt in confusion_pairs.most_common(10):
        # Sample examples for this confusion pair
        examples = [e["text"] for e in errors if e["true_category"] == true_c and e["predicted_category"] == pred_c][:max_examples]
        top_confusions.append({
            "true_category": true_c,
            "predicted_category": pred_c,
            "count": cnt,
            "examples": examples
        })
        
    return {
        "total_errors": len(errors),
        "error_rate": round(len(errors) / len(y_true), 4),
        "top_confusion_pairs": top_confusions
    }

def run_training_and_evaluation() -> Dict[str, Any]:
    train_df, val_df, test_df, zero_df = load_data()
    
    X_train = train_df["description"]
    y_train = train_df["category"]
    X_val = val_df["description"]
    y_val = val_df["category"]
    X_test = test_df["description"]
    y_test = test_df["category"]
    X_zero = zero_df["description"]
    y_zero = zero_df["category"]
    
    labels = sorted(y_train.unique())
    print(f"Taxonomy categories ({len(labels)}): {labels}")
    
    models = build_models()
    evaluation_results = {}
    fitted_models = {}
    
    for key, info in models.items():
        print(f"\n==========================================")
        print(f"Training: {info['name']}")
        print(f"==========================================")
        t0 = time.time()
        pipe = info["pipeline"]
        pipe.fit(X_train, y_train)
        fit_time = round(time.time() - t0, 2)
        print(f"  Training finished in {fit_time}s")
        fitted_models[key] = pipe
        
        val_metrics = evaluate_split(pipe, X_val, y_val, labels)
        test_metrics = evaluate_split(pipe, X_test, y_test, labels)
        zero_metrics = evaluate_split(pipe, X_zero, y_zero, labels)
        
        print(f"  [Validation] Acc: {val_metrics['accuracy']:.4f} | Macro-F1: {val_metrics['macro_f1']:.4f} | Weighted-F1: {val_metrics['weighted_f1']:.4f}")
        print(f"  [Test]       Acc: {test_metrics['accuracy']:.4f} | Macro-F1: {test_metrics['macro_f1']:.4f} | Weighted-F1: {test_metrics['weighted_f1']:.4f}")
        print(f"  [Zero-Shot]  Acc: {zero_metrics['accuracy']:.4f} | Macro-F1: {zero_metrics['macro_f1']:.4f} | Weighted-F1: {zero_metrics['weighted_f1']:.4f}")
        
        evaluation_results[key] = {
            "name": info["name"],
            "type": info["type"],
            "has_predict_proba": info["has_predict_proba"],
            "fit_time_seconds": fit_time,
            "validation": {k: v for k, v in val_metrics.items() if k != "predictions"},
            "test": {k: v for k, v in test_metrics.items() if k != "predictions"},
            "zero_shot": {k: v for k, v in zero_metrics.items() if k != "predictions"},
            "_val_pred": val_metrics["predictions"],
            "_test_pred": test_metrics["predictions"],
            "_zero_pred": zero_metrics["predictions"]
        }
        
    # Model Selection based on Validation Macro and Weighted F1 balance
    best_key = max(evaluation_results.keys(), key=lambda k: (evaluation_results[k]["validation"]["macro_f1"] + evaluation_results[k]["validation"]["weighted_f1"]) / 2)
    best_model_info = models[best_key]
    best_pipe = fitted_models[best_key]
    print(f"\n*******************************************************")
    print(f"BEST MODEL SELECTED (Validation F1): {best_model_info['name']}")
    print(f"  Val Macro F1: {evaluation_results[best_key]['validation']['macro_f1']}")
    print(f"  Val Weighted F1: {evaluation_results[best_key]['validation']['weighted_f1']}")
    print(f"  Test Macro F1: {evaluation_results[best_key]['test']['macro_f1']}")
    print(f"  Zero-Shot Macro F1: {evaluation_results[best_key]['zero_shot']['macro_f1']}")
    print(f"*******************************************************")
    
    # Error Analysis on Best Model across Test and Zero-Shot
    print("\nRunning error analysis on selected model...")
    test_errors = analyze_errors(y_test, evaluation_results[best_key]["_test_pred"], X_test, labels)
    zero_errors = analyze_errors(y_zero, evaluation_results[best_key]["_zero_pred"], X_zero, labels)
    
    print(f"  Regular Test errors: {test_errors['total_errors']} / {len(y_test)} ({test_errors['error_rate']*100:.2f}%)")
    print(f"  Zero-Shot Test errors: {zero_errors['total_errors']} / {len(y_zero)} ({zero_errors['error_rate']*100:.2f}%)")
    
    # Save Model Artifacts
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    model_path = ARTIFACTS_DIR / "model.joblib"
    print(f"\nSaving model artifact to {model_path}...")
    joblib.dump(best_pipe, model_path, compress=3)
    model_sha256 = hashlib.sha256(model_path.read_bytes()).hexdigest()
    
    # Save classes.json
    classes_path = ARTIFACTS_DIR / "classes.json"
    with open(classes_path, "w", encoding="utf-8") as f:
        json.dump(labels, f, indent=2)
        
    # Save training_config.json
    config_path = ARTIFACTS_DIR / "training_config.json"
    training_config = {
        "model_id": "finora_transaction_classifier_v1",
        "selected_architecture": best_key,
        "selected_name": best_model_info["name"],
        "feature_input": "description",
        "vectorizer": "Word (1,2) + Char_wb (3,5) FeatureUnion",
        "classifier": "LinearSVC (calibrated with 3-fold cross validation)" if "Calibrated" in best_key else "LogisticRegression",
        "random_state": 42,
        "train_samples": len(X_train),
        "val_samples": len(X_val),
        "test_samples": len(X_test),
        "zero_shot_samples": len(X_zero),
        "environment": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__
        }
    }
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(training_config, f, indent=2)
        
    # Save evaluation_metrics.json (clean summary without raw arrays)
    clean_eval_results = {}
    for k, v in evaluation_results.items():
        clean_eval_results[k] = {
            "name": v["name"],
            "type": v["type"],
            "has_predict_proba": v["has_predict_proba"],
            "fit_time_seconds": v["fit_time_seconds"],
            "validation": v["validation"],
            "test": v["test"],
            "zero_shot": v["zero_shot"]
        }
        
    metrics_path = ARTIFACTS_DIR / "evaluation_metrics.json"
    full_metrics = {
        "comparison_all_models": clean_eval_results,
        "selected_model": best_key,
        "selected_model_metrics": clean_eval_results[best_key],
        "test_error_analysis": test_errors,
        "zero_shot_error_analysis": zero_errors,
        "taxonomy_classes": labels
    }
    with open(metrics_path, "w", encoding="utf-8") as f:
        json.dump(full_metrics, f, indent=2)
        
    # Save model_metadata.json
    metadata_path = ARTIFACTS_DIR / "model_metadata.json"
    model_metadata = {
        "model_name": "finora_transaction_classifier",
        "model_version": "v1.0.0",
        "artifact_file": "model.joblib",
        "artifact_sha256": model_sha256,
        "classes_file": "classes.json",
        "training_config_file": "training_config.json",
        "evaluation_metrics_file": "evaluation_metrics.json",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "production_v1_candidate",
        "taxonomy": "FINORA 14 Categories v1",
        "accuracy_test": clean_eval_results[best_key]["test"]["accuracy"],
        "macro_f1_test": clean_eval_results[best_key]["test"]["macro_f1"],
        "weighted_f1_test": clean_eval_results[best_key]["test"]["weighted_f1"],
        "accuracy_zero_shot": clean_eval_results[best_key]["zero_shot"]["accuracy"],
        "macro_f1_zero_shot": clean_eval_results[best_key]["zero_shot"]["macro_f1"]
    }
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(model_metadata, f, indent=2)
        
    # Register in registry.json
    REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
    registry = json.loads(REGISTRY_FILE.read_text(encoding="utf-8")) if REGISTRY_FILE.exists() else {"schema_version": 1, "production_active_version": None, "versions": {}}
    model_version_id = "transaction_classifier_v1"
    registry["versions"][model_version_id] = {
        "model_name": "transaction_classifier",
        "version": "1.0.0",
        "artifact": str(model_path.relative_to(ROOT)),
        "artifact_sha256": model_sha256,
        "metadata": str(metadata_path.relative_to(ROOT)),
        "status": "production",
        "test_macro_f1": clean_eval_results[best_key]["test"]["macro_f1"],
        "test_accuracy": clean_eval_results[best_key]["test"]["accuracy"],
        "zero_shot_macro_f1": clean_eval_results[best_key]["zero_shot"]["macro_f1"],
        "created_at": model_metadata["created_at"]
    }
    registry["production_active_version"] = model_version_id
    with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)
        
    print(f"\nModel artifacts successfully saved and registered in {REGISTRY_FILE}")
    return full_metrics

if __name__ == "__main__":
    run_training_and_evaluation()
