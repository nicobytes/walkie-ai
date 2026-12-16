# walkie-ai

A screenless, offline, push-to-talk **walkie-talkie for the Raspberry Pi 5
(8 GB)**. Hold the button, speak, let go — the on-device model answers by
voice. No display, no browser, no cloud.

```
hold PTT ──► speak ──► release ──► STT ──► local LLM ──► sentence TTS ──► speaker
```

- **No UI on the device:** 4 buttons (PTT, MODEL, LANG, RESET) + 1 RGB LED + audio cues.
- **First prototype model:** `gemma4-e2b` via LiteRT-LM (Gemma 4 E2B is the
  real-time fit for Pi 5 8 GB; E4B fits RAM but is ~3x slower on CPU) and
  `Whisper small` (faster-whisper int8) for multilingual STT. Phi-4-mini deep
  mode is parked until E06–E08.
- **Persona in code:** edit `config/persona.yaml`, `just build`, `just deploy`.
- **English + Spanish** voice conversation, half-duplex.
- **Designed by experiments:** see [`specs/`](specs/README.md).

> **Status: M0–M3 + first prototype (Mac; GPIO/LED validation on Pi pending
> E10; Phase 1 pending) — see [`docs/runbook-phase1.md`](docs/runbook-phase1.md).**
> Prototype runs **Gemma 4 E2B via `litert_http` + Whisper small STT +
> Moonshine/Kokoro TTS**, with `sounddevice` audio, sentence-streaming TTS with
> overlap/barge-in, Angular Three LAN panel, replay script, working `bench.py`
> and mock mode. M4/M5 code exists (`hw/gpio.py`, `hw/led.py`, `manager.py`
> stop-then-start swap + RAM guard + spoken notice) with simulated tests.
> `litert_session`/`onnx_genai`/`llama_cpp` backends remain available for E06–E08.

## Quickstart (laptop, mock mode)

```bash
just setup     # sync .venv with uv (add extra="--extra voice" for ML/audio deps)
just check     # pytest + ruff + config/persona validation
just dev       # real one-shot: CadQuery STL + panel + litert_http/audio/Moonshine
just dev-deep  # deep mode on Mac: Phi-4-mini via llama.cpp (slot phi4-mini)
just dev-mock  # same but mock LLM/STT/TTS (no sound; useful for UI only)
just dev-only  # restart the real daemon without rebuilding CAD/panel
```

In `just dev` (terminal focused):

| Key | Action |
|---|---|
| `Space` | PTT: press once to start recording, again to stop (toggle, since terminals have no key-up) |
| `m` | next model slot |
| `l` | next language |
| `r` | reset conversation |
| `q` | quit |

Inspect the daemon: `curl http://127.0.0.1:8765/api/state`

```bash
just build     # compile config/persona.yaml -> build/persona.json (hash)
just bench     # list planned benchmarks (E01–E03, E08)
just validate  # validate persona + config without network
just replay build/tts-samples/kokoro_em_alex.wav --out build/reply.wav
just panel-build  # build Angular panel + Angular Three 3D preview into panel/dist
just cad          # CadQuery: generate STEP/STL into hardware/case/exports + panel models
just openscad     # open legacy OpenSCAD mirror in OpenSCAD (macOS)
```

## Repository layout

```
config/      app.yaml (languages, limits, pins) · models.yaml (slots) · persona.yaml
walkie/      daemon: states, app, config, persona, hw/, audio/, llm/, api/
specs/       objective, constraints, decisions (ADRs), 13 experiment cards, backlog
tests/       L0 unit tests (no network, no models, no hardware)
scripts/     build_persona, bench, replay, exp_e01/e03/e04, deploy_pi
deploy/      systemd unit + Pi bootstrap draft
hardware/    BOM, wiring, CadQuery case (STEP/STL exports, OpenSCAD mirror)
panel/       Angular LAN admin panel + Angular Three 3D walkie preview (real STL)
docs/        architecture.md
```

## Roadmap

| Milestone | Deliverable |
|---|---|
| M0 | Boilerplate, state machine, mocks, specs + 12 experiments |
| M1 | Angular panel (state + PTT), Gemma via `litert_http`, real mic + speaker on Mac |
| M2 | Streaming tokens + sentence-by-sentence TTS + persona build/deploy |
| M3 | `bench.py` works; session workers (litert_session, onnx_genai, llama.cpp) |
| M4 | GPIO buttons + RGB LED on the Pi |
| M5 | Model manager: swap + RAM guard + spoken notice |
| M6 | OpenSCAD case, BOM, wiring, assembly guide |
| M7 | Panel: persona editing, model switch, bench table |

## Design rules

- **The device is headless.** No Chromium, no kiosk, no Node on the Pi.
- **Every decision comes from an experiment** in `specs/experiments/`. No
  number, no decision.
- **Swap = stop then start.** 8 GB cannot hold Gemma + Phi-4 at once; the
  voice notice plays before the old worker stops.
- **Answer speed beats answer length.** Cap output tokens; speak the first
  sentence as soon as it is ready.
- **Audio path A is a codec HAT** (WM8960 / ReSpeaker 2-Mic). Raw INMP441 +
  MAX98357A on the same Pi needs a custom overlay and is not v1.

## Credits and license

Apache-2.0 — see [LICENSE](LICENSE). Pipeline patterns are inspired by
[google-gemma/gemma-translator](https://github.com/google-gemma/gemma-translator)
(Apache-2.0); attribution is in [NOTICE](NOTICE).
