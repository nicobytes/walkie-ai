"""Real audio I/O via sounddevice (Mac dev, USB audio or ALSA on the Pi)."""

from __future__ import annotations

import logging
import threading
from typing import Any

import numpy as np

log = logging.getLogger(__name__)


class DeviceAudio:
    """Capture 16 kHz mono float32 from the default mic and play via speaker.

    Input/output devices can be selected with constructor arguments or the
    ``WALKIE_INPUT_DEVICE`` / ``WALKIE_OUTPUT_DEVICE`` environment variables.
    """

    name = "device"

    def __init__(
        self,
        sample_rate: int = 16000,
        input_device: int | str | None = None,
        output_device: int | str | None = None,
    ) -> None:
        self._sample_rate = sample_rate
        self._input_device = input_device
        self._output_device = output_device
        self._stream: Any = None
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._playing = threading.Event()

    def _sd(self) -> Any:
        import sounddevice as sd

        return sd

    def record_start(self) -> None:
        sd = self._sd()
        if self._stream is not None:
            self.record_stop()
        with self._lock:
            self._chunks = []

        def callback(indata: np.ndarray, frames: int, time_info: Any, status: Any) -> None:
            if status:
                log.debug("audio input status: %s", status)
            mono: np.ndarray = np.array(indata[:, 0], dtype=np.float32)
            with self._lock:
                self._chunks.append(mono)

        stream = sd.InputStream(
            samplerate=self._sample_rate,
            channels=1,
            dtype="float32",
            device=self._input_device,
            callback=callback,
        )
        stream.start()
        self._stream = stream
        log.info("recording started (device audio @ %d Hz)", self._sample_rate)

    def record_stop(self) -> np.ndarray:
        stream = self._stream
        self._stream = None
        if stream is not None:
            stream.stop()
            stream.close()
        with self._lock:
            chunks = self._chunks
            self._chunks = []
        if not chunks:
            return np.zeros(0, dtype=np.float32)
        samples = np.concatenate(chunks).astype(np.float32, copy=False)
        log.info("recording stopped: %.2f s", samples.size / float(self._sample_rate))
        return samples

    def play(self, samples: np.ndarray, sample_rate: int) -> None:
        audio = np.asarray(samples, dtype=np.float32)
        if audio.size == 0:
            return
        sd = self._sd()
        self._playing.set()
        try:
            sd.play(audio, samplerate=sample_rate, device=self._output_device, blocking=True)
        finally:
            self._playing.clear()

    def stop_playback(self) -> None:
        if self._playing.is_set():
            self._sd().stop()
