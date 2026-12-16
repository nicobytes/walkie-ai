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

# Daemon + panel on localhost:8765. mode: mock | config | litert_http
dev mode="mock":
    {{run}} python -m walkie --dev --backend {{mode}}

# Daemon + panel with real litert_http + device audio + Moonshine (Mac).
dev-real:
    {{run}} python -m walkie --dev --backend litert_http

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
