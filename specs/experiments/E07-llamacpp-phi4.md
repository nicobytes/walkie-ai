# E07 — Phi-4-mini via llama.cpp (control)

- **Status:** pending
- **Phase / needs:** Phase 1 — Pi 5 8 GB over SSH; GGUF Q4_K_M (~2.3 GB)
- **Question:** What is the baseline speed of Phi-4-mini on the Pi 5 with
  llama.cpp, and does it beat ONNX if E06 fails?
- **Hypothesis:** Q4_K_M decodes at ~2–3 tok/s and is a safe plan B for RAM
  (2.3 GB) and stability.
- **Method:** build or install llama.cpp on the Pi; run `llama-bench` with
  Q4_K_M at 4 threads; then run 5 prompts through a local server with a
  persistent session. Measure same metrics as E06.
- **Metrics:** `load_s`, `rss_gb`, `prefill_tok_s`, `decode_tok_s`, `ttft_ms`
- **Decision rule:**
  - E06 failed and this runs ≥ 2 tok/s → adopt llama.cpp for `phi4-mini`.
  - E06 failed and this is < 2 tok/s → drop `phi4-mini` from v1 slots and
    document it as out-of-scope.
- **Depends on:** E06
- **Unblocks:** Phi runtime fallback; risk register.
