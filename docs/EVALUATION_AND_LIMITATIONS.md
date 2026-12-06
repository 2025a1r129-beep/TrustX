# Model Evaluation Report & Project Limitations

## 1. Observed Benchmark Evaluation (`scripts/train_models.py --source benchmark`)

> **Important Disclosure**: The metrics below were measured directly on the held-out reviewer-aware test split (`70% / 15% / 15%`) of the synthetic benchmark corpus (`273` reviews, `150` unique reviewers). Synthetic benchmark performance does **not** represent generalization accuracy on real-world marketplace fraud without retraining on a verified domain corpus.

### A. Baseline Text Classifier (`TF-IDF + Platt-Calibrated LogisticRegression`)
- **Split Strategy**: `reviewer_aware_group_shuffle_70_15_15` (`train=190`, `val=46`, `test=37`)
- **Validation-Tuned Threshold**: `0.25`
- **Precision**: `1.0000`
- **Recall**: `1.0000`
- **F1-Score**: `1.0000`
- **ROC-AUC**: `1.0000`
- **Brier Score**: `0.0033` (`is_calibrated = True`)
- **Confusion Matrix**: `TN=24, FP=0, FN=0, TP=13`

### B. Behavioral Risk Model (`XGBClassifier` on 9 Reviewer Features)
- **Split Strategy**: `reviewer_aware_group_shuffle_70_15_15` (`train=104`, `val=23`, `test=23` reviewers)
- **Precision**: `0.8571`
- **Recall**: `1.0000`
- **F1-Score**: `0.9231`
- **ROC-AUC**: `1.0000`
- **Confusion Matrix**: `TN=16, FP=1, FN=0, TP=6`
- **Top Feature Importances**: `extreme_rating_ratio (0.4580)`, `avg_review_length (0.2148)`, `rating_entropy (0.1588)`, `duplicate_ratio (0.0896)`, `review_frequency_per_day (0.0692)`

### C. DistilBERT Evaluation Note
Fine-tuning DistilBERT was evaluated against host constraints (`3.91 GB` RAM, CPU-only Intel HD Graphics 5500) and intentionally skipped to avoid out-of-memory failures and multi-hour CPU bottlenecks. The production CPU architecture combines TF-IDF + Calibrated Logistic Regression, `all-MiniLM-L6-v2` semantic embeddings, and XGBoost behavioral scoring.

---

## 2. Project Limitations & Ethical Guardrails

1. **Noisy Proxy Labels**: Public datasets (such as YelpChi) reflect platform spam-filter heuristics rather than verified ground truth; predictions must support human analysts rather than trigger automated bans.
2. **Heuristic Composite Risk Index**: The `0–100` composite risk score aggregates 6 normalized signals using configurable weights; it is an explainable triage index, **not** a calibrated posterior probability of fraud.
3. **Non-Accusatory Graph Intelligence**: NetworkX clusters flag structural/textual coordination patterns for review and never assert criminal intent.
4. **Synthetic Demo Separation**: Demo data (`is_synthetic_demo=true`) illustrates platform capabilities and should be cleared before real-world ingestion.
5. **Corpus Scale**: Pairwise similarity matrices (`O(N^2)`) in `recompute_full_corpus_intelligence` are designed for investigation batches (<= 500 reviews per pass); large-scale corpora should swap in an ANN index (e.g., `pgvector` or FAISS).
