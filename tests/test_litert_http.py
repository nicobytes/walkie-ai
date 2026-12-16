from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, cast

from walkie.llm.litert_http import LitertHttpBackend


class _Handler(BaseHTTPRequestHandler):
    requests: list[dict[str, Any]] = []

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return None

    def do_GET(self) -> None:
        if self.path == "/v1/models":
            body = b'{"data": []}'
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
        raw = self.rfile.read(length)
        parsed: object = json.loads(raw)
        if isinstance(parsed, dict):
            _Handler.requests.append(cast(dict[str, Any], parsed))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        events = [
            'data: {"choices": [{"delta": {"content": "Hola"}}]}\n\n',
            "data: not-json\n\n",
            'data: {"choices": [{"delta": {"content": " mundo"}}]}\n\n',
            "data: [DONE]\n\n",
        ]
        for event in events:
            self.wfile.write(event.encode("utf-8"))


def _start_server() -> tuple[ThreadingHTTPServer, int]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def test_chat_streams_tokens_and_sends_expected_payload():
    _Handler.requests.clear()
    server, port = _start_server()
    try:
        backend = LitertHttpBackend(
            model="gemma4-e2b",
            port=port,
            max_tokens=42,
            autostart=False,
            startup_timeout_s=2.0,
        )
        backend.load()
        tokens: list[str] = []
        reply = backend.chat(
            [{"role": "system", "content": "sys"}, {"role": "user", "content": "hola"}],
            on_token=tokens.append,
        )
        assert reply == "Hola mundo"
        assert tokens == ["Hola", " mundo"]

        assert len(_Handler.requests) == 1
        payload = _Handler.requests[0]
        assert payload["model"] == "gemma4-e2b,cpu"
        assert payload["stream"] is True
        assert payload["max_tokens"] == 42
        assert payload["messages"] == [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "hola"},
        ]
        backend.close()
    finally:
        server.shutdown()
        server.server_close()
