[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $ProjectRoot 'backend/venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $PythonExe)) { throw 'Run scripts/setup.ps1 first.' }
Push-Location $ProjectRoot
try {
    & $PythonExe -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed.' }
    & $PythonExe -m ruff check .
    if ($LASTEXITCODE -ne 0) { throw 'Ruff lint failed.' }
    & $PythonExe -m ruff format --check .
    if ($LASTEXITCODE -ne 0) { throw 'Ruff formatting failed.' }
    & $PythonExe -m mypy backend/app backend/worker
    if ($LASTEXITCODE -ne 0) { throw 'mypy failed.' }
    & $PythonExe -m pytest
    if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
    & $PythonExe scripts/generate_types.py --check
    if ($LASTEXITCODE -ne 0) { throw 'Generated frontend types are stale.' }
    Push-Location frontend
    try {
        npm run lint
        if ($LASTEXITCODE -ne 0) { throw 'Frontend lint failed.' }
        npm run typecheck
        if ($LASTEXITCODE -ne 0) { throw 'Frontend types failed.' }
        npm test
        if ($LASTEXITCODE -ne 0) { throw 'Frontend tests failed.' }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
        npm run test:e2e
        if ($LASTEXITCODE -ne 0) { throw 'Browser E2E tests failed.' }
    } finally { Pop-Location }
    Write-Host 'All ClipForge quality gates passed.'
} finally { Pop-Location }
