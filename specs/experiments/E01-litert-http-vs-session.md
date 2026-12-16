# E01 — litert_http vs litert_session (Gemma 4 E2B)

- **Status:** pending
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

_Pending._

## Decision

_Pending._
