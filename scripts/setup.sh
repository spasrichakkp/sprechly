#!/usr/bin/env bash
# One-step install of Sprechly on macOS or Linux:
#   bash scripts/setup.sh              (asks for the Deepgram key and the admin account)
#   bash scripts/setup.sh --no-prompt  (no questions: for scripted installs)
#
# Installs everything without sudo: uv (into ~/.local/bin) if it is missing, Python 3.12
# through uv when no Python 3.11-3.13 is installed, .venv with backend/requirements.txt,
# a self-check (packages, MP3 and PDF export), .env with a random SECRET_KEY, then asks for
# the Deepgram key, the first admin account and its OpenRouter key. Safe to run again.
# On Linux, soundfile needs the system's libsndfile (sudo apt install libsndfile1).
#
# macOS/Linux twin of scripts/setup.ps1 (Windows).

set -euo pipefail
export UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-300}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_VERSION="3.12"
INTERACTIVE=1
for arg in "$@"; do
  case "$arg" in
    --no-prompt) INTERACTIVE=0 ;;
    *) echo "Unknown option: $arg (use --no-prompt)" >&2; exit 2 ;;
  esac
done
[[ -t 0 ]] || INTERACTIVE=0

step() { echo ""; echo "=== $1 ==="; }

ask_yes() {  # ask_yes "Question" → 0 for yes; without a console always "no"
  [[ "$INTERACTIVE" == 1 ]] || return 1
  local answer
  read -rp "$1 [Y/n] " answer
  [[ -z "$answer" || "$answer" =~ ^[YyJj] ]]
}

env_value() {
  sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*//p" .env | tail -n 1 | tr -d "\"'" | tr -d '[:space:]'
}

set_env_value() {  # the value is never printed
  local name="$1" value="$2" tmp
  tmp="$(mktemp)"
  if grep -q "^[[:space:]]*$name[[:space:]]*=" .env; then
    NAME="$name" VALUE="$value" awk '$0 ~ "^[[:space:]]*" ENVIRON["NAME"] "[[:space:]]*=" { print ENVIRON["NAME"] "=" ENVIRON["VALUE"]; next } { print }' .env > "$tmp"
  else
    cat .env > "$tmp"
    printf '%s=%s\n' "$name" "$value" >> "$tmp"
  fi
  cat "$tmp" > .env
  rm -f "$tmp"
}

echo "=== Sprechly Setup ==="
echo "Project directory: $ROOT_DIR"

# 1. uv
step "1/6 uv (Python package manager)"
if ! command -v uv >/dev/null 2>&1 && [[ -x "$HOME/.local/bin/uv" ]]; then
  export PATH="$HOME/.local/bin:$PATH"
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv into ~/.local/bin (no sudo needed)..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi
command -v uv >/dev/null 2>&1 || { echo "Error: uv could not be installed. Check the internet connection." >&2; exit 1; }
echo "Found $(uv --version) at $(command -v uv)"

# 2. Python: an existing 3.11-3.13 is used, otherwise uv installs 3.12.
step "2/6 Python"
VENV_VERSION=""
if [[ -x .venv/bin/python ]]; then
  VENV_VERSION="$(.venv/bin/python -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null || true)"
fi
case "$VENV_VERSION" in
  3.11|3.12|3.13) echo "Existing virtual environment found in .venv (Python $VENV_VERSION)." ;;
  *)
    PYTHON_BIN=""
    for candidate in python3.13 python3.12 python3.11 python3; do
      if command -v "$candidate" >/dev/null 2>&1 &&
        "$candidate" -c "import sys; exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 13) else 1)" 2>/dev/null; then
        PYTHON_BIN="$(command -v "$candidate")"
        break
      fi
    done
    if [[ -z "$PYTHON_BIN" ]]; then
      echo "No Python 3.11-3.13 found; installing Python $PYTHON_VERSION with uv..."
      uv python install "$PYTHON_VERSION"
      PYTHON_BIN="$PYTHON_VERSION"
    fi
    echo "Using Python: $PYTHON_BIN"
    if [[ -e .venv ]]; then
      echo "Replacing .venv: it does not run here (copied from another computer, or broken)."
      rm -rf .venv
    fi
    uv venv --python "$PYTHON_BIN" .venv
    ;;
