#!/usr/bin/env python3
"""Replay a WAV file through STT -> streaming LLM -> sentence TTS with timings."""

from __future__ import annotations

import argparse
import json
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from walkie.audio.chunker import StreamingChunker  # noqa: E402
from walkie.audio.resample import resample_audio  # noqa: E402
from walkie.audio.stt import MoonshineSTT, STTBackend  # noqa: E402
from walkie.audio.tts import MoonshineTTS  # noqa: E402
from walkie.audio.whisper import WhisperSTT  # noqa: E402
from walkie.config import load_config  # noqa: E402
from walkie.llm.litert_http import LitertHttpBackend  # noqa: E402

STT_RATE = 16000
TTS_CHUNK_MAX_CHARS = 140


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sample_rate = wf.getframerate()
        channels = wf.getnchannels()
        width = wf.getsampwidth()
        frames = wf.readframes(wf.getnframes())
    if width != 2:
        raise ValueError(f"expected 16-bit PCM WAV, got {width * 8}-bit: {path}")
    pcm = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        pcm = np.reshape(pcm, (-1, channels)).mean(axis=1).astype(np.float32)
    return resample_audio(pcm, sample_rate, STT_RATE), STT_RATE


def write_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    scaled = np.asarray(samples, dtype=np.float32)
    clipped: np.ndarray = np.minimum(np.maximum(scaled, -1.0), 1.0)
    pcm: np.ndarray = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def run_replay(
    wav_path: Path,
    config_dir: Path,
    language: str,
    out_path: Path | None,
) -> dict[str, Any]:
    config = load_config(config_dir)
    slot = config.models.get(config.app.default_model)
    if slot.runtime != "litert_http":
        raise SystemExit(
            f"slot {slot.id!r} uses runtime {slot.runtime!r}; replay needs litert_http"
        )

    samples, sample_rate = read_wav(wav_path)
    stt: STTBackend
    if config.app.stt_config.backend == "whisper":
        stt = WhisperSTT(
            model_size=config.app.stt_config.model,
            compute_type=config.app.stt_config.compute_type,
            beam_size=config.app.stt_config.beam_size,
        )
    else:
        stt = MoonshineSTT(
            languages=tuple(lang.stt for lang in config.app.languages),
            keyterms={lang.code: lang.keyterms for lang in config.app.languages},
        )
    tts = MoonshineTTS(
        voices={lang.code: lang.tts for lang in config.app.languages},
        voice_ids={lang.code: lang.voice for lang in config.app.languages if lang.voice},
        sample_rate=config.app.audio.sample_rate,
        speed=config.app.audio.tts_speed,
    )
    llm = LitertHttpBackend(
        model=slot.model,
        port=config.app.llm_port,
        max_tokens=config.app.limits.max_answer_tokens,
    )

    t_all = time.perf_counter()
    try:
        stt.load()
        t0 = time.perf_counter()
        transcript = stt.transcribe(samples, sample_rate, language).strip()
        stt_ms = (time.perf_counter() - t0) * 1000.0
        print(f"user: {transcript}")

        tts.load()
        messages = [
            {"role": "system", "content": config.persona.prompt},
            {"role": "user", "content": transcript},
        ]
        llm.load()
        t_llm = time.perf_counter()
        first_token_s: float | None = None
        chunker = StreamingChunker(TTS_CHUNK_MAX_CHARS)
        chunks: list[str] = []
        streamed: list[str] = []

        def on_token(token: str) -> None:
            nonlocal first_token_s
            if first_token_s is None:
                first_token_s = time.perf_counter() - t_llm
            streamed.append(token)
            chunks.extend(chunker.feed(token))

        reply = llm.chat(messages, on_token=on_token)
        chunks.extend(chunker.flush())
        llm_total_ms = (time.perf_counter() - t_llm) * 1000.0
        llm_ttft_ms = (first_token_s or 0.0) * 1000.0
        if not chunks and reply.strip():
            chunks = [reply.strip()]
        print(f"assistant: {reply.strip()}")

        t_tts = time.perf_counter()
        first_synth_s: float | None = None
        pieces: list[np.ndarray] = []
        out_rate = config.app.audio.sample_rate
        for chunk in chunks:
            t_chunk = time.perf_counter()
            audio, out_rate = tts.synthesize(chunk, language)
            synth_ms = (time.perf_counter() - t_chunk) * 1000.0
            if first_synth_s is None:
                first_synth_s = time.perf_counter() - t_tts
            pieces.append(audio)
            print(f"  tts {synth_ms:7.1f} ms  {len(audio) / float(out_rate):5.2f} s  {chunk!r}")
        tts_total_ms = (time.perf_counter() - t_tts) * 1000.0
        if out_path is not None and pieces:
            write_wav(out_path, np.concatenate(pieces), out_rate)
    finally:
        llm.close()

    summary: dict[str, Any] = {
        "wav": str(wav_path),
        "language": language,
        "stt_ms": round(stt_ms, 1),
        "llm_ttft_ms": round(llm_ttft_ms, 1),
        "llm_total_ms": round(llm_total_ms, 1),
        "tts_chunks": len(chunks),
        "tts_first_ms": round((first_synth_s or 0.0) * 1000.0, 1),
        "tts_total_ms": round(tts_total_ms, 1),
        "total_ms": round((time.perf_counter() - t_all) * 1000.0, 1),
    }
    print(json.dumps(summary, indent=2))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="replay a WAV through the walkie pipeline")
    parser.add_argument("wav", nargs="?", help="path to a 16 kHz mono WAV file")
    parser.add_argument("--config-dir", default=str(REPO_ROOT / "config"))
    parser.add_argument("--lang", default=None, help="language code (default from app.yaml)")
    parser.add_argument("--out", type=Path, default=None, help="write synthesized reply WAV here")
    args = parser.parse_args(argv)
    wav_path = Path(args.wav) if args.wav else None
    if wav_path is None:
        parser.error("a WAV path is required")
    if not wav_path.is_file():
        parser.error(f"file not found: {wav_path}")
    config = load_config(Path(args.config_dir))
    run_replay(
        wav_path,
        Path(args.config_dir),
        args.lang or config.app.default_language,
        args.out,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
