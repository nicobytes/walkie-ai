# E02 — Prefill cost of persona length

- **Status:** done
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

Same setup as E01 (`scripts/exp_e01.py`, Mac CPU, `gemma4-e2b`, 3 measured runs
× 5 dialogues). Personas: short ≈ 45 tokens, long ≈ 526 tokens (estimate:
chars/4; the original ≈80 / ≈400 target was bracketed, not hit exactly).

| Transport | Persona | 1st turn `ttft_ms` p50 | 2nd turn `ttft_ms` p50 | 1st turn `total_s` p50 |
|---|---|---|---|---|
| http | short | 1004 | 295 | 1.43 |
| http | long | 1738 | 291 | 2.24 |
| session | short | 305 | 296 | 0.76 |
| session | long | 1036 | 293 | 1.56 |

- Long − short on `http`: **+734 ms** on the first turn → measured prefill
  ≈ **650 tok/s** on Mac CPU (≈ 480 extra tokens / 0.73 s).
- Prefill is paid **once per dialogue** on both transports: second-turn TTFT is
  ~295 ms regardless of persona length (`http` reuses the prefix; `session`
  keeps the KV cache). This confirms "prefill paid once" for session and shows
  it also holds for `http` in practice.

## Decision

- HTTP delta is **< 3 s** on the Mac → branch 2: persona budget ≤ 300 tokens
  allowed; session optional.
- **Provisional cap: keep the persona at ≤ 150 tokens until E08.** The Pi 5 is
  expected to prefill at ~30–45 tok/s (≈ 15–20× slower than this Mac): a
  400-token persona would cost ~9–13 s on the first turn after RESET, which
  the Mac measurement cannot rule out. E08 must re-measure first-turn TTFT per
  persona length on the Pi and then set the final cap.
- Not yet done: `walkie/persona.py` still only enforces `MAX_PROMPT_CHARS =
  4000` (~1000 tokens). Tighten it in M2 once E08 gives the Pi number.
