# Installation, Testing & Deployment Guide

## 1. Prerequisites
- Python 3.12+
- Node.js 20+ LTS & npm
- PostgreSQL 16 (or local portable cluster initialized in `.pgdata/`)

## 2. Environment Setup

1. Copy `.env.example` to `.env` and configure secrets:
   - `DATABASE_URL`
   - `JWT_SECRET_KEY` (use a strong random 64-char secret in production)
   - `ALLOWED_ORIGINS`
   - Optional: `LLM_PROVIDER=gemini` or `openai` and `LLM_API_KEY=...`

2. **Backend Setup**:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\pip.exe install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
   .\.venv\Scripts\pip.exe install -r requirements.txt
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe scripts\train_models.py --source benchmark
   ```

3. **Frontend Setup**:
   ```powershell
   cd frontend
   npm install
   npm run build
   ```

## 3. Running Locally (Windows PowerShell)

Use the helper script `.\start_trustx.ps1` from the project root, or launch each service in separate terminals:
- **PostgreSQL 16**: `.\.runtime\pgsql\bin\postgres.exe -D .\.pgdata -p 5432 -h 127.0.0.1`
- **Backend API**: `cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000`
- **Frontend**: `cd frontend; npm run dev -- --host 127.0.0.1 --port 5173`

Swagger / OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

## 4. Testing Instructions

- **Backend (Unit, ML, Security, API, PostgreSQL integration)**:
  ```powershell
  cd backend
  .\.venv\Scripts\pytest.exe -v
  ```
- **Frontend (Vitest + TypeScript + Production Build)**:
  ```powershell
  cd frontend
  npm run test
  npm run build
  ```

## 5. Production Deployment Checklist
- Set `APP_ENV=production`, `DEBUG=false`, and `ENABLE_DEMO_MODE=false` if deploying for real data.
- Place FastAPI behind a TLS reverse proxy (Nginx / Caddy) with HTTPS enforced.
- Restrict `ALLOWED_ORIGINS` strictly to the production frontend domain.
- Rotate `JWT_SECRET_KEY` and PostgreSQL credentials via a secrets manager.
