# Constraints

Hard facts the design must live with. Each one is owned by an experiment where
it can change.

## Product

| Constraint | Value | Notes |
|---|---|---|
| Interaction | half-duplex push-to-talk | press → speak → release → answer |
| Display | none on device | eyes-free: audio cues + one RGB LED |
| Inputs | 4 buttons | PTT, MODEL, LANG, RESET |
| Language | Spanish + English | STT and TTS per active language |
| Persona | edited in `config/persona.yaml` | rebuild + deploy, no button |
| Panel | LAN-only, optional | never required for the walkie to work |

## Hardware

| Constraint | Value | Notes |
|---|---|---|
| Compute | Raspberry Pi 5, 8 GB RAM | no GPU/NPU assumptions |
| Audio | I2S codec HAT is path A | WM8960 / ReSpeaker 2-Mic (E09) |
| Audio fallback | USB mic + MAX98357A amp | path B if HAT unavailable |
| Audio path C | INMP441 + MAX98357A raw I2S | high risk (custom overlay), not v1 |
| Status LED | 1× WS2812 (RGB) | state + model colour |
| Power | 5 V / 5 A (25 W) | battery target ≥ 3 h (E09) |
| Enclosure | 3D printed, parametric CadQuery (STEP/STL, Onshape-compatible) | text-based, versioned in git; fidget-walkie layout |
| Indicators | LEDs only | no buzzer speaker separate from main output |

## Performance budgets (to be validated by experiments)

| Budget | Estimate | Confirmed by |
|---|---|---|
| Prefill | ~30–45 tok/s on Pi 5 | E01, E02 |
| Decode | ~7–10 tok/s (Gemma E2B) | E01, E08 |
| Model RAM | one model resident at a time | E05 |
| Swap | stop old worker → start new worker | E05 |
| Max answer | 150 tokens | E08 |

## Engineering

| Constraint | Value |
|---|---|
| Runtime | Python 3.10+ daemon, systemd unit, no Node on the Pi |
| Task runner | `just` (not `make`) |
| Panel build | Angular built on the Mac, `dist/` synced to the Pi |
| License | Apache-2.0, attribution in `NOTICE` |
| No vendoring | ideas from gemma-translator only, no copied frontend |
| Offline | all models local after setup |
| Config | YAML in `config/`; no secrets in repo |
