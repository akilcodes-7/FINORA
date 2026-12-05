# Categorization model evaluation

Evaluation date: 22 November 2026. Task: map transaction narration to one of 21 publisher-provided categories. Data: pinned synthetic Indian transaction narration v3, 970 source rows. Duplicate removal and conflict checks leave 858 unique examples. Merchant/template groups do not cross splits. Frozen test has 191 examples and support for all labels.

Selected version: `tfidf_logreg_char_20261122T122007Z`, character TF-IDF with Logistic Regression. Trainer compares word, character and combined TF-IDF candidates on validation, with majority and existing rule baselines. Candidate selection uses validation macro-F1.

| Test metric | Result |
| --- | ---: |
| Accuracy | 0.4346 |
| Macro F1 | 0.4237 |
| Weighted F1 | 0.4134 |
| Test support | 191 |
| Multiclass Brier | 0.8099 |
| Top-label ECE | 0.2747 |

On the same split, rule baseline accuracy was 0.0052 and majority baseline accuracy 0.0471. These are weak comparators; selected performance is still not production-ready. There is a validation-to-test macro-F1 decrease. Probabilities are uncalibrated. No real-world, financial safety or personalization performance is established.

Reproduce with `python -m ml.evaluation.evaluate_categorizer --version tfidf_logreg_char_20261122T122007Z`. Artifacts/reports are local ignored outputs. Next evaluation needs licensed representative data, independent user/merchant/time partitions, per-class error review, validation calibration, human confirmation and shadow mode.
