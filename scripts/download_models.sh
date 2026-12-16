#!/usr/bin/env bash
# Download/prepare the prototype models (idempotent):
#   - Gemma 4 E2B .litertlm imported into litert-lm as gemma4-e2b
#   - Whisper STT model (faster-whisper / CTranslate2) cached for offline use
#
# Usage: bash scripts/download_models.sh
# Env overrides: GEMMA_MODEL_ID=gemma4-e2b WHISPER_MODEL=small
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
MODEL_ID="${GEMMA_MODEL_ID:-gemma4-e2b}"
WHISPER_MODEL="${WHISPER_MODEL:-small}"
LITERT_BIN="${PROJECT_DIR}/.venv/bin/litert-lm"
MODEL_FILE="${HOME}/.litert-lm/models/${MODEL_ID}/model.litertlm"

cd "${PROJECT_DIR}"

if [[ -f "${MODEL_FILE}" ]]; then
    echo "[models] Gemma already present: ${MODEL_FILE}"
else
    if [[ ! -x "${LITERT_BIN}" ]]; then
        echo "error: ${LITERT_BIN} not found; run 'uv sync --extra voice' first" >&2
        exit 1
    fi
    echo "[models] importing Gemma 4 E2B from HuggingFace as '${MODEL_ID}'..."
    "${LITERT_BIN}" import \
        --from-huggingface-repo litert-community/gemma-4-E2B-it-litert-lm \
        gemma-4-E2B-it.litertlm \
        "${MODEL_ID}"
fi

if [[ ! -f "${MODEL_FILE}" ]]; then
    echo "error: model import finished but ${MODEL_FILE} is missing" >&2
    exit 1
fi

echo "[models] preparing Whisper '${WHISPER_MODEL}' (faster-whisper int8 cache)..."
uv run python - "${WHISPER_MODEL}" <<'PY'
import sys
from faster_whisper import WhisperModel

size = sys.argv[1]
print(f"[models] loading/downloading faster-whisper '{size}' ...", flush=True)
WhisperModel(size, device="cpu", compute_type="int8")
print(f"[models] Whisper '{size}' ready", flush=True)
PY
