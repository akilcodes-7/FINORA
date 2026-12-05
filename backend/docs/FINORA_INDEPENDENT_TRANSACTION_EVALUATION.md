# FINORA — Independent Real-World-Style Transaction Intelligence Evaluation

See canonical report at `FINORA_INDEPENDENT_TRANSACTION_EVALUATION.md` in repository root.

- Dataset: `backend/tests/test_data/independent_indian_eval_220.csv` (220 rows, 0 overlap with `FINORA_Chennai_Bank_Statement_250.csv`)
- Direction Accuracy: `1.0000` (0.0% false income/expense)
- Deterministic Category Accuracy: `0.6136` (Macro F1 `0.6216`, Abstention `0.3909`)
- ML V2 Shadow Accuracy: `0.5682` (Macro F1 `0.4872`, Abstention `0.1545`)
- Hybrid Pipeline Accuracy: `0.6591` (Macro F1 `0.6827`, Abstention `0.3455`)
- Gemini (`gemini-3.5-flash-lite`, 12 live calls): `12/12` OK, `P50=919.2ms`, `P95=6906.9ms`, `~$0.0381` per 1,000 AI-routed calls
- Financial Integrity: Exact Income `₹16,42,727.50`, Net Expenses `₹2,07,290.00`, Deduplication `220/220`, User 2 isolated (`0` rows).
