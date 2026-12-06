# TRUSTX AI — System Architecture

## 1. Environment Assessment & Hardware Constraints
Inspected host environment:
- **OS**: Windows (x64), PowerShell 5.1
- **Compute**: CPU-only (Intel HD Graphics 5500, no CUDA GPU), **3.91 GB physical RAM**
- **Storage**: `C:\` with ~9.5 GB free space
- **Privileges**: Standard non-admin user (`IsAdmin: False`)

### Engineering Decisions Driven by Environment
1. **User-Space Toolchain**: Python 3.12, Node.js LTS, and PostgreSQL 16 installed/managed in user-writable paths (no UAC elevation required; portable PostgreSQL cluster via `initdb`/`pg_ctl` on `127.0.0.1:5432`).
2. **CPU-Efficient ML Stack**:
   - **Text Baseline**: `scikit-learn` TF-IDF (word + char n-grams) + Calibrated Logistic Regression (`CalibratedClassifierCV` sigmoid calibration) — sub-10ms inference, <100 MB RAM.
   - **Semantic Similarity**: `sentence-transformers/all-MiniLM-L6-v2` on CPU-only PyTorch (or ONNX-optimized backend), ~90 MB weights, 384-dim L2-normalized embeddings for exact cosine similarity.
   - **Behavioral Model**: `xgboost` on engineered reviewer & product behavioral features.
   - **DistilBERT Policy**: Because the host has 3.91 GB RAM and no GPU, fine-tuning DistilBERT on large corpora can exceed memory limits. We provide an explicit, memory-guarded DistilBERT evaluation module (`ml/evaluate_distilbert.py`) that runs only when sufficient RAM/dataset conditions are met, and compare baseline vs. ensemble metrics honestly without fabricating numbers.

---

## 2. High-Level Layered Architecture

```mermaid
flowchart TB
    UI["React + TypeScript + Tailwind SaaS Frontend (11 Pages)"]
    API["FastAPI REST Gateway (JWT, RBAC, Rate Limit, Pydantic v2)"]
    SEC["Security Layer (Argon2id, Audit Log, CORS, Upload Guard)"]
    ENG["Multi-Signal Detection & Explainable Trust Engine"]
    ML1["Text Classifier (TF-IDF + Calibrated LogReg)"]
    ML2["Semantic Similarity (all-MiniLM-L6-v2 + Cosine)"]
    ML3["Behavior Analyzer (XGBoost + Rating-Sentiment)"]
    ML4["Review Mafia Graph (NetworkX Communities)"]
    ML5["Burst Intelligence (Z-Score + Distribution Shift)"]
    LLM["AI Fraud Investigator (Evidence-Grounded LLM / Deterministic NLG)"]
    DB[("PostgreSQL 16 (11 Core Tables + Alembic)")]

    UI -->|HTTPS / JSON + Bearer JWT| API
    API --> SEC
    SEC --> ENG
    ENG --> ML1
    ENG --> ML2
    ENG --> ML3
    ENG --> ML4
    ENG --> ML5
    ENG --> LLM
    API --> DB
    ENG --> DB
