"""Audio backend for mock mode: records silence and discards playback."""

from __future__ import annotations

import logging

import numpy as np

log = logging.getLogger(__name__)


class NullAudio:
    name = "null"

    def __init__(self, sample_rate: int = 16000, record_seconds: float = 0.25) -> None:
        self._sample_rate = sample_rate
        self._record_seconds = record_seconds
        self.recorded = 0
        self.played: list[tuple[int, int]] = []

    def record_start(self) -> None:
        log.info("recording started (null audio)")

    def record_stop(self) -> np.ndarray:
        frames = max(1, int(self._sample_rate * self._record_seconds))
        self.recorded += 1
        log.info("recording stopped: %d samples of silence", frames)
        return np.zeros(frames, dtype=np.float32)

    def play(self, samples: np.ndarray, sample_rate: int) -> None:
        self.played.append((int(samples.size), int(sample_rate)))
        log.info("playback discarded: %d samples @ %d Hz", samples.size, sample_rate)

    def stop_playback(self) -> None:
        return None
