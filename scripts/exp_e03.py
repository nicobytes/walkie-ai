#!/usr/bin/env python3
"""E03 — Sentence-by-sentence TTS latency measurement with moonshine-voice."""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from walkie.audio.chunker import chunk_text  # noqa: E402

SAMPLES: list[tuple[str, str, str]] = [
    (
        "es_short",
        "es-es",
        "Listo, te escucho claro. La batería está al ochenta por ciento. ¿En qué te ayudo hoy?",
    ),
    (
        "es_tech",
        "es-es",
        (
            "La Raspberry Pi 5 corre Gemma 4 de forma local a 3.14 GHz sin internet. "
            "El Dr. López probó el botón PTT, y el audio salió por el altavoz "
            "en menos de un segundo. ¡Funciona de maravilla!"
        ),
    ),
    (
        "en_guide",
        "en-us",
        (
            "Copy that, loud and clear. Hold the button while you speak, then release to send. "
            "I keep answers brief so they sound natural over the radio."
        ),
    ),
]


def _load_tts(lang: str) -> Any:
    from moonshine_voice import TextToSpeech

    tts: Any = TextToSpeech().language(lang)
    tts.load()
    # Warm up ONNX Runtime once per language before measuring.
    warmup = "Hola." if lang.startswith("es") else "Hello."
    tts.synthesize(warmup)
    return tts


def run_e03(chunk_sizes: list[int], runs: int) -> None:
    engines = {lang: _load_tts(lang) for lang in ("es-es", "en-us")}
    print(
        f"{'limit':>5} {'sample':<10} {'chunks':>6} {'first_ms':>9} {'avg_ms':>8} "
        f"{'pipe_gap_ms':>11} {'seq_gap_ms':>10} {'total_ms':>9}"
    )
    print("-" * 78)

    for limit in chunk_sizes:
        firsts: list[float] = []
        avgs: list[float] = []
        pipe_gaps: list[float] = []
        seq_gaps: list[float] = []
        totals: list[float] = []

        for sample_id, lang, text in SAMPLES:
            tts = engines[lang]
            chunks = chunk_text(text, max_chars=limit)
            run_firsts: list[float] = []
            run_avgs: list[float] = []
            run_pipe_gaps: list[float] = []
            run_seq_gaps: list[float] = []
            run_totals: list[float] = []

            for _ in range(runs):
                synth_ms_list: list[float] = []
                audio_ms_list: list[float] = []
                t_start = time.perf_counter()
                for chunk in chunks:
                    t0 = time.perf_counter()
                    audio, sr = tts.synthesize(chunk)
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    dur_ms = (len(audio) / float(sr)) * 1000.0
                    synth_ms_list.append(dt_ms)
                    audio_ms_list.append(dur_ms)
                total_ms = (time.perf_counter() - t_start) * 1000.0

                # Pipelined gap: synthesizing chunk i while chunk i-1 is playing.
                p_gaps = [
                    max(0.0, synth_ms_list[i] - audio_ms_list[i - 1]) for i in range(1, len(chunks))
                ]
                s_gaps = synth_ms_list[1:]

                run_firsts.append(synth_ms_list[0])
                run_avgs.append(statistics.mean(synth_ms_list))
                run_pipe_gaps.append(max(p_gaps) if p_gaps else 0.0)
                run_seq_gaps.append(max(s_gaps) if s_gaps else 0.0)
                run_totals.append(total_ms)

            f_med = statistics.median(run_firsts)
            a_med = statistics.median(run_avgs)
            pg_med = statistics.median(run_pipe_gaps)
            sg_med = statistics.median(run_seq_gaps)
            t_med = statistics.median(run_totals)

            firsts.append(f_med)
            avgs.append(a_med)
            pipe_gaps.append(pg_med)
            seq_gaps.append(sg_med)
            totals.append(t_med)

            print(
                f"{limit:>5} {sample_id:<10} {len(chunks):>6} "
                f"{f_med:>9.1f} {a_med:>8.1f} {pg_med:>11.1f} {sg_med:>10.1f} {t_med:>9.1f}"
            )

        print(
            f"{limit:>5} {'SUMMARY':<10} {'-':>6} "
            f"{max(firsts):>9.1f} {statistics.mean(avgs):>8.1f} "
            f"{max(pipe_gaps):>11.1f} {max(seq_gaps):>10.1f} {statistics.mean(totals):>9.1f}"
        )
        print("-" * 78)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run E03 sentence-by-sentence TTS benchmark")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--limits", type=int, nargs="+", default=[80, 140, 220])
    args = parser.parse_args(argv)
    run_e03(args.limits, args.runs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
