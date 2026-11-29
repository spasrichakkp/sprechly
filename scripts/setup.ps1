# One-step install of Sprechly on native Windows 10/11 (Windows PowerShell 5.1 or PowerShell 7):
#   scripts\setup.cmd                 (double-click it in Explorer, or run it in PowerShell / cmd)
#   scripts\setup.cmd -WithNode       (also Node.js LTS, only needed for the frontend tests)
#   scripts\setup.cmd -NoPrompt       (no questions: for scripted installs)
#   -NoStart                          (used by scripts\launch.ps1: no start question, no pause)
#
# Installs everything, with no administrator rights and nothing installed beforehand:
#   1. uv (Astral's Python package manager) into %USERPROFILE%\.local\bin, if it is missing
#   2. Python 3.12, managed by uv (it does not touch another Python on this PC)
#   3. .venv with every package of backend\requirements.txt (Windows wheels only)
#   4. a self-check: every package imports, MP3 and PDF export work
#   5. .env with a random SECRET_KEY; asks for the Deepgram key
#   6. asks for the first admin account and its OpenRouter key, then offers to start Sprechly
# Running it again is safe: it updates the packages and skips what is already done.
#
# Windows twin of scripts/setup.sh. Keep this file ASCII: Windows PowerShell 5.1 reads
# scripts without a BOM as ANSI. Keep it PowerShell 5.1-compatible (no ?? / ?: / &&).

param(
  [string]$Python = '3.12',
  [switch]$WithNode,
  [switch]$NoPrompt,
  [switch]$NoStart
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
$EnvPath = Join-Path $Root '.env'
$UvHome = Join-Path $env:USERPROFILE '.local\bin'
$Interactive = (-not $NoPrompt) -and [Environment]::UserInteractive -and -not [Console]::IsInputRedirected
$env:PYTHONUTF8 = '1'
if (-not $env:UV_HTTP_TIMEOUT) { $env:UV_HTTP_TIMEOUT = '300' }

# PowerShell 5.1 still offers TLS 1.0 first; GitHub and astral.sh need TLS 1.2.
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

function Write-Step([string]$Text) { Write-Host ''; Write-Host "=== $Text ===" -ForegroundColor Cyan }

function Invoke-Checked([string]$Exe, [string[]]$Arguments) {
  # uv prints progress on stderr; with 'Stop' Windows PowerShell 5.1 can turn that into an error.
  $ErrorActionPreference = 'Continue'
  & $Exe @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw "Command failed (exit $LASTEXITCODE): $Exe $($Arguments -join ' ')"
  }
}

function Ask-YesNo([string]$Question, [bool]$Default) {
  if (-not $Interactive) { return $false }  # -NoPrompt or no console: never create, store or start anything
  $hint = if ($Default) { '[Y/n]' } else { '[y/N]' }
  $answer = (Read-Host "$Question $hint").Trim().ToLower()
  if (-not $answer) { return $Default }
  return $answer.StartsWith('y') -or $answer.StartsWith('j')
}

function Find-Uv {
  $onPath = Get-Command uv -ErrorAction SilentlyContinue
  if ($onPath) { return $onPath.Source }
  foreach ($dir in @($env:UV_INSTALL_DIR, $UvHome, (Join-Path $env:USERPROFILE '.cargo\bin'))) {
    if ($dir -and (Test-Path (Join-Path $dir 'uv.exe'))) { return (Join-Path $dir 'uv.exe') }
  }
  return $null
}

