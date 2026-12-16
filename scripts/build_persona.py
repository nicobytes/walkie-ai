#!/usr/bin/env python3
"""Validate config/persona.yaml and compile it into a versioned build artifact."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from walkie.persona import (  # noqa: E402
    PersonaError,
    load_persona,
    persona_canonical,
    persona_hash,
)


def build_persona(config_dir: Path, out_path: Path) -> dict[str, Any]:
    """Compile persona.yaml into a JSON artifact carrying its content hash."""
    persona = load_persona(Path(config_dir) / "persona.yaml")
    artifact: dict[str, Any] = {
        "compiled_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "hash": persona_hash(persona),
        "persona": persona_canonical(persona),
    }
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return artifact


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and compile persona.yaml")
    parser.add_argument("--config-dir", default=str(REPO_ROOT / "config"))
    parser.add_argument("--out", default=str(REPO_ROOT / "build" / "persona.json"))
    parser.add_argument("--check", action="store_true", help="validate only, do not write")
    args = parser.parse_args(argv)

    try:
        persona = load_persona(Path(args.config_dir) / "persona.yaml")
    except PersonaError as exc:
        print(f"persona error: {exc}", file=sys.stderr)
        return 1

    digest = persona_hash(persona)
    if args.check:
        print(f"persona ok: {persona.id} ({persona.name}) hash={digest[:12]}")
        return 0

    artifact = build_persona(Path(args.config_dir), Path(args.out))
    print(f"persona compiled: {persona.id} hash={artifact['hash'][:12]} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
