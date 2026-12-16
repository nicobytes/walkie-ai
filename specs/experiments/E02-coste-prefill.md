# E02 — Prefill cost of persona length

- **Status:** pending
- **Phase / needs:** Phase 0 — Mac with `litert-lm` (runs after E01)
- **Question:** How many seconds per turn does persona length add over a
  stateless HTTP backend?
- **Hypothesis:** ~30–45 tok/s prefill means a 400-token persona adds ~9–13 s
  per turn over HTTP; an 80-token persona adds ~2–3 s.
- **Method:** stateless `litert_http`, `gemma4-e2b`, two personas (≈80 and
  ≈400 tokens), 5 fixed prompts each. Measure TTFT and total for a 40-token
  answer. Repeat with `litert_session` from E01 to confirm prefill is paid once.
- **Metrics:** `ttft_ms`, `prefill_s`, `total_s`
- **Decision rule:**
  - HTTP delta (400 vs 80) ≥ 3 s → persona budget ≤ 150 tokens AND persistent session required.
  - delta < 3 s → persona budget ≤ 300 tokens allowed; session optional.
- **Unblocks:** persona length limit in `config/persona.yaml` (enforced in
  `walkie/persona.py`), ADR-0002 confirmation.

## Result

_Pending._

## Decision

_Pending._
