# Handoff: Phase 0 done → Phase 1 (Pi 5 over SSH)

_Written 2026-12-16 at the end of Phase 0. Read this first, then
`specs/backlog.md`._

## Where the project stands

Phase 0 (Mac only) is **complete**: E01–E04 are `done` with numbers and
decisions in their cards. M0 boilerplate (daemon, state machine, mocks, config,
persona build, tests) exists; no real audio/LLM backend is wired into the
daemon yet (that is M1).

### Decisions taken in Phase 0

| Exp | Decision | Where |
|---|---|---|
| E01 | Keep `litert_http` (ADR-0002 = A). Session gains only 0.35 s avg / 0.7 s on a dialogue's first turn; `litert-lm serve` reuses the prompt prefix on later turns. | `specs/decisions/0002-sesion-vs-http.md` |
| E02 | Persona prefill is paid once per dialogue. Mac prefill ≈ 650 tok/s. Provisional persona cap **150 tokens** until measured on the Pi. | `specs/experiments/E02-*.md` |
| E03 | TTS chunk limit `max_chars = 140`; synthesis of chunk *i+1* must overlap playback of chunk *i* (sequential gives 505–694 ms gaps). Splitter: `walkie/audio/chunker.py`. | `specs/experiments/E03-*.md` |
| E04 | No language auto-detect (wrong-language recognizer returns plausible text 20/20). Language is manual (LANG button, default `es`), announced by voice. STT p50 0.12 s (es) / 0.18 s (en) on Mac. | `specs/experiments/E04-*.md` |

## What Phase 1 must do (E05–E08, Pi 5 8 GB, SSH only)

Order: **E05 → E06 → (E07 only if E06 fails) → E08**. Each card has its own
method, metrics and decision rule; follow rule 2/3 of `specs/README.md` (rule
first, no result → no decision). Update the card **and** the `backlog.md` row
in the same commit.

**Phase 0 numbers that are Mac-only and MUST be re-checked on the Pi** (this is
the main reason Phase 1 matters):

1. **ADR-0002 (transport).** Pi prefill is expected at ~30–45 tok/s (≈15–20×
   slower than the Mac). Re-run the E01 comparison (`scripts/exp_e01.py`) on
   the Pi. If session beats http by ≥ 1.5 s on the first turn, reopen the ADR
   (adopt B or hybrid C).
2. **Persona cap.** Measure first-turn TTFT vs persona length (≈45 / ≈150 /
   ≈400 tokens) on the Pi, then set the final cap and enforce it in
   `walkie/persona.py` (today it only enforces `MAX_PROMPT_CHARS = 4000`).
3. **TTS speed.** E03's "synthesis is much faster than playback, so overlap gives
   0 ms gap" was measured on the Mac. Re-run `scripts/exp_e03.py` on the Pi
   (fold it into E08's end-to-end loop).
4. **STT.** E04 used TTS-synthesized clips. Repeat with real mic recordings:
   `scripts/exp_e04.py --dir <dir>` with `es/*.wav` and `en/*.wav` (needs the
   audio hardware, so Phase 2 / E09 is the natural slot; latency should also
   be re-measured on the Pi).

## Tooling you can reuse

| Script | Purpose | Notes |
|---|---|---|
| `scripts/exp_e01.py` | E01+E02: session vs http TTFT, persona prefill, RSS | Mac CPU. `--runs N` (run 0 discarded), `--transport`, `--personas`. Start from this for the real `scripts/bench.py` (still a `--list` skeleton). Uses port 9391 and `~/.litert-lm/models/gemma4-e2b/model.litertlm`. |
| `scripts/exp_e03.py` | E03 chunk-size / gap benchmark | `moonshine-voice` TTS. |
| `scripts/exp_e04.py` | E04 STT es/en + cross-language | Synthetic clips by default, `--dir` for real ones. |
| `walkie/audio/chunker.py` + `tests/test_chunker.py` | Sentence splitter (`max_chars=140`) | Not yet wired into `walkie/app.py` (M2). |

Run everything through `uv run …` (`just check` = pytest + basedpyright strict;
also run `uv run ruff check` and `uv run ruff format --check`).

## Gotchas learned

- `litert-lm serve` accepts `model="<id>,<backend>[,<max_tokens>]"`, e.g.
  `gemma4-e2b,cpu`. Pin the backend explicitly when comparing transports.
- In-process API: `litert_lm.Engine(path, backend=litert_lm.Backend.CPU())` →
  `engine.create_conversation(system_message=…, max_output_tokens=…)` →
  `conversation.send_message_async(text)` yields messages whose text lives in
  `content[*].text` (`type == "text"`). Streamed chunks ≈ tokens (a proxy).
- Chunk counts are a token proxy and persona sizes are `chars/4` estimates;
  use `Conversation.token_count()` if exact numbers matter.
- **License:** `moonshine-voice` prints "non-commercial Moonshine Community
  License" for the models it loads, while this repo is Apache-2.0. Not
  addressed yet; decide before anything is distributed (see `NOTICE`).
- `deploy/install-pi.sh` is a draft (no audio overlay, GPIO, or model
  download). E05–E08 will need the model download steps added there.
- I do not have Pi access details (hostname/user/SSH key) — they are not in the
  repo. Ask the owner, and keep them out of the repo.

## Open items not tied to an experiment

- `walkie/persona.py` formatting was left as-is (ruff would reflow one dict
  comprehension); unrelated to Phase 0.
- `config/models.yaml` slot sizes/speeds are still estimates until E05/E08.
- `justfile` `bench` recipe only lists planned benchmarks.

## Repo state at handoff

Nothing from Phase 0 is committed. Uncommitted:

- modified: `pyproject.toml` (`reportMissingTypeStubs = false`), `specs/backlog.md`,
  `specs/decisions/0002-sesion-vs-http.md`, `specs/experiments/E01…E04`
- new: `scripts/exp_e01.py`, `scripts/exp_e03.py`, `scripts/exp_e04.py`,
  `walkie/audio/chunker.py`, `tests/test_chunker.py`, `docs/handoff-phase1.md`

State at handoff: 40 tests pass, ruff clean, basedpyright strict 0 errors.
