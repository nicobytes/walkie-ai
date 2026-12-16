"""Persona (system prompt) loading, hashing and validation.

The persona lives in ``config/persona.yaml`` and is compiled into a versioned
artifact by ``scripts/build_persona.py`` (``just build``). No physical button
changes it: you edit the YAML, rebuild and deploy.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

import yaml

MAX_PROMPT_CHARS = 4000


class PersonaError(ValueError):
    """Raised when persona.yaml is missing a field or has an invalid value."""


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    prompt: str
    greeting: dict[str, str] = field(default_factory=dict)
    temperature: float = 0.7
    max_tokens: int = 150


def load_persona(path: Path) -> Persona:
    path = Path(path)
    if not path.is_file():
        raise PersonaError(f"Missing persona file: {path}")
    try:
        raw_data: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise PersonaError(f"Invalid YAML in {path}: {exc}") from exc
    if not isinstance(raw_data, dict):
        raise PersonaError(f"{path} must contain a YAML mapping")
    data = {str(key): item for key, item in cast(dict[object, Any], raw_data).items()}

    required: dict[str, str] = {}
    for key in ("id", "name", "prompt"):
        value: Any = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise PersonaError(f"{path}: {key!r} must be a non-empty string")
        required[key] = value.strip()

    prompt = required["prompt"]
    if len(prompt) > MAX_PROMPT_CHARS:
        raise PersonaError(f"{path}: prompt is {len(prompt)} chars (max {MAX_PROMPT_CHARS})")

    raw_temperature: Any = data.get("temperature", 0.7)
    try:
        temperature = float(raw_temperature)
    except (TypeError, ValueError) as exc:
        raise PersonaError(f"{path}: 'temperature' must be a number") from exc
    if not 0.0 <= temperature <= 2.0:
        raise PersonaError(f"{path}: 'temperature' must be between 0.0 and 2.0")

    raw_max_tokens: Any = data.get("max_tokens", 150)
    if isinstance(raw_max_tokens, bool) or not isinstance(raw_max_tokens, int):
        raise PersonaError(f"{path}: 'max_tokens' must be an integer")
    if raw_max_tokens <= 0:
        raise PersonaError(f"{path}: 'max_tokens' must be positive")

    raw_greeting: Any = data.get("greeting") or {}
    if not isinstance(raw_greeting, dict):
        raise PersonaError(f"{path}: 'greeting' must be a mapping of language -> text")
    greeting = {
        str(key): str(value)
        for key, value in cast(dict[object, object], raw_greeting).items()
    }

    return Persona(
        id=required["id"],
        name=required["name"],
        prompt=prompt,
        greeting=greeting,
        temperature=temperature,
        max_tokens=raw_max_tokens,
    )


def persona_canonical(persona: Persona) -> dict[str, Any]:
    """Canonical, JSON-serialisable view used for hashing and build artifacts."""
    return {
        "id": persona.id,
        "name": persona.name,
        "prompt": persona.prompt,
        "greeting": dict(sorted(persona.greeting.items())),
        "temperature": persona.temperature,
        "max_tokens": persona.max_tokens,
    }


def persona_hash(persona: Persona) -> str:
    payload = json.dumps(
        persona_canonical(persona),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def greeting_for(persona: Persona, language: str) -> str:
    return persona.greeting.get(language) or persona.greeting.get("en") or ""
