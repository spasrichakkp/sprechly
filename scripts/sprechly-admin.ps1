# Sprechly accounts and invites on native Windows: scripts\sprechly-admin.cmd --help
# Windows twin of scripts/sprechly-admin.sh. Keep this file ASCII (Windows PowerShell 5.1).
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'

if (-not (Test-Path $VenvPython)) {
  Write-Host 'Create .venv and install backend/requirements.txt first: scripts\setup.cmd' -ForegroundColor Red
  exit 1
}
if (-not $env:LOGURU_LEVEL) { $env:LOGURU_LEVEL = 'WARNING' }
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = Join-Path $Root 'backend'
& $VenvPython -m app.cli @args
exit $LASTEXITCODE
