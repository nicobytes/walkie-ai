"""Model swap manager (M5): stop old worker, RAM guard, start new worker."""

from __future__ import annotations

import logging
from collections.abc import Callable

from walkie.config import ModelSlot
from walkie.llm.backend import LLMBackend

log = logging.getLogger(__name__)


class SwapError(RuntimeError):
    """Raised when a model swap cannot be completed."""


class InsufficientMemoryError(SwapError):
    """Raised when free RAM is insufficient for the next model."""


def _default_available_gb() -> float:
    try:
        import psutil

        return float(psutil.virtual_memory().available) / (1024.0**3)
    except Exception:
        return float("inf")


class ModelManager:
    """Owns stop-then-start model swaps with a RAM guard.

    Overlap of two models in 8 GB is not safe (E05), so the old backend is
    always closed before the new one is created/loaded. The caller is expected
    to emit the spoken notice before calling :meth:`swap` (the notice uses TTS,
    not the old LLM).
    """

    def __init__(
        self,
        backend_factory: Callable[[ModelSlot], LLMBackend],
        *,
        available_gb: Callable[[], float] | None = None,
        min_headroom_gb: float = 0.5,
    ) -> None:
        self._factory = backend_factory
        self._available_gb = available_gb or _default_available_gb
        self.min_headroom_gb = min_headroom_gb

    def available_gb(self) -> float:
        return float(self._available_gb())

    def can_load(self, slot: ModelSlot) -> bool:
        return self.available_gb() >= slot.size_gb + self.min_headroom_gb

    def swap(
        self,
        current: LLMBackend,
        slot: ModelSlot,
        *,
        on_before_stop: Callable[[], None] | None = None,
    ) -> LLMBackend:
        if on_before_stop is not None:
            on_before_stop()
        log.info("stopping old LLM worker before loading %s", slot.id)
        current.close()
        available = self.available_gb()
        if available < slot.size_gb + self.min_headroom_gb:
            raise InsufficientMemoryError(
                f"not enough RAM for {slot.id}: need "
                f"{slot.size_gb + self.min_headroom_gb:.2f} GB, "
                f"have {available:.2f} GB"
            )
        new_backend = self._factory(slot)
        try:
            new_backend.load()
        except Exception:
            new_backend.close()
            raise
        return new_backend
