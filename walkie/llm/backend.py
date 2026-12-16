"""LLM backend contract.

Every runtime (mock, LiteRT-LM http/session, ONNX Runtime GenAI) exposes the
same streaming chat call, so the application is runtime-agnostic.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Protocol


class LLMBackend(Protocol):
    name: str

    def load(self) -> None: ...

    def reset(self) -> None: ...

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str: ...

    def close(self) -> None: ...
