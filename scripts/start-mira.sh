#!/usr/bin/env bash
# Start or restart Sprechly (Mira):
#   bash scripts/start-mira.sh
#   MIRA_PORT=8765 bash scripts/start-mira.sh
#
# If Mira is already running on the target port, this gracefully stops
# the existing instance first and starts fresh. If not running, it starts fresh.
set -euo pipefail

MIRA_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$MIRA_ROOT"

if [[ ! -x .venv/bin/python ]]; then
  echo 'Create .venv and install backend/requirements.txt first.' >&2
  exit 1
fi

MIRA_HOST="${MIRA_HOST:-127.0.0.1}"
MIRA_PORT="${MIRA_PORT:-8000}"
export LOGURU_LEVEL="${LOGURU_LEVEL:-INFO}"

PID_DIR="$MIRA_ROOT/.logs"
PID_FILE="$PID_DIR/mira-${MIRA_PORT}.pid"

stop_existing_instance() {
  local target_port="$1"
  local candidate_pids=""

  # 1. Check PID from pidfile if present
  if [[ -f "$PID_FILE" ]]; then
    local file_pid
    file_pid="$(cat "$PID_FILE" 2>/dev/null || true)"
    if [[ -n "$file_pid" && "$file_pid" =~ ^[0-9]+$ ]]; then
      candidate_pids="$file_pid"
    fi
  fi

  # 2. Check listener on target TCP port
  local port_pids=""
  if command -v lsof >/dev/null 2>&1; then
    port_pids="$(lsof -nP -iTCP:"${target_port}" -sTCP:LISTEN -t 2>/dev/null | tr '\n' ' ' || true)"
    if [[ -n "$port_pids" ]]; then
      candidate_pids="${candidate_pids:+$candidate_pids }$port_pids"
    fi
  fi

  # 3. Check pgrep for app.main:app on this port
  if command -v pgrep >/dev/null 2>&1; then
    local pgrep_matches
    pgrep_matches="$(pgrep -f "app\.main:app.*--port[= ]*${target_port}" 2>/dev/null | tr '\n' ' ' || true)"
    if [[ -n "$pgrep_matches" ]]; then
      candidate_pids="${candidate_pids:+$candidate_pids }$pgrep_matches"
    fi
  fi

  # Deduplicate PIDs and exclude current process
  local unique_pids=""
  for p in $candidate_pids; do
    if [[ -z "$p" || "$p" == "$$" ]]; then
      continue
    fi
    if [[ " $unique_pids " != *" $p "* ]]; then
      unique_pids="${unique_pids:+$unique_pids }$p"
    fi
  done

  if [[ -z "$unique_pids" ]]; then
    rm -f "$PID_FILE"
    return 0
  fi

  local stopped_any=0
  for pid in $unique_pids; do
    if ! kill -0 "$pid" 2>/dev/null; then
      continue
    fi

    local cmd
    cmd="$(ps -ww -p "$pid" -o command= 2>/dev/null || true)"

    # Safety check: ensure it is a Mira / uvicorn / python process
    if [[ "$cmd" != *"app.main:app"* && "$cmd" != *"uvicorn"* ]]; then
      if [[ " $port_pids " == *" $pid "* ]]; then
        echo "Port ${target_port} is already in use by PID ${pid} (${cmd})." >&2
        echo "It does not appear to be a Mira process. Please terminate it manually or choose another port." >&2
        echo "Example: MIRA_PORT=8765 bash scripts/start-mira.sh" >&2
        exit 1
      fi
      continue
    fi

    echo "Stopping existing Mira server on port ${target_port} (PID ${pid})..."
    kill -TERM "$pid" 2>/dev/null || true
    stopped_any=1

    # Wait gracefully for up to 5 seconds
    local waited=0
    while kill -0 "$pid" 2>/dev/null && [[ $waited -lt 20 ]]; do
      sleep 0.25
      waited=$((waited + 1))
    done

    # Force kill if still alive after timeout
    if kill -0 "$pid" 2>/dev/null; then
      echo "Process ${pid} did not exit cleanly within 5s; sending SIGKILL..." >&2
      kill -KILL "$pid" 2>/dev/null || true
      sleep 0.5
    fi
  done

  # Wait for port to be released
  if command -v lsof >/dev/null 2>&1; then
    local port_waited=0
    while lsof -nP -iTCP:"${target_port}" -sTCP:LISTEN -t >/dev/null 2>&1 && [[ $port_waited -lt 20 ]]; do
      sleep 0.25
      port_waited=$((port_waited + 1))
    done

    if lsof -nP -iTCP:"${target_port}" -sTCP:LISTEN -t >/dev/null 2>&1; then
      echo "Error: Port ${target_port} is still in use after stopping process." >&2
      exit 1
    fi
  fi

  rm -f "$PID_FILE"
  if [[ $stopped_any -eq 1 ]]; then
    echo "Existing Mira server stopped."
  fi
}

stop_existing_instance "$MIRA_PORT"

mkdir -p "$PID_DIR"
echo $$ > "$PID_FILE"

echo "Starting fresh Mira server on http://${MIRA_HOST}:${MIRA_PORT}..."
exec .venv/bin/python -m uvicorn --app-dir backend app.main:app \
  --host "${MIRA_HOST}" --port "${MIRA_PORT}" "$@"