```

---

## 3. Core Subsystems

### A. Multi-Signal Review Detection Engine
1. **Text Classification (`ml/text_classifier.py`)**:
   - TF-IDF vectorization (`ngram_range=(1,2)`, `sublinear_tf=True`, `max_features=25000`) + Logistic Regression with Platt calibration.
   - Outputs calibrated probability `p_text_suspicious` only when validated on held-out calibration split; otherwise marked uncalibrated.
2. **Semantic Similarity (`ml/similarity_engine.py`)**:
   - `all-MiniLM-L6-v2` embeddings + cosine similarity.
   - Flags exact duplicates (normalized SHA-256 hash), near-duplicates (`cos >= 0.88`), and semantically templated clusters (`cos >= 0.78`).
3. **Behavioral Analysis (`ml/behavior_analyzer.py`)**:
   - Computes reviewer frequency, burstiness (inter-review time std/min), extreme-rating ratio, review length CV, duplicate rate, and product-level anomaly ratios.
   - Trains XGBoost on structured behavioral features with reviewer-aware train/val/test splits.
4. **Rating-Sentiment Consistency (`ml/sentiment.py`)**:
   - Compares VADER compound sentiment polarity against normalized star rating (`1..5`).
   - Flags major mismatches (e.g., 5 stars with strong negative polarity `<= -0.35`, or 1 star with `>= 0.45`) as *contributing signals*, never automatic fraud verdicts.

### B. Unique Intelligence Modules
1. **Review Mafia Detection (`ml/network_intelligence.py`)**:
   - NetworkX heterogeneous graph with `Reviewer`, `Product`, and `Review` nodes plus `WROTE`, `BELONGS_TO`, `SIMILAR_TO`, and `CO_REVIEWED` edges.
   - Projects reviewer co-activity + textual similarity into weighted reviewer-cohesion graphs and detects suspicious communities using greedy modularity + connected component density.
   - **Policy**: Never labels accounts as "criminals" or "confirmed fraudsters"; presents findings as *coordinated suspicious patterns requiring human investigation*.
2. **Review Burst Intelligence (`ml/burst_intelligence.py`)**:
   - Sliding daily/hourly window analysis per product.
   - Documented statistical thresholds: volume spike `z >= 2.5` over 14-day rolling baseline (with minimum `n >= 5` reviews in window), rating distribution shift (`|delta_5star| >= 0.30` or Jensen-Shannon divergence `>= 0.15`), and inter-window similarity concentration.
3. **Explainable Trust Engine (`ml/trust_engine.py`)**:
   - Combines independent normalized signals `[0, 1]` with transparent signal weights and human-readable evidence items.
   - Distinguishes three explicit verdicts:
     - `suspicious` (`composite_risk >= 0.65` or high-confidence multi-signal convergence)
     - `inconclusive` (`0.35 <= composite_risk < 0.65` or conflicting signals)
     - `likely_genuine` (`composite_risk < 0.35`)
   - Clearly labels composite risk scores (`0-100`) as **heuristic multi-signal risk indices**, distinct from calibrated single-model probabilities.
4. **AI Fraud Investigator (`ml/ai_investigator.py`)**:
   - Receives *strictly* the structured JSON evidence returned by the analysis engine (review IDs, cluster IDs, signal scores, timestamps, similarity pairs).
   - Uses an optional external LLM API (`GEMINI_API_KEY` or `OPENAI_API_KEY`) with strict citation-check validation, or a deterministic template-free NLG synthesizer when no API key is configured.

---

## 4. Security Architecture
- **Authentication**: JWT access tokens (HS256, short expiry) + refresh/session rotation; Argon2id password hashing (`argon2-cffi`).
- **Authorization**: RBAC with `admin`, `investigator`, and `analyst` roles enforced via FastAPI dependencies.
- **Input & Upload Defense**: Strict Pydantic v2 schemas, parameterized SQLAlchemy ORM queries (SQLi prevention), HTML/script sanitization & CSP headers (XSS prevention), CSV MIME/size/formula-injection (`=`, `+`, `-`, `@`) sanitization.
- **Rate Limiting & Audit Logging**: Per-IP/user rate limits (`slowapi`), immutable `audit_logs` table recording login attempts, CSV uploads, model retraining, and case resolutions.
- **CORS**: Explicit allowlist from `.env` (`ALLOWED_ORIGINS`), never wildcard `*` with credentials.

---

## 5. Dataset & Demo Mode Policy
- **Research Datasets**: Adapters for YelpChi and Amazon Reviews 2023 with explicit license/terms verification, noisy-label warnings (platform filter labels are proxies, not verified truth), and reviewer-aware splits to prevent data leakage.
- **Unlabelled Datasets**: Used strictly for unsupervised semantic similarity, burst detection, and behavioral clustering — never assigned fabricated fake/genuine labels.
- **Demo Mode**: Clearly flagged synthetic dataset (`is_synthetic_demo = true`) separated from `datasets/research/` and `tests/fixtures/`, enabling full interactive walkthroughs without misrepresenting synthetic data as real-world fraud findings.
