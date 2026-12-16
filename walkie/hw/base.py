"""Input backend contract.

Every input source (laptop keyboard, panel button, Raspberry Pi GPIO) emits the
same minimal event set, so the application never knows what hardware is
attached.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

EVENT_KINDS = ("ptt_press", "ptt_release", "model", "lang", "reset", "quit")


@dataclass(frozen=True)
class InputEvent:
    """A physical input action (one of ``EVENT_KINDS``)."""

    kind: str


class InputBackend(Protocol):
    name: str

    def start(self, emit: Callable[[InputEvent], None]) -> None: ...

    def stop(self) -> None: ...


class NullInput:
    """No-op input backend used by tests."""

    name = "null"

    def start(self, emit: Callable[[InputEvent], None]) -> None:
        return None

    def stop(self) -> None:
        return None
