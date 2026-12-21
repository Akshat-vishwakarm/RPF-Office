# Seed synthetic demonstration data idempotently
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location "$Root\backend"
python -m app.seed
Pop-Location
