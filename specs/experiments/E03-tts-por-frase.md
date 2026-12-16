# E03 — Sentence-by-sentence TTS latency

- **Status:** pending
- **Phase / needs:** Phase 0 — Mac with `moonshine-voice`
- **Question:** How fast can playback start after the first sentence is
  available, and which chunk size keeps gaps between sentences inaudible?
- **Hypothesis:** first-chunk synthesis ≤ 1.0 s; chunking at ~140 chars avoids
  audible gaps while keeping the first chunk fast.
- **Method:** take 3 sample answers (2–3 sentences, es and en). Split into
  chunks at 80 / 140 / 220 char limits. Synthesize chunks sequentially with
  `moonshine-voice`. Measure first-chunk time, per-chunk time, total, and
  chunk gap. Also test the sentence splitter against punctuation edge cases
  (`¿?`, `¡!`, decimals, abbreviations).
- **Metrics:** `first_chunk_ms`, `chunk_ms_avg`, `max_gap_ms`, `total_ms`
- **Decision rule:**
  - pick the largest chunk size whose first chunk is ≤ 1.0 s and max gap ≤ 300 ms.
  - if even 80-char chunks exceed 1.0 s → pre-synthesize while waiting and
    raise the first-audio target to 4 s (update `000-objective.md`).
- **Unblocks:** sentence splitter + TTS queue design (M2), E08 latency budget.

## Result

_Pending._

## Decision

_Pending._
