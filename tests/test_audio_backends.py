from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np

from walkie.audio.device import DeviceAudio
from walkie.audio.resample import resample_audio
from walkie.audio.stt import MoonshineSTT
from walkie.audio.tts import MoonshineTTS


def test_resample_changes_length_and_keeps_float32():
    source = np.linspace(0.0, 1.0, num=24000, dtype=np.float32)
    result = resample_audio(source, 24000, 16000)
    assert result.dtype == np.float32
    assert result.size == 16000
    same = resample_audio(source, 16000, 16000)
    assert same.size == 24000
    assert resample_audio(np.zeros(0, dtype=np.float32), 24000, 16000).size == 0


class _FakeTTSEngine:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def synthesize(self, text: str) -> tuple[list[float], int]:
        self.texts.append(text)
        return [0.0] * 24000, 24000


def test_moonshine_tts_maps_voice_and_resamples():
    voices: list[str] = []
    engine = _FakeTTSEngine()

    def factory(voice: str) -> Any:
        voices.append(voice)
        return engine

    tts = MoonshineTTS(
        voices={"es": "es-es", "en": "en-us"},
        sample_rate=16000,
        engine_factory=factory,
    )
    audio = tts.synthesize("Hola", "es")
    assert voices == ["es-es"]
    assert engine.texts == ["Hola"]
    assert audio.dtype == np.float32
    assert audio.size == 16000
    assert tts.synthesize("", "es").size == 0


class _FakeRecognizer:
    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    def transcribe_without_streaming(self, samples: np.ndarray, sample_rate: int) -> Any:
        self.calls.append((int(samples.size), int(sample_rate)))
        return SimpleNamespace(
            lines=[SimpleNamespace(text=" hola "), SimpleNamespace(text="mundo")]
        )


def test_moonshine_stt_resamples_and_joins_lines():
    langs: list[str] = []
    recognizer = _FakeRecognizer()

    def factory(language: str) -> Any:
        langs.append(language)
        return recognizer

    stt = MoonshineSTT(languages=("es",), recognizer_factory=factory)
    stt.load()
    text = stt.transcribe(np.zeros(8000, dtype=np.float32), 16000, "es")
    assert langs == ["es"]
    assert text == "hola mundo"
    assert recognizer.calls == [(8000, 16000)]

    stt.transcribe(np.zeros(4000, dtype=np.float32), 8000, "es")
    assert recognizer.calls[-1] == (8000, 16000)


def test_device_audio_no_stream_returns_empty_and_empty_play_is_noop():
    audio = DeviceAudio(sample_rate=16000)
    assert audio.record_stop().size == 0
    audio.play(np.zeros(0, dtype=np.float32), 16000)
