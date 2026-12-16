"""Text-to-speech backends (moonshine-voice in real mode, silence in mock mode)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from typing import Any, Protocol

import numpy as np

log = logging.getLogger(__name__)

DEFAULT_VOICES: dict[str, str] = {"es": "es-es", "en": "en-us"}


class TTSBackend(Protocol):
    name: str

    def load(self) -> None: ...

    def synthesize(self, text: str, language: str) -> tuple[np.ndarray, int]: ...


class MockTTS:
    name = "mock"

    def __init__(self, sample_rate: int = 16000) -> None:
        self._sample_rate = sample_rate
        self.calls: list[tuple[str, str]] = []

    def load(self) -> None:
        return None

    def synthesize(self, text: str, language: str) -> tuple[np.ndarray, int]:
        self.calls.append((text, language))
        frames = max(1, int(self._sample_rate * 0.1))
        return np.zeros(frames, dtype=np.float32), self._sample_rate


class MoonshineTTS:
    """Moonshine Voice TTS, one engine per language, returned at native rate.

    ``voices`` maps app language codes to Moonshine language tags (``es`` ->
    ``es-es``) and ``voice_ids`` optionally selects a catalog voice per language
    (e.g. ``kokoro_ef_dora``, ``piper_es_MX-claude-high``).
    """

    name = "moonshine"

    def __init__(
        self,
        voices: Mapping[str, str] | None = None,
        sample_rate: int = 16000,
        *,
        voice_ids: Mapping[str, str] | None = None,
        speed: float = 1.0,
        engine_factory: Callable[[str, str | None], Any] | None = None,
    ) -> None:
        self._voices = dict(DEFAULT_VOICES if voices is None else voices)
        self._voice_ids = dict(voice_ids or {})
        self._sample_rate = sample_rate
        self._speed = speed
        self._engine_factory = engine_factory
        self._engines: dict[tuple[str, str | None], Any] = {}

    def _language_tag(self, language: str) -> str:
        return self._voices.get(language, language)

    def _voice_id(self, language: str) -> str | None:
        return self._voice_ids.get(language)

    def load(self) -> None:
        for code in self._voices:
            engine = self._engine(code)
            warmup = "Hola." if self._language_tag(code).startswith("es") else "Hello."
            engine.synthesize(warmup, speed=self._speed)

    def _create_engine(self, language_tag: str, voice_id: str | None) -> Any:
        if self._engine_factory is not None:
            return self._engine_factory(language_tag, voice_id)
        from moonshine_voice import TextToSpeech

        engine: Any = TextToSpeech().language(language_tag)
        if voice_id:
            engine.voice(voice_id)
        engine.load()
        return engine

    def _engine(self, language: str) -> Any:
        language_tag = self._language_tag(language)
        voice_id = self._voice_id(language)
        key = (language_tag, voice_id)
        if key not in self._engines:
            log.info("loading TTS voice %s (%s)", voice_id or "default", language_tag)
            self._engines[key] = self._create_engine(language_tag, voice_id)
        return self._engines[key]

    def synthesize(self, text: str, language: str) -> tuple[np.ndarray, int]:
        engine = self._engine(language)
        if not text.strip():
            return np.zeros(0, dtype=np.float32), self._sample_rate
        audio, sample_rate = engine.synthesize(text, speed=self._speed)
        return np.asarray(audio, dtype=np.float32), int(sample_rate)
