"""Text-to-speech backends (moonshine-voice in real mode, silence in mock mode)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any, Protocol

import numpy as np

from walkie.audio.resample import resample_audio

log = logging.getLogger(__name__)

DEFAULT_VOICES: dict[str, str] = {"es": "es-es", "en": "en-us"}


class TTSBackend(Protocol):
    name: str

    def load(self) -> None: ...

    def synthesize(self, text: str, language: str) -> np.ndarray: ...


class MockTTS:
    name = "mock"

    def __init__(self, sample_rate: int = 16000) -> None:
        self._sample_rate = sample_rate
        self.calls: list[tuple[str, str]] = []

    def load(self) -> None:
        return None

    def synthesize(self, text: str, language: str) -> np.ndarray:
        self.calls.append((text, language))
        frames = max(1, int(self._sample_rate * 0.1))
        return np.zeros(frames, dtype=np.float32)


class MoonshineTTS:
    """Moonshine Voice TTS, one engine per voice, resampled to the app rate."""

    name = "moonshine"

    def __init__(
        self,
        voices: Mapping[str, str] | None = None,
        sample_rate: int = 16000,
        *,
        engine_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self._voices = dict(DEFAULT_VOICES if voices is None else voices)
        self._sample_rate = sample_rate
        self._engine_factory = engine_factory
        self._engines: dict[str, Any] = {}

    def load(self) -> None:
        for voice in self._voices.values():
            engine = self._engine(voice)
            warmup = "Hola." if voice.startswith("es") else "Hello."
            engine.synthesize(warmup)

    def _create_engine(self, voice: str) -> Any:
        if self._engine_factory is not None:
            return self._engine_factory(voice)
        from moonshine_voice import TextToSpeech

        engine: Any = TextToSpeech().language(voice)
        engine.load()
        return engine

    def _engine(self, voice: str) -> Any:
        if voice not in self._engines:
            log.info("loading TTS voice %s", voice)
            self._engines[voice] = self._create_engine(voice)
        return self._engines[voice]

    def synthesize(self, text: str, language: str) -> np.ndarray:
        voice = self._voices.get(language, language)
        engine = self._engine(voice)
        if not text.strip():
            return np.zeros(0, dtype=np.float32)
        audio, sample_rate = engine.synthesize(text)
        samples = np.asarray(audio, dtype=np.float32)
        return resample_audio(samples, int(sample_rate), self._sample_rate)
