# API & Dataset Documentation

## 1. REST API Groups (FastAPI + OpenAPI `/docs`)

| Group | Endpoints | Auth / RBAC |
|---|---|---|
| **Health** | `GET /api/health` | Public |
| **Authentication** | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` | Public / JWT |
| **Reviews & Analysis** | `POST /api/analysis/quick`, `POST /api/reviews/submit`, `POST /api/reviews/upload-csv`, `GET /api/reviews`, `GET /api/analysis/{id}`, `POST /api/analysis/recompute` | Authenticated |
| **Product Intelligence** | `GET /api/products`, `GET /api/products/{id}` | Authenticated |
| **Reviewer Intelligence** | `GET /api/reviewers`, `GET /api/reviewers/{id}` | Authenticated |
| **Similarity & Network** | `GET /api/similarity/pairs`, `GET /api/network/graph`, `GET /api/network/clusters`, `PATCH /api/network/clusters/{id}` | Authenticated (`PATCH`: `admin`/`investigator`) |
| **Analytics & Models** | `GET /api/analytics/overview`, `GET /api/analytics/models` | Authenticated |
| **Investigations & Reports** | `GET /api/investigations`, `POST /api/investigations`, `POST /api/investigations/ai-brief`, `PATCH /api/investigations/{id}`, `GET /api/reports/export` | Authenticated (`PATCH`: `admin`/`investigator`) |
| **Admin & Demo** | `GET /api/admin/users`, `PATCH /api/admin/users/{id}`, `GET /api/admin/audit-logs`, `GET/PUT /api/admin/settings`, `POST /api/demo/seed`, `DELETE /api/demo/clear` | `admin` for RBAC/logs/weights |

---

## 2. Dataset Pipeline & Research Dataset Policy

### Supported Adapters (`backend/app/ml/preprocess.py` & `scripts/train_models.py`)
1. **YelpChi (`--source yelpchi --input-path <csv>`)**:
   - Research dataset where platform filter flags (`Y`/`N`) are treated strictly as **noisy proxy labels**, not verified legal fraud ground truth.
2. **Amazon Reviews 2023 (`--source amazon_unlabelled --input-path <jsonl>`)**:
   - Unlabelled review corpus. `train_models.py` explicitly inspects `has_labels` and **refuses supervised training** on unlabelled datasets instead of fabricating labels; use unlabelled data strictly for semantic similarity, burst detection, and behavioral clustering.
3. **Synthetic Benchmark (`--source benchmark`)**:
   - Reproducible labelled benchmark corpus stored separately from Demo UI data and unit test fixtures.

### Leakage Prevention & Cleaning
- Normalizes whitespace/case and computes SHA-256 `content_hash` for exact deduplication.
- Drops malformed rows missing valid ratings (`1..5`) or review text.
- Splits datasets using **`reviewer_aware_split`** (`GroupShuffleSplit` on `reviewer_id`) or **`time_aware_split`** so no reviewer or future timestamp leaks from training into validation/test splits.
