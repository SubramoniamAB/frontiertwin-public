#!/usr/bin/env bash
# FrontierTwin: install / remove a macOS LaunchAgent (starts at login, restarts if it stops)
# Developer: Subramoniam AB (SAB)
#
#   ./service/macos-service.sh            install + start + start at login
#   ./service/macos-service.sh --remove   stop + delete
#   ./service/macos-service.sh --status   show status and recent log
set -euo pipefail

LABEL="com.frontiertwin"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
LOG="$HOME/Library/Logs/frontiertwin.log"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DOMAIN="gui/$(id -u)"

if [ "${1:-}" = "--status" ]; then
  launchctl print "${DOMAIN}/${LABEL}" 2>/dev/null | grep -E "state|pid|last exit" || echo "Not loaded."
  tail -n 20 "$LOG" 2>/dev/null || true
  exit 0
fi
if [ "${1:-}" = "--remove" ]; then
  launchctl bootout "${DOMAIN}/${LABEL}" 2>/dev/null || launchctl unload -w "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
  echo "Removed ${LABEL}. App files in ${APP_DIR} were not touched."
  exit 0
fi

PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
  echo "python3 not found. Install it: brew install python   (or from https://www.python.org/downloads/macos/)"
  exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
  echo "Python 3.8 or newer is required (found $("$PY" --version))."
  exit 1
fi

# Files downloaded from the internet are quarantined; clear it for the app folder
xattr -dr com.apple.quarantine "$APP_DIR" 2>/dev/null || true

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array>
    <string>${PY}</string>
    <string>${APP_DIR}/ft.py</string>
    <string>serve</string>
  </array>
  <key>WorkingDirectory</key><string>${APP_DIR}</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>${LOG}</string>
  <key>StandardErrorPath</key><string>${LOG}</string>
  <key>EnvironmentVariables</key>
  <dict><key>PYTHONUNBUFFERED</key><string>1</string><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
</dict>
</plist>
EOF

# Reload if already present
launchctl bootout "${DOMAIN}/${LABEL}" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST" 2>/dev/null || launchctl load -w "$PLIST"
sleep 2

PORT="$("$PY" -c "import json;print(json.load(open('${APP_DIR}/config.json')).get('port', 8080))" 2>/dev/null || echo 8080)"
echo "FrontierTwin runs in the background and starts at login."
echo "Open: http://localhost:${PORT}"
echo "Log:  ${LOG}   (if the port was busy, the log shows the port actually used)"
