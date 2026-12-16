"""Speech-to-text backends (Moonshine in real mode, fixed text in mock mode)."""

from __future__ import annotations

from typing import Protocol

import numpy as np


class STTBackend(Protocol):
    name: str

    def transcribe(self, samples: np.ndarray, sample_rate: int, language: str) -> str: ...


class MockSTT:
    name = "mock"

    def __init__(self, text: str = "hola, ¿qué tal?") -> None:
        self.text = text
        self.calls: list[tuple[str, int]] = []

    def transcribe(self, samples: np.ndarray, sample_rate: int, language: str) -> str:
        self.calls.append((language, int(samples.size)))
        return self.text
