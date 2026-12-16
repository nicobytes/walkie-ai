from dataclasses import replace
from pathlib import Path

from walkie.app import WalkieApp
from walkie.audio.null import NullAudio
from walkie.audio.stt import MockSTT
from walkie.audio.tts import MockTTS
from walkie.config import load_config
from walkie.hw.base import InputEvent, NullInput
from walkie.llm.mock import MockBackend
from walkie.states import State

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def _build(**overrides):
    config = load_config(CONFIG_DIR)
    parts = {
        "llm": overrides.get("llm", MockBackend(reply="Hola, te escucho.")),
        "stt": overrides.get("stt", MockSTT("hola")),
        "tts": overrides.get("tts", MockTTS()),
        "audio": overrides.get("audio", NullAudio()),
    }
    app = WalkieApp(
        config.app,
        config.models,
        config.persona,
        input_backend=NullInput(),
        audio=parts["audio"],
        stt=parts["stt"],
        tts=parts["tts"],
        llm=parts["llm"],
    )
    return app, parts


def test_full_turn_ends_idle_with_reply():
    app, parts = _build()

    app.handle(InputEvent("ptt_press"))
    assert app.state is State.LISTENING

    app.handle(InputEvent("ptt_release"))
    assert app.state is State.IDLE
    assert app.last_transcript == "hola"
    assert app.last_reply == "Hola, te escucho."
    assert len(app.history) == 2

    assert parts["llm"].calls == 1
    messages = parts["llm"].last_messages
    assert messages[0] == {"role": "system", "content": app.persona.prompt}
    assert messages[-1] == {"role": "user", "content": "hola"}

    assert parts["audio"].recorded == 1
    assert len(parts["audio"].played) == 1
    assert parts["tts"].calls == [("Hola, te escucho.", "es")]


def test_second_turn_sends_history():
    app, parts = _build()
    for _ in range(2):
        app.handle(InputEvent("ptt_press"))
        app.handle(InputEvent("ptt_release"))

    messages = parts["llm"].last_messages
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
    assert app.history

    app.handle(InputEvent("reset"))
    assert app.history == []
    assert app.last_transcript == ""
    assert app.last_reply == ""


def test_ptt_release_without_press_is_ignored():
    app, parts = _build()
    app.handle(InputEvent("ptt_release"))
    assert app.state is State.IDLE
    assert parts["llm"].calls == 0


def test_failure_enters_error_and_reset_recovers():
    class FailingLLM:
        name = "failing"

        def load(self):
            return None

        def reset(self):
            return None

        def chat(self, messages, on_token=None):
            raise RuntimeError("boom")

    app, _ = _build(llm=FailingLLM())
    app.handle(InputEvent("ptt_press"))
    app.handle(InputEvent("ptt_release"))
    assert app.state is State.ERROR

    app.handle(InputEvent("reset"))
    assert app.state is State.IDLE
    assert app.history == []


def test_snapshot_contains_panel_fields():
    app, _ = _build()
    snapshot = app.snapshot()
    assert snapshot["state"] == "idle"
    assert snapshot["model"] == "gemma4-e2b"
    assert snapshot["language"] == "es"
    assert snapshot["persona"] == "Walkie"
    assert len(snapshot["persona_hash"]) == 64
    assert snapshot["history_messages"] == 0
