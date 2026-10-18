# Start or restart Sprechly (Mira) on native Windows:
#   scripts\start-mira.cmd
#   (PowerShell) $env:MIRA_PORT = '8765'; scripts\start-mira.cmd
#   (cmd)        set MIRA_PORT=8765 && scripts\start-mira.cmd
#
# Windows twin of scripts/start-mira.sh. If Mira already listens on the target port, that
# server is stopped first (Windows has no SIGTERM, so it is ended at once; SQLite keeps
# every committed write). A port held by anything else is left alone.
# Keep this file ASCII: Windows PowerShell 5.1 reads scripts without a BOM as ANSI.

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$Extra = @($args)

if (-not (Test-Path $VenvPython)) {
  Write-Host 'Create .venv and install backend/requirements.txt first: scripts\setup.cmd' -ForegroundColor Red
  exit 1
}

$MiraHost = if ($env:MIRA_HOST) { $env:MIRA_HOST } else { '127.0.0.1' }
$MiraPort = if ($env:MIRA_PORT) { [int]$env:MIRA_PORT } else { 8000 }
if (-not $env:LOGURU_LEVEL) { $env:LOGURU_LEVEL = 'INFO' }
# UTF-8 for console and log output (umlauts, emoji), as on macOS and Linux.
$env:PYTHONUTF8 = '1'

function Get-ListenerPids([int]$Port) {
  $found = @()
  try {
    $found = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop |
      Select-Object -ExpandProperty OwningProcess)
  } catch {
    # No listener (the cmdlet throws) or no NetTCPIP module: ask netstat. Its state column
    # is translated on non-English Windows, so a listener is "foreign address *:0".
    $pattern = "^\s*TCP\s+\S+:$Port\s+(0\.0\.0\.0:0|\[::\]:0)\s+\S+\s+(\d+)\s*$"
    $found = @(netstat -ano 2>$null | Select-String -Pattern $pattern |
      ForEach-Object { [int]$_.Matches[0].Groups[2].Value })
  }
  return @($found | Where-Object { $_ -gt 0 } | Select-Object -Unique)
}

function Stop-ExistingInstance([int]$Port) {
  $stoppedAny = $false
  foreach ($procId in (Get-ListenerPids $Port)) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $procId" -ErrorAction SilentlyContinue
    $command = if ($process -and $process.CommandLine) { $process.CommandLine } else { '' }
    if ($command -notlike '*app.main:app*' -and $command -notlike '*uvicorn*') {
      Write-Host "Port $Port is already in use by PID $procId ($command)." -ForegroundColor Red
      Write-Host 'It does not appear to be a Mira process. Please end it manually or choose another port.'
      Write-Host "Example (PowerShell): `$env:MIRA_PORT = '8765'; scripts\start-mira.cmd"
      exit 1
    }
    Write-Host "Stopping existing Mira server on port $Port (PID $procId)..."
    Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
    $stoppedAny = $true
  }
  if (-not $stoppedAny) { return }

  # Wait up to 5 s for the port to be released.
  for ($i = 0; $i -lt 20 -and (Get-ListenerPids $Port).Count -gt 0; $i++) {
    Start-Sleep -Milliseconds 250
  }
  if ((Get-ListenerPids $Port).Count -gt 0) {
    Write-Host "Error: Port $Port is still in use after stopping the process." -ForegroundColor Red
    exit 1
  }
  Write-Host 'Existing Mira server stopped.'
}

Stop-ExistingInstance $MiraPort

Write-Host "Starting fresh Mira server on http://${MiraHost}:${MiraPort}..."
& $VenvPython -m uvicorn --app-dir backend app.main:app --host $MiraHost --port $MiraPort @Extra
exit $LASTEXITCODE
