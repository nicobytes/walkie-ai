#!/usr/bin/env bash
# Bootstrap a fresh Raspberry Pi 5 (Raspberry Pi OS Bookworm 64-bit) for walkie-ai.
# Run on the Pi itself: bash deploy/install-pi.sh
#
# Downloads/imports the prototype models (Gemma 4 E2B + Whisper).
# TODO(M4): audio overlay + codec HAT setup (see specs/experiments/E09),
#            gpiozero/lgpio (E10).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
CURRENT_USER="$(whoami)"
CURRENT_UID="$(id -u)"

echo "[1/5] installing OS packages and uv"
sudo apt-get update
sudo apt-get install -y curl ca-certificates alsa-utils
if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
fi

echo "[2/5] syncing virtualenv with uv (voice extras)"
cd "${PROJECT_DIR}"
uv sync --no-dev --extra voice

echo "[3/5] preparing models (Gemma 4 E2B + Whisper)"
if [[ "${SKIP_MODELS:-0}" == "1" ]]; then
    echo "SKIP_MODELS=1: skipping model download"
else
    bash "${PROJECT_DIR}/scripts/download_models.sh"
fi

echo "[4/5] registering systemd unit"
sed -e "s|{{USER}}|${CURRENT_USER}|g" \
    -e "s|{{PROJECT_DIR}}|${PROJECT_DIR}|g" \
    -e "s|{{UID}}|${CURRENT_UID}|g" \
    "${PROJECT_DIR}/deploy/walkie-ai.service" \
    | sudo tee /etc/systemd/system/walkie-ai.service > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable walkie-ai.service

echo "[5/5] install done"
echo "start with: sudo systemctl start walkie-ai.service"
echo "logs: journalctl -u walkie-ai.service -f"
echo "TODO: audio overlay (E09) + GPIO/LED (E10) — see specs/backlog.md"
