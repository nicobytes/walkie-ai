"""GPIO input backend: PTT/MODEL/RESET buttons + rotary LANG encoder (pending E10)."""

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable
from typing import Any

from walkie.hw.base import InputEvent

log = logging.getLogger(__name__)


def _press_handler(emit: Callable[[InputEvent], None], kind: str) -> Callable[[], None]:
    def handler() -> None:
        emit(InputEvent(kind))

    return handler


class GpioInput:
    """Read PTT (press + release), MODEL, RESET and a rotary LANG encoder.

    Buttons are wired to GND with internal pull-ups; the encoder A/B pins use
    gpiozero's RotaryEncoder. Real hardware validation and the final pin map
    are E10; unit tests inject fake factories.
    """

    name = "gpio"

    def __init__(
        self,
        *,
        ptt_pin: int = 17,
        model_pin: int = 27,
        lang_pin: int = 22,
        lang_b_pin: int = 24,
        reset_pin: int = 5,
        button_factory: Callable[[int], Any] | None = None,
        encoder_factory: Callable[[int, int], Any] | None = None,
    ) -> None:
        self._pins: tuple[tuple[int, str], ...] = (
            (ptt_pin, "ptt_press"),
            (model_pin, "model"),
            (reset_pin, "reset"),
        )
        self._encoder_pins = (lang_pin, lang_b_pin)
        self._button_factory = button_factory
        self._encoder_factory = encoder_factory
        self._buttons: list[Any] = []
        self._encoder: Any = None

    @staticmethod
    def _default_button(pin: int) -> Any:
        module: Any = importlib.import_module("gpiozero")
        button_cls: Any = module.Button
        button: Any = button_cls(pin, pull_up=True, bounce_time=0.05)
        return button

    @staticmethod
    def _default_encoder(pin_a: int, pin_b: int) -> Any:
        module: Any = importlib.import_module("gpiozero")
        encoder_cls: Any = module.RotaryEncoder
        encoder: Any = encoder_cls(pin_a, pin_b, max_steps=0)
        return encoder

    def start(self, emit: Callable[[InputEvent], None]) -> None:
        if self._buttons or self._encoder is not None:
            return
        factory = self._button_factory or self._default_button
        for pin, kind in self._pins:
            try:
                button = factory(pin)
            except Exception as exc:
                log.warning("could not open GPIO button on pin %d: %s", pin, exc)
                continue
            button.when_pressed = _press_handler(emit, kind)
            if kind == "ptt_press":
                button.when_released = _press_handler(emit, "ptt_release")
            self._buttons.append(button)
        encoder_factory = self._encoder_factory or self._default_encoder
        try:
            encoder = encoder_factory(*self._encoder_pins)
        except Exception as exc:
            log.warning("could not open rotary encoder: %s", exc)
            return
        encoder.when_rotated = _press_handler(emit, "lang")
        self._encoder = encoder

    def stop(self) -> None:
        devices = [*self._buttons, self._encoder]
        for device in devices:
            if device is None:
                continue
            close = getattr(device, "close", None)
            if callable(close):
                try:
                    close()
                except Exception as exc:
                    log.debug("GPIO device close failed: %s", exc)
        self._buttons = []
        self._encoder = None
