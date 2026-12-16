"""Speech-to-text backends (Moonshine in real mode, fixed text in mock mode)."""

from __future__ import annotations

import difflib
import logging
import re
from collections.abc import Callable, Mapping, Sequence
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


def correct_keyterms(text: str, keyterms: Sequence[str]) -> str:
    """Fix near-misses of configured proper nouns in a transcript."""
    if not text or not keyterms:
        return text
    tokens = text.split()
    for term in keyterms:
        term_words = term.split()
        width = len(term_words)
        if width == 0:
            continue
        index = 0
        while index + width <= len(tokens):
            window = tokens[index : index + width]
            cleaned = " ".join(word.strip(".,;:!?¿¡\"'()[]{}") for word in window)
            similarity = difflib.SequenceMatcher(None, cleaned.lower(), term.lower()).ratio()
            if cleaned.lower() == term.lower() or similarity >= 0.82:
                original = window[0]
                prefix = original[: len(original) - len(original.lstrip("¿¡\"'("))]
                last = window[-1]
                suffix = last[len(last.rstrip(".,;:!?\"')]")) :]
                tokens[index : index + width] = [f"{prefix}{term}{suffix}"]
                index += 1
            else:
                index += 1
    return " ".join(tokens)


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
        keyterms: Mapping[str, Sequence[str]] | None = None,
        recognizer_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self._languages = tuple(languages)
        self._keyterms = {lang: tuple(terms) for lang, terms in (keyterms or {}).items()}
        self._recognizer_factory = recognizer_factory
        self._recognizers: dict[str, Any] = {}

    def load(self) -> None:
        for language in self._languages:
            self._recognizer(language)

    def _create_recognizer(self, language: str) -> Any:
        if self._recognizer_factory is not None:
            recognizer: Any = self._recognizer_factory(language)
        else:
            from moonshine_voice import Transcriber, get_model_for_language

            model_path, model_arch = get_model_for_language(language)
            recognizer = Transcriber(model_path=model_path, model_arch=model_arch)
            # Warm up ONNX Runtime once so the first real utterance is not penalised.
            recognizer.transcribe_without_streaming(
                np.zeros(8000, dtype=np.float32), STT_SAMPLE_RATE
            )
        terms = list(self._keyterms.get(language, ()))
        setter: Any = getattr(recognizer, "set_keyterms", None)
        if terms and callable(setter):
            try:
                setter(terms)
            except Exception as exc:
                log.warning("could not apply STT keyterms for %s: %s", language, exc)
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
        text = " ".join(str(line.text).strip() for line in lines).strip()
        text = re.sub(r"\s+", " ", text)
        return correct_keyterms(text, self._keyterms.get(language, ()))
