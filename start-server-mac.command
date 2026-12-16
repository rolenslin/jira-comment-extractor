#!/bin/bash
# ==========================================================
#  Jira Spreadsheet Integrator - one-click start (macOS/Linux)
#  Double-click this file. It serves this folder on
#  http://localhost:8000 and opens the tool in your browser.
#  Google sign-in only works from http://, not file://.
#  Keep this window open while you use the tool.
#
#  First time on macOS: if double-clicking does nothing, run
#    chmod +x start-server-mac.command
#  once in Terminal, then double-click again.
# ==========================================================
cd "$(dirname "$0")" || exit 1

# ---- If your company requires a proxy, uncomment and set the address ----
# export HTTPS_PROXY=http://proxy.company.com:8080

PORT=8000
PAGE=index.html
BRIDGE=jira-bridge.py

for required in "$PAGE" "$BRIDGE"; do
  if [ ! -f "$required" ]; then
    echo "Could not find $required in this folder:"
    echo "  $PWD"
    echo "Put all three files (HTML, jira-bridge.py, this script) in the same folder."
    read -r -p "Press Enter to close..."
    exit 1
  fi
done

PY=""
command -v python3 >/dev/null 2>&1 && PY=python3
[ -z "$PY" ] && command -v python >/dev/null 2>&1 && PY=python

if [ -z "$PY" ]; then
  echo "Python was not found, so the local server cannot start."
  echo "Install it from https://www.python.org/downloads/ and run this again."
  read -r -p "Press Enter to close..."
  exit 1
fi

echo "Starting the local bridge (serves the page and forwards Jira calls)."
echo "Close this window when you are finished."
exec "$PY" "$BRIDGE"
