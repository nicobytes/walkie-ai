# Runbook — Phase 1 on Raspberry Pi 5 (8 GB, SSH only)

_Current prototype stack: Gemma 4 E2B (`litert_http`) + Whisper small
(`faster-whisper int8`) + Kokoro TTS voice `kokoro_em_alex`. Phi-4-mini is
parked (E06/E07) and cloned voice (Piper fine-tune) is the last experiment
(E13). Follow `specs/README.md`: decision rule first, no result → no decision._

## 0. Pi prerequisites

- Raspberry Pi 5 **8 GB**, Raspberry Pi OS **64-bit** (Bookworm or newer), SSH
  enabled, Wi-Fi/Ethernet, good microSD (A2) or NVMe HAT.
- Official 27 W USB-C PSU (5 V / 5 A), Active Cooler installed.
- No display needed. First boot can be prepared with Raspberry Pi Imager
  (hostname/user/SSH key/Wi-Fi).
- Free disk ≥ 12 GB (Gemma 2.6 GB + compile cache ~1 GB + Whisper small ~0.5 GB
  + repo/venv/panel ~1 GB, plus margin).
- Printing (later): `hardware/case/exports/coupon.stl` first, then
  `print-plate.stl` (shells + panels, 148×200 mm) and `small-parts.stl`
  (~126×86 mm).

Sanity check over SSH:

```bash
uname -m                 # aarch64
free -h
vcgencmd measure_temp
df -h ~
```

## 1. Deploy and install

On the Mac, from the repo root:

```bash
just panel-build
PI_HOST=pi@<host-or-ip> just deploy
```

On the Pi (first time):

```bash
cd ~/walkie-ai
bash deploy/install-pi.sh
```

`install-pi.sh` installs `uv`, syncs the venv with `--extra voice`, runs
`scripts/download_models.sh` (imports Gemma 4 E2B as `gemma4-e2b` and
pre-downloads Whisper), registers `walkie-ai.service` and enables it.
Use `SKIP_MODELS=1 bash deploy/install-pi.sh` to skip downloads.

Verify models:

```bash
ls -lh ~/.litert-lm/models/gemma4-e2b/model.litertlm
ls -lh ~/.cache/huggingface/hub/models--Systran--faster-whisper-small
bash scripts/download_models.sh   # idempotent check
```

## 2. Phase 1 experiment order

Run **E05 → E06 (parked) → E08**. E01/E02 transport and E03/E04 speed must be
re-measured on the Pi as part of E08; stop the systemd service before any
benchmark so it does not compete for RAM/CPU:

```bash
sudo systemctl stop walkie-ai.service || true
```

### E04 — STT on Pi with real speech (Whisper vs Moonshine)

Record real clips on the Mac/Pi (16 kHz mono WAV), e.g.:

```
recordings/es/01.wav ... 10 clips
recordings/en/01.wav ... 10 clips
```

Run the clip benchmark on the Pi (Moonshine, Whisper or both):

```bash
uv run python scripts/exp_e04.py --dir recordings/ --backend both --whisper-model small
```

For Whisper (the prototype STT), time the same clips via the replay helper or a
small snippet:

```bash
uv run python - <<'PY'
import time, wave
from pathlib import Path
from walkie.audio.whisper import WhisperSTT
from walkie.audio.resample import resample_audio
import numpy as np

stt = WhisperSTT(model_size="small", compute_type="int8", beam_size=1)
stt.load()
for path in sorted(Path("recordings").glob("*/*.wav")):
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate(); frames = wf.readframes(wf.getnframes())
    audio = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    audio = resample_audio(audio, sr, 16000)
    t0 = time.perf_counter()
    text = stt.transcribe(audio, 16000, path.parent.name)
    print(path, f"{(time.perf_counter()-t0)*1000:.0f} ms", repr(text))
PY
```

If Whisper `small` is too slow on Pi, try `model: base` in `config/app.yaml`
(or `tiny`); record p50/p95 latency and transcript accuracy in E04.

### E05 — Load time and RSS per model

Measure baseline (OS + Python + Whisper + TTS, no LLM) and one LLM at a time.

```bash
# 1) baseline RSS of daemon without models is not useful; measure components:
uv run python - <<'PY'
import os, psutil
print("python rss MB", psutil.Process(os.getpid()).memory_info().rss / 2**20)
from walkie.audio.whisper import WhisperSTT
from walkie.audio.tts import MoonshineTTS
stt = WhisperSTT(model_size="small", compute_type="int8"); stt.load()
print("after whisper rss MB", psutil.Process(os.getpid()).memory_info().rss / 2**20)
tts = MoonshineTTS(voices={"es": "es-es"}, voice_ids={"es": "kokoro_em_alex"}, sample_rate=16000)
tts.load()
print("after tts rss MB", psutil.Process(os.getpid()).memory_info().rss / 2**20)
PY
free -m
```

