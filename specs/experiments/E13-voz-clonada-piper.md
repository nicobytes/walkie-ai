# E13 — Custom cloned voice on Pi: fine-tuned Piper (last step)

- **Status:** pending
- **Phase / needs:** last voice step — train on Mac/GPU (or Colab) + Pi 5 8 GB for inference; 30–60 min clean owner voice dataset (with consent)
- **Question:** Can a Piper voice fine-tuned on the owner's voice run in real time on the
  Pi 5 alongside Gemma + Whisper as an optional cloned voice?
- **Hypothesis:** Piper VITS (~20–30M params) runs at RTF ~0.07–0.1 and ~150–300 MB RSS
  on Pi CPU. Similarity should be good with 30–60 min of clean speech; naturalness may
  stay below Kokoro `kokoro_em_alex`, so this is an optional voice, not necessarily the
  default.
- **Context / parked alternatives:** zero-shot Qwen3-TTS 0.6B (~1.3 GB int8, CPU RTF
  ~1.5–3×) is too slow for the ≤3 s first-audio target; VoxCPM2 (~2B, ~8 GB VRAM,
  RTF 0.13–0.3 on RTX 4090) does not fit the Pi. ZipVoice inside `moonshine-voice`
  (0.1B) can be a quick check before training. Fine-tuned Piper is the realistic path
  for a cloned voice on Pi 5 8 GB.
- **Method:**
  1. Record 30–60 min of clean, expressive Spanish (and some English) speech; split
     train/validation; check transcription.
  2. Fine-tune a Piper checkpoint (e.g. `es_ES`/`es_MX` base) on Mac/GPU/Colab; export
     ONNX + config.
  3. Add `PiperTTS` backend behind `TTSBackend` and select it as optional voice in
     `config/app.yaml` (keeps Kokoro default).
  4. On Mac then Pi: synthesize 10 fixed prompts (2 languages); measure load/RSS,
     first-chunk latency, RTF, playback gaps; run STT WER on outputs and a short
     naturalness/similarity listening score.
  5. Check coexistence with Gemma E2B + Whisper small under 8 GB RAM.
- **Metrics:** `train_min`, `dataset_min`, `load_s`, `rss_mb`, `rtf_cpu`,
  `first_audio_ms`, `stt_wer_pct`, `naturalness_1_5`, `similarity_1_5`
- **Decision rule (before measuring):**
  - On Pi: `rtf_cpu ≤ 0.25`, `first_audio_ms ≤ 800` for the first 140-char chunk,
    `rss_mb ≤ 400`, and owner accepts naturalness/similarity → ship as optional
    cloned voice (`voice_profile: cloned` in config).
  - RTF > 0.5 or first audio > 1.5 s → not usable for walkie; keep Kokoro/Piper
    stock voices and ship cloned audio only as pre-rendered fixed phrases.
  - Quality clearly worse than Kokoro → keep Kokoro default and document E13 closed.
- **Depends on:** E03, E04, E08
- **Unblocks:** optional cloned-voice profile; `PiperTTS` backend; final voice
  selection for v1.

## Result

_Pending (last voice step; do after prototype measurements on the Pi)._

## Decision

_Pending._
