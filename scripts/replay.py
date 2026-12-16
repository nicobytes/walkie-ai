#!/usr/bin/env python3
"""Replay a WAV file through STT -> LLM -> TTS and print timings (lands in M2)."""

from __future__ import annotations

import argparse
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="replay a WAV through the walkie pipeline")
    parser.add_argument("wav", nargs="?", help="path to a 16 kHz mono WAV file")
    args = parser.parse_args(argv)
    if not args.wav:
        parser.error("a WAV path is required")
    if not Path(args.wav).is_file():
        parser.error(f"file not found: {args.wav}")
    print(f"replay of {args.wav}: not implemented yet (lands in M2)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
