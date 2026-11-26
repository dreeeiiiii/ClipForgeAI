[CmdletBinding()]
param([switch]$Json)
$ErrorActionPreference = 'Stop'
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $ProjectRoot 'backend/venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $PythonExe)) { throw 'Run scripts/setup.ps1 first.' }
Push-Location (Join-Path $ProjectRoot 'backend')
try {
    if ($Json) { & $PythonExe -m app.doctor --json } else { & $PythonExe -m app.doctor }
    if ($LASTEXITCODE -ne 0) { throw 'Diagnostics failed; inspect the error above.' }
} finally { Pop-Location }
