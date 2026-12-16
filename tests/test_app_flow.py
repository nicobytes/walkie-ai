import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from walkie.app import WalkieApp
from walkie.audio.null import NullAudio
from walkie.audio.stt import MockSTT
from walkie.audio.tts import MockTTS
from walkie.config import load_config
from walkie.hw.base import InputEvent, NullInput
from walkie.llm.backend import LLMBackend
from walkie.llm.mock import MockBackend
from walkie.states import State

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


@dataclass(frozen=True)
class MockParts:
    llm: MockBackend
    stt: MockSTT
    tts: MockTTS
    audio: NullAudio


def _build(
    llm: LLMBackend | None = None,
    tts: MockTTS | None = None,
    stt: MockSTT | None = None,
) -> tuple[WalkieApp, MockParts]:
    config = load_config(CONFIG_DIR)
    default_llm = MockBackend(reply="Hola, te escucho.")
    parts = MockParts(
        llm=default_llm,
        stt=MockSTT("hola") if stt is None else stt,
        tts=MockTTS() if tts is None else tts,
        audio=NullAudio(),
    )
    app = WalkieApp(
        config.app,
        config.models,
        config.persona,
        input_backend=NullInput(),
        audio=parts.audio,
        stt=parts.stt,
        tts=parts.tts,
        llm=default_llm if llm is None else llm,
    )
    return app, parts


def test_full_turn_ends_idle_with_reply():
    app, parts = _build()

    app.handle(InputEvent("ptt_press"))
    assert app.state is State.LISTENING

    app.handle(InputEvent("ptt_release"))
    assert app.wait_for_idle(2)
    assert app.state is State.IDLE
    assert app.last_transcript == "hola"
    assert app.last_reply == "Hola, te escucho."
    assert len(app.history) == 2

    assert parts.llm.calls == 1
    messages = parts.llm.last_messages
    assert messages[0] == {"role": "system", "content": app.persona.prompt}
    assert messages[-1] == {"role": "user", "content": "hola"}

    assert parts.audio.recorded == 1
    assert len(parts.audio.played) == 1
    assert parts.tts.calls == [("Hola, te escucho.", "es")]


def test_second_turn_sends_history():
    app, parts = _build()
    for _ in range(2):
        app.handle(InputEvent("ptt_press"))
        app.handle(InputEvent("ptt_release"))
        assert app.wait_for_idle(2)

    messages = parts.llm.last_messages
    assert [message["role"] for message in messages] == [
        "system",
        "user",
        "assistant",
        "user",
    ]


def test_history_is_trimmed_to_limit():
    app, _ = _build()
    app.config = replace(app.config, limits=replace(app.config.limits, history_turns=1))
    for _ in range(3):
        app.handle(InputEvent("ptt_press"))
        app.handle(InputEvent("ptt_release"))
        assert app.wait_for_idle(2)
    assert len(app.history) == 2


def test_model_button_rotates_slots_only_when_idle():
    app, _ = _build()
    assert app.current_model.id == "gemma4-e2b"

    app.handle(InputEvent("model"))
    assert app.current_model.id == "phi4-mini"
    app.handle(InputEvent("model"))
    assert app.current_model.id == "gemma3-1b"
    app.handle(InputEvent("model"))
    assert app.current_model.id == "gemma4-e2b"

    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("model"))
    assert app.current_model.id == "gemma4-e2b"
    assert app.state is State.LISTENING


def test_lang_button_rotates_languages():
    app, _ = _build()
    assert app.language == "es"
    app.handle(InputEvent("lang"))
    assert app.language == "en"
    app.handle(InputEvent("lang"))
    assert app.language == "es"


def test_reset_clears_history():
    app, _ = _build()
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert app.wait_for_idle(2)
    assert app.history

    app.handle(InputEvent("reset"))
    assert app.history == []
    assert app.last_transcript == ""
    assert app.last_reply == ""


