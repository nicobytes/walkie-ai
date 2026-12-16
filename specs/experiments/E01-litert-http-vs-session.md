# E01 — litert_http vs litert_session (Gemma 4 E2B)

- **Status:** done
- **Phase / needs:** Phase 0 — Mac with `litert-lm` and `gemma4-e2b` imported
- **Question:** Which LiteRT-LM transport gives the lowest time-to-first-audio
  per turn for the same model?
- **Hypothesis:** `litert_session` (in-process `Conversation`, warm KV cache)
  wins because the persona is prefilled once instead of every turn.
- **Method:** same model, same persona, 5 fixed prompts, 2 consecutive turns per
  prompt. Run each transport 3 times, discard the first (warm-up). Record TTFT,
  prefill seconds, decode tok/s, total seconds for ~40 tokens, peak RSS.
  Implement inside `scripts/bench.py`.
- **Metrics:** `ttft_ms`, `prefill_s`, `decode_tok_s`, `total_40_tok_s`, `rss_mb`
- **Decision rule (not measured yet):**
  - `session` TTFT ≤ 2.5 s and ≥ 1.5 s better than `http` → adopt session (close ADR-0002 as B).
  - gain < 0.5 s, or session unstable across 3 runs → keep `litert_http` (ADR-0002 as A) and apply E02 persona cap.
  - session works but occasionally fails → hybrid worker with HTTP fallback (C).
- **Unblocks:** ADR-0002, `walkie/llm/` transport, M1 implementation choice.

## Result

Measured on Mac, **CPU backend for both transports** (`gemma4-e2b`,
`litert-lm 0.20.1`; `http` = `litert-lm serve` with model `gemma4-e2b,cpu`;
`session` = in-process `Engine` + one `Conversation` per dialogue). 5 dialogues
× 2 turns per run, 4 runs, run 0 discarded (n = 30 turns per row). Script:
`scripts/exp_e01.py`. Short persona ≈ 45 tokens.

| Transport | Turn | `ttft_ms` p50 | p95 | `total_s` p50 | `decode_tok_s` | `rss_mb` |
|---|---|---|---|---|---|---|
| session | 1st | 305 | 306 | 0.76 | 41.3 | 1366 |
| session | 2nd | 296 | 300 | 0.80 | 41.1 | 1366 |
| http | 1st | 1004 | 1064 | 1.43 | 41.5 | 1602 |
| http | 2nd | 295 | 305 | 0.78 | 41.6 | 1602 |

- First turn of a dialogue: session is **~0.7 s** faster. Second turn: **no
  difference** — `litert-lm serve` reuses the prompt prefix between requests,
  so it is *not* effectively stateless for a growing conversation.
- Averaged over all turns: 298 ms (session) vs 652 ms (http) = **0.35 s**.
- Decode ≈ 41 tok/s on both (chunk count is a proxy for tokens).
- No failures or instability observed in 3 measured runs × 2 transports.

## Decision

- Gain (0.35 s overall, 0.7 s on the first turn) is **< 0.5 s on average and
  far below the 1.5 s adoption bar** → **keep `litert_http`**; ADR-0002 closed
  as **A**.
- **Caveats:** Mac CPU decodes ~4–5× faster than the expected Pi 5, and prefill
  is ~650 tok/s here (see E02). The first-turn gap grows with prefill cost, so
  **E08 must repeat this comparison on the Pi** before M1 hard-codes the choice.
  Prefix reuse in `serve` should be re-checked there too (it is undocumented
  behaviour).
