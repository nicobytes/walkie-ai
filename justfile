# walkie-ai — recipes for local development and deployment.

set shell := ["bash", "-euo", "pipefail", "-c"]

python := ".venv/bin/python"

default:
    @just --list

# Create the local virtualenv and install runtime + dev dependencies.
setup:
    python3 -m venv .venv
    .venv/bin/pip install -q --upgrade pip
    .venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt

# L0: pytest, no network, no models, no hardware.
test:
    {{python}} -m pytest -q

# Lint + tests + config/persona validation.
check: test
    {{python}} -m ruff check walkie tests scripts
    {{python}} scripts/build_persona.py --check

# Daemon + panel on localhost:8765. mode: mock | config
dev mode="mock":
    {{python}} -m walkie --dev --backend {{mode}}

# Compile config/persona.yaml into build/persona.json (versioned artifact).
build:
    {{python}} scripts/build_persona.py

# List planned benchmarks (E01-E03, E08). Full harness lands in M3.
bench:
    {{python}} scripts/bench.py --list

# Replay a WAV through STT -> LLM -> TTS with timings (lands in M2).
replay file:
    {{python}} scripts/replay.py {{file}}

# Sync to the Pi and restart walkie-ai.service. Needs PI_HOST=user@host.
deploy:
    bash scripts/deploy_pi.sh

# Validate everything without touching the network.
validate:
    {{python}} scripts/build_persona.py --check
    {{python}} -c "from walkie.config import load_config; load_config('config'); print('config ok')"