function Install-Uv {
  # The official installer (it also puts uv on the user's PATH for new terminals). If it
  # cannot run (proxy, blocked script), download the release zip from GitHub instead.
  $ErrorActionPreference = 'Continue'
  & powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = 'Tls12'; irm https://astral.sh/uv/install.ps1 | iex"
  $ErrorActionPreference = 'Stop'
  if (Find-Uv) { return }
  $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'aarch64' } else { 'x86_64' }
  $zip = Join-Path $env:TEMP "uv-$arch-pc-windows-msvc.zip"
  Invoke-WebRequest -UseBasicParsing -OutFile $zip "https://github.com/astral-sh/uv/releases/latest/download/uv-$arch-pc-windows-msvc.zip"
  New-Item -ItemType Directory -Force -Path $UvHome | Out-Null
  Expand-Archive -Force -Path $zip -DestinationPath $UvHome
  Remove-Item $zip -ErrorAction SilentlyContinue
  $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
  if (-not $userPath) { $userPath = '' }
  if (($userPath.Split(';') -notcontains $UvHome)) {
    [Environment]::SetEnvironmentVariable('Path', ($userPath.TrimEnd(';') + ";$UvHome").TrimStart(';'), 'User')
  }
}

function Get-VenvVersion {
  # "3.12" for a working Windows venv, '' otherwise (missing, broken or copied from macOS/Linux).
  if (-not (Test-Path $VenvPython)) { return '' }
  $ErrorActionPreference = 'Continue'
  $out = & $VenvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>$null
  if ($LASTEXITCODE -ne 0 -or -not $out) { return '' }
  return "$out".Trim()
}

function Get-EnvValue([string]$Name) {
  foreach ($line in [System.IO.File]::ReadAllLines($EnvPath)) {
    if ($line -match "^\s*$Name\s*=(.*)$") { return $Matches[1].Trim().Trim('"', "'") }
  }
  return ''
}

function Set-EnvValue([string]$Name, [string]$Value) {
  # Rewrites one line of .env (UTF-8 without BOM, LF); the value itself is never printed.
  $lines = [System.Collections.Generic.List[string]]([System.IO.File]::ReadAllLines($EnvPath))
  $index = -1
  for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match "^\s*$Name\s*=") { $index = $i; break } }
  if ($index -ge 0) { $lines[$index] = "$Name=$Value" } else { $lines.Add("$Name=$Value") }
  [System.IO.File]::WriteAllText($EnvPath, (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
}

function Read-Secret([string]$Prompt) {
  $secure = Read-Host $Prompt -AsSecureString
  $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
  try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr).Trim() }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Test-StartedFromExplorer {
  # Double-clicked setup.cmd (explorer -> cmd -> powershell) or "Run with PowerShell" (explorer -> powershell).
  try {
    $parent = Get-CimInstance Win32_Process -Filter "ProcessId = $((Get-CimInstance Win32_Process -Filter "ProcessId = $PID").ParentProcessId)"
    if ($parent.Name -eq 'cmd.exe') { $parent = Get-CimInstance Win32_Process -Filter "ProcessId = $($parent.ParentProcessId)" }
    return ($parent -and $parent.Name -eq 'explorer.exe')
  } catch { return $false }
}

function Exit-Setup([int]$Code) {
  # A window opened by a double-click closes at once; keep it open so the result can be read.
  if ($StartedFromExplorer -and -not [Console]::IsInputRedirected) {
    Write-Host ''
    Read-Host 'Press Enter to close this window' | Out-Null
  }
  exit $Code
}

function Invoke-Admin([string[]]$Arguments) {
  # Not captured: the CLI talks to the console itself (hidden password/key prompts, umlauts).
  $ErrorActionPreference = 'Continue'
  $env:LOGURU_LEVEL = 'WARNING'
  $env:PYTHONPATH = Join-Path $Root 'backend'
  & $VenvPython -m app.cli @Arguments
}

$StartedFromExplorer = Test-StartedFromExplorer
trap {
  Write-Host ''
  Write-Host "Setup stopped: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host 'Fix the problem above (often the internet connection) and run scripts\setup.cmd again.'
  Exit-Setup 1
}

Write-Host '=== Sprechly Setup (Windows) ==='
Write-Host "Project directory: $Root"
if (-not [Environment]::Is64BitOperatingSystem) {
  Write-Host 'Error: Sprechly needs 64-bit Windows 10 or 11.' -ForegroundColor Red
  Exit-Setup 1
}

