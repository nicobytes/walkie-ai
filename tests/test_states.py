from collections.abc import Sequence

import pytest

from walkie.states import Event, Machine, State


@pytest.mark.parametrize(
    ("events", "expected"),
    [
        ([], State.IDLE),
        ([Event.PTT_PRESS], State.LISTENING),
        ([Event.PTT_PRESS, Event.PTT_RELEASE], State.THINKING),
        ([Event.PTT_PRESS, Event.PTT_RELEASE, Event.FIRST_SENTENCE], State.SPEAKING),
        (
            [Event.PTT_PRESS, Event.PTT_RELEASE, Event.FIRST_SENTENCE, Event.PLAYBACK_DONE],
            State.IDLE,
        ),
    ],
)
def test_happy_path(events: Sequence[Event], expected: State) -> None:
    machine = Machine()
    for event in events:
        machine.handle(event)
    assert machine.state is expected


def test_barge_in_from_speaking_and_thinking():
    machine = Machine()
    for event in (Event.PTT_PRESS, Event.PTT_RELEASE, Event.FIRST_SENTENCE):
        machine.handle(event)
    assert machine.state is State.SPEAKING

    transition = machine.handle(Event.PTT_PRESS)
    assert machine.state is State.LISTENING
    assert transition.changed

    machine.handle(Event.PTT_RELEASE)
    assert machine.state is State.THINKING
    assert machine.handle(Event.PTT_PRESS).after is State.LISTENING


def test_swap_only_from_idle():
    machine = Machine()
    machine.handle(Event.PTT_PRESS)
    assert machine.handle(Event.SWAP_REQUEST).changed is False
    assert machine.state is State.LISTENING

    machine2 = Machine()
    assert machine2.handle(Event.SWAP_REQUEST).after is State.SWAPPING
    assert machine2.handle(Event.SWAP_DONE).after is State.IDLE


def test_failure_and_recovery():
    machine = Machine()
    machine.handle(Event.PTT_PRESS)
    machine.handle(Event.FAIL)
    assert machine.state is State.ERROR
    assert machine.handle(Event.PTT_PRESS).changed is False
    assert machine.handle(Event.RESET).after is State.IDLE


def test_cancel_returns_to_idle():
    machine = Machine()
    machine.handle(Event.PTT_PRESS)
    machine.handle(Event.CANCEL)
    assert machine.state is State.IDLE
    assert machine.handle(Event.CANCEL).changed is False


def test_unlisted_events_are_ignored():
    machine = Machine()
    transition = machine.handle(Event.PTT_RELEASE)
    assert transition.changed is False
    assert machine.state is State.IDLE
