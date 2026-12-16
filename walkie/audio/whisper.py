"""Whisper STT backend via faster-whisper (multilingual, general vocabulary)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import numpy as np

from walkie.audio.resample import resample_audio

log = logging.getLogger(__name__)

WHISPER_SAMPLE_RATE = 16000


class WhisperSTT:
    """faster-whisper backend: one multilingual model for all languages.

    Unlike Moonshine's per-language recognizers, Whisper handles mixed-language
    speech and arbitrary proper nouns better. It is heavier; measure on the Pi
    in E04 before choosing model size (tiny/base/small) there.
    """

    name = "whisper"

    def __init__(
        self,
        model_size: str = "small",
        *,
        device: str = "cpu",
        compute_type: str = "int8",
        beam_size: int = 1,
        model_factory: Callable[..., Any] | None = None,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.beam_size = beam_size
        self._model_factory = model_factory
        self._model: Any = None

    def load(self) -> None:
        if self._model is not None:
            return
        if self._model_factory is not None:
            self._model = self._model_factory(self.model_size)
            return
        from faster_whisper import WhisperModel

        log.info(
            "loading Whisper STT model %s (%s, %s)",
            self.model_size,
            self.device,
            self.compute_type,
        )
        self._model = WhisperModel(
            self.model_size,
            device=self.device,
            compute_type=self.compute_type,
        )

    def transcribe(self, samples: np.ndarray, sample_rate: int, language: str) -> str:
        if not samples.size:
            return ""
        model: Any = self._model
        if model is None:
            self.load()
            model = self._model
        audio = resample_audio(samples, sample_rate, WHISPER_SAMPLE_RATE)
        segments: Any
        info: Any
        segments, info = model.transcribe(
            audio,
            language=language if language in ("es", "en") else None,
            beam_size=self.beam_size,
            vad_filter=False,
            condition_on_previous_text=False,
        )
        text = " ".join(str(segment.text).strip() for segment in segments).strip()
        log.debug("whisper language=%s p=%.2f", info.language, info.language_probability)
        return text
