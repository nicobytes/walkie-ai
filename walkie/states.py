"""Half-duplex state machine.

The machine is pure: no I/O, no threads. The single-threaded event loop in
``walkie.app`` owns it, so it is trivial to unit-test every transition.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class State(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    SWAPPING = "swapping"
    ERROR = "error"


class Event(str, Enum):
    PTT_PRESS = "ptt_press"
    PTT_RELEASE = "ptt_release"
    FIRST_SENTENCE = "first_sentence"
    PLAYBACK_DONE = "playback_done"
    SWAP_REQUEST = "swap_request"
    SWAP_DONE = "swap_done"
    CANCEL = "cancel"
    FAIL = "fail"
    RESET = "reset"


# Explicit table: anything not listed is ignored (state unchanged).
_TRANSITIONS: dict[tuple[State, Event], State] = {
    # Normal walkie-talkie cycle.
    (State.IDLE, Event.PTT_PRESS): State.LISTENING,
    (State.LISTENING, Event.PTT_RELEASE): State.THINKING,
    (State.THINKING, Event.FIRST_SENTENCE): State.SPEAKING,
    (State.SPEAKING, Event.PLAYBACK_DONE): State.IDLE,
    # Barge-in: pressing PTT while the model speaks or thinks starts listening.
    (State.SPEAKING, Event.PTT_PRESS): State.LISTENING,
    (State.THINKING, Event.PTT_PRESS): State.LISTENING,
    # Model swap is only allowed from IDLE.
    (State.IDLE, Event.SWAP_REQUEST): State.SWAPPING,
    (State.SWAPPING, Event.SWAP_DONE): State.IDLE,
    # Cancellation (RESET button) from any active state.
    (State.LISTENING, Event.CANCEL): State.IDLE,
    (State.THINKING, Event.CANCEL): State.IDLE,
    (State.SPEAKING, Event.CANCEL): State.IDLE,
    # Failures from any working state.
    (State.LISTENING, Event.FAIL): State.ERROR,
    (State.THINKING, Event.FAIL): State.ERROR,
    (State.SPEAKING, Event.FAIL): State.ERROR,
    (State.SWAPPING, Event.FAIL): State.ERROR,
    # Recovery.
    (State.ERROR, Event.RESET): State.IDLE,
    (State.ERROR, Event.CANCEL): State.IDLE,
}


@dataclass(frozen=True)
class Transition:
    event: Event
    before: State
    after: State

    @property
    def changed(self) -> bool:
        return self.before != self.after


class Machine:
    def __init__(self, initial: State = State.IDLE) -> None:
        self._state = initial

    @property
    def state(self) -> State:
        return self._state

    def handle(self, event: Event) -> Transition:
        before = self._state
        after = _TRANSITIONS.get((before, event), before)
        self._state = after
        return Transition(event=event, before=before, after=after)
