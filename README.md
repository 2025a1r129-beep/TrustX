# TrustX

### AI-Assisted Fake Review Detection & Fraud Network Intelligence Platform

\<p align="center">   \<img src="[https://img.shields.io/badge/Project-TrustX-6C63FF?style=for-the-badge](https://img.shields.io/badge/Project-TrustX-6C63FF?style=for-the-badge)" alt="TrustX"/>   \<img src="[https://img.shields.io/badge/Python-Backend-blue?style=for-the-badge&logo=python](https://img.shields.io/badge/Python-Backend-blue?style=for-the-badge\&logo=python)" alt="Python"/>   \<img src="[https://img.shields.io/badge/React-Frontend-61DAFB?style=for-the-badge&logo=react](https://img.shields.io/badge/React-Frontend-61DAFB?style=for-the-badge\&logo=react)" alt="React"/>   \<img src="[https://img.shields.io/badge/Status-Project_Repository-success?style=for-the-badge](https://img.shields.io/badge/Status-Project_Repository-success?style=for-the-badge)" alt="Project status"/> \</p>

## Overview

**TrustX** is a full-stack AI and cybersecurity investigation platform designed to identify suspicious online review activity through multiple analytical signals.

Instead of relying on a single detection model, TrustX combines text classification, semantic similarity, reviewer behaviour analysis, temporal burst intelligence, network analysis, and explainable risk assessment.

The platform helps investigators examine suspicious review patterns and understand the evidence behind a risk assessment.

## Problem Statement

Online platforms can be affected by manipulated reviews, coordinated reviewer activity, duplicate content, and unusual rating patterns. These activities can influence consumer decisions and reduce trust in online feedback.

TrustX aims to provide a multi-signal investigation system that can analyse review patterns and present understandable evidence for further examination.

## Key Features

### 1. Multi-Signal Review Detection

- TF-IDF based text classification with Logistic Regression.
- Semantic similarity using Sentence Transformers.
- Exact duplicate detection using normalized review text and SHA-256.
- Reviewer behaviour analysis.
- Rating and sentiment consistency checks.

### 2. Review Network Intelligence

- Reviewer–Review–Product relationship graph.
- Similarity and co-review relationship analysis.
- Suspicious community detection using NetworkX.

### 3. Review Burst Intelligence

- Time-window based review activity analysis.
- Unusual review volume detection.
- Rating distribution and concentration analysis.

### 4. Explainable Trust Engine

- Composite risk index from multiple signals.
- Individual signal contribution analysis.
- Three assessment categories:
  - Suspicious
  - Likely Genuine
  - Inconclusive

### 5. AI Fraud Investigator

- Generates investigation summaries from verified analysis evidence.
- Supports Gemini/OpenAI integrations through configuration.
- Includes a deterministic evidence-based text generation fallback.

### 6. Security Features

- Argon2id password hashing.
- JWT authentication.
- Role-based access control.
- API rate limiting.
- Input validation and upload validation.
- Audit logging and security-focused request handling.

## Technology Stack

| Layer               | Technologies                              |
| ------------------- | ----------------------------------------- |
| Frontend            | React, TypeScript, Tailwind CSS           |
| Backend             | Python, FastAPI                           |
| Database            | PostgreSQL, SQLAlchemy                    |
| Database Migrations | Alembic                                   |
| Machine Learning    | Scikit-learn, TF-IDF, Logistic Regression |
| Semantic Analysis   | Sentence Transformers, MiniLM             |
| Behaviour Analysis  | XGBoost                                   |
| Network Analysis    | NetworkX                                  |
| Authentication      | JWT, Argon2id                             |
| Testing             | Pytest                                    |

## System Architecture

```text
             USER
               |
               v
       REACT FRONTEND
               |
               v
        FASTAPI BACKEND
               |
       ANALYSIS PIPELINE
               |
   +-----------+------------+
   |           |            |
   v           v            v
 Text       Behaviour    Similarity
 Analysis   Analysis     Analysis
   |           |            |
   +-----------+------------+
               |
       +-------+--------+
       |                |
       v                v
  Network &          Burst
  Community        Intelligence
  Analysis             |
       +--------+-------+
                |
                v
        EXPLAINABLE TRUST
             ENGINE
                |
                v
       INVESTIGATION REPORT
                |
                v
        REACT DASHBOARD
```

## Project Structure

```text
TrustX/
│
├── backend/
│   ├── alembic/
│   ├── app/
│   │   ├── ml/
│   │   ├── routers/
│   │   ├── services/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   └── security.py
│   ├── scripts/
│   ├── tests/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   └── api/
│   ├── package.json
│   └── vite.config.ts
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API_AND_DATASET_GUIDE.md
│   ├── EVALUATION_AND_LIMITATIONS.md
│   └── INSTALLATION_AND_DEPLOYMENT.md
│
├── .env.example
├── .gitignore
├── README.md
└── start_trustx.ps1
```

## Documentation

Detailed project documentation is available below:

| Document                                                         | Description                         |
| ---------------------------------------------------------------- | ----------------------------------- |
| [Architecture](docs/ARCHITECTURE.md)                             | System design and components        |
| [Database Schema](docs/DATABASE_SCHEMA.md)                       | Database structure                  |
| [API & Dataset Guide](docs/API_AND_DATASET_GUIDE.md)             | API and dataset information         |
| [Evaluation & Limitations](docs/EVALUATION_AND_LIMITATIONS.md)   | Evaluation approach and limitations |
| [Installation & Deployment](docs/INSTALLATION_AND_DEPLOYMENT.md) | Setup and deployment guide          |

## Installation and Setup

For complete prerequisites, environment configuration, database setup, and startup instructions, refer to:

[**Installation and Deployment Guide**](docs/INSTALLATION_AND_DEPLOYMENT.md)

The repository includes a Windows startup helper named `start_trustx.ps1`.

Do not commit real `.env` files, API keys, passwords, or private datasets.

## Screenshots and Demo

Application screenshots and demonstration material can be added here.

Suggested screenshots:

- Landing Page
- Main Dashboard
- Review Analysis
- Reviewer Intelligence
- Fraud Network
- Investigation Centre
- Trust Analytics

> Add genuine screenshots from the running TrustX application. Do not use placeholder images as actual project results.

## Testing and Evaluation

TrustX includes backend tests covering machine-learning engines, API behaviour, and security-related functionality.

Evaluation documentation discusses the methodology, limitations, and testing considerations.

No unverified accuracy or performance figures are claimed in this README.

## Important Limitations

- A suspicious review signal does not independently prove fraud.
- Automated risk assessments should be interpreted with supporting evidence.
- Model performance depends on dataset quality, labels, and evaluation methodology.
- Demo or synthetic data should not be interpreted as verified real-world fraud findings.

## Future Scope

- Expand evaluation using additional verified datasets.
- Improve model validation and monitoring.
- Extend investigation and reporting capabilities.
- Explore additional explainability methods.
- Improve deployment and scalability.

## Team

**Project: TrustX**

- Team Member 1: [Piyush Baloria(2025a1r129)]
- Team Member 2: [Mohammad Umar(2025a1r137)]

## License

A license has not yet been specified. All rights and usage permissions should be clarified before external redistribution.

---

\<p align="center">   \*\*TrustX — Building More Trustworthy Online Reviews\*\* \</p>
