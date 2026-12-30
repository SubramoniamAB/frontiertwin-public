#!/usr/bin/env bash
# FrontierTwin: install / remove the systemd service (Ubuntu, Debian, DGX OS)
# Developer: Subramoniam AB (SAB)
#
#   ./service/linux-service.sh            install + start + enable at boot
#   ./service/linux-service.sh --remove   stop + disable + delete the service
#   ./service/linux-service.sh --status   show status and recent log
set -euo pipefail

UNIT_NAME="frontiertwin"
UNIT_FILE="/etc/systemd/system/${UNIT_NAME}.service"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUN_USER="${SUDO_USER:-$USER}"

# --- status / remove ---
if [ "${1:-}" = "--status" ]; then
  systemctl --no-pager status "$UNIT_NAME" || true
  journalctl -u "$UNIT_NAME" -n 30 --no-pager || true
  exit 0
fi
if [ "${1:-}" = "--remove" ]; then
  sudo systemctl disable --now "$UNIT_NAME" 2>/dev/null || true
  sudo rm -f "$UNIT_FILE"
  sudo systemctl daemon-reload
  echo "Removed ${UNIT_NAME}. App files in ${APP_DIR} were not touched."
  exit 0
fi

# --- checks ---
PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
  echo "python3 not found. Install it: sudo apt update && sudo apt install -y python3"
  exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
  echo "Python 3.8 or newer is required (found $("$PY" --version))."
  exit 1
fi
if ! command -v systemctl >/dev/null; then
  echo "systemd not found. Start manually with ./start.sh, or use Docker (docker compose up -d)."
  exit 1
fi

# --- unit file ---
sudo tee "$UNIT_FILE" >/dev/null <<EOF
[Unit]
Description=FrontierTwin dashboard (developer: Subramoniam AB)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${RUN_USER}
WorkingDirectory=${APP_DIR}
ExecStart=${PY} ${APP_DIR}/ft.py serve
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now "$UNIT_NAME"
sleep 2
systemctl --no-pager --lines=5 status "$UNIT_NAME" || true

PORT="$("$PY" -c "import json;print(json.load(open('${APP_DIR}/config.json')).get('port', 8080))" 2>/dev/null || echo 8080)"
echo
echo "FrontierTwin runs as a service and starts at boot."
echo "Open: http://localhost:${PORT}  (or http://$(hostname -I 2>/dev/null | awk '{print $1}'):${PORT} from another machine)"
echo "If the port was busy, the log shows the port actually used: journalctl -u ${UNIT_NAME} -n 20"
