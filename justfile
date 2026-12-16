# walkie-ai — recipes for local development and deployment.

set shell := ["bash", "-euo", "pipefail", "-c"]

run := "uv run"

default:
    @just --list

# Sync local .venv via uv (base + dev). Pass extra="--extra voice" for ML/audio deps.
setup extra="":
    uv sync {{extra}}

# L0: pytest, no network, no models, no hardware.
test:
    {{run}} pytest -q

# Strict static type checking via basedpyright.
typecheck:
    {{run}} basedpyright

# Lint + typecheck + tests + config/persona validation.
check: test typecheck
    {{run}} ruff check walkie tests scripts
    {{run}} python scripts/build_persona.py --check

# One-shot local loop: regenerate CAD/STL exports, build the Angular panel
# (real STL preview), then start daemon + panel on http://127.0.0.1:8765.
# Default is real litert_http + device audio + Moonshine on the Mac.
# mode: mock | config | litert_session | litert_http | ...
dev mode="litert_http": cad panel-build
    {{run}} python -m walkie --dev --backend {{mode}}

# Same one-shot loop with mock LLM/STT/TTS (no audio output).
dev-mock: cad panel-build
    {{run}} python -m walkie --dev --backend mock

# Alias for `dev` (kept for compatibility).
dev-real: cad panel-build
    {{run}} python -m walkie --dev --backend litert_http

# Deep mode on Mac: Phi-4-mini via llama.cpp (GGUF in ~/.walkie-ai/models/phi4-mini/).
dev-deep: cad panel-build
    {{run}} python -m walkie --dev --backend llama_cpp --slot phi4-mini

# Start the daemon without regenerating assets (faster restart).
dev-only mode="litert_http":
    {{run}} python -m walkie --dev --backend {{mode}}

# Compile config/persona.yaml into build/persona.json (versioned artifact).
build:
    {{run}} python scripts/build_persona.py

# List planned benchmarks (E01-E03, E08).
bench:
    {{run}} python scripts/bench.py --list

# Run a bench experiment, e.g. `just bench-run E01` or `just bench-run E08`.
bench-run exp="E01" *args:
    {{run}} python scripts/bench.py --experiment {{exp}} {{args}}

# Build the Angular LAN panel (static files served by the daemon).
panel-build:
    cd panel && npm run build

# Run the Angular panel dev server on :4200 proxied to the daemon on :8765.
panel-dev:
    cd panel && npm start

# Generate STEP/STL case + coupon exports and Angular preview meshes (CadQuery).
cad:
    uv run --with cadquery python hardware/case/generate.py

# Download/prepare prototype models (Gemma 4 E2B + Whisper).
models:
    bash scripts/download_models.sh

# Open the legacy OpenSCAD mirror in OpenSCAD (macOS); CadQuery is canonical.
openscad:
    @echo "open hardware/case/case.scad or hardware/case/coupon.scad in OpenSCAD"
    @open -a OpenSCAD hardware/case/case.scad 2>/dev/null || true

# Replay a WAV through STT -> streaming LLM -> sentence TTS with timings.
replay file:
    {{run}} python scripts/replay.py {{file}}

# Sync to the Pi and restart walkie-ai.service. Needs PI_HOST=user@host.
deploy:
    bash scripts/deploy_pi.sh

# Validate everything without touching the network.
validate:
    {{run}} python scripts/build_persona.py --check
    {{run}} python -c "from walkie.config import load_config; load_config('config'); print('config ok')"
