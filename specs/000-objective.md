# 000 — Objective

## What we are building

A **handheld, screenless walkie-talkie** for the Raspberry Pi 5 (8 GB) that
lets one person hold a spoken conversation with an on-device LLM.

Interaction is push-to-talk and half-duplex, like a radio:

```
hold PTT ──► speak ──► release ──► (wait) ──► model answers by voice
```

There is **no display**. The only interfaces are one RGB status LED, four
physical buttons (PTT, MODEL, LANG, RESET) and audio cues.

## What it is NOT

- Not a translator, not a two-person kiosk.
- Not a browser app: no Chromium, no kiosk, no X server on the device.
- No touchscreen, no on-device UI. A LAN admin panel exists for development
  and inspection only; the device must work with the panel disabled.
- Not cloud-connected. After setup it runs fully offline.

## Model slots

The MODEL button cycles between slots defined in `config/models.yaml`:

| Slot | Runtime | Role |
|---|---|---|
| `gemma3-1b` | LiteRT-LM | fast, lightweight conversation |
| `gemma4-e2b` | LiteRT-LM | default: best balance of speed and quality |
| `phi4-mini` | ONNX Runtime GenAI (or fallback, see E06/E07) | deep/slow answers |

The default slot is decided by experiment **E08**, not up front.

## Persona

The system prompt/personality lives in `config/persona.yaml`. Changing it is a
code-level operation: edit the YAML, run `just build`, deploy. There is no
physical button for it.

## Success criteria (the "north star")

A result is only accepted against these numbers, all measured on the Pi 5:

| Criterion | Target | Proven by |
|---|---|---|
| First audio after PTT release | ≤ 3 s on the default model | E01, E02, E03, E08 |
| Answer length | 1–3 spoken sentences, hard-capped tokens | persona + E08 |
| Runs offline | no network access in steady state | E05, E08 |
| Model switch | ≤ 45 s end-to-end with spoken notice | E05, E06, E08 |
| Cold boot to ready | ≤ 60 s | E05 |
| RAM headroom | never OOM with STT + TTS + one model loaded | E05, E08 |
| Voice input | reliable STT in Spanish and English | E04 |
| Hardware | 4 buttons + 1 RGB LED + I2S audio, no display | E09, E10 |
| Enclosure | printable, assembles without glue/epoxy | E11, E12 |
| Portability | runs at least 3 h on battery | E09 |

Targets may be revised only by updating this file with a reference to the
experiment that forced the change.

## How we get there

`backlog.md` is the single source of truth for progress. Experiments run in
order; each one is small enough to finish, and its result decides the next
design choice.
