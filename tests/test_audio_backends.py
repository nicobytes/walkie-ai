from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import numpy as np

from walkie.audio.device import DeviceAudio
from walkie.audio.resample import resample_audio
from walkie.audio.stt import MoonshineSTT, correct_keyterms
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
        self.speeds: list[float] = []

    def synthesize(self, text: str, *, speed: float = 1.0) -> tuple[list[float], int]:
        self.texts.append(text)
        self.speeds.append(speed)
        return [0.0] * 24000, 24000


def test_moonshine_tts_uses_voice_ids_and_native_rate():
    calls: list[tuple[str, str | None]] = []
    engine = _FakeTTSEngine()

    def factory(language_tag: str, voice_id: str | None) -> Any:
        calls.append((language_tag, voice_id))
        return engine

    tts = MoonshineTTS(
        voices={"es": "es-es", "en": "en-us"},
        voice_ids={"es": "kokoro_em_alex"},
        speed=0.95,
        engine_factory=factory,
    )
    audio, sample_rate = tts.synthesize("Hola", "es")
    assert calls == [("es-es", "kokoro_em_alex")]
    assert engine.texts == ["Hola"]
    assert engine.speeds == [0.95]
    assert sample_rate == 24000
    assert audio.dtype == np.float32
    assert audio.size == 24000
    empty, empty_sr = tts.synthesize("", "es")
    assert empty.size == 0
    assert empty_sr == 16000


class _FakeRecognizer:
    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []
        self.keyterms: list[str] = []

    def set_keyterms(self, terms: list[str]) -> None:
        self.keyterms = terms

    def transcribe_without_streaming(self, samples: np.ndarray, sample_rate: int) -> Any:
        self.calls.append((int(samples.size), int(sample_rate)))
        return SimpleNamespace(
            lines=[SimpleNamespace(text=" hola "), SimpleNamespace(text="mundo")]
        )


def test_moonshine_stt_resamples_joins_lines_and_sets_keyterms():
    langs: list[str] = []
    recognizer = _FakeRecognizer()

    def factory(language: str) -> Any:
        langs.append(language)
        return recognizer

    stt = MoonshineSTT(
        languages=("es",),
        keyterms={"es": ["Big Bang", "Walkie"]},
        recognizer_factory=factory,
    )
    stt.load()
    assert recognizer.keyterms == ["Big Bang", "Walkie"]
    text = stt.transcribe(np.zeros(8000, dtype=np.float32), 16000, "es")
    assert langs == ["es"]
    assert text == "hola mundo"
    assert recognizer.calls == [(8000, 16000)]

    stt.transcribe(np.zeros(4000, dtype=np.float32), 8000, "es")
    assert recognizer.calls[-1] == (8000, 16000)


def test_correct_keyterms_fixes_near_misses() -> None:
    terms = ["Big Bang", "Raspberry Pi"]
    assert correct_keyterms("el big band del universo", terms) == "el Big Bang del universo"
    assert correct_keyterms("la big ban y el big bang", terms) == "la Big Bang y el Big Bang"
    assert correct_keyterms("un big band cualquiera", []) == "un big band cualquiera"
    assert (
        correct_keyterms("uso una raspberry pi para todo", terms)
        == "uso una Raspberry Pi para todo"
    )


def test_device_audio_no_stream_returns_empty_and_empty_play_is_noop():
    audio = DeviceAudio(sample_rate=16000)
    assert audio.record_stop().size == 0
    audio.play(np.zeros(0, dtype=np.float32), 16000)
