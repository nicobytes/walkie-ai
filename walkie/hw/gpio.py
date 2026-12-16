"""GPIO input backend: four tactile buttons via gpiozero (M4, pending E10 on Pi)."""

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
    """Read PTT (press + release), MODEL, LANG and RESET buttons.

    Buttons are wired to GND with internal pull-ups. Real hardware validation
    and the final pin map are E10; unit tests inject a fake button factory.
    """

    name = "gpio"

    def __init__(
        self,
        *,
        ptt_pin: int = 17,
        model_pin: int = 27,
        lang_pin: int = 22,
        reset_pin: int = 5,
        button_factory: Callable[[int], Any] | None = None,
    ) -> None:
        self._pins: tuple[tuple[int, str], ...] = (
            (ptt_pin, "ptt_press"),
            (model_pin, "model"),
            (lang_pin, "lang"),
            (reset_pin, "reset"),
        )
        self._button_factory = button_factory
        self._buttons: list[Any] = []

    @staticmethod
    def _default_button(pin: int) -> Any:
        module: Any = importlib.import_module("gpiozero")
        button_cls: Any = module.Button
        button: Any = button_cls(pin, pull_up=True, bounce_time=0.05)
        return button

    def start(self, emit: Callable[[InputEvent], None]) -> None:
        if self._buttons:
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

    def stop(self) -> None:
        for button in self._buttons:
            close = getattr(button, "close", None)
            if callable(close):
                try:
                    close()
                except Exception as exc:
                    log.debug("GPIO button close failed: %s", exc)
        self._buttons = []
