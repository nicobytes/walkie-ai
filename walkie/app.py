"""Application orchestrator: state machine + mic + STT + LLM + TTS."""

from __future__ import annotations

import logging
import queue
from typing import Any

import numpy as np

from walkie import __version__
from walkie.audio.base import AudioIO
from walkie.audio.stt import STTBackend
from walkie.audio.tts import TTSBackend
from walkie.config import AppConfig, ModelsConfig, ModelSlot
from walkie.hw.base import InputBackend, InputEvent
from walkie.llm.backend import LLMBackend
from walkie.persona import Persona, greeting_for, persona_hash
from walkie.states import Event, Machine, State

log = logging.getLogger(__name__)


class WalkieApp:
    """Single-threaded half-duplex loop.

    Hold PTT -> record -> release -> transcribe -> generate -> speak -> idle.
    Pressing PTT while speaking interrupts playback and starts listening again.
    """

    def __init__(
        self,
        config: AppConfig,
        models: ModelsConfig,
        persona: Persona,
        *,
        input_backend: InputBackend,
        audio: AudioIO,
        stt: STTBackend,
        tts: TTSBackend,
        llm: LLMBackend,
    ) -> None:
        self.config = config
        self.models = models
        self.persona = persona
        self.input = input_backend
        self.audio = audio
        self.stt = stt
        self.tts = tts
        self.llm = llm

        self.machine = Machine()
        self.persona_hash = persona_hash(persona)
        self.history: list[dict[str, str]] = []
        self.last_transcript = ""
        self.last_reply = ""

        self._model_index = self._index_of_model(config.default_model)
        self._lang_index = self._index_of_language(config.default_language)
        self._queue: queue.Queue[InputEvent] = queue.Queue()

    # ------------------------------------------------------------------ lookups

    def _index_of_model(self, slot_id: str) -> int:
        for index, slot in enumerate(self.models.slots):
            if slot.id == slot_id:
                return index
        raise ValueError(f"Unknown model slot: {slot_id!r}")

    def _index_of_language(self, code: str) -> int:
        for index, language in enumerate(self.config.languages):
            if language.code == code:
                return index
        raise ValueError(f"Unknown language: {code!r}")

    @property
    def state(self) -> State:
        return self.machine.state

    @property
    def current_model(self) -> ModelSlot:
        return self.models.slots[self._model_index]

    @property
    def language(self) -> str:
        return self.config.languages[self._lang_index].code

    # ----------------------------------------------------------------- lifecycle

    def start(self) -> None:
        self.llm.load()
        self.stt.load()
        self.tts.load()
        self.input.start(self.submit)
        log.info(
            "walkie-ai %s ready: model=%s language=%s persona=%s (%s)",
            __version__,
            self.current_model.id,
            self.language,
            self.persona.name,
            self.persona_hash[:8],
        )
        greeting = greeting_for(self.persona, self.language)
        if greeting:
            log.info("greeting: %s", greeting)

    def stop(self) -> None:
        self.input.stop()

    def submit(self, event: InputEvent) -> None:
        """Thread-safe entry point for input backends."""
        self._queue.put(event)

    def run(self) -> None:
        self.start()
        try:
            while True:
                event = self._queue.get()
                if event.kind == "quit":
                    break
                self.handle(event)
        finally:
            self.stop()

    # ------------------------------------------------------------------ events

    def handle(self, event: InputEvent) -> None:
        handler = {
            "ptt_press": self._on_ptt_press,
            "ptt_release": self._on_ptt_release,
            "model": self._on_model,
            "lang": self._on_lang,
            "reset": self._on_reset,
        }.get(event.kind)
        if handler is None:
            log.warning("unknown input event: %r", event.kind)
            return
        handler()

    def _advance(self, event: Event) -> None:
        transition = self.machine.handle(event)
        if transition.changed:
            log.info(
                "state: %s -> %s (%s)",
                transition.before.value,
                transition.after.value,
                event.value,
            )
        else:
            log.debug("ignored %s in state %s", event.value, transition.before.value)

    def _on_ptt_press(self) -> None:
        if self.state not in (State.IDLE, State.SPEAKING):
            self._advance(Event.PTT_PRESS)
            return
        if self.state is State.SPEAKING:
            self.audio.stop_playback()
        self.audio.record_start()
        self.last_transcript = ""
        self.last_reply = ""
        self._advance(Event.PTT_PRESS)

    def _on_ptt_release(self) -> None:
        if self.state is not State.LISTENING:
            self._advance(Event.PTT_RELEASE)
            return
        samples = self.audio.record_stop()
        self._advance(Event.PTT_RELEASE)
        self._run_turn(samples)

    def _on_model(self) -> None:
        if self.state is not State.IDLE:
            return
        self._model_index = (self._model_index + 1) % len(self.models.slots)
        slot = self.current_model
        # Selection only in M0. Runtime swap (stop worker -> start new worker)
        # arrives with the model manager in M5.
        log.info("model selected: %s (runtime=%s; swap lands in M5)", slot.id, slot.runtime)

    def _on_lang(self) -> None:
        if self.state is not State.IDLE:
            return
        self._lang_index = (self._lang_index + 1) % len(self.config.languages)
        log.info("language selected: %s", self.language)

    def _on_reset(self) -> None:
        if self.state is State.ERROR:
            self._advance(Event.RESET)
        elif self.state is not State.IDLE:
            self.audio.stop_playback()
            self._advance(Event.CANCEL)
        self.history.clear()
        self.last_transcript = ""
        self.last_reply = ""
        log.info("conversation reset")

    # -------------------------------------------------------------------- turn

    def _run_turn(self, samples: np.ndarray) -> None:
        try:
            transcript = self.stt.transcribe(
                samples, self.config.audio.sample_rate, self.language
            ).strip()
            self.last_transcript = transcript
            log.info("user: %s", transcript)

            messages: list[dict[str, str]] = [{"role": "system", "content": self.persona.prompt}]
            messages.extend(self.history)
            messages.append({"role": "user", "content": transcript})

            reply = self.llm.chat(messages).strip()
            self.last_reply = reply
            log.info("assistant: %s", reply)

            self.history.extend(
                [
                    {"role": "user", "content": transcript},
                    {"role": "assistant", "content": reply},
                ]
            )
            self._trim_history()

            # M0: the whole reply is synthesized at once. Sentence-by-sentence
            # TTS (first sentence triggers playback while generation continues)
            # lands in M2.
            self._advance(Event.FIRST_SENTENCE)
            if self.state is State.SPEAKING:
                output = self.tts.synthesize(reply, self.language)
                self.audio.play(output, self.config.audio.sample_rate)
                self._advance(Event.PLAYBACK_DONE)
        except Exception:
            log.exception("turn failed")
            self.audio.stop_playback()
            self._advance(Event.FAIL)

    def _trim_history(self) -> None:
        keep = max(0, self.config.limits.history_turns) * 2
        if keep == 0:
            self.history = []
        elif len(self.history) > keep:
            self.history = self.history[-keep:]

    # ---------------------------------------------------------------- snapshot

    def snapshot(self) -> dict[str, Any]:
        """Read-only state for the LAN admin panel."""
        return {
            "version": __version__,
            "state": self.state.value,
            "model": self.current_model.id,
            "runtime": self.current_model.runtime,
            "language": self.language,
            "persona": self.persona.name,
            "persona_hash": self.persona_hash,
            "last_transcript": self.last_transcript,
            "last_reply": self.last_reply,
            "history_messages": len(self.history),
        }
