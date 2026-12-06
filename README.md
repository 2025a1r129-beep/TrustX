# TRUSTX AI — Fake Review Detection & Fraud Network Intelligence Platform

TRUSTX AI is a full-stack AI & Cybersecurity investigation platform designed to detect suspicious review activity using multiple independent signals rather than relying on a single black-box classifier.

## Key Capabilities

1. **Multi-Signal Detection Engine**
   - **Text Classification**: TF-IDF (1–2 n-grams) + Platt-calibrated Logistic Regression (`CalibratedClassifierCV`).
   - **Semantic Similarity**: `sentence-transformers/all-MiniLM-L6-v2` embeddings + cosine similarity + SHA-256 normalized exact-duplicate detection.
   - **Behavioral Analysis**: Reviewer frequency, rating entropy, extreme-rating ratio, duplicate ratio, inter-review intervals, and XGBoost scoring.
   - **Rating–Sentiment Consistency**: VADER compound sentiment vs. 1–5 star rating alignment checks (supporting anomaly indicator, never standalone fraud proof).
2. **Review Mafia Detection (NetworkX)**
   - Constructs a heterogeneous `Reviewer ↔ Review ↔ Product` graph with `SIMILAR_TO` and `CO_REVIEWED` edges and detects suspicious communities via greedy modularity.
3. **Review Burst Intelligence**
   - Sliding-window temporal spike detection using documented z-score (`z >= 2.0`), concentration (`>= 45%`), and rating-distribution shift checks.
4. **Explainable Trust Engine**
   - Decomposes composite risk indices (`0–100`) into per-signal contributions and separates verdicts into `suspicious`, `likely_genuine`, and `inconclusive`.
5. **Evidence-Grounded AI Fraud Investigator**
   - Produces natural-language investigation briefings strictly from engine-verified PostgreSQL evidence (supports Gemini/OpenAI via `.env` or a built-in deterministic evidence NLG synthesizer).
6. **Application Security**
   - Argon2id password hashing, JWT authentication, RBAC (`admin`, `investigator`, `analyst`), SlowAPI rate limiting, strict CORS, parameterized ORM queries, XSS escaping, CSV formula-injection neutralization, upload validation, and immutable `audit_logs`.

## Project Structure

```text
trustx-ai/
├── backend/
│   ├── alembic/                 # PostgreSQL database migrations
│   ├── app/
│   │   ├── ml/                  # Preprocess, TF-IDF, MiniLM, XGBoost, NetworkX, Burst, Trust, AI Investigator
│   │   ├── routers/             # FastAPI REST endpoints
│   │   ├── services/            # Pipeline orchestration & synthetic demo seeder
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models.py            # 11 PostgreSQL tables
│   │   ├── schemas.py
│   │   └── security.py
│   ├── scripts/train_models.py  # Reproducible dataset inspection & training CLI
│   └── tests/                   # Pytest ML, API, DB & security test suite
├── frontend/                    # React + TypeScript + Tailwind + Recharts (11 pages)
├── docs/                        # Architecture, DB schema, API, Dataset, Evaluation & Deployment guides
├── .env.example
└── start_trustx.ps1             # Local Windows startup helper
```

## Documentation Index

- [Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Installation, Testing & Deployment](docs/INSTALLATION_AND_DEPLOYMENT.md)
- [API & Dataset Guide](docs/API_AND_DATASET_GUIDE.md)
- [Model Evaluation & Project Limitations](docs/EVALUATION_AND_LIMITATIONS.md)
