from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

import pytest

from walkie.app import WalkieApp
from walkie.audio.null import NullAudio
from walkie.audio.stt import MockSTT
from walkie.audio.tts import MockTTS
from walkie.config import ModelSlot, load_config
from walkie.hw.base import InputEvent, NullInput
from walkie.manager import InsufficientMemoryError, ModelManager
from walkie.states import State

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class _FakeBackend:
    name = "fake"

    def __init__(self, label: str, log: list[str]) -> None:
        self.label = label
        self.log = log
        self.loaded = False
        self.closed = False
        self._log(log, f"create:{label}")

    @staticmethod
    def _log(log: list[str], entry: str) -> None:
        log.append(entry)

    def load(self) -> None:
        self.loaded = True
        self.log.append(f"load:{self.label}")

    def reset(self) -> None:
        return None

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        return "ok"

    def close(self) -> None:
        self.closed = True
        self.log.append(f"close:{self.label}")


def _slot(slot_id: str, size_gb: float = 2.0) -> ModelSlot:
    return ModelSlot(
        id=slot_id,
        runtime="mock",
        model=slot_id,
        size_gb=size_gb,
        speed_class="normal",
        color="#60a5fa",
    )


def test_manager_stops_old_before_creating_new() -> None:
    log: list[str] = []
    old = _FakeBackend("old", log)
    log.clear()

    def factory(slot: ModelSlot) -> _FakeBackend:
        return _FakeBackend(slot.id, log)

    manager = ModelManager(factory, available_gb=lambda: 4.0)
    new = manager.swap(old, _slot("new"), on_before_stop=lambda: log.append("notice"))
    assert old.closed
    assert isinstance(new, _FakeBackend)
    assert new.loaded
    assert log == ["notice", "close:old", "create:new", "load:new"]


def test_manager_ram_guard_refuses_without_creating_new_backend() -> None:
    log: list[str] = []
    old = _FakeBackend("old", log)
    log.clear()
    created = 0

    def factory(slot: ModelSlot) -> _FakeBackend:
        nonlocal created
        created += 1
        return _FakeBackend(slot.id, log)

    manager = ModelManager(factory, available_gb=lambda: 2.0, min_headroom_gb=0.5)
    with pytest.raises(InsufficientMemoryError, match="not enough RAM"):
        manager.swap(old, _slot("big", size_gb=2.0), on_before_stop=lambda: log.append("notice"))
    assert old.closed
    assert created == 0
    assert log == ["notice", "close:old"]


def _make_app(*, failing_factory: bool = False) -> tuple[WalkieApp, MockTTS, NullAudio, list[str]]:
    config = load_config(CONFIG_DIR)
    slots = (_slot("first", 2.0), _slot("second", 2.0))
    models = replace(config.models, slots=slots)
    log: list[str] = []
    app_tts = MockTTS()
    audio = NullAudio()
    initial = _FakeBackend("first", log)

    def factory(slot: ModelSlot) -> _FakeBackend:
        if failing_factory:
            raise RuntimeError("boom")
        return _FakeBackend(slot.id, log)

    app = WalkieApp(
        replace(config.app, default_model="first"),
        models,
        config.persona,
        input_backend=NullInput(),
        audio=audio,
        stt=MockSTT("hola"),
        tts=app_tts,
        llm=initial,
        backend_factory=factory,
        available_gb=lambda: 8.0,
    )
    return app, app_tts, audio, log


def test_model_button_swaps_backend_with_spoken_notice() -> None:
    app, app_tts, audio, log = _make_app()
    app.handle(InputEvent("model"))
    assert app.state is State.IDLE
    assert app.current_model.id == "second"
    assert isinstance(app.llm, _FakeBackend)
    assert app.llm.label == "second"
    assert app_tts.calls == [("Cambiando a second.", "es")]
    assert len(audio.played) == 1
    assert "close:first" in log
    assert log.index("close:first") < log.index("create:second")


def test_model_swap_failure_enters_error_and_old_is_stopped() -> None:
    app, _, _, _ = _make_app(failing_factory=True)
    app.handle(InputEvent("model"))
    assert app.state is State.ERROR
    assert isinstance(app.llm, _FakeBackend)
    assert app.llm.closed
