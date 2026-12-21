# Run Alembic database migrations
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location "$Root\backend"
python -m alembic upgrade head
Pop-Location
