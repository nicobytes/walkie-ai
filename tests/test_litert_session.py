from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from walkie.llm.litert_session import LitertSessionBackend, message_text


class _FakeConversation:
    def __init__(self, seed_messages: list[dict[str, str]] | None = None) -> None:
        self.seed_messages = seed_messages
        self.sent: list[str] = []
        self.closed = False

    def send_message_async(
        self, prompt: str, max_output_tokens: int | None = None
    ) -> Iterator[dict[str, Any]]:
        self.sent.append(prompt)
        yield {"role": "assistant", "content": [{"type": "text", "text": "Hola "}]}
        yield {"role": "assistant", "content": [{"type": "text", "text": "mundo"}]}

    def close(self) -> None:
        self.closed = True


class _FakeEngine:
    def __init__(self) -> None:
        self.created: list[dict[str, Any]] = []
        self.conversations: list[_FakeConversation] = []
        self.closed = False

    def create_conversation(self, **kwargs: Any) -> _FakeConversation:
        self.created.append(kwargs)
        conv = _FakeConversation(kwargs.get("messages"))
        self.conversations.append(conv)
        return conv

    def close(self) -> None:
        self.closed = True


def _make_backend(tmp_path: Path) -> tuple[LitertSessionBackend, _FakeEngine, list[Path]]:
    model_file = tmp_path / "model.litertlm"
    model_file.write_bytes(b"fake")
    engine = _FakeEngine()
    paths: list[Path] = []

    def factory(path: Path) -> Any:
        paths.append(path)
        return engine

    backend = LitertSessionBackend(
        model="gemma4-e2b",
        model_path=model_file,
        max_tokens=40,
        engine_factory=factory,
    )
    return backend, engine, paths


def test_message_text_reads_dict_content() -> None:
    msg = {"content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}
    assert message_text(msg) == "ab"
    assert message_text({"content": "plain"}) == "plain"


def test_missing_model_file_is_reported(tmp_path: Path) -> None:
    backend = LitertSessionBackend(
        model_path=tmp_path / "missing.litertlm", engine_factory=lambda _: _FakeEngine()
    )
    with pytest.raises(RuntimeError, match="missing LiteRT-LM model"):
        backend.load()


def test_chat_reuses_conversation_and_streams_tokens(tmp_path: Path) -> None:
    backend, engine, paths = _make_backend(tmp_path)
    backend.load()
    assert paths == [tmp_path / "model.litertlm"]

    tokens: list[str] = []
    messages = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "hola"},
    ]
    reply = backend.chat(messages, on_token=tokens.append)
    assert reply == "Hola mundo"
    assert tokens == ["Hola ", "mundo"]
    assert len(engine.created) == 1
    assert engine.created[0]["system_message"] == "sys"
    assert engine.created[0]["max_output_tokens"] == 40
    assert "messages" not in engine.created[0]
    conv = engine.conversations[0]
    assert conv.sent == ["hola"]

    messages.extend(
        [{"role": "assistant", "content": "Hola mundo"}, {"role": "user", "content": "otra"}]
    )
    assert backend.chat(messages) == "Hola mundo"
    assert len(engine.created) == 1
    assert conv.sent == ["hola", "otra"]


def test_history_mismatch_rebuilds_seeded_conversation(tmp_path: Path) -> None:
    backend, engine, _ = _make_backend(tmp_path)
    backend.load()
    first = [{"role": "system", "content": "sys"}, {"role": "user", "content": "hola"}]
    backend.chat(first)
    old_conv = engine.conversations[0]

    new_history = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "nuevo"},
        {"role": "assistant", "content": "respuesta"},
        {"role": "user", "content": "sigue"},
    ]
    backend.chat(new_history)
    assert old_conv.closed
    assert len(engine.created) == 2
    assert engine.created[1]["messages"] == new_history[1:3]
    assert engine.conversations[1].seed_messages == new_history[1:3]


def test_reset_and_close_release_conversation_and_engine(tmp_path: Path) -> None:
    backend, engine, _ = _make_backend(tmp_path)
    backend.load()
    backend.chat([{"role": "user", "content": "hola"}])
    conv = engine.conversations[0]
    backend.reset()
    assert conv.closed
    backend.close()
    assert engine.closed
