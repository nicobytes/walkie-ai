#!/usr/bin/env python3
"""Benchmark harness skeleton (experiments E01-E03, E08; implemented in M3)."""

from __future__ import annotations

import argparse

PLANNED = [
    ("E01", "litert_http vs litert_session with gemma4-e2b (Mac)"),
    ("E02", "prefill cost: 100 vs 400 token persona (Mac)"),
    ("E03", "sentence-by-sentence TTS latency (Mac)"),
    ("E08", "full model matrix on the Pi (Pi over SSH)"),
]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="walkie-ai benchmark harness")
    parser.add_argument("--list", action="store_true", help="list planned benchmarks")
    parser.add_argument("--experiment", default="E01")
    args = parser.parse_args(argv)

    if args.list:
        for exp_id, title in PLANNED:
            print(f"{exp_id}  {title}")
        return 0

    print(
        f"{args.experiment}: benchmark not implemented yet "
        f"(lands in M3 — see specs/experiments/{args.experiment}-*.md)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
