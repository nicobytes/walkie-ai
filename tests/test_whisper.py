from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np

from walkie.audio.whisper import WhisperSTT


class _FakeWhisperModel:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def transcribe(
        self,
        audio: np.ndarray,
        *,
        language: str | None,
        beam_size: int,
        vad_filter: bool,
        condition_on_previous_text: bool,
    ) -> tuple[list[SimpleNamespace], SimpleNamespace]:
        self.calls.append(
            {
                "size": int(audio.size),
                "language": language,
                "beam_size": beam_size,
                "vad_filter": vad_filter,
                "condition_on_previous_text": condition_on_previous_text,
            }
        )
        return (
            [SimpleNamespace(text=" hola "), SimpleNamespace(text="mundo")],
            SimpleNamespace(language="es", language_probability=0.99),
        )


def test_whisper_transcribes_and_passes_language():
    fake = _FakeWhisperModel()
    sizes: list[str] = []

    def factory(size: str) -> Any:
        sizes.append(size)
        return fake

    stt = WhisperSTT(model_size="small", beam_size=2, model_factory=factory)
    stt.load()
    stt.load()
    assert sizes == ["small"]
    text = stt.transcribe(np.zeros(8000, dtype=np.float32), 16000, "es")
    assert text == "hola mundo"
    assert fake.calls == [
        {
            "size": 8000,
            "language": "es",
            "beam_size": 2,
            "vad_filter": False,
            "condition_on_previous_text": False,
        }
    ]
    assert stt.transcribe(np.zeros(0, dtype=np.float32), 16000, "es") == ""
    assert len(fake.calls) == 1
