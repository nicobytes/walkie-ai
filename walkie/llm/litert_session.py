"""LiteRT-LM in-process session backend (``litert_lm.Engine`` + ``Conversation``).

Keeps one persistent conversation so the persona is prefilled once and the KV
cache stays warm across turns. If the caller's history changes (reset, barge-in
or history trimming), the conversation is rebuilt and seeded with that history.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, cast

log = logging.getLogger(__name__)


def message_text(msg: object) -> str:
    content_obj: object = []
    if isinstance(msg, dict):
        content_obj = cast(dict[object, object], msg).get("content", [])
    if isinstance(content_obj, str):
        return content_obj
    out: list[str] = []
    if isinstance(content_obj, list):
        for item in cast(list[object], content_obj):
            if isinstance(item, dict):
                entry = cast(dict[object, object], item)
                if entry.get("type") == "text":
                    out.append(str(entry.get("text", "")))
    return "".join(out)


def _default_model_path(model: str) -> Path:
    return Path.home() / ".litert-lm" / "models" / model / "model.litertlm"


class LitertSessionBackend:
    name = "litert_session"

    def __init__(
        self,
        model: str = "gemma4-e2b",
        *,
        model_path: Path | None = None,
        backend: str = "cpu",
        max_tokens: int = 150,
        cache_dir: Path | None = None,
        engine_factory: Callable[[Path], Any] | None = None,
    ) -> None:
        self.model = model
        self.model_path = model_path if model_path is not None else _default_model_path(model)
        self.backend = backend
        self.max_tokens = max_tokens
        self.cache_dir = cache_dir
        self._engine_factory = engine_factory
        self._engine: Any = None
        self._conversation: Any = None
        self._system_message: str | None = None
        self._history: list[dict[str, str]] = []
        self._loaded = False

    def _create_engine(self, path: Path) -> Any:
        if self._engine_factory is not None:
            return self._engine_factory(path)
        import litert_lm

        litert_lm.set_min_log_severity(litert_lm.LogSeverity.ERROR)
        backend_name = self.backend.lower()
        if backend_name == "cpu":
            backend_obj: Any = litert_lm.Backend.CPU()
        elif backend_name == "gpu":
            backend_obj = litert_lm.Backend.GPU()
        elif backend_name == "npu":
            backend_obj = litert_lm.Backend.NPU()
        else:
            raise ValueError(f"unknown LiteRT backend {self.backend!r}")
        if self.cache_dir is not None:
            return litert_lm.Engine(str(path), backend=backend_obj, cache_dir=str(self.cache_dir))
        return litert_lm.Engine(str(path), backend=backend_obj)

    def load(self) -> None:
        if self._loaded:
            return
        if not self.model_path.is_file():
            raise RuntimeError(
                f"missing LiteRT-LM model file: {self.model_path} (slot model {self.model!r})"
            )
        log.info("loading LiteRT-LM session engine from %s", self.model_path)
        self._engine = self._create_engine(self.model_path)
        self._loaded = True

    def _close_conversation(self) -> None:
        conv = self._conversation
        self._conversation = None
        self._system_message = None
        self._history = []
        if conv is not None:
            try:
                conv.close()
            except Exception:
                pass

    def reset(self) -> None:
        self._close_conversation()

    def _ensure_conversation(
        self, system_message: str | None, history: list[dict[str, str]]
    ) -> Any:
        if (
            self._conversation is not None
            and self._system_message == system_message
            and self._history == history
        ):
            return self._conversation
        self._close_conversation()
        kwargs: dict[str, Any] = {"max_output_tokens": self.max_tokens}
        if system_message is not None:
            kwargs["system_message"] = system_message
        if history:
            kwargs["messages"] = history
        self._conversation = self._engine.create_conversation(**kwargs)
        self._system_message = system_message
        self._history = [dict(message) for message in history]
        return self._conversation

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        if not self._loaded:
            self.load()
        if not messages:
            raise ValueError("messages must not be empty")
        system_message: str | None = None
        history_messages: list[dict[str, str]] = []
        user_text = ""
        for index, message in enumerate(messages):
            role = message.get("role", "")
            content = message.get("content", "")
            if index == 0 and role == "system":
                system_message = content
            elif index == len(messages) - 1 and role == "user":
                user_text = content
            else:
                history_messages.append({"role": role, "content": content})
        if not user_text:
            raise ValueError("messages must end with a non-empty user message")

        conversation = self._ensure_conversation(system_message, history_messages)
        parts: list[str] = []
        for msg in conversation.send_message_async(user_text, max_output_tokens=self.max_tokens):
            text = message_text(msg)
            if not text:
                continue
            parts.append(text)
            if on_token is not None:
                on_token(text)
        reply = "".join(parts)
        self._history.extend(
            [
                {"role": "user", "content": user_text},
                {"role": "assistant", "content": reply},
            ]
        )
        return reply

    def close(self) -> None:
        self._close_conversation()
        engine = self._engine
        self._engine = None
        self._loaded = False
        if engine is not None:
            try:
                engine.close()
            except Exception:
                pass
