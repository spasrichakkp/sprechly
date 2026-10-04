#!/usr/bin/env bash
set -euo pipefail
MIRA_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$MIRA_ROOT"
if [[ ! -x .venv/bin/python ]]; then
  echo 'Create .venv and install backend/requirements.txt first.' >&2
  exit 1
fi
export LOGURU_LEVEL="${LOGURU_LEVEL:-INFO}"
exec .venv/bin/python -m uvicorn --app-dir backend app.main:app \
  --host 127.0.0.1 --port "${MIRA_PORT:-8000}"
