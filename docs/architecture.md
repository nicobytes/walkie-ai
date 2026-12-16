# Architecture

## One daemon, no display

`walkie-ai` is a single Python daemon (`walkie`) running under systemd on a
Raspberry Pi 5. There is no browser and no UI on the device: inputs are four
buttons plus a microphone, outputs are a speaker and one RGB LED.

```
           ┌─────────────── walkie (single Python process) ───────────────┐
           │                                                              │
buttons ──►│ InputBackend (keyboard | web | gpio)                         │
           │        │ InputEvent                                          │
           │        ▼                                                     │
           │   WalkieApp ──► Machine (idle → listening → thinking → ...)  │
           │        │                                                     │
mic ──────►│   AudioIO ──► STTBackend ──► LLMBackend ──► TTSBackend ─────┼──► speaker
           │                                  │                           │
           │                                  ▼                           │
           │   LLM worker process: litert-lm (http / session) or ONNX    │
           │                                                              │
phone ────►│   api/app.py (FastAPI, optional, --no-panel disables)        │
           │                                                              │
           └──────────────────────────────────────────────────────────────┘
```

## State machine (`walkie/states.py`)

Pure and unit-tested; it knows nothing about audio or models.

```
IDLE ──ptt_press──► LISTENING ──ptt_release──► THINKING ──first_sentence──► SPEAKING
 ▲                       │                        │                             │
 │                       │ cancel/fail            │ cancel/fail                 │ playback_done
 └───────────────────────┴────────────────────────┴─────────────────────────────┘

SPEAKING or THINKING ──ptt_press──► LISTENING        (barge-in: stop and listen again)
IDLE ──swap_request──► SWAPPING ──swap_done──► IDLE  (only from IDLE)
any active ──fail──► ERROR ──reset──► IDLE
```

## Swappable backends (why tests need no hardware)

Every external dependency is a `Protocol` in its own module:

| Axis | Real implementation | Mock / dev implementation |
|---|---|---|
| Input | `hw/gpio.py` (4 buttons, pending E10), `hw/web.py` (M7) | `hw/keyboard.py` (terminal keys) |
| LED | `hw/led.py::GpioLed` (WS2812, pending E10) | `hw/led.py::NullLed` |
| Audio I/O | `audio/device.py` via `sounddevice` (M1) | `audio/null.py` |
| STT | Moonshine (M1) | `audio/stt.py::MockSTT` |
| STT (prototype) | `audio/whisper.py::WhisperSTT` (faster-whisper small int8) | `audio/stt.py::MockSTT` |
| STT (alt) | `audio/stt.py::MoonshineSTT` | |
| TTS | moonshine-voice (M1/M2) | `audio/tts.py::MockTTS` |
| LLM | LiteRT-LM / ONNX GenAI (M1/M3) | `llm/mock.py::MockBackend` |

Real backends: `litert_http` and `litert_session` (LiteRT-LM),
`onnx_genai` (ONNX Runtime GenAI) and `llama_cpp` (llama-server HTTP) for the
LLM; `audio/device.py` (sounddevice), `audio/stt.py::MoonshineSTT` and
`audio/tts.py::MoonshineTTS` for audio. `walkie/__main__.py::build_app` wires
them from config / `--backend`; ONNX and llama.cpp still need their models and
runtimes installed (E06/E07 on the Pi). Input backends `web` and `gpio` remain
for M4/M7.

## Test levels

| Level | What runs | Where | Needs |
|---|---|---|---|
| L0 | `pytest`: state machine, config, persona, app flow, API | Mac / CI | Python only |
| L1 | daemon + panel with mock backends | Mac | Python only |
| L2 | real audio/STT/TTS/LLM with keyboard or panel PTT | Mac | `litert-lm`, `moonshine-voice` |
| L3 | same code on the Pi, audio via USB/HDMI or null | Pi (SSH) | Pi 5 |
| L4 | GPIO buttons, I2S codec HAT, printed case | Pi + hardware | full BOM |

## Panel

`walkie/api/app.py` is a small FastAPI app with `GET /api/health`,
`GET /api/state`, `GET /api/events` (SSE snapshot stream) and `POST /api/input`
(button pad). It is started only when `--dev` or panel is enabled in config;
`--prod` always disables it. The Angular client lives in `panel/` (built to
`panel/dist` on the Mac and served as static files by the daemon). Its 3D
device preview uses Angular Three and mirrors the parametric OpenSCAD case in
`hardware/case/`. The panel is an instrument, never a requirement for the
device to work.

## Persona build

`config/persona.yaml` → `scripts/build_persona.py` (also `just build`) →
`build/persona.json` with a SHA-256 `hash` over a canonical JSON view. The
daemon prints the hash at startup and exposes it in `/api/state`, so what is
running on the device can be compared against what was compiled.

## Design process

Architecture decisions are derived from experiments in `specs/`. Start at
`specs/README.md`, then `specs/backlog.md`.