esac

# 3. Packages
step "3/6 Packages"
echo "Installing backend packages (the first time takes a few minutes)..."
uv pip install --python .venv/bin/python -r backend/requirements.txt

# 4. Self-check
step "4/6 Self-check"
(cd backend && LOGURU_LEVEL=WARNING ../.venv/bin/python -m app.install_check)
# The one-click launcher runs the self-check again only when backend/requirements.txt changes.
.venv/bin/python -c "import hashlib; print(hashlib.sha256(open('backend/requirements.txt', 'rb').read()).hexdigest())" \
  > .venv/.sprechly-requirements.sha256

# 5. .env and the Deepgram key
step "5/6 Settings (.env)"
if [[ ! -f .env ]]; then
  NEW_SECRET="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(48))')"
  sed "s/SECRET_KEY=CHANGE_ME_TO_A_RANDOM_32_PLUS_CHARACTER_STRING/SECRET_KEY=${NEW_SECRET}/" .env.example > .env
  echo "Created .env with a random SECRET_KEY."
else
  echo ".env already exists; it is kept."
fi
if [[ -n "$(env_value DEEPGRAM_API_KEY)" ]]; then
  echo "[OK] DEEPGRAM_API_KEY is set."
elif [[ "$INTERACTIVE" == 1 ]]; then
  echo "Speech recognition and voices need a Deepgram key (free starter credit: https://console.deepgram.com)."
  read -rsp "Paste your Deepgram key (hidden; Enter to skip): " DEEPGRAM_KEY; echo
  if [[ -n "${DEEPGRAM_KEY// /}" ]]; then
    set_env_value DEEPGRAM_API_KEY "${DEEPGRAM_KEY// /}"
    echo "[OK] DEEPGRAM_API_KEY saved in .env."
  else
    echo "[!] Skipped. Add DEEPGRAM_API_KEY=... to .env later."
  fi
  unset DEEPGRAM_KEY
else
  echo "[!] DEEPGRAM_API_KEY is not set yet. Add it to .env."
fi

# 6. First admin account and its OpenRouter key
step "6/6 Account"
ADMIN_NAME="$(bash scripts/sprechly-admin.sh users 2>/dev/null | awk '$3 == "admin" { print $2; exit }' || true)"
USERNAME=""
if [[ -n "$ADMIN_NAME" ]]; then
  echo "An admin account exists already ($ADMIN_NAME)."
elif ask_yes "Create the admin account now?"; then
  read -rp "Username (e.g. admin): " USERNAME
  USERNAME="${USERNAME:-admin}"
  if ! bash scripts/sprechly-admin.sh create-admin --username "$USERNAME"; then
    echo "[!] The account was not created. Later: bash scripts/sprechly-admin.sh create-admin --username admin"
    USERNAME=""
  fi
else
  echo "Create it later: bash scripts/sprechly-admin.sh create-admin --username admin"
fi
if [[ -n "$USERNAME" ]] && ask_yes "Save your OpenRouter key for this account now? (sk-or-..., input hidden)"; then
  bash scripts/sprechly-admin.sh set-openrouter-key --username "$USERNAME" ||
    echo "[!] Not saved. Add it after logging in: Einstellungen -> Dein Konto."
fi

echo ""
echo "=== Setup complete ==="
[[ "${SPRECHLY_LAUNCHING:-}" == 1 ]] && exit 0  # scripts/launch.sh starts Sprechly itself
echo "Start Sprechly:   double-click Sprechly.command (macOS; installs what is missing, starts or restarts, opens the browser)"
echo "                  or bash scripts/launch.sh, or bash scripts/start-mira.sh (then open http://127.0.0.1:8000)"
echo "Accounts:         bash scripts/sprechly-admin.sh --help"
echo "Frontend tests need Node.js 22+ (macOS: brew install node)."
echo "Run setup again any time to update the packages."
