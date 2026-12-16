"""Deterministic LLM stand-in for L0/L1 tests and the mock dev loop."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Sequence

log = logging.getLogger(__name__)


class MockBackend:
    name = "mock"

    def __init__(self, reply: str | None = None, delay_per_word: float = 0.0) -> None:
        self.reply = reply
        self.delay_per_word = delay_per_word
        self.loaded = False
        self.calls = 0
        self.last_messages: list[dict[str, str]] = []
        self.seen_messages: list[list[dict[str, str]]] = []

    def load(self) -> None:
        self.loaded = True
        log.info("mock LLM ready")

    def reset(self) -> None:
        self.calls = 0
        self.last_messages = []
        self.seen_messages = []

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        self.calls += 1
        conversation = [dict(message) for message in messages]
        self.last_messages = conversation
        self.seen_messages.append(conversation)

        user_text = next(
            (
                message["content"]
                for message in reversed(conversation)
                if message.get("role") == "user"
            ),
            "",
        )
        reply = self.reply if self.reply is not None else f"Mock reply to: {user_text}"

        if on_token is None:
            return reply

        words = reply.split(" ")
        for index, word in enumerate(words):
            token = word if index == len(words) - 1 else word + " "
            on_token(token)
            if self.delay_per_word:
                time.sleep(self.delay_per_word)
        return reply

    def close(self) -> None:
        return None
