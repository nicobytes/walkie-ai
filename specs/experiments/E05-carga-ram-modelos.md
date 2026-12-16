# E05 — Load time and RSS per model on the Pi 5

- **Status:** pending
- **Phase / needs:** Phase 1 — Pi 5 8 GB over SSH
- **Question:** How long does each model take to become usable (cold and warm)
  and how much RAM does it really consume alongside STT and TTS?
- **Hypothesis:** `gemma4-e2b` cold load ≤ 40 s, warm (disk cache) ≤ 15 s;
  one model + STT + TTS + OS stays under ~6.5 GB. Phi-4 q8 (3.9 GB) cannot
  coexist with Gemma (2.4 GB) in 8 GB.
- **Method:** on the Pi, with `litert-lm` and disk cache enabled: load each slot
  one at a time, send one request, then measure process RSS (`ps`/`smem`) and
  free RAM. Stop, wait, repeat cold (drop caches / reboot) and warm. Also
  measure startup of Python + Moonshine es + TTS es as baseline.
- **Metrics:** `cold_load_s`, `warm_load_s`, `rss_gb`, `free_ram_gb`, `boot_to_ready_s`
- **Decision rule:**
  - overlap of two models (old + new RSS) would leave < 0.5 GB free → swap must
    be **stop-then-start**, with spoken notice emitted before stopping.
  - warm load ≤ 15 s for a slot → that slot can be `warm: true`.
  - if base system (OS + Python + STT + TTS) exceeds 2 GB → cut TTS cache or
    STT cache before touching models.
- **Unblocks:** model manager + RAM guard (M5), `config/models.yaml` `warm` flags,
  swap UX, cold-boot criterion.

## Result

_Pending._

## Decision

_Pending._