# 1. uv
Write-Step '1/6 uv (Python package manager)'
$Uv = Find-Uv
if ($Uv) {
  Write-Host "Found uv: $Uv"
} else {
  Write-Host 'Installing uv (no administrator rights needed)...'
  Install-Uv
  $Uv = Find-Uv
  if (-not $Uv) {
    Write-Host 'Error: uv could not be installed. Check the internet connection (or proxy) and run this script again.' -ForegroundColor Red
    Exit-Setup 1
  }
  Write-Host "Installed uv: $Uv"
}
$uvDir = Split-Path -Parent $Uv
if (($env:Path.Split(';') -notcontains $uvDir)) { $env:Path = "$uvDir;$env:Path" }
Invoke-Checked $Uv @('--version')

# 2. Python. Every dependency ships wheels for x64 Windows, so ARM64 Windows runs x64 Python (emulated).
Write-Step "2/6 Python $Python"
$pyRequest = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { "cpython-$Python-windows-x86_64-none" } else { $Python }
$venvVersion = Get-VenvVersion
if ($venvVersion -and @('3.11', '3.12', '3.13') -contains $venvVersion) {
  Write-Host "Existing virtual environment found in .venv (Python $venvVersion)."
} else {
  Invoke-Checked $Uv @('python', 'install', $pyRequest)
}

# 3. Virtual environment and packages
Write-Step '3/6 Packages'
if (-not $venvVersion -or @('3.11', '3.12', '3.13') -notcontains $venvVersion) {
  if (Test-Path '.venv') {
    # A .venv without Scripts\python.exe was copied from macOS/Linux (or broke); it cannot run here.
    Write-Host 'Replacing .venv: it does not work on Windows (copied from another computer, or broken).'
    Remove-Item -Recurse -Force '.venv'
  }
  Write-Host 'Creating virtual environment in .venv...'
  Invoke-Checked $Uv @('venv', '--python', $pyRequest, '--python-preference', 'managed', '.venv')
}
Write-Host 'Installing backend packages (the first time takes a few minutes)...'
Invoke-Checked $Uv @('pip', 'install', '--python', $VenvPython, '-r', 'backend\requirements.txt')

# 4. Self-check
Write-Step '4/6 Self-check'
$env:LOGURU_LEVEL = 'WARNING'
Push-Location (Join-Path $Root 'backend')
try { Invoke-Checked $VenvPython @('-m', 'app.install_check') } finally { Pop-Location }
# The one-click launcher runs the self-check again only when backend\requirements.txt changes.
$requirementsHash = "$(& $VenvPython -c "import hashlib; print(hashlib.sha256(open('backend/requirements.txt', 'rb').read()).hexdigest())")".Trim()
[System.IO.File]::WriteAllText((Join-Path $Root '.venv\.sprechly-requirements.sha256'), $requirementsHash)

# 5. .env (UTF-8 without BOM) and the Deepgram key
Write-Step '5/6 Settings (.env)'
if (-not (Test-Path $EnvPath)) {
  $secret = (& $VenvPython -c 'import secrets; print(secrets.token_urlsafe(48))').Trim()
  $text = [System.IO.File]::ReadAllText((Join-Path $Root '.env.example'))
  $text = $text.Replace('SECRET_KEY=CHANGE_ME_TO_A_RANDOM_32_PLUS_CHARACTER_STRING', "SECRET_KEY=$secret")
  [System.IO.File]::WriteAllText($EnvPath, $text, (New-Object System.Text.UTF8Encoding($false)))
  Write-Host 'Created .env with a random SECRET_KEY.'
} else {
  Write-Host '.env already exists; it is kept.'
}
if (Get-EnvValue 'DEEPGRAM_API_KEY') {
  Write-Host '[OK] DEEPGRAM_API_KEY is set.'
} elseif ($Interactive) {
  Write-Host 'Speech recognition and voices need a Deepgram key (free starter credit: https://console.deepgram.com).'
  $key = Read-Secret 'Paste your Deepgram key (hidden; Enter to skip)'
  if ($key) { Set-EnvValue 'DEEPGRAM_API_KEY' $key; Write-Host '[OK] DEEPGRAM_API_KEY saved in .env.' }
  else { Write-Host '[!] Skipped. Add DEEPGRAM_API_KEY=... to .env later (notepad .env).' }
} else {
  Write-Host '[!] DEEPGRAM_API_KEY is not set yet. Add it to .env (notepad .env).'
}

