#!/usr/bin/env bash
# macOS: double-click to install what is missing, start (or restart) Sprechly and open the browser.
# Runs scripts/launch.sh; Linux: bash scripts/launch.sh
exec bash "$(dirname "$0")/scripts/launch.sh" "$@"
