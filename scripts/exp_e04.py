#!/usr/bin/env python3
"""E04 — STT Spanish/English accuracy, cross-language behavior, and latency."""

from __future__ import annotations

import argparse
import math
import re
import statistics
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

ES_PROMPTS = [
    "Hola Walkie, ¿qué hora es en Tokio ahora mismo?",
    "Explícame en dos frases por qué el cielo se ve azul.",
    "Necesito una receta rápida de pasta con ajo y aceite de oliva.",
    "¿Cuántos gramos son tres cuartos de taza de harina?",
    "Cambia el tema y cuéntame un dato curioso sobre los pulpos.",
    "Resúmeme cómo funciona una batería de litio de forma sencilla.",
    "¿Cuál es la diferencia entre corriente alterna y continua?",
    "Dame tres ideas para regalar en un cumpleaños sin gastar mucho.",
    "Traduce al inglés: el tren sale dentro de diez minutos.",
    "¿Qué distancia hay aproximadamente entre Madrid y Barcelona?",
]

EN_PROMPTS = [
    "Hey Walkie, what time is it in London right now?",
    "Explain in two sentences why the ocean looks blue.",
    "Give me a quick idea for a healthy five minute breakfast.",
    "How many milliliters are in twelve fluid ounces?",
    "Tell me one surprising fact about deep sea creatures.",
    "Summarize how a lithium battery stores energy in simple terms.",
    "What is the difference between RAM and flash storage?",
    "Give me three quick stretches I can do at my desk.",
    "How far is San Francisco from Los Angeles by car?",
    "Remind me what the boiling point of water is in Celsius.",
]


def resample_audio(samples: np.ndarray, src_rate: int, dst_rate: int = 16000) -> np.ndarray:
    """Resample mono float32 audio to ``dst_rate`` using numpy interpolation."""
    if src_rate == dst_rate or samples.size == 0:
        return samples.astype(np.float32, copy=False)
    dst_len = max(1, int(round(samples.size * (dst_rate / float(src_rate)))))
    x_old = np.linspace(0.0, 1.0, num=samples.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=dst_len, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def _normalize_words(text: str) -> list[str]:
    return re.findall(r"[a-záéíóúüñ0-9]+", text.lower())


def _word_overlap(reference: str, hypothesis: str) -> float:
    ref = _normalize_words(reference)
    hyp = set(_normalize_words(hypothesis))
    if not ref:
        return 0.0
    hits = sum(1 for word in ref if word in hyp)
    return hits / len(ref)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, math.ceil((pct / 100.0) * len(ordered)) - 1)
    return ordered[max(0, idx)]


def _load_stt(lang: str) -> Any:
    from moonshine_voice import Transcriber, get_model_for_language

    model_path, model_arch = get_model_for_language(lang)
    recognizer: Any = Transcriber(model_path=model_path, model_arch=model_arch)
    # Warm up once on 0.5 s of silence.
    recognizer.transcribe_without_streaming(np.zeros(8000, dtype=np.float32), 16000)
    return recognizer


def _load_tts(lang: str) -> Any:
    from moonshine_voice import TextToSpeech

    tts: Any = TextToSpeech().language(lang)
    tts.load()
    return tts


def _transcribe(recognizer: Any, audio_16k: np.ndarray) -> tuple[str, float]:
    t0 = time.perf_counter()
    transcript: Any = recognizer.transcribe_without_streaming(audio_16k, 16000)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    text = " ".join(str(line.text).strip() for line in transcript.lines).strip()
    return text, dt_ms


def _load_whisper(model_size: str) -> Any:
    from walkie.audio.whisper import WhisperSTT

    stt = WhisperSTT(model_size=model_size, compute_type="int8", beam_size=1)
    stt.load()
    return stt


def _transcribe_whisper(stt: Any, audio_16k: np.ndarray, language: str) -> tuple[str, float]:
    t0 = time.perf_counter()
    text: str = stt.transcribe(audio_16k, 16000, language)
    dt_ms = (time.perf_counter() - t0) * 1000.0
    return text, dt_ms


def _read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        channels = wf.getnchannels()
        frames = wf.readframes(wf.getnframes())
    pcm: np.ndarray = np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0
    if channels > 1:
        pcm = np.reshape(pcm, (-1, channels)).mean(axis=1).astype(np.float32)
    return pcm, sr


