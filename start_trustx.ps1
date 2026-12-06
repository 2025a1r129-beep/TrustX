# TRUSTX AI Local Startup Helper (Windows PowerShell)
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PgBin = Join-Path $Root ".runtime\pgsql\bin"
$PgData = Join-Path $Root ".pgdata"
$NodeBin = Join-Path $Root ".runtime\node"
$BackendVenv = Join-Path $Root "backend\.venv\Scripts"

Write-Host "Starting PostgreSQL 16.8 on 127.0.0.1:5432..."
Start-Process -FilePath "$PgBin\postgres.exe" -ArgumentList "-D `"$PgData`" -p 5432 -h 127.0.0.1" -WindowStyle Hidden
Start-Sleep -Seconds 2

Write-Host "Starting TRUSTX AI FastAPI Backend on http://127.0.0.1:8000..."
Start-Process -FilePath "$BackendVenv\uvicorn.exe" -ArgumentList "app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory (Join-Path $Root "backend")

Write-Host "Starting TRUSTX AI React Frontend on http://127.0.0.1:5173..."
$env:PATH = "$NodeBin;$env:PATH"
Start-Process -FilePath "$NodeBin\npm.cmd" -ArgumentList "run dev -- --host 127.0.0.1 --port 5173" -WorkingDirectory (Join-Path $Root "frontend")

Write-Host "TRUSTX AI is launching -> Frontend: http://127.0.0.1:5173 | API Docs: http://127.0.0.1:8000/docs"
