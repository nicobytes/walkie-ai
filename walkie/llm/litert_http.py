"""LiteRT-LM HTTP backend.

Spawns (or attaches to) ``litert-lm serve`` and calls its OpenAI-compatible
``/v1/chat/completions`` endpoint with SSE streaming. Stateless: the caller
sends the full message history on every turn.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator, Sequence
from pathlib import Path
from typing import cast

log = logging.getLogger(__name__)


def _sse_pieces(lines: Iterable[bytes]) -> Iterator[str]:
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


class LitertHttpBackend:
    name = "litert_http"

    def __init__(
        self,
        model: str = "gemma4-e2b",
        *,
        host: str = "127.0.0.1",
        port: int = 9391,
        runtime_backend: str = "cpu",
        max_tokens: int = 150,
        temperature: float = 0.7,
        timeout_s: float = 300.0,
        autostart: bool = True,
        executable: Path | None = None,
        startup_timeout_s: float = 180.0,
    ) -> None:
        self.model = model
        self.host = host
        self.port = port
        self.runtime_backend = runtime_backend
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout_s = timeout_s
        self.autostart = autostart
        self.executable = executable
        self.startup_timeout_s = startup_timeout_s
        self._proc: subprocess.Popen[bytes] | None = None
        self._loaded = False

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    @property
    def model_spec(self) -> str:
        return f"{self.model},{self.runtime_backend}"

    def _default_executable(self) -> Path:
        if self.executable is not None:
            return self.executable
        return Path(sys.executable).parent / "litert-lm"

    def _is_up(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/v1/models", timeout=1.0) as resp:
                resp.read()
            return True
        except Exception:
            return False

    def _wait_ready(self) -> bool:
        deadline = time.monotonic() + self.startup_timeout_s
        while time.monotonic() < deadline:
            if self._proc is not None and self._proc.poll() is not None:
                raise RuntimeError(
                    f"litert-lm serve exited early with code {self._proc.returncode}"
                )
            if self._is_up():
                return True
            time.sleep(0.25)
        return False

    def load(self) -> None:
        if self._loaded:
            return
        if self.autostart and not self._is_up():
            exe = self._default_executable()
            if not exe.is_file():
                raise RuntimeError(f"litert-lm executable not found: {exe}")
            log.info("starting litert-lm serve on port %d", self.port)
            self._proc = subprocess.Popen(
                [str(exe), "serve", "--port", str(self.port)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif self._is_up():
            log.info("attaching to litert-lm serve on port %d", self.port)
        if not self._wait_ready():
            raise RuntimeError(f"litert-lm serve did not come up on port {self.port}")
        self._loaded = True

    def reset(self) -> None:
        return None

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        if not self._loaded:
            self.load()
        body = json.dumps(
            {
                "model": self.model_spec,
                "messages": list(messages),
                "stream": True,
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        parts: list[str] = []
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as resp:
                for piece in _sse_pieces(resp):
                    parts.append(piece)
                    if on_token is not None:
                        on_token(piece)
        except urllib.error.URLError as exc:
            raise RuntimeError(f"litert-lm request failed: {exc}") from exc
        return "".join(parts)

    def close(self) -> None:
        proc = self._proc
        self._proc = None
        self._loaded = False
        if proc is None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
