"""Shared helpers for OpenAI-compatible SSE chat endpoints."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import cast


def sse_pieces(lines: Iterable[bytes]) -> Iterator[str]:
    for raw in lines:
        line = raw.decode("utf-8", errors="replace").strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            return
        try:
            parsed: object = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            continue
        data = cast(dict[object, object], parsed)
        choices_obj = data.get("choices")
        if not isinstance(choices_obj, list):
            continue
        choices = cast(list[object], choices_obj)
        if not choices or not isinstance(choices[0], dict):
            continue
        first = cast(dict[object, object], choices[0])
        delta_obj = first.get("delta")
        if not isinstance(delta_obj, dict):
            continue
        delta = cast(dict[object, object], delta_obj)
        content = delta.get("content")
        if isinstance(content, str) and content:
            yield content


def stream_chat(
    base_url: str,
    payload: dict[str, object],
    *,
    timeout_s: float = 300.0,
    on_token: Callable[[str], None] | None = None,
    label: str = "llm",
) -> str:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    parts: list[str] = []
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as resp:
            for piece in sse_pieces(resp):
                parts.append(piece)
                if on_token is not None:
                    on_token(piece)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"{label} request failed: {exc}") from exc
    return "".join(parts)


def messages_list(messages: Sequence[dict[str, str]]) -> list[dict[str, str]]:
    return [{"role": m.get("role", ""), "content": m.get("content", "")} for m in messages]
