from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

import pytest

from walkie.llm.llama_cpp import LlamaCppBackend, resolve_gguf


class _Handler(BaseHTTPRequestHandler):
    requests: list[dict[str, Any]] = []

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return None

    def do_GET(self) -> None:
        if self.path == "/health":
            body = b'{"status": "ok"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        parsed: object = json.loads(self.rfile.read(length))
        if isinstance(parsed, dict):
            _Handler.requests.append(cast(dict[str, Any], parsed))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        events = [
            'data: {"choices": [{"delta": {"content": "Uno"}}]}\n\n',
            'data: {"choices": [{"delta": {"content": " dos"}}]}\n\n',
            "data: [DONE]\n\n",
        ]
        for event in events:
            self.wfile.write(event.encode("utf-8"))


def test_chat_streams_from_llama_server():
    _Handler.requests.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        backend = LlamaCppBackend(
            model="phi4-mini",
            port=port,
            max_tokens=33,
            autostart=False,
            startup_timeout_s=2.0,
        )
        backend.load()
        tokens: list[str] = []
        reply = backend.chat(
            [{"role": "system", "content": "sys"}, {"role": "user", "content": "hola"}],
            on_token=tokens.append,
        )
        assert reply == "Uno dos"
        assert tokens == ["Uno", " dos"]
        assert len(_Handler.requests) == 1
        payload = _Handler.requests[0]
        assert payload["model"] == "llama.cpp"
        assert payload["max_tokens"] == 33
        assert payload["stream"] is True
        backend.close()
    finally:
        server.shutdown()
        server.server_close()


def testresolve_gguf_from_directory(tmp_path: Path):
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"fake")
    assert resolve_gguf(str(tmp_path), None).name == "model.gguf"
    assert resolve_gguf("anything", model_file) == model_file


def test_missing_gguf_or_server_is_reported(tmp_path: Path):
    missing_model = LlamaCppBackend(
        model_path=tmp_path / "missing.gguf", port=1, startup_timeout_s=0.5
    )
    with pytest.raises(RuntimeError, match="missing GGUF model"):
        missing_model.load()

    gguf = tmp_path / "model.gguf"
    gguf.write_bytes(b"fake")
    missing_server = LlamaCppBackend(
        model_path=gguf,
        port=1,
        executable=tmp_path / "missing-llama-server",
        startup_timeout_s=0.5,
    )
    with pytest.raises(RuntimeError, match="llama-server executable not found"):
        missing_server.load()
