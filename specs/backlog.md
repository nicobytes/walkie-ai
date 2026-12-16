# Experiment backlog

Status is updated here and in each card. `needs` = hardware/software required
to run the experiment.

| ID | Experiment | Phase | Needs | Unblocks | Status |
|---|---|---|---|---|---|
| [E01](experiments/E01-litert-http-vs-session.md) | litert_http vs litert_session (Gemma E2B) | 0 | Mac + litert-lm | [ADR-0002](decisions/0002-sesion-vs-http.md), transport | done |
| [E02](experiments/E02-coste-prefill.md) | Prefill cost of persona length | 0 | Mac + litert-lm | persona budget | done |
| [E03](experiments/E03-tts-por-frase.md) | Sentence-by-sentence TTS latency | 0 | Mac + moonshine-voice | splitter + TTS pipeline | done |
| [E04](experiments/E04-stt-es-en.md) | STT Spanish/English accuracy + latency | 0 | Mac + moonshine-voice | language strategy | done |
| [E05](experiments/E05-carga-ram-modelos.md) | Load time + RSS per model on Pi | 1 | Pi 5 (SSH) | RAM budget, swap design | pending |
| [E06](experiments/E06-phi4-onnx-aarch64.md) | Phi-4 ONNX GenAI on aarch64 | 1 | Pi 5 (SSH) | Phi runtime | pending |
| [E07](experiments/E07-llamacpp-phi4.md) | Phi-4 via llama.cpp (control) | 1 | Pi 5 (SSH) | Phi plan B | pending |
| [E08](experiments/E08-bench-decidir-default.md) | Full bench matrix + default slot | 1 | Pi 5 (SSH) | default model, token cap | pending |
| [E09](experiments/E09-audio-i2s-vs-usb.md) | Audio path: HAT vs USB mic + amp | 2 | Pi 5 + audio HW | BOM, case layout | pending |
| [E10](experiments/E10-botones-led-gpio.md) | 4 buttons + RGB LED on GPIO | 2 | Pi 5 + buttons/LED | final pin map | pending |
| [E11](experiments/E11-cupon-pruebas-3d.md) | 3D test coupon: button/grille/fit | 3 | 3D printer | case tolerances | pending |
| [E12](experiments/E12-carcasa-montaje.md) | Full case print + assembly | 3 | Printer + all HW | final milestone | pending |
| [E13](experiments/E13-voz-clonada-piper.md) | Cloned voice on Pi: fine-tuned Piper (last step) | last | Mac/GPU train + Pi 5 + voice dataset | optional cloned voice | pending |

## Phases

- **Phase 0 — Mac only.** Runs today with `litert-lm` on macOS. No Pi needed.
- **Phase 1 — Pi over SSH.** Pi 5 with no audio/GPIO accessories needed.
- **Phase 2 — Pi with audio/GPIO hardware.** Needs the BOM parts.
- **Phase 3 — Enclosure.** Needs a 3D printer.

## Update rule

When a card changes status, update its row here in the same commit. When a card
produces a decision that changes a dependency, link the ADR in `decisions/`.
