#!/usr/bin/env bash
# Sprechly accounts and invites: bash scripts/sprechly-admin.sh --help
set -euo pipefail
MIRA_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$MIRA_ROOT"
if [[ ! -x .venv/bin/python ]]; then
  echo 'Create .venv and install backend/requirements.txt first.' >&2
  exit 1
fi
export LOGURU_LEVEL="${LOGURU_LEVEL:-WARNING}"
PYTHONPATH=backend exec .venv/bin/python -m app.cli "$@"
