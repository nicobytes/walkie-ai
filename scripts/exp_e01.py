#!/usr/bin/env python3
"""E01 / E02 — litert_http vs litert_session, and persona-length prefill cost.

Both transports use the same model (``gemma4-e2b``) on the CPU backend.

* ``http``    — ``litert-lm serve`` (OpenAI-compatible, SSE). Stateless: the full
                history (system persona included) is re-sent every request.
* ``session`` — in-process ``litert_lm.Engine`` + one persistent ``Conversation``
                per dialogue; KV cache stays warm between turns.

Each dialogue = 1 prompt + 1 follow-up (2 turns). 5 dialogues per run, N runs;
run 0 is discarded as warm-up. Token counts are streamed-chunk counts (a proxy
for tokens), so ``decode_tok_s`` is approximate.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MODEL_ID = "gemma4-e2b"
MODEL_PATH = Path.home() / ".litert-lm" / "models" / MODEL_ID / "model.litertlm"
PORT = 9391
MAX_TOKENS = 40

PERSONA_SHORT = (
    "Eres Walkie, un asistente de voz en un walkie-talkie. Tus respuestas se "
    "escuchan, no se leen. Responde en el idioma del usuario, en una o dos "
    "frases cortas, sin listas ni símbolos."
)

_LONG_EXTRA = (
    " Reglas adicionales: nunca uses markdown, emojis ni listas. Si no entiendes, "
    "pide que repitan en una frase. Si piden algo que no puedes hacer, dilo con "
    "brevedad y ofrece una alternativa. Los números se dicen con palabras. Evita "
    "siglas poco comunes; si las usas, explícalas. Cuando des instrucciones, usa "
    "como máximo tres pasos y conéctalos con palabras como primero, luego y "
    "después. No repitas la pregunta del usuario. No pidas disculpas de forma "
    "innecesaria. Si el usuario cambia de idioma a mitad de la charla, cambia "
    "con él sin comentarlo. Mantén un tono cálido, claro y directo, como un "
    "compañero de viaje que conoce bien la zona. Si la pregunta es ambigua, "
    "elige la interpretación más probable y respóndela, ofreciendo aclarar "
    "después. Ante temas médicos, legales o financieros, da información "
    "general y recomienda consultar a un profesional. Nunca inventes datos: si "
    "no estás seguro, dilo. Para la hora y el clima, explica que no tienes "
    "acceso a internet. "
)
PERSONA_LONG = PERSONA_SHORT + _LONG_EXTRA * 2

DIALOGUES: list[tuple[str, str]] = [
    ("¿Por qué el cielo es azul?", "¿Y por qué los atardeceres son rojos?"),
    ("Give me a quick breakfast idea.", "Make it vegetarian."),
    ("¿Cuántos gramos son tres cuartos de taza de harina?", "¿Y de azúcar?"),
    ("What is the difference between RAM and flash storage?", "Which one is faster?"),
    ("Dame un dato curioso sobre los pulpos.", "Cuéntame otro."),
]


def est_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


@dataclass
class Turn:
    ttft_ms: float
    total_s: float
    chunks: int
    text: str


@dataclass
class Result:
    transport: str
    persona: str
    turns: list[Turn] = field(default_factory=lambda: [])  # all, warm-up excluded
    first_turns: list[Turn] = field(default_factory=lambda: [])
    second_turns: list[Turn] = field(default_factory=lambda: [])
    rss_mb: float = 0.0


def _rss_mb(pid: int) -> float:
    out = subprocess.run(
        ["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True, check=False
    ).stdout.strip()
    return float(out) / 1024.0 if out else 0.0


# --------------------------------------------------------------------------- session


class SessionTransport:
    name = "session"

    def __init__(self) -> None:
        import litert_lm

        litert_lm.set_min_log_severity(litert_lm.LogSeverity.ERROR)
        self._lib: Any = litert_lm
        self.engine: Any = litert_lm.Engine(str(MODEL_PATH), backend=litert_lm.Backend.CPU())

    def pid(self) -> int:
        import os

        return os.getpid()

    def dialogue(self, persona: str, prompts: tuple[str, str]) -> list[Turn]:
        turns: list[Turn] = []
        with self.engine.create_conversation(
            system_message=persona, max_output_tokens=MAX_TOKENS
        ) as conv:
            for prompt in prompts:
                t0 = time.perf_counter()
                ttft = 0.0
                chunks = 0
                parts: list[str] = []
                for msg in conv.send_message_async(prompt, max_output_tokens=MAX_TOKENS):
                    text = _message_text(msg)
                    if not text:
                        continue
                    if chunks == 0:
                        ttft = (time.perf_counter() - t0) * 1000.0
                    chunks += 1
                    parts.append(text)
                turns.append(Turn(ttft, time.perf_counter() - t0, chunks, "".join(parts)))
        return turns

    def close(self) -> None:
        self.engine.close()


def _message_text(msg: Any) -> str:
    content = msg.get("content", []) if isinstance(msg, dict) else []  # type: ignore[reportUnknownMemberType]
    if isinstance(content, str):
        return content
    out: list[str] = []
    for item in content:  # type: ignore[reportUnknownVariableType]
        if isinstance(item, dict) and item.get("type") == "text":  # type: ignore[reportUnknownMemberType]
            out.append(str(item.get("text", "")))  # type: ignore[reportUnknownMemberType]
    return "".join(out)


# ----------------------------------------------------------------------------- http


class HttpTransport:
    name = "http"

    def __init__(self) -> None:
        litert = Path(sys.executable).parent / "litert-lm"
        self.proc = subprocess.Popen(
            [str(litert), "serve", "--port", str(PORT)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/v1/models", timeout=2).read()
                return
            except Exception:
                time.sleep(0.5)
        raise RuntimeError("litert-lm serve did not come up")

    def pid(self) -> int:
        return self.proc.pid

    def _stream(self, messages: list[dict[str, str]]) -> Iterator[str]:
        body = json.dumps(
            {
                "model": f"{MODEL_ID},cpu",
                "messages": messages,
                "stream": True,
                "max_tokens": MAX_TOKENS,
            }
        ).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            for raw in resp:
                line = raw.decode().strip()
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if payload == "[DONE]":
                    return
                delta = json.loads(payload)["choices"][0].get("delta", {})
                if delta.get("content"):
                    yield str(delta["content"])

    def dialogue(self, persona: str, prompts: tuple[str, str]) -> list[Turn]:
        messages: list[dict[str, str]] = [{"role": "system", "content": persona}]
        turns: list[Turn] = []
        for prompt in prompts:
            messages.append({"role": "user", "content": prompt})
            t0 = time.perf_counter()
            ttft = 0.0
            chunks = 0
            parts: list[str] = []
            for piece in self._stream(messages):
                if chunks == 0:
                    ttft = (time.perf_counter() - t0) * 1000.0
                chunks += 1
                parts.append(piece)
            reply = "".join(parts)
            messages.append({"role": "assistant", "content": reply})
            turns.append(Turn(ttft, time.perf_counter() - t0, chunks, reply))
        return turns

    def close(self) -> None:
        self.proc.terminate()
        self.proc.wait(timeout=10)


# ------------------------------------------------------------------------- driver


def run_matrix(transport: Any, runs: int, personas: dict[str, str]) -> list[Result]:
    results: list[Result] = []
    for pname, persona in personas.items():
        res = Result(transport.name, pname)
        peak = 0.0
        for run in range(runs):
            for dlg in DIALOGUES:
                turns = transport.dialogue(persona, dlg)
                peak = max(peak, _rss_mb(transport.pid()))
                if run == 0:
                    continue  # warm-up
                res.turns.extend(turns)
                res.first_turns.append(turns[0])
                res.second_turns.append(turns[1])
        res.rss_mb = peak
        results.append(res)
        print(f"  done {transport.name}/{pname}", flush=True)
    return results


def _p50(vals: list[float]) -> float:
    return statistics.median(vals) if vals else 0.0


def _p95(vals: list[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    return s[min(len(s) - 1, int(round(0.95 * len(s))) - 1)]


def report(results: list[Result]) -> None:
    print(
        f"\n{'transport':<8} {'persona':<6} {'turn':<5} {'ttft_p50':>9} {'ttft_p95':>9} "
        f"{'total_p50_s':>11} {'dec_tok/s':>9} {'rss_mb':>7} n"
    )
    print("-" * 78)
    for r in results:
        for label, turns in (("1st", r.first_turns), ("2nd", r.second_turns), ("all", r.turns)):
            ttfts = [t.ttft_ms for t in turns]
            totals = [t.total_s for t in turns]
            rates = [
                (t.chunks - 1) / (t.total_s - t.ttft_ms / 1000.0)
                for t in turns
                if t.chunks > 1 and t.total_s > t.ttft_ms / 1000.0
            ]
            print(
                f"{r.transport:<8} {r.persona:<6} {label:<5} {_p50(ttfts):>9.0f} "
                f"{_p95(ttfts):>9.0f} {_p50(totals):>11.2f} {_p50(rates):>9.1f} "
                f"{r.rss_mb:>7.0f} {len(turns)}"
            )
    short, long_ = est_tokens(PERSONA_SHORT), est_tokens(PERSONA_LONG)
    print(f"\npersona tokens (est.): short≈{short} long≈{long_}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E01/E02 litert transport + prefill bench")
    ap.add_argument("--runs", type=int, default=3, help="runs per cell; first is discarded")
    ap.add_argument("--transport", choices=["http", "session", "both"], default="both")
    ap.add_argument("--personas", choices=["short", "both"], default="both")
    args = ap.parse_args(argv)

    if not MODEL_PATH.exists():
        print(f"missing model: {MODEL_PATH}", file=sys.stderr)
        return 2
    personas = {"short": PERSONA_SHORT}
    if args.personas == "both":
        personas["long"] = PERSONA_LONG

    results: list[Result] = []
    # Run transports one at a time so they never compete for CPU/RAM.
    if args.transport in ("session", "both"):
        print("session…", flush=True)
        t = SessionTransport()
        try:
            results += run_matrix(t, args.runs, personas)
        finally:
            t.close()
    if args.transport in ("http", "both"):
        print("http…", flush=True)
        h = HttpTransport()
        try:
            results += run_matrix(h, args.runs, personas)
        finally:
            h.close()
    report(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
