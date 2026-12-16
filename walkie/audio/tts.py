"""Text-to-speech backends (moonshine-voice in real mode, silence in mock mode)."""

from __future__ import annotations

from typing import Protocol

import numpy as np


class TTSBackend(Protocol):
    name: str

    def synthesize(self, text: str, language: str) -> np.ndarray: ...


class MockTTS:
    name = "mock"

    def __init__(self, sample_rate: int = 16000) -> None:
        self._sample_rate = sample_rate
        self.calls: list[tuple[str, str]] = []

    def synthesize(self, text: str, language: str) -> np.ndarray:
        self.calls.append((text, language))
        frames = max(1, int(self._sample_rate * 0.1))
        return np.zeros(frames, dtype=np.float32)
