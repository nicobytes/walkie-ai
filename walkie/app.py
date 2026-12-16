"""Application orchestrator: state machine + mic + STT + LLM + TTS."""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from walkie import __version__
from walkie.audio.base import AudioIO
from walkie.audio.chunker import StreamingChunker
from walkie.audio.stt import STTBackend
from walkie.audio.tts import TTSBackend
from walkie.config import AppConfig, ModelsConfig, ModelSlot
from walkie.hw.base import InputBackend, InputEvent
from walkie.hw.led import STATE_COLORS, NullLed, StatusLed
from walkie.llm.backend import LLMBackend
from walkie.manager import ModelManager
from walkie.persona import Persona, greeting_for, persona_hash
from walkie.states import Event, Machine, State

log = logging.getLogger(__name__)

TTS_CHUNK_MAX_CHARS = 140


@dataclass
class _Turn:
    id: int
    language: str
    persona_prompt: str
    history: list[dict[str, str]]
    sample_rate: int
    cancelled: threading.Event = field(default_factory=threading.Event)
    failed: bool = False


class WalkieApp:
    """Half-duplex push-to-talk loop.

    Hold PTT -> record -> release -> transcribe -> generate -> speak -> idle.
    Turns run on background workers so the input loop stays responsive:
    tokens are chunked by sentence, synthesized while the previous chunk
    plays, and barge-in (PTT while thinking/speaking) cancels the turn.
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
        led: StatusLed | None = None,
        backend_factory: Callable[[ModelSlot], LLMBackend] | None = None,
        available_gb: Callable[[], float] | None = None,
    ) -> None:
        self.config = config
        self.models = models
        self.persona = persona
        self.input = input_backend
        self.audio = audio
        self.stt = stt
        self.tts = tts
        self.llm = llm
        self.led: StatusLed = led if led is not None else NullLed()
        self._backend_factory = backend_factory
        self._model_manager = (
            ModelManager(backend_factory, available_gb=available_gb)
            if backend_factory is not None
            else None
        )

        self.machine = Machine()
        self.persona_hash = persona_hash(persona)
        self.history: list[dict[str, str]] = []
        self.last_transcript = ""
        self.last_reply = ""

        self._model_index: int = self._index_of_model(config.default_model)
        self._lang_index: int = self._index_of_language(config.default_language)
        self._queue: queue.Queue[InputEvent] = queue.Queue()
        self._lock = threading.RLock()
        self._idle_cond = threading.Condition(self._lock)
        self._turn: _Turn | None = None
        self._turn_counter = 0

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
        self._update_led()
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
        self._cancel_active_turn()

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

    def wait_for_idle(self, timeout: float | None = None) -> bool:
        """Wait until the active turn finishes (used by tests and scripts)."""
        deadline = None if timeout is None else time.monotonic() + timeout
        with self._idle_cond:
            while self._turn is not None:
                if deadline is None:
                    self._idle_cond.wait()
                    continue
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                self._idle_cond.wait(remaining)
            return True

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
        with self._lock:
            transition = self.machine.handle(event)
            if transition.changed:
                log.info(
                    "state: %s -> %s (%s)",
                    transition.before.value,
                    transition.after.value,
                    event.value,
                )
                self._update_led()
            else:
                log.debug("ignored %s in state %s", event.value, transition.before.value)

    def _led_color(self) -> str:
        state = self.state
        if state is State.IDLE:
            return self.current_model.color
        return STATE_COLORS.get(state.value, self.current_model.color)

    def _update_led(self) -> None:
        try:
            self.led.set_color(self._led_color())
        except Exception as exc:
            log.warning("LED update failed: %s", exc)

    def _advance_for_turn(self, turn: _Turn, event: Event) -> None:
        with self._lock:
            if self._turn is not turn or turn.cancelled.is_set():
                return
            self._advance(event)

    def _clear_last(self) -> None:
        self.last_transcript = ""
        self.last_reply = ""

    def _cancel_active_turn(self) -> None:
        with self._lock:
            turn = self._turn
            if turn is None:
                return
            turn.cancelled.set()
            self._turn = None
            self._idle_cond.notify_all()
        self.audio.stop_playback()

    def _on_ptt_press(self) -> None:
        if self.state is State.IDLE:
            self.audio.record_start()
            self._clear_last()
            self._advance(Event.PTT_PRESS)
            return
        if self.state in (State.SPEAKING, State.THINKING):
            self._cancel_active_turn()
            self.audio.record_start()
            self._clear_last()
            self._advance(Event.PTT_PRESS)
            return
        self._advance(Event.PTT_PRESS)

    def _on_ptt_release(self) -> None:
        if self.state is not State.LISTENING:
            self._advance(Event.PTT_RELEASE)
            return
        samples = self.audio.record_stop()
        self._advance(Event.PTT_RELEASE)
        self._start_turn(samples)

    def _on_model(self) -> None:
        if self.state is not State.IDLE:
            return
        if len(self.models.slots) <= 1:
            log.info("model button ignored: only one slot configured")
            return
        next_index: int = (self._model_index + 1) % len(self.models.slots)
        slot = self.models.slots[next_index]
        if self._model_manager is None:
            # Selection only (single-slot prototype or tests without a factory).
            self._model_index = next_index
            self._update_led()
            log.info("model selected: %s (runtime=%s)", slot.id, slot.runtime)
            return
        self._advance(Event.SWAP_REQUEST)
        try:
            self._speak_swap_notice(slot)
            manager = self._model_manager
            new_backend = manager.swap(self.llm, slot)
            self.llm = new_backend
            self._model_index = next_index
            log.info("model swapped: %s (runtime=%s)", slot.id, slot.runtime)
            self._advance(Event.SWAP_DONE)
        except Exception:
            log.exception("model swap to %s failed", slot.id)
            self._advance(Event.FAIL)

    def _speak_swap_notice(self, slot: ModelSlot) -> None:
        text = f"Cambiando a {slot.id}." if self.language == "es" else f"Switching to {slot.id}."
        try:
            output, sample_rate = self.tts.synthesize(text, self.language)
            self.audio.play(output, sample_rate)
        except Exception as exc:
            log.warning("could not play swap notice: %s", exc)

    def _on_lang(self) -> None:
        if self.state is not State.IDLE:
            return
        self._lang_index = (self._lang_index + 1) % len(self.config.languages)
        log.info("language selected: %s", self.language)

    def _on_reset(self) -> None:
        self._cancel_active_turn()
        with self._lock:
            if self.state is State.ERROR:
                self._advance(Event.RESET)
            elif self.state is not State.IDLE:
                if self.state is State.LISTENING:
                    self.audio.record_stop()
                self._advance(Event.CANCEL)
            self.history.clear()
            self._clear_last()
        self.llm.reset()
        log.info("conversation reset")

    # -------------------------------------------------------------------- turn

    def _start_turn(self, samples: np.ndarray) -> None:
        with self._lock:
            self._turn_counter += 1
            turn = _Turn(
                id=self._turn_counter,
                language=self.language,
                persona_prompt=self.persona.prompt,
                history=list(self.history),
                sample_rate=self.config.audio.sample_rate,
            )
            self._turn = turn
        text_queue: queue.Queue[str | None] = queue.Queue()
        audio_queue: queue.Queue[tuple[np.ndarray, int] | None] = queue.Queue()

        threads = [
            threading.Thread(
                target=self._synthesize_worker,
                args=(turn, text_queue, audio_queue),
                name=f"tts-{turn.id}",
                daemon=True,
            ),
            threading.Thread(
                target=self._playback_worker,
                args=(turn, audio_queue),
                name=f"playback-{turn.id}",
                daemon=True,
            ),
            threading.Thread(
                target=self._llm_worker,
                args=(turn, samples, text_queue),
                name=f"llm-{turn.id}",
                daemon=True,
            ),
        ]
        for thread in threads:
            thread.start()

    def _llm_worker(
        self,
        turn: _Turn,
        samples: np.ndarray,
        text_queue: queue.Queue[str | None],
    ) -> None:
        try:
            transcript = self.stt.transcribe(samples, turn.sample_rate, turn.language).strip()
            if turn.cancelled.is_set():
                return
            with self._lock:
                if self._turn is not turn:
                    return
                self.last_transcript = transcript
            if not transcript:
                log.warning("empty transcript; skipping turn")
                return
            log.info("user: %s", transcript)

            messages: list[dict[str, str]] = [{"role": "system", "content": turn.persona_prompt}]
            messages.extend(turn.history)
            messages.append({"role": "user", "content": transcript})

            chunker = StreamingChunker(TTS_CHUNK_MAX_CHARS)
            streamed: list[str] = []

            def on_token(token: str) -> None:
                if turn.cancelled.is_set():
                    return
                streamed.append(token)
                for chunk in chunker.feed(token):
                    text_queue.put(chunk)

            reply = self.llm.chat(messages, on_token=on_token)
            if turn.cancelled.is_set():
                return
            if not streamed and reply.strip():
                for chunk in chunker.feed(reply):
                    text_queue.put(chunk)
            for chunk in chunker.flush():
                text_queue.put(chunk)

            final_reply = reply.strip() or "".join(streamed).strip()
            with self._lock:
                if self._turn is not turn or turn.cancelled.is_set():
                    return
                self.last_reply = final_reply
                log.info("assistant: %s", final_reply)
                self.history.extend(
                    [
                        {"role": "user", "content": transcript},
                        {"role": "assistant", "content": final_reply},
                    ]
                )
                self._trim_history()
        except Exception as exc:
            self._fail_turn(turn, exc)
        finally:
            text_queue.put(None)

    def _synthesize_worker(
        self,
        turn: _Turn,
        text_queue: queue.Queue[str | None],
        audio_queue: queue.Queue[tuple[np.ndarray, int] | None],
    ) -> None:
        try:
            while not turn.cancelled.is_set():
                try:
                    chunk = text_queue.get(timeout=0.05)
                except queue.Empty:
                    continue
                if chunk is None:
                    break
                if turn.cancelled.is_set():
                    break
                try:
                    audio, sample_rate = self.tts.synthesize(chunk, turn.language)
                except Exception as exc:
                    self._fail_turn(turn, exc)
                    break
                if turn.cancelled.is_set():
                    break
                audio_queue.put((audio, sample_rate))
        finally:
            audio_queue.put(None)

    def _playback_worker(
        self,
        turn: _Turn,
        audio_queue: queue.Queue[tuple[np.ndarray, int] | None],
    ) -> None:
        started = False
        try:
            while not turn.cancelled.is_set():
                try:
                    item = audio_queue.get(timeout=0.05)
                except queue.Empty:
                    continue
                if item is None:
                    break
                if turn.cancelled.is_set():
                    break
                audio, sample_rate = item
                if not started:
                    started = True
                    self._advance_for_turn(turn, Event.FIRST_SENTENCE)
                    if turn.cancelled.is_set():
                        break
                try:
                    self.audio.play(audio, sample_rate)
                except Exception as exc:
                    self._fail_turn(turn, exc)
                    break
            if not turn.cancelled.is_set():
                if not started:
                    self._advance_for_turn(turn, Event.FIRST_SENTENCE)
                self._advance_for_turn(turn, Event.PLAYBACK_DONE)
        except Exception as exc:
            self._fail_turn(turn, exc)
        finally:
            self._finish_turn(turn)

    def _fail_turn(self, turn: _Turn, exc: Exception) -> None:
        with self._lock:
            if self._turn is not turn or turn.cancelled.is_set():
                return
            first = not turn.failed
            turn.failed = True
            turn.cancelled.set()
            self.audio.stop_playback()
            self._advance(Event.FAIL)
        if first:
            log.error("turn failed: %s", exc)

    def _finish_turn(self, turn: _Turn) -> None:
        with self._lock:
            if self._turn is turn:
                self._turn = None
                self._idle_cond.notify_all()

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
            "llm": self.llm.name,
            "language": self.language,
            "persona": self.persona.name,
            "persona_hash": self.persona_hash,
            "last_transcript": self.last_transcript,
            "last_reply": self.last_reply,
            "history_messages": len(self.history),
        }
