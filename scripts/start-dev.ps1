# Start PostgreSQL (if portable local instance exists), Backend API, and Frontend Dev Server
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$PgBin = "C:\Users\Akshat\.local\tools\pgsql\bin"
$PgData = "C:\Users\Akshat\.local\pgdata"

if (Test-Path "$PgBin\pg_ctl.exe") {
    & "$PgBin\pg_isready.exe" -h 127.0.0.1 -p 5432 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Starting local PostgreSQL 17.4..."
        & "$PgBin\pg_ctl.exe" -D $PgData -l "C:\Users\Akshat\.local\pg.log" -o "-p 5432" start
    }
}

Write-Host "Running Alembic migrations..."
Push-Location "$Root\backend"
python -m alembic upgrade head
Pop-Location

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..."
Start-Process -FilePath "python" -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory "$Root\backend"

Write-Host "Starting Vite React frontend on http://127.0.0.1:5173 ..."
Start-Process -FilePath "npm" -ArgumentList "run", "dev" -WorkingDirectory "$Root\frontend"
