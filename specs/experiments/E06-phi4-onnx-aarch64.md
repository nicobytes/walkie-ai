# E06 — Phi-4-mini ONNX Runtime GenAI on aarch64

- **Status:** pending
- **Phase / needs:** Phase 1 — Pi 5 8 GB over SSH
- **Question:** Can `onnxruntime-genai` run `Phi-4-mini-instruct-onnx`
  (`cpu-int4-rtn-block-32`) on the Pi 5, and how fast is it?
- **Hypothesis:** a linux_aarch64 wheel exists (or is easy to install); int4
  Phi-4-mini (~2.5 GB) decodes at ~2–4 tok/s; total turn is slower than Gemma
  but usable for "deep" mode.
- **Method:** on the Pi: `pip install onnxruntime-genai`; download the int4
  CPU ONNX model; write a tiny token-loop script with persistent KV cache;
  run 5 fixed prompts. Measure load time, RSS, prefill, TTFT, decode tok/s.
  If no wheel: try build from source (record time spent) — stop after 2 h.
- **Metrics:** `install_ok`, `load_s`, `rss_gb`, `prefill_tok_s`, `decode_tok_s`, `ttft_ms`
- **Decision rule:**
  - installs AND int4 RSS ≤ 3.5 GB → keep `onnx_genai` runtime for `phi4-mini`.
  - installs but decode < 1.5 tok/s → mark slot `deep` only with spoken warning,
    or drop it if E08 shows it breaks the ≤ 45 s swap target.
  - cannot install in ≤ 2 h → fall back to E07 (llama.cpp).
- **Unblocks:** Phi runtime choice; `models.yaml` `runtime: onnx_genai`;
  note that `litertlm` q8 (3.9 GB) is the same-runtime but heavier alternative.
