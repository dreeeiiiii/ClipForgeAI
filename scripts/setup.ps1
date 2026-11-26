[CmdletBinding()]
param([switch]$SkipInstall)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $ProjectRoot 'backend/venv/Scripts/python.exe'
Push-Location $ProjectRoot
try {
    python -c "import sys; assert sys.version_info[:2] == (3, 11), 'Python 3.11 is required'"
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 before setup.' }
    if (-not (Test-Path -LiteralPath $PythonExe)) {
        python -m venv backend/venv
        if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
    }
    if (-not $SkipInstall) {
        & $PythonExe -m pip install -r backend/requirements-dev.txt
        if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
    }
    & $PythonExe -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency check failed.' }
    Push-Location frontend
    try {
        if (-not $SkipInstall) {
            npm ci --ignore-scripts --no-fund --no-audit
            if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
        }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    } finally { Pop-Location }
    if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
    Push-Location backend
    try {
        & $PythonExe -m app.bootstrap
        if ($LASTEXITCODE -ne 0) { throw 'Database initialization failed. Stop any active worker before setup.' }
    } finally { Pop-Location }
    & (Join-Path $PSScriptRoot 'doctor.ps1')
    Write-Host 'Setup complete. Run .\scripts\start.ps1. No AI models were downloaded.'
} finally { Pop-Location }