# 6. First admin account and its OpenRouter key
Write-Step '6/6 Account'
$ErrorActionPreference = 'Continue'
$env:LOGURU_LEVEL = 'WARNING'
$env:PYTHONPATH = Join-Path $Root 'backend'
$accounts = @(& $VenvPython -m app.cli users 2>$null)
$ErrorActionPreference = 'Stop'
$admins = @($accounts | Where-Object { $_ -match '^\s*\d+\s+\S+\s+admin\s' })
$username = ''
if ($admins.Count -gt 0) {
  Write-Host "An admin account exists already ($((($admins[0] -split '\s+') | Where-Object { $_ })[1]))."
} elseif ($Interactive -and (Ask-YesNo 'Create the admin account now?' $true)) {
  $username = (Read-Host 'Username (e.g. admin)').Trim()
  if (-not $username) { $username = 'admin' }
  Invoke-Admin @('create-admin', '--username', $username)
  if ($LASTEXITCODE -ne 0) {
    Write-Host '[!] The account was not created. Later: scripts\sprechly-admin.cmd create-admin --username admin' -ForegroundColor Yellow
    $username = ''
  }
} else {
  Write-Host 'Create it later: scripts\sprechly-admin.cmd create-admin --username admin'
}
if ($username -and (Ask-YesNo 'Save your OpenRouter key for this account now? (sk-or-..., input hidden)' $true)) {
  Invoke-Admin @('set-openrouter-key', '--username', $username)
  if ($LASTEXITCODE -ne 0) {
    Write-Host '[!] Not saved. Add it after logging in: Einstellungen -> Dein Konto.' -ForegroundColor Yellow
  }
}

# Optional: Node.js, only for the frontend tests (node --test "tests/*.test.mjs").
if ($WithNode) {
  Write-Step 'Node.js (frontend tests)'
  if (Get-Command node -ErrorAction SilentlyContinue) {
    Write-Host "Found Node.js $(& node --version)."
  } elseif (Get-Command winget -ErrorAction SilentlyContinue) {
    Invoke-Checked 'winget' @('install', '--id', 'OpenJS.NodeJS.LTS', '-e', '--accept-source-agreements', '--accept-package-agreements')
    Write-Host 'Node.js installed; open a new terminal so "node" is on the PATH.'
  } else {
    Write-Host '[!] winget is missing. Install Node.js LTS from https://nodejs.org (only needed for the tests).'
  }
}

Write-Host ''
Write-Host '=== Setup complete ===' -ForegroundColor Green
if ($NoStart) { exit 0 }  # scripts\launch.ps1 starts Sprechly itself
Write-Host 'Start Sprechly:   double-click Sprechly.cmd (installs what is missing, starts or restarts, opens the browser)'
Write-Host '                  or scripts\start-mira.cmd   (then open http://127.0.0.1:8000)'
Write-Host 'Accounts:         scripts\sprechly-admin.cmd --help'
Write-Host 'Run setup again any time to update the packages.'
if (Ask-YesNo 'Start Sprechly now? (stop it with Ctrl+C)' $true) {
  # Opens the browser once the server answers (a separate job, since the server runs here).
  $port = if ($env:MIRA_PORT) { $env:MIRA_PORT } else { '8000' }
  $url = "http://127.0.0.1:$port"
  Start-Job -ArgumentList $url -ScriptBlock {
    param($Url)
    for ($i = 0; $i -lt 90; $i++) {
      try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "$Url/health" | Out-Null; Start-Process $Url; return }
      catch { Start-Sleep -Seconds 1 }
    }
  } | Out-Null
  & (Join-Path $PSScriptRoot 'start-mira.ps1')
  Exit-Setup $LASTEXITCODE
}
Exit-Setup 0