def _build_synth_clips() -> list[tuple[str, str, np.ndarray, int]]:
    tts_es = _load_tts("es-es")
    tts_en = _load_tts("en-us")
    clips: list[tuple[str, str, np.ndarray, int]] = []
    for prompt in ES_PROMPTS:
        audio, sr = tts_es.synthesize(prompt)
        clips.append(("es", prompt, np.asarray(audio, dtype=np.float32), int(sr)))
    for prompt in EN_PROMPTS:
        audio, sr = tts_en.synthesize(prompt)
        clips.append(("en", prompt, np.asarray(audio, dtype=np.float32), int(sr)))
    return clips


def _build_dir_clips(wav_dir: Path) -> list[tuple[str, str, np.ndarray, int]]:
    clips: list[tuple[str, str, np.ndarray, int]] = []
    for lang in ("es", "en"):
        lang_dir = wav_dir / lang
        if not lang_dir.is_dir():
            continue
        for wav_path in sorted(lang_dir.glob("*.wav")):
            samples, sr = _read_wav(wav_path)
            clips.append((lang, wav_path.stem, samples, sr))
    return clips


def _evaluate(
    clips: list[tuple[str, str, np.ndarray, int]],
    backend: str,
    recognizers: dict[str, Any] | None,
    whisper: Any | None,
) -> None:
    latencies: dict[str, list[float]] = {"es": [], "en": []}
    same_overlaps: dict[str, list[float]] = {"es": [], "en": []}
    same_failures: dict[str, int] = {"es": 0, "en": 0}
    wrong_outputs: dict[str, list[str]] = {"es": [], "en": []}

    print(f"\n== backend: {backend} ==")
    print(f"{'lang':<4} {'dur_s':>5} {'same_ms':>8} {'overlap':>7} {'same_text'} | {'wrong_text'}")
    print("-" * 100)

    for lang, reference, raw_audio, src_rate in clips:
        other = "en" if lang == "es" else "es"
        audio_16k = resample_audio(raw_audio, src_rate, 16000)
        dur_s = audio_16k.size / 16000.0

        if backend.startswith("whisper"):
            assert whisper is not None
            same_text, same_ms = _transcribe_whisper(whisper, audio_16k, lang)
            wrong_text, _ = _transcribe_whisper(whisper, audio_16k, other)
        else:
            assert recognizers is not None
            same_text, same_ms = _transcribe(recognizers[lang], audio_16k)
            wrong_text, _ = _transcribe(recognizers[other], audio_16k)

        overlap = _word_overlap(reference, same_text)
        latencies[lang].append(same_ms)
        same_overlaps[lang].append(overlap)
        if not same_text or overlap < 0.5:
            same_failures[lang] += 1
        wrong_outputs[lang].append(wrong_text)

        print(
            f"{lang:<4} {dur_s:>5.2f} {same_ms:>8.1f} {overlap:>7.2f} "
            f"{same_text!r} | {other}={wrong_text!r}"
        )

    print("\nSummary:")
    for lang in ("es", "en"):
        lats = latencies[lang]
        if not lats:
            continue
        non_empty_wrong = sum(1 for item in wrong_outputs[lang] if len(item.split()) >= 3)
        print(
            f"  {lang}: n={len(lats)} p50={statistics.median(lats):.1f}ms "
            f"p95={_percentile(lats, 95):.1f}ms "
            f"avg_overlap={statistics.mean(same_overlaps[lang]):.2f} "
            f"failures={same_failures[lang]}/{len(lats)} "
            f"wrong_lang_plausible(>3w)={non_empty_wrong}/{len(lats)}"
        )


def run_e04(
    clips: list[tuple[str, str, np.ndarray, int]],
    backend: str = "moonshine",
    whisper_model: str = "small",
) -> None:
    if not clips:
        raise SystemExit("No clips found to evaluate.")

    if backend in ("moonshine", "both"):
        recognizers = {"es": _load_stt("es"), "en": _load_stt("en")}
        _evaluate(clips, "moonshine", recognizers, None)
    if backend in ("whisper", "both"):
        whisper = _load_whisper(whisper_model)
        _evaluate(clips, f"whisper-{whisper_model}", None, whisper)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run E04 Spanish/English STT evaluation")
    parser.add_argument(
        "--dir", type=Path, default=None, help="directory with es/*.wav and en/*.wav"
    )
    parser.add_argument(
        "--backend",
        choices=["moonshine", "whisper", "both"],
        default="moonshine",
        help="STT backend to evaluate",
    )
    parser.add_argument("--whisper-model", default="small", help="faster-whisper model size")
    args = parser.parse_args(argv)

    clips = _build_dir_clips(args.dir) if args.dir else _build_synth_clips()
    run_e04(clips, args.backend, args.whisper_model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
