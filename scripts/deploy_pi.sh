#!/usr/bin/env bash
# Sync the project to the Pi and restart walkie-ai.service.
# Usage: PI_HOST=pi@walkie.local just deploy
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -z "${PI_HOST:-}" ]]; then
    echo "error: set PI_HOST, e.g. PI_HOST=pi@walkie.local just deploy" >&2
    exit 1
fi

REMOTE_DIR="${PI_REMOTE_DIR:-~/walkie-ai}"

echo "[deploy] syncing ${PROJECT_DIR} -> ${PI_HOST}:${REMOTE_DIR}"
rsync -az --delete \
    --exclude '.git' \
    --exclude '.venv' \
    --exclude 'build' \
    --exclude '__pycache__' \
    --exclude '.pytest_cache' \
    --exclude '.ruff_cache' \
    --exclude 'panel/node_modules' \
    --exclude 'panel/dist' \
    "${PROJECT_DIR}/" "${PI_HOST}:${REMOTE_DIR}/"

echo "[deploy] restarting walkie-ai.service"
ssh "${PI_HOST}" "sudo systemctl restart walkie-ai.service && systemctl --no-pager --lines=5 status walkie-ai.service"
