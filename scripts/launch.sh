#!/usr/bin/env bash
# One click for Sprechly on macOS or Linux: install what is missing, then start (or restart)
# the server and open the browser.
#   Double-click Sprechly.command (macOS), or: bash scripts/launch.sh [--no-browser]
#
# 1. No working .venv, no uv or no .env yet: runs scripts/setup.sh (the full install, with
#    its questions on the first run).
# 2. Otherwise brings the packages up to date with backend/requirements.txt (uv only installs
#    what is missing, in well under a second when nothing is), and runs the self-check when
#    the requirements changed since the last successful check.
# 3. Starts Sprechly with scripts/start-mira.sh, which stops a running Sprechly on the same
#    port first, so clicking again restarts it. The browser opens once the server answers.
#
# macOS/Linux twin of scripts/launch.ps1 (Windows).

set -euo pipefail
export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-300}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

OPEN_BROWSER=1
for arg in "$@"; do
  case "$arg" in
    --no-browser) OPEN_BROWSER=0 ;;
    *) echo "Unknown option: $arg (use --no-browser)" >&2; exit 2 ;;
  esac
done

VENV_PYTHON=".venv/bin/python"
STAMP=".venv/.sprechly-requirements.sha256"
MIRA_PORT="${MIRA_PORT:-8000}"
URL="http://127.0.0.1:${MIRA_PORT}"

[[ -x "$HOME/.local/bin/uv" ]] && export PATH="$HOME/.local/bin:$PATH"

venv_works() {
  [[ -x "$VENV_PYTHON" ]] &&
    "$VENV_PYTHON" -c "import sys; exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 13) else 1)" 2>/dev/null
}

requirements_hash() {
  "$VENV_PYTHON" -c "import hashlib; print(hashlib.sha256(open('backend/requirements.txt', 'rb').read()).hexdigest())"
}

echo "=== Sprechly ==="
if ! venv_works || ! command -v uv >/dev/null 2>&1 || [[ ! -f .env ]]; then
  echo "First start (or something is missing): running the full setup..."
  SPRECHLY_LAUNCHING=1 bash scripts/setup.sh
else
  echo "Checking the packages..."
  if ! uv pip install --quiet --python "$VENV_PYTHON" -r backend/requirements.txt; then
    echo "[!] The packages could not be updated (offline?). Starting with the installed ones." >&2
  fi
  if [[ "$(cat "$STAMP" 2>/dev/null || true)" != "$(requirements_hash)" ]]; then
    echo "The requirements changed: running the self-check..."
    (cd backend && LOGURU_LEVEL=WARNING ../"$VENV_PYTHON" -m app.install_check) || {
      echo "[!] The self-check failed. Run: bash scripts/setup.sh" >&2
      exit 1
    }
    requirements_hash > "$STAMP"
  fi
fi

if [[ "$OPEN_BROWSER" == 1 ]]; then
  # In the background, so it can wait for the server that start-mira.sh runs in this window.
  (
    for _ in $(seq 1 90); do
      if curl -fs --noproxy '*' -o /dev/null --max-time 2 "$URL/health"; then
        if command -v open >/dev/null 2>&1; then open "$URL"; else xdg-open "$URL" >/dev/null 2>&1 || true; fi
        exit 0
      fi
      sleep 1
    done
  ) &
fi

echo "Sprechly runs at $URL (stop it with Ctrl+C or by closing this window; click again to restart)."
exec bash scripts/start-mira.sh