def test_ptt_release_without_press_is_ignored():
    app, parts = _build()
    app.handle(InputEvent("ptt_release"))
    assert app.wait_for_idle(2)
    assert app.state is State.IDLE
    assert parts.llm.calls == 0


def test_failure_enters_error_and_reset_recovers():
    class FailingLLM:
        name = "failing"

        def load(self) -> None:
            return None

        def reset(self) -> None:
            return None

        def chat(
            self,
            messages: Sequence[dict[str, str]],
            on_token: Callable[[str], None] | None = None,
        ) -> str:
            raise RuntimeError("boom")

        def close(self) -> None:
            return None

    app, _ = _build(llm=FailingLLM())
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert app.wait_for_idle(2)
    assert app.state is State.ERROR

    app.handle(InputEvent("reset"))
    assert app.state is State.IDLE
    assert app.history == []


def test_empty_transcript_skips_llm_and_returns_idle():
    app, parts = _build(stt=MockSTT("   "))
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert app.wait_for_idle(2)
    assert app.state is State.IDLE
    assert parts.llm.calls == 0
    assert app.history == []
    assert parts.tts.calls == []


def test_snapshot_contains_panel_fields():
    app, _ = _build()
    snapshot = app.snapshot()
    assert snapshot["state"] == "idle"
    assert snapshot["model"] == "gemma4-e2b"
    assert snapshot["runtime"] == "litert_http"
    assert snapshot["llm"] == "mock"
    assert snapshot["language"] == "es"
    assert snapshot["persona"] == "Walkie"
    assert len(snapshot["persona_hash"]) == 64
    assert snapshot["history_messages"] == 0


def test_reply_is_chunked_by_sentence_for_tts():
    app, parts = _build(llm=MockBackend(reply="Primera frase. Segunda frase. Tercera."))
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert app.wait_for_idle(2)
    assert parts.tts.calls == [
        ("Primera frase.", "es"),
        ("Segunda frase.", "es"),
        ("Tercera.", "es"),
    ]
    assert app.last_reply == "Primera frase. Segunda frase. Tercera."


class _GateLLM:
    name = "gate"

    def __init__(self) -> None:
        self.first_emitted = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def load(self) -> None:
        return None

    def reset(self) -> None:
        return None

    def close(self) -> None:
        return None

    def chat(
        self,
        messages: Sequence[dict[str, str]],
        on_token: Callable[[str], None] | None = None,
    ) -> str:
        self.calls += 1
        if on_token is not None:
            on_token("Hola. ")
        self.first_emitted.set()
        if not self.release.wait(2.0):
            raise RuntimeError("gate timeout")
        if on_token is not None:
            on_token("Adiós.")
        return "Hola. Adiós."


def _wait_for(predicate: Callable[[], bool], timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("condition not met before timeout")
        time.sleep(0.01)


def test_first_sentence_is_synthesized_while_llm_streams():
    llm = _GateLLM()
    app, parts = _build(llm=llm)
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert llm.first_emitted.wait(2.0)
    _wait_for(lambda: len(parts.tts.calls) >= 1)
    _wait_for(lambda: app.state is State.SPEAKING)
    assert parts.tts.calls == [("Hola.", "es")]

    llm.release.set()
    assert app.wait_for_idle(2)
    assert app.state is State.IDLE
    assert parts.tts.calls == [("Hola.", "es"), ("Adiós.", "es")]
    assert app.last_reply == "Hola. Adiós."


def test_barge_in_while_speaking_cancels_turn():
    llm = _GateLLM()
    app, parts = _build(llm=llm)
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert llm.first_emitted.wait(2.0)
    _wait_for(lambda: app.state is State.SPEAKING)

    app.handle(InputEvent("ptt_press"))
    assert app.state is State.LISTENING
    llm.release.set()
    time.sleep(0.1)
    assert app.state is State.LISTENING
    assert app.history == []
    assert parts.tts.calls == [("Hola.", "es")]

    app.handle(InputEvent("reset"))
    assert app.state is State.IDLE
