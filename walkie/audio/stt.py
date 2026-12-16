"""Speech-to-text backends (Moonshine in real mode, fixed text in mock mode)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from typing import Any, Protocol

import numpy as np

from walkie.audio.resample import resample_audio

log = logging.getLogger(__name__)

STT_SAMPLE_RATE = 16000


class STTBackend(Protocol):
    name: str

    def load(self) -> None: ...

    def transcribe(self, samples: np.ndarray, sample_rate: int, language: str) -> str: ...


class MockSTT:
    name = "mock"

    def __init__(self, text: str = "hola, ¿qué tal?") -> None:
        self.text = text
        self.calls: list[tuple[str, int]] = []

    def load(self) -> None:
        return None

    def transcribe(self, samples: np.ndarray, sample_rate: int, language: str) -> str:
        self.calls.append((language, int(samples.size)))
        return self.text


class MoonshineSTT:
    """Moonshine Voice transcriber, one recognizer per language.

    Importing and loading ``moonshine_voice`` happens lazily so mock mode and
    L0 tests never touch the model files.
    """

    name = "moonshine"

    def __init__(
        self,
        languages: Sequence[str] = ("es", "en"),
        *,
        recognizer_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self._languages = tuple(languages)
        self._recognizer_factory = recognizer_factory
        self._recognizers: dict[str, Any] = {}

    def load(self) -> None:
        for language in self._languages:
            self._recognizer(language)

    def _create_recognizer(self, language: str) -> Any:
        if self._recognizer_factory is not None:
            return self._recognizer_factory(language)
        from moonshine_voice import Transcriber, get_model_for_language

        model_path, model_arch = get_model_for_language(language)
        recognizer: Any = Transcriber(model_path=model_path, model_arch=model_arch)
        # Warm up ONNX Runtime once so the first real utterance is not penalised.
        recognizer.transcribe_without_streaming(np.zeros(8000, dtype=np.float32), STT_SAMPLE_RATE)
        return recognizer

    def _recognizer(self, language: str) -> Any:
        if language not in self._recognizers:
            log.info("loading STT model for %s", language)
            self._recognizers[language] = self._create_recognizer(language)
        return self._recognizers[language]

    def transcribe(self, samples: np.ndarray, sample_rate: int, language: str) -> str:
        audio = resample_audio(samples, sample_rate, STT_SAMPLE_RATE)
        recognizer = self._recognizer(language)
        transcript: Any = recognizer.transcribe_without_streaming(audio, STT_SAMPLE_RATE)
        lines: Any = transcript.lines
        return " ".join(str(line.text).strip() for line in lines).strip()
