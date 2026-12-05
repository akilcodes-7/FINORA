# ML pipeline

## Current scope

The implemented task is transaction-description categorization. It is a reproducible research pipeline, isolated under `ml/`; FastAPI core does not load scikit-learn. Training dependencies are used by the research environment, not core API modules.

```powershell
python -m ml.data.fetch_dataset
python -m ml.data.prepare_dataset
python -m ml.training.train_categorizer
python -m ml.evaluation.evaluate_categorizer --version <model-version>
```

The pipeline pins source revision and file hashes, audits the declared synthetic generator, removes exact duplicate narration rows, rejects conflicting-label duplicate text, normalizes narration, and groups merchant/template families before assigning train/validation/test. It compares word, character and combined TF-IDF Logistic Regression candidates with majority and existing rule baselines. Validation selects the candidate; the frozen grouped test reports accuracy, macro/weighted F1, per-class metrics, confusion matrix, Brier and top-label ECE.

## Artifacts, inference and monitoring

Artifacts, processed data, splits and evaluation reports are local and git-ignored. `ml/models/registry.json` records version/checksum/metrics and a null production version. The loader verifies artifact checksum and refuses research-only versions unless explicitly enabled. Predictions include alternatives, version, feature signals and an uncalibrated score; low confidence can abstain to `Uncategorized`.

Joblib artifacts are pickle-based and must be trusted local artifacts only. There is no retraining scheduler, artifact signing, online learning or drift monitor. Future monitoring should compare reviewed labels against frozen reference metrics and alert, never silently retrain or promote.

## Current evaluation and limits

Current selected version is `tfidf_logreg_char_20261122T122007Z`: grouped test support 191 across 21 labels; accuracy 0.4346, macro-F1 0.4237, weighted-F1 0.4134. These metrics use a small synthetic dataset, not real transactions. Raw probabilities are uncalibrated. No real-world performance or user personalization is established.

Every new task needs its own licensed dataset, target definition, leakage review, baseline, split strategy, validation-only selection/calibration, frozen test, model card and rollback. Forecasting needs chronological splits; entity tasks need merchant/user-group splits. Do not combine unrelated synthetic datasets to inflate sample size.
