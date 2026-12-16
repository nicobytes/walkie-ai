# panel (Angular) — LAN admin panel

Not part of the device UI: the walkie has **no screen**. This is a local-only
instrument panel served by the daemon on `:8765` so you can observe and, later,
drive the device from a laptop or phone browser.

- Stack: Angular (latest stable), standalone components, no SSR, no NgRx.
- 3D viewer: [Angular Three](https://angularthree.org/) v5 (`angular-three` +
  `three`) loads the **CadQuery-exported fidget-walkie STL parts** from
  `public/models/` (`just cad` regenerates them from `hardware/case/generate.py`).
  Yellow shell, red-tipped antenna, orange rotary LANG knob, orange side PTT,
  silver speaker grille, RGB status lens, colored buttons and perforated
  charcoal panel echo the physical print; LED colour follows daemon state and
  the side PTT glows while listening. Drag to orbit, double-click to reset.
- Redesign UI: tactile fidget-toy workbench (powder-blue perforated stage,
  warm paper deck, orange PTT paddle, rotary language dial, red reset key,
  radio-log transcript), responsive down to mobile with reduced-motion and
  visible focus states.
- Served as static files by the daemon. No Node.js on the Pi: build from the Mac
  and ship `panel/dist` with `just deploy`.
- Out of scope: it is never displayed on the device and must not be required for
  the walkie to work. `--prod` / `--no-panel` disables it completely.

## Run

```bash
# One-shot: regenerate CAD STLs + build panel + serve on :8765 (real audio)
just dev            # real litert_http/audio/Moonshine
just dev-mock       # mock LLM/STT/TTS, no audio
just dev-only       # skip the CAD/panel rebuild on restart

# Only the panel pieces
just panel-build    # build static files from public/ + src/
just panel-dev      # live-reload dev server on :4200 (proxies /api to :8765)
```

## Planned scope

| Milestone | What the panel does |
|---|---|
| M1 | Live state over SSE, last transcript/reply, TTFT, button pad as fallback input |
| M5 | Switch model, RAM headroom, swap progress |
| M7 | Edit persona and trigger rebuild, bench table, logs, volume |

The Angular workspace is scaffolded in M1. Until then the API stub lives in
`walkie/api/app.py`:

- `GET /api/health` → `{"status": "ok", "version": "..."}`
- `GET /api/state` → current snapshot (state, model, language, transcript, reply, persona hash)
