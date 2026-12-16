#!/usr/bin/env python3
"""Benchmark harness: E01/E02 (transport + persona), E03 (TTS chunks), E08 (slots).

Runs against the configured backends without requiring hardware. On the Pi,
use it for E05/E06/E07/E08: one row per slot/runtime, JSON exportable with
``--json-out``.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import exp_e03  # noqa: E402
from scripts.exp_e01 import (  # noqa: E402
    DIALOGUES,
    PERSONA_LONG,
    PERSONA_SHORT,
)
from scripts.replay import read_wav  # noqa: E402
from walkie.__main__ import build_app  # noqa: E402
from walkie.config import Config, ModelSlot, load_config  # noqa: E402
from walkie.hw.base import InputEvent, NullInput  # noqa: E402
from walkie.llm.backend import LLMBackend  # noqa: E402
from walkie.llm.litert_http import LitertHttpBackend  # noqa: E402
from walkie.llm.litert_session import LitertSessionBackend  # noqa: E402
from walkie.llm.llama_cpp import LlamaCppBackend  # noqa: E402
from walkie.llm.onnx_genai import OnnxGenAiBackend  # noqa: E402

PLANNED = [
    ("E01", "litert_http vs litert_session with gemma4-e2b"),
    ("E02", "prefill cost of persona length (short vs long)"),
    ("E03", "sentence-by-sentence TTS latency (Moonshine)"),
    ("E08", "full model/slot matrix on the Pi"),
]


@dataclass
class TurnSample:
    turn_index: int
    ttft_ms: float
    total_s: float
    chunks: int


@dataclass
class BenchRow:
    runtime: str
    label: str
    persona: str
    turn: str
    status: str
    load_s: float
    ttft_p50_ms: float
    ttft_p95_ms: float
    total_p50_s: float
    decode_tok_s: float
    rss_gb: float
    n: int


@dataclass
class E2ERow:
    runtime: str
    label: str
    status: str
    load_s: float
    first_audio_p50_s: float
    first_audio_p95_s: float
    total_p50_s: float
    n: int
    reply: str


class _BenchAudio:
    """No-hardware AudioIO: replays a WAV capture and simulates playback."""

    name = "bench"

    def __init__(self, samples: np.ndarray, sample_rate: int = 16000) -> None:
        self._samples = np.asarray(samples, dtype=np.float32)
        self._sample_rate = sample_rate
        self.release_time: float | None = None
        self.first_audio_time: float | None = None
        self.done_time: float | None = None

    def reset(self) -> None:
        self.release_time = None
        self.first_audio_time = None
        self.done_time = None

    def record_start(self) -> None:
        return None

    def record_stop(self) -> np.ndarray:
        self.release_time = time.perf_counter()
        return self._samples

    def play(self, samples: np.ndarray, sample_rate: int) -> None:
        now = time.perf_counter()
        if self.first_audio_time is None:
            self.first_audio_time = now
        audio = np.asarray(samples, dtype=np.float32)
        if audio.size > 0 and sample_rate > 0:
            time.sleep(float(audio.size) / float(sample_rate))
        self.done_time = time.perf_counter()

    def stop_playback(self) -> None:
        return None


def run_e08_e2e(
    config: Config,
    slots: Sequence[str] | None,
    runtime_override: str | None,
    wav_path: Path,
    language: str | None,
    runs: int,
) -> list[E2ERow]:
    samples, sample_rate = read_wav(wav_path)
    selected = [slot for slot in config.models.slots if slots is None or slot.id in set(slots)]
    rows: list[E2ERow] = []
    for slot in selected:
        runtime = runtime_override or slot.runtime
        cfg = replace(config, app=replace(config.app, default_model=slot.id))
        if language:
            cfg = replace(cfg, app=replace(cfg.app, default_language=language))
        app = None
        try:
            app = build_app(cfg, runtime)
            audio = _BenchAudio(samples, sample_rate)
            app.audio = audio
            app.input = NullInput()
            t0 = time.perf_counter()
            app.start()
            load_s = time.perf_counter() - t0
            firsts: list[float] = []
            totals: list[float] = []
            reply = ""
            for run in range(runs):
                audio.reset()
                app.handle(InputEvent("ptt_press"))
                app.handle(InputEvent("ptt_release"))
                if not app.wait_for_idle(180.0):
                    raise RuntimeError("e2e turn timed out")
                if app.state.value == "error":
                    raise RuntimeError("e2e turn failed")
                reply = app.last_reply
                if run == 0:
                    continue
                if (
                    audio.release_time is None
                    or audio.first_audio_time is None
                    or audio.done_time is None
                ):
                    raise RuntimeError("e2e turn produced no audio")
                firsts.append(audio.first_audio_time - audio.release_time)
                totals.append(audio.done_time - audio.release_time)
                app.handle(InputEvent("reset"))
            rows.append(
                E2ERow(
                    runtime=runtime,
                    label=slot.id,
                    status="ok",
                    load_s=round(load_s, 2),
                    first_audio_p50_s=round(statistics.median(firsts), 2) if firsts else 0.0,
                    first_audio_p95_s=round(_p95(firsts), 2) if firsts else 0.0,
                    total_p50_s=round(statistics.median(totals), 2) if totals else 0.0,
                    n=len(firsts),
                    reply=reply[:160],
                )
            )
        except Exception as exc:
            rows.append(E2ERow(runtime, slot.id, f"error: {exc}", 0.0, 0.0, 0.0, 0.0, 0, ""))
        finally:
            if app is not None:
                app.stop()
                app.llm.close()
    return rows


def _print_e2e_rows(rows: Sequence[E2ERow]) -> None:
    header = (
        f"{'runtime':<14} {'label':<12} {'status':<7} {'load_s':>6} "
        f"{'first_audio_p50':>16} {'first_audio_p95':>16} {'total_p50':>10} n"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        print(
            f"{row.runtime:<14} {row.label:<12} {row.status:<7} {row.load_s:>6.2f} "
            f"{row.first_audio_p50_s:>16.2f} {row.first_audio_p95_s:>16.2f} "
            f"{row.total_p50_s:>10.2f} {row.n}"
        )
    for row in rows:
        if row.reply:
            print(f"  {row.label}: {row.reply!r}")


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(0.95 * len(ordered))) - 1)
    return ordered[max(0, index)]


def _backend_pid(backend: object) -> int:
    proc: Any = getattr(backend, "_proc", None)
    pid: Any = getattr(proc, "pid", None)
    return int(pid) if isinstance(pid, int) else os.getpid()


def _rss_gb(pid: int) -> float:
    try:
        import psutil

        return psutil.Process(pid).memory_info().rss / (1024.0**3)
    except Exception:
        return 0.0


def make_backend(config: Config, runtime: str, slot: ModelSlot) -> LLMBackend:
    max_tokens = config.app.limits.max_answer_tokens
    if runtime == "litert_http":
        return LitertHttpBackend(
            model=slot.model,
            port=config.app.llm_port,
            max_tokens=max_tokens,
        )
    if runtime == "litert_session":
        return LitertSessionBackend(model=slot.model, max_tokens=max_tokens)
    if runtime == "onnx_genai":
        return OnnxGenAiBackend(model=slot.model, max_tokens=max_tokens)
    if runtime == "llama_cpp":
        model = os.environ.get("WALKIE_LLAMA_MODEL", slot.id)
        port = int(os.environ.get("WALKIE_LLAMA_PORT", str(config.app.llm_port + 1)))
        return LlamaCppBackend(model=model, port=port, max_tokens=max_tokens)
    raise ValueError(f"unknown runtime {runtime!r}")


def measure_dialogues(
    backend: LLMBackend,
    persona: str,
    dialogues: Sequence[tuple[str, ...]],
    runs: int,
) -> list[TurnSample]:
    samples: list[TurnSample] = []
    for run in range(runs):
        for dialogue in dialogues:
            messages: list[dict[str, str]] = [{"role": "system", "content": persona}]
            for turn_index, prompt in enumerate(dialogue):
                messages.append({"role": "user", "content": prompt})
                t0 = time.perf_counter()
                first_token_s: float | None = None
                chunks = 0

                def on_token(token: str, start: float = t0) -> None:
                    nonlocal first_token_s, chunks
                    if first_token_s is None:
                        first_token_s = time.perf_counter() - start
                    chunks += 1

                reply = backend.chat(messages, on_token=on_token)
                total_s = time.perf_counter() - t0
                messages.append({"role": "assistant", "content": reply})
                if run == 0:
                    continue
                samples.append(
                    TurnSample(
                        turn_index=turn_index,
                        ttft_ms=(first_token_s or 0.0) * 1000.0,
                        total_s=total_s,
                        chunks=chunks,
                    )
                )
    return samples


def summarize(
    runtime: str,
    label: str,
    persona: str,
    status: str,
    load_s: float,
    samples: Sequence[TurnSample],
    rss_gb: float,
    *,
    all_turns_only: bool = False,
) -> list[BenchRow]:
    groups: list[tuple[str, list[TurnSample]]] = []
    if not all_turns_only:
        groups.append(("1st", [s for s in samples if s.turn_index == 0]))
        groups.append(("2nd", [s for s in samples if s.turn_index == 1]))
    groups.append(("all", list(samples)))
    rows: list[BenchRow] = []
    for turn_label, turns in groups:
        if not turns and all_turns_only:
            rows.append(
                BenchRow(runtime, label, persona, turn_label, status, load_s, 0, 0, 0, 0, rss_gb, 0)
            )
            continue
        ttfts = [t.ttft_ms for t in turns]
        totals = [t.total_s for t in turns]
        rates = [
            (t.chunks - 1) / (t.total_s - t.ttft_ms / 1000.0)
            for t in turns
            if t.chunks > 1 and t.total_s > t.ttft_ms / 1000.0
        ]
        rows.append(
            BenchRow(
                runtime=runtime,
                label=label,
                persona=persona,
                turn=turn_label,
                status=status,
                load_s=round(load_s, 2),
                ttft_p50_ms=round(statistics.median(ttfts), 1) if ttfts else 0.0,
                ttft_p95_ms=round(_p95(ttfts), 1),
                total_p50_s=round(statistics.median(totals), 3) if totals else 0.0,
                decode_tok_s=round(statistics.median(rates), 1) if rates else 0.0,
                rss_gb=round(rss_gb, 2),
                n=len(turns),
            )
        )
    return rows


def _bench_backend(
    config: Config,
    runtime: str,
    label: str,
    slot: ModelSlot,
    personas: dict[str, str],
    dialogues: Sequence[tuple[str, ...]],
    runs: int,
    *,
    all_turns_only: bool = False,
) -> list[BenchRow]:
    backend = make_backend(config, runtime, slot)
    rows: list[BenchRow] = []
    try:
        t0 = time.perf_counter()
        backend.load()
        load_s = time.perf_counter() - t0
        for persona_name, persona in personas.items():
            samples = measure_dialogues(backend, persona, dialogues, runs)
            rss = _rss_gb(_backend_pid(backend))
            rows.extend(
                summarize(
                    runtime,
                    label,
                    persona_name,
                    "ok",
                    load_s,
                    samples,
                    rss,
                    all_turns_only=all_turns_only,
                )
            )
        return rows
    except Exception as exc:
        for persona_name in personas:
            rows.extend(
                summarize(
                    runtime,
                    label,
                    persona_name,
                    f"error: {exc}",
                    0.0,
                    [],
                    0.0,
                    all_turns_only=all_turns_only,
                )
            )
        return rows
    finally:
        backend.close()


def _print_rows(rows: Sequence[BenchRow]) -> None:
    header = (
        f"{'runtime':<14} {'label':<14} {'persona':<7} {'turn':<4} {'status':<7} "
        f"{'load_s':>6} {'ttft_p50':>8} {'ttft_p95':>8} {'total_s':>8} "
        f"{'dec_tok/s':>9} {'rss_gb':>6} n"
    )
    print(header)
    print("-" * len(header))
    for row in rows:
        print(
            f"{row.runtime:<14} {row.label:<14} {row.persona:<7} {row.turn:<4} "
            f"{row.status:<7} {row.load_s:>6.2f} {row.ttft_p50_ms:>8.1f} "
            f"{row.ttft_p95_ms:>8.1f} {row.total_p50_s:>8.2f} "
            f"{row.decode_tok_s:>9.1f} {row.rss_gb:>6.2f} {row.n}"
        )


def run_e01_e02(
    config: Config,
    runtimes: Sequence[str],
    personas: dict[str, str],
    runs: int,
) -> list[BenchRow]:
    slot = config.models.get(config.app.default_model)
    rows: list[BenchRow] = []
    for runtime in runtimes:
        rows.extend(_bench_backend(config, runtime, slot.model, slot, personas, DIALOGUES, runs))
    return rows


def run_e08(
    config: Config,
    slots: Sequence[str] | None,
    runtime_override: str | None,
    runs: int,
) -> list[BenchRow]:
    selected = [slot for slot in config.models.slots if slots is None or slot.id in set(slots)]
    dialogues: tuple[tuple[str, ...], ...] = tuple((prompt,) for prompt, _ in DIALOGUES)
    rows: list[BenchRow] = []
    for slot in selected:
        runtime = runtime_override or slot.runtime
        rows.extend(
            _bench_backend(
                config,
                runtime,
                slot.id,
                slot,
                {"short": PERSONA_SHORT},
                dialogues,
                runs,
                all_turns_only=True,
            )
        )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="walkie-ai benchmark harness")
    parser.add_argument("--list", action="store_true", help="list planned benchmarks")
    parser.add_argument(
        "--experiment",
        choices=["E01", "E02", "E03", "E08"],
        default="E01",
        help="experiment to run",
    )
    parser.add_argument("--runs", type=int, default=2, help="runs per cell; first is warm-up")
    parser.add_argument(
        "--runtimes",
        default="litert_http,litert_session",
        help="comma-separated LLM runtimes for E01/E02 (default http,session)",
    )
    parser.add_argument("--runtime", default=None, help="force one runtime for E08")
    parser.add_argument("--personas", choices=["short", "both"], default="short")
    parser.add_argument("--slots", default=None, help="comma-separated slot ids for E08")
    parser.add_argument("--limits", type=int, nargs="+", default=[140], help="E03 chunk limits")
    parser.add_argument("--config-dir", default=str(REPO_ROOT / "config"))
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument(
        "--e2e",
        action="store_true",
        help="E08 end-to-end PTT turn using --wav through STT+LLM+TTS (no audio hardware)",
    )
    parser.add_argument("--wav", type=Path, default=None, help="16 kHz mono WAV input for --e2e")
    parser.add_argument(
        "--lang", default=None, help="language code for --e2e (default from app.yaml)"
    )
    args = parser.parse_args(argv)

    if args.list:
        for exp_id, title in PLANNED:
            print(f"{exp_id}  {title}")
        return 0

    if args.runs < 2:
        parser.error("--runs must be >= 2 (first run is discarded as warm-up)")

    if args.experiment == "E03":
        exp_e03.run_e03(args.limits, args.runs)
        return 0

    config = load_config(Path(args.config_dir))
    personas = {"short": PERSONA_SHORT}
    if args.personas == "both":
        personas["long"] = PERSONA_LONG

    if args.experiment == "E08" and args.e2e:
        if args.wav is None or not args.wav.is_file():
            parser.error("--e2e requires --wav <path-to-wav>")
        slots_e2e = [item.strip() for item in args.slots.split(",")] if args.slots else None
        e2e_rows = run_e08_e2e(config, slots_e2e, args.runtime, args.wav, args.lang, args.runs)
        _print_e2e_rows(e2e_rows)
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(
                    {"experiment": "E08-e2e", "rows": [asdict(r) for r in e2e_rows]},
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        return 0

    if args.experiment in ("E01", "E02"):
        runtimes = [item.strip() for item in args.runtimes.split(",") if item.strip()]
        rows = run_e01_e02(config, runtimes, personas, args.runs)
    else:
        slots = [item.strip() for item in args.slots.split(",")] if args.slots else None
        rows = run_e08(config, slots, args.runtime, args.runs)

    _print_rows(rows)
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps({"experiment": args.experiment, "rows": [asdict(r) for r in rows]}, indent=2)
            + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
