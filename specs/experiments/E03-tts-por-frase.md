# E03 — Sentence-by-sentence TTS latency

- **Status:** done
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

Measured on Mac (3 runs per limit, median per sample, `moonshine-voice 0.1.6`,
24 kHz output, warmed up once per language; script: `scripts/exp_e03.py`):

| Limit | Worst `first_chunk_ms` | `chunk_ms_avg` | Pipelined `max_gap_ms` | Sequential `max_gap_ms` | Avg `total_ms` |
|---|---|---|---|---|---|
| 80 chars | 553.8 ms | 350.0 ms | 0.0 ms | 505.5 ms | 948.9 ms |
| 140 chars | 961.6 ms | 709.0 ms | 0.0 ms | 694.3 ms | 916.2 ms |
| 220 chars | 1244.5 ms | 908.0 ms | 0.0 ms | 0.0 ms | 908.0 ms |

Per-sample highlights at **140 chars**:
- `es_short` (1 chunk): `first_chunk_ms` = 543.9 ms
- `es_tech` (2 chunks): `first_chunk_ms` = 548.5 ms, `pipe_gap_ms` = 0.0 ms, `total_ms` = 1243.1 ms
- `en_guide` (1 chunk): `first_chunk_ms` = 961.6 ms

Sentence splitter edge cases verified in `tests/test_chunker.py`: Spanish `¿?` /
`¡!`, decimals (`3.14`, `2.5`, `10.30`), and abbreviations (`Dr.`, `a.m.`, `p.ej.`).

## Decision

- **Adopt `max_chars = 140`** as the TTS chunk limit (largest size with
  `first_chunk_ms <= 1000 ms` and pipelined `max_gap_ms <= 300 ms`).
- **Require overlapped synthesis + playback in M2:** purely sequential
  synthesis produces 505–694 ms gaps between chunks (> 300 ms), whereas
  synthesizing chunk `i+1` while chunk `i` plays reduces inter-chunk gap to
  **0.0 ms** because synthesis is much faster than audio duration on Mac.
  (Will re-check Pi 5 synthesis speed in E08.)
- Splitter implemented in `walkie/audio/chunker.py`.
