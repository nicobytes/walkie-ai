# E10 — Four buttons + RGB LED on GPIO (gpiozero/lgpio)

- **Status:** pending
- **Phase / needs:** Phase 2 — Pi 5 + 4 tactile buttons + 1 WS2812 LED
- **Question:** Can we read PTT, MODEL, LANG, RESET and drive the status LED
  with low latency and no missed presses while the LLM is busy?
- **Hypothesis:** `gpiozero` on `lgpio` reads buttons in a background thread
  with ≤ 30 ms event latency; recording/playback in the main loop does not
  block button events; 50 ms debounce is enough.
- **Method:** wire 4 buttons (pull-ups) to pins from `config/app.yaml` and a
  WS2812 LED. Run a small script that timestamps every edge from OS level.
  Press each button 50 times; check debounce, missed events, and CPU load
  while a dummy 100% CPU loop runs (simulating LLM inference). Test LED
  colors for each state.
- **Metrics:** `event_latency_ms_p95`, `missed_events/50`, `cpu_load_pct`,
  `debounce_ok`
- **Decision rule:**
  - p95 ≤ 30 ms and 0 missed → accept pin map from `app.yaml` as final.
  - missed events under load → move button handling into a dedicated thread
    with `gpiozero` callbacks (already planned) and retest; if still failing,
    switch to `lgpio` direct callbacks.
- **Unblocks:** `walkie/hw/gpio.py` (M4), LED state colors, final `gpio:` block
  in `config/app.yaml`, E11 button geometry.
