# E08 — Full bench matrix and default model decision

- **Status:** pending
- **Phase / needs:** Phase 1 — Pi 5 over SSH; consumes E01–E07 results
- **Question:** Which slot should be the default, and what token cap keeps
  turns short enough to feel like a walkie-talkie?
- **Hypothesis:** `gemma4-e2b` is the best default; `gemma3-1b` is the fast
  fallback; `phi4-mini` only as deep mode. 150-token cap fits in ≤ 6–8 s
  including STT and first-sentence TTS.
- **Method:** run `scripts/bench.py` on the Pi for every slot/runtime pair
  that passed E01–E07. Metrics: cold/warm load, TTFT, decode tok/s, total for
  1/2/3 sentences, RSS, swap time. Then run one real end-to-end PTT loop per
  slot (STT + LLM + sentence TTS) and record time-to-first-audio and total.
- **Metrics table:** one row per candidate slot.
- **Decision rule:**
  - default = highest quality slot whose end-to-end time-to-first-audio ≤ 3 s and total ≤ 8 s for 2 sentences.
  - if no slot meets 3 s → default = fastest slot, update target in `000-objective.md` with evidence.
  - cap `max_answer_tokens` at the smallest value where 90% of answers are complete (compare 80/120/150).
- **Depends on:** E01–E07
- **Unblocks:** `config/app.yaml` `llm.default_model`, persona `max_tokens`,
  `config/models.yaml` `warm` flags, M5 model manager.
