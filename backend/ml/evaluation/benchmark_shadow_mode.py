"""
Benchmark and empirical validation script for FINORA Shadow Mode Integration.
Runs real transaction narrations through the shadow categorization service to produce
verified production latency and agreement metrics.
"""

import json
import time
from decimal import Decimal
import pandas as pd
from pathlib import Path

from backend.app.services.shadow_classifier import (
    run_shadow_prediction,
    get_shadow_model,
)
from backend.app.services.shadow_metrics import shadow_metrics_service
from backend.app.services.pipeline import resolve_merchant_and_category

def run_empirical_shadow_benchmark():
    print("--- FINORA Empirical Shadow Mode Benchmark ---")
    
    # 1. Warm up singleton model
    model = get_shadow_model()
    assert model is not None, "Model failed to load"
    
    # 2. Load benchmark test records from D:\FINORA_DATA
    test_path = Path(r"D:\FINORA_DATA\processed\splits\test.parquet")
    if not test_path.exists():
        test_path = Path(r"D:\FINORA_DATA\processed\finora_100k_canonical.parquet")
        
    if test_path.exists():
        print(f"Loading benchmark data from: {test_path}")
        df = pd.read_parquet(test_path)
        # Sample 1,000 diverse rows
        sample_df = df.sample(n=min(1000, len(df)), random_state=42)
    else:
        print("Dataset file not found, using synthesized benchmark dataset")
        sample_df = pd.DataFrame([
            {"description": "Starbucks Coffee #491", "category": "Food & Dining"},
            {"description": "Whole Foods Market Groceries", "category": "Groceries"},
            {"description": "Uber Trip San Francisco", "category": "Transportation"},
            {"description": "Netflix monthly subscription", "category": "Software & Subscriptions"},
            {"description": "Salary deposit TechCorp", "category": "Income"},
        ] * 200)

    shadow_metrics_service.reset()
    
    # Measure end-to-end shadow evaluation
    records = []
    t_start = time.perf_counter()
    
    for idx, row in sample_df.iterrows():
        desc = str(row.get("description", ""))
        auth_cat = str(row.get("category", "Uncategorized"))
        
        res = run_shadow_prediction(description=desc, authoritative_category=auth_cat)
        records.append(res)
        
    total_duration = time.perf_counter() - t_start
    
    metrics = shadow_metrics_service.compute_metrics(threshold=0.85)
    
    print("\n=== BENCHMARK RESULTS ===")
    print(f"Total Transactions Processed: {metrics['total_predictions']}")
    print(f"Valid Evaluations: {metrics['valid_evaluations_count']}")
    print(f"Overall Agreement Rate: {metrics['overall_agreement_rate'] * 100:.2f}%")
    print(f"Failure / Error Rate: {metrics['failure_rate'] * 100:.2f}%")
    print(f"Skip Rate: {metrics['skip_rate'] * 100:.2f}%")
    
    print("\n--- Latency Performance ---")
    print(f"Total Elapsed Time: {total_duration:.3f} s")
    print(f"Throughput: {len(sample_df) / total_duration:.1f} tx/sec")
    print(f"Min Latency: {metrics['latency_stats_ms']['min_ms']:.3f} ms")
    print(f"Median Latency: {metrics['latency_stats_ms']['median_ms']:.3f} ms")
    print(f"Mean Latency: {metrics['latency_stats_ms']['mean_ms']:.3f} ms")
    print(f"P90 Latency: {metrics['latency_stats_ms']['p90_ms']:.3f} ms")
    print(f"P95 Latency: {metrics['latency_stats_ms']['p95_ms']:.3f} ms")
    print(f"Max Latency: {metrics['latency_stats_ms']['max_ms']:.3f} ms")
    
    print("\n--- Confidence Statistics ---")
    print(f"Min Confidence: {metrics['confidence_stats']['min']:.4f}")
    print(f"Median Confidence: {metrics['confidence_stats']['median']:.4f}")
    print(f"Mean Confidence: {metrics['confidence_stats']['mean']:.4f}")
    print(f"P90 Confidence: {metrics['confidence_stats']['p90']:.4f}")
    print(f"P95 Confidence: {metrics['confidence_stats']['p95']:.4f}")
    print(f"Max Confidence: {metrics['confidence_stats']['max']:.4f}")
    
    print("\n--- High-Confidence Disagreements (>=0.85) ---")
    print(f"Count: {metrics['high_confidence_disagreements']['count']}")
    print(f"Rate: {metrics['high_confidence_disagreements']['rate'] * 100:.2f}%")
    
    # Save benchmark metrics to json
    output_path = Path("backend/ml/reports/shadow_benchmark_metrics.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)
    print(f"\nMetrics saved to: {output_path}")

if __name__ == "__main__":
    run_empirical_shadow_benchmark()
