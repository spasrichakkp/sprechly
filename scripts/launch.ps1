# One click for Sprechly on native Windows: install what is missing, then start (or restart)
# the server and open the browser.
#   Double-click Sprechly.cmd, or run: scripts\launch.cmd [-NoBrowser]
#
# 1. No working .venv, no uv or no .env yet: runs scripts\setup.ps1 (the full install, with
#    its questions on the first run).
# 2. Otherwise brings the packages up to date with backend\requirements.txt (uv only installs
#    what is missing, in well under a second when nothing is), and runs the self-check when
#    the requirements changed since the last successful check.
# 3. Starts Sprechly with scripts\start-mira.ps1, which stops a running Sprechly on the same
#    port first, so clicking again restarts it. The browser opens once the server answers.
#
# Windows twin of scripts/launch.sh. Keep this file ASCII: Windows PowerShell 5.1 reads
# scripts without a BOM as ANSI. Keep it PowerShell 5.1-compatible (no ?? / ?: / &&).

param([switch]$NoBrowser)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$Stamp = Join-Path $Root '.venv\.sprechly-requirements.sha256'
$Port = if ($env:MIRA_PORT) { $env:MIRA_PORT } else { '8000' }
$Url = "http://127.0.0.1:$Port"
$env:PYTHONUTF8 = '1'
if (-not $env:UV_HTTP_TIMEOUT) { $env:UV_HTTP_TIMEOUT = '300' }

function Wait-ForClose([int]$Code) {
  # A double-clicked window closes at once; keep it open so the error can be read.
  if (-not [Console]::IsInputRedirected) {
    Write-Host ''
    Read-Host 'Press Enter to close this window' | Out-Null
  }
  exit $Code
}

function Find-Uv {
  $onPath = Get-Command uv -ErrorAction SilentlyContinue
  if ($onPath) { return $onPath.Source }
  foreach ($dir in @($env:UV_INSTALL_DIR, (Join-Path $env:USERPROFILE '.local\bin'), (Join-Path $env:USERPROFILE '.cargo\bin'))) {
    if ($dir -and (Test-Path (Join-Path $dir 'uv.exe'))) { return (Join-Path $dir 'uv.exe') }
  }
  return $null
}

function Test-Venv {
  if (-not (Test-Path $VenvPython)) { return $false }
  $ErrorActionPreference = 'Continue'
  & $VenvPython -c 'import sys; exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 13) else 1)' 2>$null
  return ($LASTEXITCODE -eq 0)
}

function Get-RequirementsHash {
  $code = "import hashlib; print(hashlib.sha256(open('backend/requirements.txt', 'rb').read()).hexdigest())"
  return "$(& $VenvPython -c $code)".Trim()
}

trap {
  Write-Host ''
  Write-Host "Sprechly could not start: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host 'Fix the problem above and click Sprechly.cmd again (or run scripts\setup.cmd).'
  Wait-ForClose 1
}

Write-Host '=== Sprechly ===' -ForegroundColor Cyan
$Uv = Find-Uv
if (-not (Test-Venv) -or -not $Uv -or -not (Test-Path (Join-Path $Root '.env'))) {
  Write-Host 'First start (or something is missing): running the full setup...'
  & (Join-Path $PSScriptRoot 'setup.ps1') -NoStart
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }  # setup has shown the error and kept the window open
} else {
  Write-Host 'Checking the packages...'
  $ErrorActionPreference = 'Continue'  # uv prints progress on stderr
  & $Uv pip install --quiet --python $VenvPython -r 'backend\requirements.txt'
  $installed = ($LASTEXITCODE -eq 0)
  $ErrorActionPreference = 'Stop'
  if (-not $installed) {
    Write-Host '[!] The packages could not be updated (offline?). Starting with the installed ones.' -ForegroundColor Yellow
  }
  $hash = Get-RequirementsHash
  $known = if (Test-Path $Stamp) { [System.IO.File]::ReadAllText($Stamp).Trim() } else { '' }
  if ($known -ne $hash) {
    Write-Host 'The requirements changed: running the self-check...'
    $logLevel = $env:LOGURU_LEVEL
    $env:LOGURU_LEVEL = 'WARNING'
    Push-Location (Join-Path $Root 'backend')
    $ErrorActionPreference = 'Continue'
    & $VenvPython -m app.install_check
    $checked = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = 'Stop'
    Pop-Location
    $env:LOGURU_LEVEL = $logLevel
    if (-not $checked) {
      Write-Host '[!] The self-check failed. Run scripts\setup.cmd' -ForegroundColor Red
      Wait-ForClose 1
    }
    [System.IO.File]::WriteAllText($Stamp, $hash)
  }
}

if (-not $NoBrowser) {
  # A separate job, since the server runs in this window.
  Start-Job -ArgumentList $Url -ScriptBlock {
    param($Url)
    for ($i = 0; $i -lt 90; $i++) {
      try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "$Url/health" | Out-Null; Start-Process $Url; return }
      catch { Start-Sleep -Seconds 1 }
    }
  } | Out-Null
}

Write-Host "Sprechly runs at $Url (stop it with Ctrl+C or by closing this window; click again to restart)."
& (Join-Path $PSScriptRoot 'start-mira.ps1')
$code = $LASTEXITCODE
# -1: ended by Stop-Process, i.e. restarted by another click; this window can close.
if ($code -ne 0 -and $code -ne -1) { Wait-ForClose $code }
exit $code
