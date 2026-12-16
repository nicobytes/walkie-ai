# E04 — STT Spanish / English accuracy and latency

- **Status:** pending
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

_Pending._

## Decision

_Pending._
