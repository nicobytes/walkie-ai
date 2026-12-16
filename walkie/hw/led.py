"""Status RGB LED backends (WS2812 on the Pi; null in dev/mock mode)."""

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable
from typing import Any, Protocol

log = logging.getLogger(__name__)

# State colours used when not idle; idle shows the active model slot colour.
STATE_COLORS: dict[str, str] = {
    "listening": "#fbbf24",
    "thinking": "#38bdf8",
    "speaking": "#c084fc",
    "swapping": "#fb923c",
    "error": "#f87171",
}


class StatusLed(Protocol):
    name: str

    def set_color(self, color: str) -> None: ...


class NullLed:
    name = "null"

    def set_color(self, color: str) -> None:
        return None


def parse_hex_color(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"invalid RGB colour: {color!r}")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


class _RpiWs281xStrip:
    """Minimal rpi_ws281x wrapper for one WS2812 pixel."""

    def __init__(self, pin: int, brightness: int) -> None:
        module: Any = importlib.import_module("rpi_ws281x")
        color_cls: Any = module.Color
        pixel_strip_cls: Any = module.PixelStrip
        strip_type: Any = module.WS2811_STRIP_GRB
        self._color: Any = color_cls
        self._strip: Any = pixel_strip_cls(
            1,
            pin,
            freq_hz=800_000,
            dma=10,
            invert=False,
            brightness=brightness,
            channel=0,
            strip_type=strip_type,
        )
        self._strip.begin()

    def set_color_rgb(self, red: int, green: int, blue: int) -> None:
        self._strip.setPixelColor(0, self._color(red, green, blue))
        self._strip.show()


class GpioLed:
    """WS2812 status LED on a GPIO pin (hardware validation pending E10)."""

    name = "gpio"

    def __init__(
        self,
        pin: int = 18,
        *,
        brightness: int = 64,
        strip_factory: Callable[[int], Any] | None = None,
    ) -> None:
        self.pin = pin
        self.brightness = brightness
        self._strip_factory = strip_factory
        self._strip: Any = None

    def _ensure_strip(self) -> Any:
        if self._strip is None:
            if self._strip_factory is not None:
                self._strip = self._strip_factory(self.pin)
            else:
                self._strip = _RpiWs281xStrip(self.pin, self.brightness)
        return self._strip

    def set_color(self, color: str) -> None:
        red, green, blue = parse_hex_color(color)
        self._ensure_strip().set_color_rgb(red, green, blue)
