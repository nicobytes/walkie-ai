# 0001 — Headless Python daemon, no frontend on the device

- **Status:** Accepted
- **Date:** 2026-12-16

## Context

gemma-translator is a browser kiosk: Chromium renders a React UI, and the mic is
captured with Web Audio *inside the browser*. That requires a display and an X
session. Our device has **no screen**: it is a handheld walkie-talkie with four
buttons and one LED.

## Decision

1. The product is a **single Python daemon** (module `walkie`) running under
   systemd. No browser, no Node.js, no X server on the device.
2. Mic capture, STT, LLM calls, TTS and playback all live in Python.
3. Input comes from a swappable `InputBackend`: `keyboard` on the laptop,
   `web` from the panel, `gpio` on the Pi.
4. A **LAN admin panel** (Angular, static files served by the daemon) is the
   developer instrument and inspection UI. It is optional and never required
   for the walkie to work; `--prod` disables it.
5. Design is driven by experiments in `specs/experiments/`, not up-front
   architecture documents.

## Consequences

- Everything must be testable without hardware: mock LLM, mock STT/TTS, null
  audio, null input. That is why the backend protocols exist in M0.
- The gemma-translator `frontend/` is not reused. Attribution is kept in
  `NOTICE` because the pipeline patterns come from it.
- The panel must be built on the Mac and shipped as static assets; the Pi never
  runs npm.
- GPIO and audio device wiring is deferred behind experimental results
  (E09, E10).
