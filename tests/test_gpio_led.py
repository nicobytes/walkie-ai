from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from walkie.app import WalkieApp
from walkie.audio.null import NullAudio
from walkie.audio.stt import MockSTT
from walkie.audio.tts import MockTTS
from walkie.config import load_config
from walkie.hw.base import InputEvent, NullInput
from walkie.hw.gpio import GpioInput
from walkie.hw.led import GpioLed, parse_hex_color
from walkie.llm.mock import MockBackend
from walkie.states import State

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


class _FakeButton:
    def __init__(self) -> None:
        self.when_pressed: Callable[[], None] | None = None
        self.when_released: Callable[[], None] | None = None
        self.closed = False

    def close(self) -> None:
        self.closed = True


class _FakeEncoder:
    def __init__(self) -> None:
        self.when_rotated: Callable[[], None] | None = None
        self.closed = False

    def close(self) -> None:
        self.closed = True


def test_gpio_input_maps_buttons_ptt_release_and_rotary_encoder() -> None:
    buttons: dict[int, _FakeButton] = {}
    encoder = _FakeEncoder()

    def factory(pin: int) -> Any:
        button = _FakeButton()
        buttons[pin] = button
        return button

    def encoder_factory(pin_a: int, pin_b: int) -> Any:
        assert (pin_a, pin_b) == (22, 24)
        return encoder

    gpio = GpioInput(
        ptt_pin=17,
        model_pin=27,
        lang_pin=22,
        lang_b_pin=24,
        reset_pin=5,
        button_factory=factory,
        encoder_factory=encoder_factory,
    )
    events: list[InputEvent] = []
    gpio.start(events.append)
    assert set(buttons) == {17, 27, 5}

    ptt = buttons[17]
    assert ptt.when_pressed is not None and ptt.when_released is not None
    ptt.when_pressed()
    ptt.when_released()
    assert encoder.when_rotated is not None
    encoder.when_rotated()
    for pin, kind in ((27, "model"), (5, "reset")):
        handler = buttons[pin].when_pressed
        assert handler is not None
        handler()
        assert events[-1] == InputEvent(kind)
    assert [event.kind for event in events] == [
        "ptt_press",
        "ptt_release",
        "lang",
        "model",
        "reset",
    ]
    gpio.stop()
    assert all(button.closed for button in buttons.values())
    assert encoder.closed


class _FakeStrip:
    def __init__(self) -> None:
        self.colors: list[tuple[int, int, int]] = []

    def set_color_rgb(self, red: int, green: int, blue: int) -> None:
        self.colors.append((red, green, blue))


def test_gpio_led_parses_hex_and_uses_injected_strip() -> None:
    strips: list[tuple[int, _FakeStrip]] = []

    def factory(pin: int) -> Any:
        strip = _FakeStrip()
        strips.append((pin, strip))
        return strip

    led = GpioLed(pin=18, strip_factory=factory)
    led.set_color("#60a5fa")
    assert strips == [(18, strips[0][1])]
    assert strips[0][1].colors == [(0x60, 0xA5, 0xFA)]
    assert parse_hex_color("#ffffff") == (255, 255, 255)
    with pytest.raises(ValueError, match="RGB colour"):
        led.set_color("#fff")


class _RecordingLed:
    name = "recording"

    def __init__(self) -> None:
        self.colors: list[str] = []

    def set_color(self, color: str) -> None:
        self.colors.append(color)


def test_app_led_colors_follow_state_and_model() -> None:
    config = load_config(CONFIG_DIR)
    led = _RecordingLed()
    app = WalkieApp(
        config.app,
        config.models,
        config.persona,
        input_backend=NullInput(),
        audio=NullAudio(),
        stt=MockSTT("hola"),
        tts=MockTTS(),
        llm=MockBackend(reply="Hola."),
        led=led,
    )
    app.start()
    model_color = config.models.get(config.app.default_model).color
    assert led.colors == [model_color]

    app.handle(InputEvent("ptt_press"))
    assert app.state is State.LISTENING
    assert led.colors[-1] == "#fbbf24"
    app.handle(InputEvent("ptt_release"))
    assert led.colors[-1] == "#38bdf8"
    assert app.wait_for_idle(2)
    assert app.state is State.IDLE
    assert led.colors[-1] == model_color
    assert led.colors == [model_color, "#fbbf24", "#38bdf8", "#c084fc", model_color]
