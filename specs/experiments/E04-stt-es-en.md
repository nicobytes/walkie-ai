# E04 — STT Spanish / English accuracy and latency

- **Status:** done
- **Phase / needs:** Phase 0 — Mac with `moonshine-voice`; 10 own clips per language
- **Question:** Which language strategy works without a screen and without a
  separate language-detect model?
- **Hypothesis:** each Moonshine language recognizer works well only in its own
  language (≤ 0.8 s for a 5 s clip); the wrong-language recognizer returns
  empty or clearly broken text.
- **Method:** record 10 realistic PTT clips per language (2–6 s, normal
  distance, quiet and noisy). Transcribe each with the `es` and `en`
  recognizers. Measure latency and note failures by hand. Also test 16 kHz
  resampling path end to end.
- **Metrics:** `latency_ms_p50`, `latency_ms_p95`, `clear_failures/10`,
  `cross_language_garbage_rate`
- **Decision rule:**
  - wrong-language recognizer fails cleanly (empty/short/garbage) → auto-retry:
    try active language, if empty retry the other; LANG button overrides.
  - wrong-language recognizer produces plausible wrong text → no auto-detect:
    language is manual only (LANG button, default `es`), announce the change by voice.
- **Unblocks:** language handling in `walkie/app.py` (M2), `app.yaml` language list.

## Result

Measured on Mac (`moonshine-voice 0.1.6`, both recognizers warmed up; 10 clips
per language; script: `scripts/exp_e04.py`). **Caveat:** clips were synthesized
with moonshine TTS (24 kHz, resampled to 16 kHz), not recorded with a real mic
in quiet/noisy rooms. Re-run with `--dir <clips>` (`es/*.wav`, `en/*.wav`)
before M2 ships; the latency and cross-language findings are the robust part.

| Lang | `latency_ms_p50` | `latency_ms_p95` | `clear_failures/10` | avg word overlap | wrong-lang output ≥3 words |
|---|---|---|---|---|---|
| es | 121.0 | 133.4 | 0 | 0.91 | 10/10 |
| en | 183.3 | 213.0 | 0 | 0.97 | 10/10 |

- Latency is far below the 0.8 s target (3–5 s clips).
- The wrong-language recognizer never fails cleanly. Spanish audio through `en`
  gives plausible English-looking text (`'I need a quick recipe of pasta with
  ajó...'`); English audio through `es` gives phonetic Spanish-ish garbage
  (`'Exply in and tous and chances...'`). An empty/short-output check cannot
  tell wrong from right.

## Decision

- **No auto-detect / no auto-retry.** Language is manual only: LANG button,
  default `es`, with a spoken confirmation of the change (decision rule branch
  2). `app.yaml` keeps an explicit language list.
- Latency is not a constraint on this axis, so one recognizer per active
  language is enough; only load the other on LANG switch.
- Follow-up: repeat with real mic clips (`--dir`) in Phase 2 (E09).
