# 0002 — Persistent LLM session vs stateless HTTP

- **Status:** Accepted — option A (`litert_http`), provisional until E08 on the Pi
- **Date:** 2026-12-16

## Context

`litert-lm serve` exposes an OpenAI-compatible HTTP endpoint. On a Pi 5,
prefill runs at roughly 30–45 tok/s while decode runs at roughly 7–10 tok/s.
If the system prompt (persona) is re-sent on every request without a warm KV
cache, a 300–400-token persona costs ~10–13 s **before the first word**, every
turn. That would dominate total turn latency.

`litert_lm_api` exposes `Engine` → `Conversation`, where a conversation keeps
its KV state across turns and the persona is prefilled once.

## Options

| Option | Pros | Cons |
|---|---|---|
| A. `litert_http` (`litert-lm serve`, SSE) | documented, simple, process isolation | stateless: persona re-prefilled per request |
| B. `litert_session` (in-process Python API, worker process) | warm KV cache, lowest TTFT | under-documented API surface, more moving parts |
| C. Hybrid: worker per model, session by default, HTTP fallback | best latency with a clean fallback | most code |

## Decision rule (from E01)

E01 measures both transports with `gemma4-e2b`, 5 fixed prompts, 2-turn
conversation, on a Mac:

- If B's time-to-first-token is **≤ 2.5 s** and at least **1.5 s better than
  A**, adopt **B** (worker per model with a persistent session).
- If the gain is **< 0.5 s**, or B is unstable, adopt **A** and enforce the
  short persona from E02.
- If B works but is flaky, adopt **C**.

## Status

Closed as **A** by E01 on the Mac (see `experiments/E01-litert-http-vs-session.md`):
session gained 0.35 s on average (0.7 s on the first turn of a dialogue) and
nothing on later turns, because `litert-lm serve` reuses the prompt prefix.
Re-verify on the Pi in E08 (prefill is ~15–20× slower there, so the first-turn
gap may exceed the 1.5 s adoption bar); reopen this ADR if it does.