Gemma E2B cold/warm load + RSS:

```bash
# warm load (kill any litert-lm serve first):
pkill -f 'litert-lm serve' || true
uv run python - <<'PY'
import time, subprocess
from walkie.llm.litert_http import LitertHttpBackend
b = LitertHttpBackend(model="gemma4-e2b", port=9391)
t0 = time.perf_counter(); b.load(); load = time.perf_counter() - t0
print("load_s", round(load, 2))
print(b.chat([{"role": "user", "content": "Hola, ¿qué tal?"}])[:80])
pid = b._proc.pid if b._proc else None
if pid:
    print(subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip(), "KB RSS")
b.close()
PY
free -m

# cold load (drop caches, needs sudo):
sync
echo 3 | sudo tee /proc/sys/vm/drop_caches
# rerun the snippet above; repeat after reboot too
```

Record in `specs/experiments/E05-carga-ram-modelos.md`: `cold_load_s`,
`warm_load_s`, `rss_gb`, `free_ram_gb`, `boot_to_ready_s`. Apply its decision
rules (`warm ≤15 s` → warm flag; overlap leaves <0.5 GB free → stop-then-start).

### E01/E02/E03/E08 — bench matrix + default decision

```bash
# full slot matrix (RSS, load, TTFT, decode) -> JSON
uv run python scripts/bench.py --experiment E08 --runs 2 \
    --json-out build/bench-e08-pi.json

# re-check transport on Pi (http vs in-process session; ADR-0002)
uv run python scripts/bench.py --experiment E01 --runs 3 \
    --runtimes litert_http,litert_session --personas short \
    --json-out build/bench-e01-pi.json

# persona prefill cost short vs long (E02)
uv run python scripts/bench.py --experiment E02 --runs 3 --personas both

# TTS chunk latency on Pi (E03)
uv run python scripts/bench.py --experiment E03 --runs 3 --limits 140
```

End-to-end PTT turn without audio hardware (replays a WAV through Whisper +
Gemma + Kokoro and simulates playback; measures release → first audio and
total):

```bash
uv run python scripts/bench.py --experiment E08 --e2e \
    --wav recordings/es/01.wav --runs 2 \
    --json-out build/bench-e08-e2e-pi.json
```

Then run at least one real end-to-end PTT turn with the actual mic/speaker
(`just dev` style on Mac, or `python -m walkie --dev` on the Pi) and note
**time-to-first-audio** and **total turn** in E08. Also record swap time (stop
worker → start new worker) if testing more than one slot.

Apply E08 rules:
- default = highest-quality slot with end-to-end first audio ≤ 3 s and total
  ≤ 8 s for 2 sentences;
- otherwise default = fastest and update `specs/000-objective.md` with evidence;
- cap `max_answer_tokens` at smallest value where 90% of answers complete
  (80/120/150).

### E06/E07 — Phi-4-mini (parked, optional)

Not part of the first prototype; only run if revisiting deep mode. GGUF Q4_K_M
is in the repo docs/experiments E07; ONNX E06.

### E13 — cloned voice (last step)

Fine-tuned Piper; see `specs/experiments/E13-voz-clonada-piper.md`. Do after
the prototype numbers above.

## 3. Recording results

For every card that changes state:

1. Fill `Result` table with numbers (and JSON output path or link in `build/`).
2. Write `Decision` referencing the rule and update `specs/backlog.md` in the
   same commit.
3. If a decision changes design, add/update an ADR in `specs/decisions/` and
   sync `config/app.yaml` / `config/models.yaml`.

## Phase 1 checklist

- [ ] Pi reachable over SSH; `deploy/install-pi.sh` OK
- [ ] Models present: Gemma E2B + Whisper small (+ timing)
- [ ] E04 re-measured with real clips (Whisper small, fallback base)
- [ ] E05 cold/warm load + RSS + free RAM → `warm` flags, swap mode
- [ ] E03 TTS speed on Pi (`max_chars=140`, overlap)
- [ ] E01/E02 transport check on Pi (reopen ADR-0002 if session ≥1.5 s better)
- [ ] E08 bench matrix + end-to-end PTT turn → default slot + token cap
