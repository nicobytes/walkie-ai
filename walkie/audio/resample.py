"""Small audio helpers shared by the real STT/TTS backends."""

from __future__ import annotations

import numpy as np


def resample_audio(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Resample mono float32 audio to ``dst_rate`` using linear interpolation."""
    audio = np.asarray(samples, dtype=np.float32)
    if src_rate <= 0 or dst_rate <= 0:
        raise ValueError("sample rates must be positive")
    if src_rate == dst_rate or audio.size == 0:
        return audio.astype(np.float32, copy=False)
    dst_len = max(1, int(round(audio.size * (dst_rate / float(src_rate)))))
    x_old = np.linspace(0.0, 1.0, num=audio.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=dst_len, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(np.float32)
