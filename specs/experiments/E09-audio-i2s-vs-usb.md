# E09 — Audio path: codec HAT vs USB mic + I2S amp

- **Status:** pending
- **Phase / needs:** Phase 2 — Pi 5 + audio hardware
- **Question:** Which audio path gives reliable 16 kHz capture + playback with
  acceptable latency, and what is the final BOM?
- **Hypothesis:** path A (single codec HAT: ReSpeaker 2-Mic / WM8960) is the
  most reliable because it is one overlay and one device; path B (USB mic +
  MAX98357A) works but needs two separate audio devices. Path C (raw INMP441 +
  MAX98357A) needs a custom overlay and should not be v1.
- **Method:** bring up each path on Raspberry Pi OS Bookworm with ALSA/PipeWire.
  Record 10 clips and play 10 TTS outputs. Measure capture start latency,
  playback latency, xruns/glitches over a 1 h loop, and power draw. Check
  mic placement: close-talk walkie requires ≤ 5 cm from mouth or a small
  windscreen.
- **Metrics:** `capture_start_ms`, `playback_latency_ms`, `glitches_per_hour`,
  `power_w`, `bom_cost_usd`, `battery_hours`
- **Decision rule:**
  - single HAT boots with one overlay and zero glitches → choose A, lock layout.
  - HAT unavailable or > 2× cost → choose B with USB mic inside the case.
  - C only if A and B both fail and with a documented overlay build step.
- **Unblocks:** definitive BOM (`hardware/BOM.md`), case layout and openings,
  `install-pi.sh` audio setup, battery/PD decision.
