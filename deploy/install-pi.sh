#!/usr/bin/env bash
# Draft: bootstrap a fresh Raspberry Pi 5 (Raspberry Pi OS Bookworm) for walkie-ai.
# Run on the Pi itself: bash deploy/install-pi.sh
#
# TODO(M4): audio overlay + codec HAT setup (see specs/experiments/E09),
#            gpiozero/lgpio (E10), model download (E05-E08).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
CURRENT_USER="$(whoami)"
CURRENT_UID="$(id -u)"

echo "[1/4] installing OS packages and uv"
sudo apt-get update
sudo apt-get install -y curl alsa-utils
if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

echo "[2/4] syncing virtualenv with uv"
cd "${PROJECT_DIR}"
uv sync --no-dev --extra voice

echo "[3/4] registering systemd unit"
sed -e "s|{{USER}}|${CURRENT_USER}|g" \
    -e "s|{{PROJECT_DIR}}|${PROJECT_DIR}|g" \
    -e "s|{{UID}}|${CURRENT_UID}|g" \
    "${PROJECT_DIR}/deploy/walkie-ai.service" \
    | sudo tee /etc/systemd/system/walkie-ai.service > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable walkie-ai.service

echo "[4/4] draft install done"
echo "start with: sudo systemctl start walkie-ai.service"
echo "TODO: audio overlays, GPIO deps, model download — see specs/backlog.md"
