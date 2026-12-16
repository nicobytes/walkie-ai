"""Audio I/O contract: raw 16 kHz mono float32 PCM in, synthesized PCM out."""

from __future__ import annotations

from typing import Protocol

import numpy as np


class AudioIO(Protocol):
    name: str

    def record_start(self) -> None: ...

    def record_stop(self) -> np.ndarray: ...

    def play(self, samples: np.ndarray, sample_rate: int) -> None: ...

    def stop_playback(self) -> None: ...
