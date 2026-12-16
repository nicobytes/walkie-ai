"""Phi-4-mini via llama.cpp server (OpenAI-compatible HTTP, control for E07).

Spawns (or attaches to) ``llama-server`` serving a GGUF file and streams
``/v1/chat/completions`` SSE responses.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable, Sequence
from pathlib import Path

from walkie.llm.http_common import messages_list, stream_chat

log = logging.getLogger(__name__)


def resolve_gguf(model: str, model_path: Path | None) -> Path:
    if model_path is not None:
        return model_path.expanduser()
    raw = Path(model).expanduser()
    if raw.is_file():
        return raw
    for directory in (Path.home() / ".walkie-ai" / "models" / model, raw):
        if directory.is_dir():
            files = sorted(directory.glob("*.gguf"))
            if files:
                return files[0]
    return raw


class LlamaCppBackend:
    name = "llama_cpp"

    def __init__(
        self,
        model: str = "phi4-mini",
        *,
        model_path: Path | None = None,
        host: str = "127.0.0.1",
        port: int = 9392,
        threads: int = 4,
        max_tokens: int = 150,
        temperature: float = 0.7,
        timeout_s: float = 300.0,
        autostart: bool = True,
        executable: Path | None = None,
        startup_timeout_s: float = 180.0,
    ) -> None:
        self.model = model
        self.model_path = resolve_gguf(model, model_path)
        self.host = host
        self.port = port
        self.threads = threads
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

    def _resolve_executable(self) -> Path | None:
        if self.executable is not None:
            return self.executable
        env_exe = os.environ.get("WALKIE_LLAMA_SERVER")
        if env_exe:
            return Path(env_exe).expanduser()
        local = Path(sys.executable).parent / "llama-server"
        if local.is_file():
            return local
        found = shutil.which("llama-server")
        return Path(found) if found is not None else None

    def _is_up(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.base_url}/health", timeout=1.0) as resp:
                return resp.status == 200
        except Exception:
            return False

    def _wait_ready(self) -> bool:
        deadline = time.monotonic() + self.startup_timeout_s
        while time.monotonic() < deadline:
            if self._proc is not None and self._proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early with code {self._proc.returncode}")
            if self._is_up():
                return True
            time.sleep(0.25)
        return False

    def load(self) -> None:
        if self._loaded:
            return
        if self.autostart and not self._is_up():
            if not self.model_path.is_file():
                raise RuntimeError(f"missing GGUF model file: {self.model_path}")
            exe = self._resolve_executable()
            if exe is None or not exe.is_file():
                raise RuntimeError(
                    "llama-server executable not found; install llama.cpp or set "
                    "WALKIE_LLAMA_SERVER"
                )
            log.info("starting llama-server on port %d with %s", self.port, self.model_path)
            self._proc = subprocess.Popen(
                [
                    str(exe),
                    "-m",
                    str(self.model_path),
                    "--host",
                    self.host,
                    "--port",
                    str(self.port),
                    "--threads",
                    str(self.threads),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif self._is_up():
            log.info("attaching to llama-server on port %d", self.port)
        if not self._wait_ready():
            raise RuntimeError(f"llama-server did not come up on port {self.port}")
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
        payload: dict[str, object] = {
            "model": "llama.cpp",
            "messages": messages_list(messages),
            "stream": True,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
        }
        return stream_chat(
            self.base_url,
            payload,
            timeout_s=self.timeout_s,
            on_token=on_token,
            label="llama-server",
        )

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
